"""
CLI命令行入口模块
支持 scan、report、visualize、export 四个子命令
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional, List

# 导入项目模块
from .regulation_parser import RegulationParser
from .indicator_extractor import IndicatorExtractor
from .hospital_data_adapter import HospitalDataAdapter, MockDataGenerator
from .gap_detector import GapDetector
from .gap_report_generator import GapReportGenerator
from .gap_visualizer import GapVisualizer, load_gap_results
from .pdf_exporter import PDFExporter, create_pdf_exporter_from_json
from .setup_wizard import SetupWizard
from .exceptions import (
    ComplianceScannerError,
    RegulationParseError,
    DataNotFoundError,
    GapDetectionError,
    ExportError
)


def print_error(error: Exception) -> None:
    """友好地打印错误信息（中文）"""
    if isinstance(error, ComplianceScannerError):
        print(f"\n{'='*60}", file=sys.stderr)
        print(f"错误: {error.message}", file=sys.stderr)
        if error.details:
            for key, value in error.details.items():
                print(f"  - {key}: {value}", file=sys.stderr)
        if error.suggestion:
            print(f"\n解决建议: {error.suggestion}", file=sys.stderr)
        print(f"{'='*60}\n", file=sys.stderr)
    else:
        print(f"\n{'='*60}", file=sys.stderr)
        print(f"错误: {error}", file=sys.stderr)
        print(f"{'='*60}\n", file=sys.stderr)


def setup_logging(verbose: bool = False) -> logging.Logger:
    """配置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    return logging.getLogger("compliance-gap-scanner")


def load_config(config_path: Optional[str]) -> dict:
    """加载配置文件"""
    if config_path is None:
        return {}

    import yaml
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception as e:
        print(f"警告: 无法加载配置文件 {config_path}: {e}")
        return {}


