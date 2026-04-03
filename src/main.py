"""
合规差距扫描台账 - 主程序入口
整合所有模块，实现一键扫描命令
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False

from .regulation_parser import RegulationParser
from .indicator_extractor import IndicatorExtractor
from .hospital_data_adapter import HospitalDataAdapter, MockDataGenerator
from .rag_retriever import RAGRetriever
from .gap_detector import GapDetector, GapResult
from .gap_report_generator import GapReportGenerator
from .gap_visualizer import GapVisualizer
from .pdf_exporter import PDFExporter


class ComplianceGapScanner:
    """
    合规差距扫描台账主类
    整合 Parser + Adapter + RAG + Detector + Reporter + Visualizer + Exporter
    实现一键执行法规解析→指标抽取→院内数据加载→差距扫描→报告生成→可视化
    """

    def __init__(
        self,
        regulation_path: Optional[str] = None,
        data_path: Optional[str] = None,
        output_dir: str = "output",
        hospital_name: str = "某医院",
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化扫描器

        Args:
            regulation_path: 法规文件或目录路径
            data_path: 院内数据文件路径
            output_dir: 输出目录
            hospital_name: 医院名称（用于报告）
            logger: 日志记录器
        """
        self.regulation_path = regulation_path
        self.data_path = data_path
        self.output_dir = output_dir
        self.hospital_name = hospital_name

        # 日志配置
        self.logger = logger or logging.getLogger(__name__)

        # 各模块实例
        self.parser: Optional[RegulationParser] = None
        self.extractor: Optional[IndicatorExtractor] = None
        self.data_adapter: Optional[HospitalDataAdapter] = None
        self.rag_retriever: Optional[RAGRetriever] = None
        self.detector: Optional[GapDetector] = None
        self.report_generator: Optional[GapReportGenerator] = None
        self.visualizer: Optional[GapVisualizer] = None
        self.pdf_exporter: Optional[PDFExporter] = None

        # 结果数据
        self.gaps: List[GapResult] = []
        self.summary: Dict[str, Any] = {}
        self.regulations_info: List[Dict[str, Any]] = []

        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

    def _setup_logging(self, verbose: bool = False) -> None:
        """配置日志"""
        level = logging.DEBUG if verbose else logging.INFO
        logging.basicConfig(
            level=level,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        self.logger = logging.getLogger("ComplianceGapScanner")

    def _progress_wrapper(self, iterable, desc: str, total: Optional[int] = None):
        """进度条封装"""
        if TQDM_AVAILABLE:
            return tqdm(iterable, desc=desc, total=total)
        return iterable

    def _parse_regulations(self) -> List[Dict[str, Any]]:
        """
        解析法规文件

        Returns:
            条款列表
        """
        self.logger.info(f"解析法规文件: {self.regulation_path}")

        if not self.regulation_path or not os.path.exists(self.regulation_path):
            raise FileNotFoundError(f"法规文件不存在: {self.regulation_path}")

        self.parser = RegulationParser()
        all_clauses = []
        self.regulations_info = []

        if os.path.isdir(self.regulation_path):
            # 目录：遍历所有法规文件
            for filename in self._progress_wrapper(
                os.listdir(self.regulation_path),
                desc="扫描法规文件"
            ):
                if filename.endswith((".txt", ".md", ".json", ".pdf", ".docx")):
                    filepath = os.path.join(self.regulation_path, filename)
                    try:
                        regulation = self.parser.parse_file(filepath)
                        clause_dicts = [c.to_dict() for c in regulation.clauses]
                        all_clauses.extend(clause_dicts)
                        self.regulations_info.append({
                            "name": regulation.name,
                            "file_path": filepath,
                            "clause_count": len(regulation.clauses)
                        })
                        self.logger.info(f"  解析完成: {filename}, 条款数: {len(regulation.clauses)}")
                    except Exception as e:
                        self.logger.warning(f"  解析失败: {filename}, 错误: {e}")

        elif os.path.isfile(self.regulation_path):
            # 单个文件
            regulation = self.parser.parse_file(self.regulation_path)
            all_clauses = [c.to_dict() for c in regulation.clauses]
            self.regulations_info.append({
                "name": regulation.name,
                "file_path": self.regulation_path,
                "clause_count": len(regulation.clauses)
            })
            self.logger.info(f"解析完成: {self.regulation_path}, 条款数: {len(all_clauses)}")

        self.logger.info(f"法规解析完成: 共 {len(all_clauses)} 条条款")
        return all_clauses

    def _extract_indicator_rules(self, clauses: List[Dict[str, Any]]) -> List:
        """
        从条款中抽取指标规则

        Args:
            clauses: 条款列表

        Returns:
            指标规则列表
        """
        self.logger.info("抽取指标规则")

        self.extractor = IndicatorExtractor()
        regulation_name = self.regulations_info[0]["name"] if self.regulations_info else "未知法规"
        rules = self.extractor.build_rule_mapping(clauses, regulation_name)

        self.logger.info(f"指标规则抽取完成: 共 {len(rules)} 条规则")
        return rules

    def _load_hospital_data(self):
        """加载院内数据"""
        self.logger.info(f"加载院内数据: {self.data_path}")

        if self.data_path and os.path.exists(self.data_path):
            # 使用提供的真实数据文件
            self.data_adapter = HospitalDataAdapter()
            self.data_adapter.load_from_json(self.data_path)
            self.logger.info(f"使用真实数据: {self.data_path}")
        else:
            # 使用或生成模拟数据
            sample_data_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "data", "sample_hospital_metrics.json"
            )

            if os.path.exists(sample_data_path):
                self.data_adapter = HospitalDataAdapter()
                self.data_adapter.load_from_json(sample_data_path)
                self.logger.info(f"使用示例数据: {sample_data_path}")
            else:
                # 生成模拟数据
                generator = MockDataGenerator(seed=42)
                mock_metrics = generator.generate_metrics(
                    departments=None,
                    metrics=None,
                    periods=["2024Q1"]
                )
                self.data_adapter = HospitalDataAdapter()
                self.data_adapter.metrics = mock_metrics
                self.data_adapter._update_index()
                self.logger.info("使用自动生成的模拟数据")

        self.logger.info(
            f"院内数据加载完成: 科室数={len(self.data_adapter.departments)}, "
            f"指标数={len(self.data_adapter.metric_names)}"
        )

    def _init_rag_retriever(self, clauses: List[Dict[str, Any]]) -> None:
        """
        初始化RAG检索器

        Args:
            clauses: 条款列表
        """
        self.logger.info("初始化RAG检索器")

        self.rag_retriever = RAGRetriever()

        # 尝试初始化embedding模型和向量数据库
        if self.rag_retriever.initialize():
            # 向量化条款
            clause_embeddings = self.rag_retriever.embed_clauses(clauses)
            if clause_embeddings:
                self.rag_retriever.add_clauses_to_collection(clause_embeddings)
                self.logger.info(f"RAG检索器初始化完成: {len(clause_embeddings)} 条条款已向量化")

        # 同时建立BM25索引作为备选
        self.rag_retriever.index_clauses_for_bm25(clauses)

    def _detect_gaps(self, rules: List) -> List[GapResult]:
        """
        执行差距检测

        Args:
            rules: 指标规则列表

        Returns:
            差距结果列表
        """
        self.logger.info("执行差距检测")

        self.detector = GapDetector(rules, self.data_adapter)
        gaps = self.detector.detect_gaps()
        self.summary = self.detector.gaps_summary

        self.logger.info(f"差距检测完成:")
        self.logger.info(f"  - 总检测项: {self.summary.get('total_count', 0)}")
        self.logger.info(f"  - 合规项: {self.summary.get('compliant_count', 0)}")
        self.logger.info(f"  - 不合规项: {self.summary.get('non_compliant_count', 0)}")
        self.logger.info(f"  - 合规率: {self.summary.get('compliance_rate', 0)}%")
        self.logger.info(f"  - 平均严重度: {self.summary.get('avg_severity', 0)}分")

        return gaps

    def _generate_reports(self) -> None:
        """生成报告"""
        self.logger.info("生成差距报告")

        self.report_generator = GapReportGenerator(self.gaps, self.summary)
        self.logger.info("报告生成完成")

    def _generate_visualizations(self, output_format: str = "html") -> Optional[str]:
        """
        生成可视化

        Args:
            output_format: 输出格式 (html/pdf)

        Returns:
            可视化文件路径
        """
        self.logger.info("生成可视化图表")

        self.visualizer = GapVisualizer(self.gaps, self.summary)

        if output_format == "html":
            # 生成HTML仪表板
            output_file = os.path.join(self.output_dir, "gap_dashboard.html")
            fig = self.visualizer.generate_dashboard()
            self.visualizer.export_to_html(fig, output_file)
            self.logger.info(f"可视化HTML已导出: {output_file}")
            return output_file

        return None

    def _export_pdf(self, export_type: str = "summary") -> Optional[str]:
        """
        导出PDF报告

        Args:
            export_type: 导出类型 (summary/department/all/combined)

        Returns:
            PDF文件路径
        """
        self.logger.info(f"导出PDF报告: {export_type}")

        self.pdf_exporter = PDFExporter(
            self.gaps,
            self.summary,
            output_dir=self.output_dir
        )

        if export_type == "summary":
            output_file = self.pdf_exporter.export_summary_pdf(
                hospital_name=self.hospital_name
            )
            return output_file
        elif export_type == "combined":
            output_file = self.pdf_exporter.export_combined_pdf(
                hospital_name=self.hospital_name
            )
            return output_file

        return None

    def _save_scan_results(self) -> str:
        """
        保存扫描结果

        Returns:
            扫描结果文件路径
        """
        result_file = os.path.join(self.output_dir, "scan_result.json")

        result_data = {
            "gaps": [g.to_dict() for g in self.gaps],
            "summary": self.summary,
            "metadata": {
                "regulation_count": len(self.regulations_info),
                "clause_count": sum(r["clause_count"] for r in self.regulations_info),
                "rule_count": len(self.extractor.rules) if self.extractor else 0,
                "department_count": len(self.data_adapter.departments) if self.data_adapter else 0,
                "hospital_name": self.hospital_name
            }
        }

        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"扫描结果已保存: {result_file}")
        return result_file

    def _save_summary_report(self) -> str:
        """
        保存汇总报告

        Returns:
            汇总报告文件路径
        """
        summary_file = os.path.join(self.output_dir, "summary_report.json")
        summary_report = self.report_generator.generate_summary_report()

        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary_report, f, ensure_ascii=False, indent=2)

        self.logger.info(f"汇总报告已保存: {summary_file}")
        return summary_file

    def run(
        self,
        formats: Optional[List[str]] = None,
        hospital_name: Optional[str] = None,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        一键执行完整扫描流程

        Args:
            formats: 输出格式列表，支持 ["json", "html", "pdf"]
            hospital_name: 医院名称
            verbose: 是否显示详细日志

        Returns:
            执行结果字典
        """
        # 配置日志
        self._setup_logging(verbose)

        if hospital_name:
            self.hospital_name = hospital_name

        if formats is None:
            formats = ["json"]

        self.logger.info("=" * 60)
        self.logger.info("开始合规差距扫描")
        self.logger.info("=" * 60)

        result = {
            "success": False,
            "output_dir": self.output_dir,
            "files": {},
            "summary": {}
        }

        try:
            # 步骤1: 解析法规
            with self._progress_wrapper([], desc="解析法规", total=1):
                clauses = self._parse_regulations()

            # 步骤2: 抽取指标规则
            with self._progress_wrapper([], desc="抽取指标规则", total=1):
                rules = self._extract_indicator_rules(clauses)

            # 步骤3: 加载院内数据
            with self._progress_wrapper([], desc="加载院内数据", total=1):
                self._load_hospital_data()

            # 步骤4: 初始化RAG检索器（可选）
            try:
                self._init_rag_retriever(clauses)
            except Exception as e:
                self.logger.warning(f"RAG检索器初始化失败: {e}")

            # 步骤5: 执行差距检测
            with self._progress_wrapper([], desc="检测合规差距", total=1):
                self.gaps = self._detect_gaps(rules)

            # 步骤6: 生成报告
            with self._progress_wrapper([], desc="生成报告", total=1):
                self._generate_reports()

            # 步骤7: 输出各格式结果
            for fmt in formats:
                if fmt == "json":
                    result["files"]["scan_result"] = self._save_scan_results()
                    result["files"]["summary_report"] = self._save_summary_report()
                elif fmt == "html":
                    result["files"]["dashboard"] = self._generate_visualizations("html")
                elif fmt == "pdf":
                    result["files"]["pdf"] = self._export_pdf("summary")

            # 汇总信息
            result["summary"] = {
                "total_gaps": self.summary.get("total_count", 0),
                "non_compliant": self.summary.get("non_compliant_count", 0),
                "compliance_rate": self.summary.get("compliance_rate", 0),
                "avg_severity": self.summary.get("avg_severity", 0)
            }
            result["success"] = True

            self.logger.info("=" * 60)
            self.logger.info("扫描完成!")
            self.logger.info(f"  总检测项: {result['summary']['total_gaps']}")
            self.logger.info(f"  不合规项: {result['summary']['non_compliant']}")
            self.logger.info(f"  合规率: {result['summary']['compliance_rate']}%")
            self.logger.info("=" * 60)

        except Exception as e:
            self.logger.error(f"扫描执行失败: {e}", exc_info=True)
            result["error"] = str(e)

        return result

    def get_gaps(
        self,
        compliance_status: Optional[str] = None,
        department: Optional[str] = None,
        metric_name: Optional[str] = None,
        min_severity: Optional[float] = None
    ) -> List[GapResult]:
        """
        获取差距列表（支持过滤）

        Args:
            compliance_status: 合规状态过滤 ("compliant" 或 "non_compliant")
            department: 科室过滤
            metric_name: 指标名称过滤
            min_severity: 最低严重度过滤

        Returns:
            过滤后的 GapResult 列表
        """
        if self.detector is None:
            return []

        return self.detector.get_gaps(
            compliance_status=compliance_status,
            department=department,
            metric_name=metric_name,
            min_severity=min_severity
        )

    def get_top_gaps(self, n: int = 10) -> List[GapResult]:
        """
        获取最严重的差距列表

        Args:
            n: 返回数量

        Returns:
            按严重度降序的 GapResult 列表
        """
        if self.detector is None:
            return []

        return self.detector.get_top_gaps(n=n)

    def get_departments(self) -> List[str]:
        """获取所有科室名称"""
        if self.data_adapter is None:
            return []
        return self.data_adapter.departments

    def get_metrics(self) -> List[str]:
        """获取所有指标名称"""
        if self.data_adapter is None:
            return []
        return self.data_adapter.metric_names


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="compliance-gap-scanner",
        description="合规差距扫描台账 - 一键扫描法规合规差距"
    )

    parser.add_argument(
        "--regulation-path", "-r",
        help="法规文件或目录路径",
        dest="regulation_path"
    )
    parser.add_argument(
        "--data-path", "-d",
        help="院内运行数据文件路径 (JSON)",
        dest="data_path"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="output",
        help="输出目录路径 (默认: output)"
    )
    parser.add_argument(
        "--format", "-f",
        nargs="+",
        choices=["json", "html", "pdf"],
        default=["json"],
        help="输出格式 (默认: json)"
    )
    parser.add_argument(
        "--hospital-name",
        default="某医院",
        help="医院名称 (用于报告)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细日志"
    )

    return parser


def main():
    """主入口函数"""
    parser = create_parser()
    args = parser.parse_args()

    # 如果没有提供法规路径，显示帮助
    if not args.regulation_path:
        parser.print_help()
        print("\n示例:")
        print("  python -m src.main --regulation-path data/regulations/ --output-dir output")
        print("  python -m src.main -r data/regulations/ -d data/sample_hospital_metrics.json -o output -f json html pdf")
        return 1

    # 创建扫描器并执行
    scanner = ComplianceGapScanner(
        regulation_path=args.regulation_path,
        data_path=args.data_path,
        output_dir=args.output_dir,
        hospital_name=args.hospital_name
    )

    result = scanner.run(
        formats=args.format,
        hospital_name=args.hospital_name,
        verbose=args.verbose
    )

    # 打印结果摘要
    if result["success"]:
        print("\n" + "=" * 60)
        print("扫描完成!")
        print("=" * 60)
        print(f"总检测项: {result['summary'].get('total_gaps', 0)}")
        print(f"不合规项: {result['summary'].get('non_compliant', 0)}")
        print(f"合规率: {result['summary'].get('compliance_rate', 0)}%")
        print(f"\n输出文件:")
        for key, filepath in result["files"].items():
            if filepath:
                print(f"  {key}: {filepath}")
        print("=" * 60)
        return 0
    else:
        print(f"\n扫描失败: {result.get('error', '未知错误')}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