def cmd_scan(args, logger: logging.Logger) -> int:
    """执行差距扫描命令"""
    logger.info("=" * 60)
    logger.info("开始执行差距扫描")
    logger.info("=" * 60)

    try:
        # 1. 解析法规文件
        logger.info(f"步骤1: 解析法规文件 - {args.regulation_dir}")
        parser = RegulationParser()

        all_clauses = []
        regulations_info = []

        if os.path.isdir(args.regulation_dir):
            for filename in os.listdir(args.regulation_dir):
                if filename.endswith((".txt", ".md", ".json")):
                    filepath = os.path.join(args.regulation_dir, filename)
                    try:
                        regulation = parser.parse_file(filepath)
                        clause_dicts = [c.to_dict() for c in regulation.clauses]
                        all_clauses.extend(clause_dicts)
                        regulations_info.append({
                            "name": regulation.name,
                            "file_path": filepath,
                            "clause_count": len(regulation.clauses)
                        })
                        logger.info(f"  解析完成: {filename}, 条款数: {len(regulation.clauses)}")
                    except Exception as e:
                        logger.warning(f"  解析失败: {filename}, 错误: {e}")
        elif os.path.isfile(args.regulation_dir):
            regulation = parser.parse_file(args.regulation_dir)
            clause_dicts = [c.to_dict() for c in regulation.clauses]
            all_clauses = clause_dicts
            regulations_info.append({
                "name": regulation.name,
                "file_path": args.regulation_dir,
                "clause_count": len(regulation.clauses)
            })
            logger.info(f"  解析完成: {args.regulation_dir}, 条款数: {len(regulation.clauses)}")

        logger.info(f"法规解析完成: 共 {len(all_clauses)} 条条款")

        # 2. 抽取指标规则
        logger.info("步骤2: 抽取指标规则")
        extractor = IndicatorExtractor()
        regulation_name = regulations_info[0]["name"] if regulations_info else "未知法规"
        rules = extractor.build_rule_mapping(all_clauses, regulation_name)
        logger.info(f"指标规则抽取完成: 共 {len(rules)} 条规则")

        if args.save_rules:
            rules_file = os.path.join(args.output, "indicator_rules.json")
            extractor.save_rules(rules_file)
            logger.info(f"规则已保存: {rules_file}")

        # 3. 加载院内数据
        logger.info(f"步骤3: 加载院内数据 - {args.hospital_data}")

        # 优先使用院内真实数据文件
        if args.hospital_data and os.path.exists(args.hospital_data):
            adapter = HospitalDataAdapter()
            adapter.load_from_json(args.hospital_data)
        else:
            # 如果没有提供数据文件，尝试使用示例数据或生成模拟数据
            sample_data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "data", "sample_hospital_metrics.json"
            )
            if os.path.exists(sample_data_path):
                adapter = HospitalDataAdapter()
                adapter.load_from_json(sample_data_path)
                logger.info(f"使用示例数据: {sample_data_path}")
            else:
                # 生成模拟数据
                generator = MockDataGenerator()
                mock_metrics = generator.generate_metrics(
                    departments=None,
                    metrics=None,
                    periods=["2024Q1"]
                )
                adapter = HospitalDataAdapter()
                adapter.metrics = mock_metrics
                adapter._update_index()
                logger.info("使用自动生成的模拟数据")

        logger.info(f"院内数据加载完成: 科室数={len(adapter.departments)}, 指标数={len(adapter.metric_names)}")

        # 4. 执行差距检测
        logger.info("步骤4: 执行差距检测")
        detector = GapDetector(rules, adapter)
        gaps = detector.detect_gaps()
        summary = detector.gaps_summary

        logger.info(f"差距检测完成:")
        logger.info(f"  - 总检测项: {summary.get('total_count', 0)}")
        logger.info(f"  - 合规项: {summary.get('compliant_count', 0)}")
        logger.info(f"  - 不合规项: {summary.get('non_compliant_count', 0)}")
        logger.info(f"  - 合规率: {summary.get('compliance_rate', 0)}%")
        logger.info(f"  - 平均严重度: {summary.get('avg_severity', 0)}分")

        # 5. 保存扫描结果
        os.makedirs(args.output, exist_ok=True)
        result_file = os.path.join(args.output, "scan_result.json")

        result_data = {
            "gaps": [g.to_dict() for g in gaps],
            "summary": summary,
            "metadata": {
                "regulation_count": len(regulations_info),
                "clause_count": len(all_clauses),
                "rule_count": len(rules),
                "department_count": len(adapter.departments),
            }
        }

        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)

        logger.info(f"扫描结果已保存: {result_file}")

        # 6. 生成汇总报告
        logger.info("步骤5: 生成汇总报告")
        report_generator = GapReportGenerator(gaps, summary)
        summary_report = report_generator.generate_summary_report()

        summary_file = os.path.join(args.output, "summary_report.json")
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary_report, f, ensure_ascii=False, indent=2)
        logger.info(f"汇总报告已保存: {summary_file}")

        # 打印汇总信息
        print("\n" + "=" * 60)
        print("扫描完成！")
        print("=" * 60)
        print(f"总检测项: {summary.get('total_count', 0)}")
        print(f"不合规项: {summary.get('non_compliant_count', 0)}")
        print(f"合规率: {summary.get('compliance_rate', 0)}%")
        print(f"平均严重度: {summary.get('avg_severity', 0)}分")
        print(f"\n结果文件: {result_file}")
        print(f"汇总报告: {summary_file}")
        print("=" * 60)

        return 0

    except (RegulationParseError, DataNotFoundError, GapDetectionError) as e:
        print_error(e)
        logger.error(f"扫描执行失败: {e}", exc_info=True)
        return 1
    except Exception as e:
        print_error(e)
        logger.error(f"扫描执行失败: {e}", exc_info=True)
        return 1


def cmd_report(args, logger: logging.Logger) -> int:
    """生成差距报告命令"""
    logger.info("生成差距报告")

    try:
        # 加载扫描结果
        if not os.path.exists(args.scan_result):
            logger.error(f"扫描结果文件不存在: {args.scan_result}")
            return 1

        with open(args.scan_result, "r", encoding="utf-8") as f:
            data = json.load(f)

        gaps_data = data.get("gaps", [])
        summary = data.get("summary", {})

        # 导入 GapResult
        from .gap_detector import GapResult
        gaps = [GapResult.from_dict(g) for g in gaps_data]

        # 生成报告
        report_generator = GapReportGenerator(gaps, summary)

        if args.format == "json":
            output_file = args.output or "gap_report.json"
            report_generator.export_to_json(output_file)
            logger.info(f"报告已导出: {output_file}")
            print(f"\n报告已生成: {output_file}")

        elif args.format == "department":
            output_dir = args.output or "department_reports"
            os.makedirs(output_dir, exist_ok=True)
            report_generator.export_department_reports_to_json(output_dir)
            logger.info(f"科室报告已导出: {output_dir}")
            print(f"\n科室报告已生成: {output_dir}")

        elif args.format == "summary":
            summary_report = report_generator.generate_summary_report()
            output_file = args.output or "summary_report.json"
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(summary_report, f, ensure_ascii=False, indent=2)
            logger.info(f"汇总报告已导出: {output_file}")
            print(f"\n汇总报告已生成: {output_file}")

        elif args.format == "suggestions":
            suggestions = report_generator.generate_remediation_suggestions(min_severity=args.min_severity)
            output_file = args.output or "remediation_suggestions.json"
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump([s.to_dict() for s in suggestions], f, ensure_ascii=False, indent=2)
            logger.info(f"整改建议已导出: {output_file}")
            print(f"\n整改建议已生成: {output_file}")

        return 0

    except (RegulationParseError, DataNotFoundError, GapDetectionError) as e:
        print_error(e)
        logger.error(f"报告生成失败: {e}", exc_info=True)
        return 1
    except Exception as e:
        print_error(e)
        logger.error(f"报告生成失败: {e}", exc_info=True)
        return 1


def cmd_visualize(args, logger: logging.Logger) -> int:
    """生成可视化图表命令"""
    logger.info("生成可视化图表")

    try:
        # 加载扫描结果
        if not os.path.exists(args.scan_result):
            logger.error(f"扫描结果文件不存在: {args.scan_result}")
            return 1

        with open(args.scan_result, "r", encoding="utf-8") as f:
            data = json.load(f)

        gaps_data = data.get("gaps", [])
        summary = data.get("summary", {})

        from .gap_detector import GapResult
        gaps = [GapResult.from_dict(g) for g in gaps_data]

        visualizer = GapVisualizer(gaps, summary)

        output_file = args.output or "gap_dashboard.html"

        # 根据图表类型生成不同图表
        if args.chart_type == "dashboard":
            fig = visualizer.generate_dashboard()
        elif args.chart_type == "heatmap":
            fig = visualizer.plot_department_heatmap()
        elif args.chart_type == "severity":
            fig = visualizer.plot_severity_distribution()
        elif args.chart_type == "compliance_rate":
            fig = visualizer.plot_metric_compliance_rate()
        elif args.chart_type == "attribution":
            fig = visualizer.plot_attribution_distribution()
        else:
            logger.error(f"未知的图表类型: {args.chart_type}")
            return 1

        visualizer.export_to_html(fig, output_file)
        logger.info(f"可视化图表已导出: {output_file}")
        print(f"\n可视化图表已生成: {output_file}")

        return 0

    except (RegulationParseError, DataNotFoundError, GapDetectionError) as e:
        print_error(e)
        logger.error(f"可视化生成失败: {e}", exc_info=True)
        return 1
    except Exception as e:
        print_error(e)
        logger.error(f"可视化生成失败: {e}", exc_info=True)
        return 1


def cmd_setup(args, logger: logging.Logger) -> int:
    """运行配置向导命令"""
    import os as _os
    project_root = args.project_root or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    wizard = SetupWizard(project_root=project_root)
    return wizard.run()


def cmd_export(args, logger: logging.Logger) -> int:
    """导出PDF报告命令"""
    logger.info("导出PDF报告")

    try:
        # 加载扫描结果
        if not os.path.exists(args.scan_result):
            logger.error(f"扫描结果文件不存在: {args.scan_result}")
            return 1

        with open(args.scan_result, "r", encoding="utf-8") as f:
            data = json.load(f)

        gaps_data = data.get("gaps", [])
        summary = data.get("summary", {})

        from .gap_detector import GapResult
        gaps = [GapResult.from_dict(g) for g in gaps_data]

        output_dir = os.path.dirname(args.output) if args.output else "output"
        os.makedirs(output_dir, exist_ok=True)

        exporter = PDFExporter(gaps, summary, output_dir)

        if args.export_type == "summary":
            output_file = exporter.export_summary_pdf(
                file_path=args.output,
                hospital_name=args.hospital_name or "某医院",
                scan_period=args.period or ""
            )
            print(f"\n汇总PDF已生成: {output_file}")

        elif args.export_type == "department":
            if not args.department:
                logger.error("导出单科室PDF需要指定 --department 参数")
                return 1
            output_file = exporter.export_department_pdf(
                department=args.department,
                file_path=args.output,
                hospital_name=args.hospital_name or "某医院"
            )
            print(f"\n科室PDF已生成: {output_file}")

        elif args.export_type == "all":
            output_files = exporter.export_all_departments_pdf(
                output_dir=output_dir,
                hospital_name=args.hospital_name or "某医院"
            )
            print(f"\n批量科室PDF已生成: {len(output_files)} 个文件")
            for f in output_files:
                print(f"  - {f}")

        elif args.export_type == "combined":
            output_file = exporter.export_combined_pdf(
                file_path=args.output,
                hospital_name=args.hospital_name or "某医院",
                scan_period=args.period or ""
            )
            print(f"\n合并PDF已生成: {output_file}")

        return 0

    except (RegulationParseError, DataNotFoundError, GapDetectionError, ExportError) as e:
        print_error(e)
        logger.error(f"PDF导出失败: {e}", exc_info=True)
        return 1
    except Exception as e:
        print_error(e)
        logger.error(f"PDF导出失败: {e}", exc_info=True)
        return 1


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="compliance-gap-scanner",
        description="合规差距扫描台账 - 录入监管法规清单，对接院内运行数据，自动检查合规差距并输出整改建议清单"
    )

    parser.add_argument(
        "--config", "-c",
        help="配置文件路径 (YAML/JSON)",
        dest="config"
    )

    parser.add_argument(
        "--verbose", "-v",
        help="显示详细日志",
        action="store_true"
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # ===== scan 子命令 =====
    scan_parser = subparsers.add_parser("scan", help="执行差距扫描")
    scan_parser.add_argument(
        "--regulation-dir", "-r",
        required=True,
        help="法规文件目录或单个法规文件路径"
    )
    scan_parser.add_argument(
        "--hospital-data", "-d",
        help="院内运行数据文件路径 (JSON/CSV)"
    )
    scan_parser.add_argument(
        "--output", "-o",
        default="output",
        help="输出目录路径"
    )
    scan_parser.add_argument(
        "--save-rules",
        action="store_true",
        help="保存抽取的指标规则"
    )

    # ===== report 子命令 =====
    report_parser = subparsers.add_parser("report", help="生成差距报告")
    report_parser.add_argument(
        "--scan-result", "-s",
        required=True,
        help="扫描结果JSON文件路径"
    )
    report_parser.add_argument(
        "--format", "-f",
        choices=["json", "department", "summary", "suggestions"],
        default="summary",
        help="报告格式"
    )
    report_parser.add_argument(
        "--output", "-o",
        help="输出文件路径"
    )
    report_parser.add_argument(
        "--min-severity",
        type=float,
        default=0.0,
        help="最低严重度阈值 (用于整改建议)"
    )

    # ===== visualize 子命令 =====
    visualize_parser = subparsers.add_parser("visualize", help="生成可视化图表")
    visualize_parser.add_argument(
        "--scan-result", "-s",
        required=True,
        help="扫描结果JSON文件路径"
    )
    visualize_parser.add_argument(
        "--chart-type", "-t",
        choices=["dashboard", "heatmap", "severity", "compliance_rate", "attribution"],
        default="dashboard",
        help="图表类型"
    )
    visualize_parser.add_argument(
        "--output", "-o",
        default="gap_dashboard.html",
        help="输出HTML文件路径"
    )

    # ===== export 子命令 =====
    export_parser = subparsers.add_parser("export", help="导出PDF报告")
    export_parser.add_argument(
        "--scan-result", "-s",
        required=True,
        help="扫描结果JSON文件路径"
    )
    export_parser.add_argument(
        "--export-type", "-e",
        choices=["summary", "department", "all", "combined"],
        default="summary",
        help="导出类型"
    )
    export_parser.add_argument(
        "--output", "-o",
        help="输出文件路径"
    )
    export_parser.add_argument(
        "--department",
        help="科室名称 (用于单科室导出)"
    )
    export_parser.add_argument(
        "--hospital-name",
        help="医院名称"
    )
    export_parser.add_argument(
        "--period",
        help="扫描周期"
    )

    # ===== setup 子命令 =====
    setup_parser = subparsers.add_parser("setup", help="运行交互式配置向导")
    setup_parser.add_argument(
        "--project-root", "-p",
        help="项目根目录路径",
        dest="project_root"
    )

    return parser


def main():
    """CLI主入口"""
    parser = create_parser()
    args = parser.parse_args()

    # 设置日志
    logger = setup_logging(args.verbose)

    # 如果没有子命令，显示帮助
    if not args.command:
        parser.print_help()
        return 0

    # 执行对应子命令
    if args.command == "scan":
        return cmd_scan(args, logger)
    elif args.command == "report":
        return cmd_report(args, logger)
    elif args.command == "visualize":
        return cmd_visualize(args, logger)
    elif args.command == "export":
        return cmd_export(args, logger)
    elif args.command == "setup":
        return cmd_setup(args, logger)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())