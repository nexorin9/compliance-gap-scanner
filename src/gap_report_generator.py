"""
差距报告生成器
生成结构化差距报告，包含差距清单、科室级汇总、整改建议，支持JSON格式输出
"""

import json
import logging
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime

from .gap_detector import GapResult, GapDetector
from .logger import get_logger


@dataclass
class RemediationSuggestion:
    """整改建议数据类"""
    metric_name: str
    department: str
    clause_number: str
    regulation_name: str
    problem_description: str
    remediation_steps: List[str]
    reference_clause: str
    severity_score: float
    priority: str  # "high", "medium", "low"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class GapReportGenerator:
    """差距报告生成器"""

    def __init__(
        self,
        gaps: List[GapResult],
        summary: Dict[str, Any],
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化差距报告生成器

        Args:
            gaps: 差距结果列表
            summary: 差距汇总统计（来自 GapDetector.gaps_summary）
            logger: 日志记录器
        """
        self.gaps = gaps
        self.summary = summary
        self.logger = logger if logger else get_logger(__name__)

    def generate_summary_report(self) -> Dict[str, Any]:
        """
        生成差距汇总报告

        Returns:
            汇总报告字典，包含：
            - 差距总数
            - 合规/不合规数量
            - 科室覆盖数
            - 指标类型分布
            - 归因分布
            - 高严重度差距数量
        """
        non_compliant_gaps = [g for g in self.gaps if not g.is_compliant()]
        high_severity_gaps = [g for g in non_compliant_gaps if g.severity_score >= 70]

        # 指标类型分布
        metric_distribution: Dict[str, int] = {}
        for gap in non_compliant_gaps:
            metric_distribution[gap.metric_name] = metric_distribution.get(gap.metric_name, 0) + 1

        # 归因分布
        attribution_distribution: Dict[str, int] = self.summary.get("by_attribution", {})

        # 科室覆盖
        departments = set(g.department for g in self.gaps)
        non_compliant_departments = set(g.department for g in non_compliant_gaps)

        report = {
            "report_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_gaps": len(self.gaps),
            "compliant_count": self.summary.get("compliant_count", 0),
            "non_compliant_count": len(non_compliant_gaps),
            "compliance_rate": self.summary.get("compliance_rate", 0.0),
            "avg_severity": self.summary.get("avg_severity", 0.0),
            "department_coverage": {
                "total": len(departments),
                "non_compliant": len(non_compliant_departments)
            },
            "metric_distribution": metric_distribution,
            "attribution_distribution": attribution_distribution,
            "high_severity_count": len(high_severity_gaps),
            "top_severity_gaps": [
                {
                    "metric_name": g.metric_name,
                    "department": g.department,
                    "severity_score": g.severity_score,
                    "gap_description": g.gap_description
                }
                for g in sorted(non_compliant_gaps, key=lambda x: x.severity_score, reverse=True)[:10]
            ]
        }

        self.logger.info(f"汇总报告生成完成: 总差距={report['total_gaps']}, 不合规={report['non_compliant_count']}")
        return report

    def generate_department_report(self, department: str) -> Dict[str, Any]:
        """
        生成指定科室的差距报告

        Args:
            department: 科室名称

        Returns:
            科室差距报告字典
        """
        dept_gaps = [g for g in self.gaps if g.department == department]
        non_compliant_gaps = [g for g in dept_gaps if not g.is_compliant()]

        if not dept_gaps:
            return {
                "department": department,
                "error": "科室不存在或无数据"
            }

        # 按指标聚合
        metric_stats: Dict[str, Dict[str, Any]] = {}
        for gap in dept_gaps:
            if gap.metric_name not in metric_stats:
                metric_stats[gap.metric_name] = {
                    "total": 0,
                    "compliant": 0,
                    "non_compliant": 0,
                    "avg_severity": 0.0,
                    "total_severity": 0.0,
                    "gaps": []
                }
            stats = metric_stats[gap.metric_name]
            stats["total"] += 1
            stats["total_severity"] += gap.severity_score
            stats["gaps"].append(gap.to_dict())
            if gap.is_compliant():
                stats["compliant"] += 1
            else:
                stats["non_compliant"] += 1

        # 计算平均严重度
        for metric_name, stats in metric_stats.items():
            stats["avg_severity"] = round(
                stats["total_severity"] / stats["total"], 2
            ) if stats["total"] > 0 else 0.0
            del stats["total_severity"]

        # 归因分布
        attribution_dist: Dict[str, int] = {}
        for gap in non_compliant_gaps:
            attr = gap.attribution
            attribution_dist[attr] = attribution_dist.get(attr, 0) + 1

        report = {
            "report_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "department": department,
            "total_gaps": len(dept_gaps),
            "compliant_count": len(dept_gaps) - len(non_compliant_gaps),
            "non_compliant_count": len(non_compliant_gaps),
            "compliance_rate": round(
                (len(dept_gaps) - len(non_compliant_gaps)) / len(dept_gaps) * 100, 2
            ) if dept_gaps else 0.0,
            "avg_severity": round(
                sum(g.severity_score for g in dept_gaps) / len(dept_gaps), 2
            ) if dept_gaps else 0.0,
            "metrics": metric_stats,
            "attribution_distribution": attribution_dist,
            "non_compliant_gaps": [g.to_dict() for g in non_compliant_gaps]
        }

        self.logger.info(f"科室报告生成完成: {department}, 不合规差距={len(non_compliant_gaps)}")
        return report

    def generate_all_department_reports(self) -> Dict[str, Dict[str, Any]]:
        """
        生成所有科室的报告

        Returns:
            所有科室报告的字典 {科室名: 报告字典}
        """
        departments = set(g.department for g in self.gaps)
        reports = {}

        for dept in sorted(departments):
            reports[dept] = self.generate_department_report(dept)

        self.logger.info(f"全部科室报告生成完成: 共 {len(reports)} 个科室")
        return reports

    def generate_remediation_suggestions(
        self,
        min_severity: float = 0.0,
        top_n: Optional[int] = None
    ) -> List[RemediationSuggestion]:
        """
        为每个差距生成结构化整改建议

        Args:
            min_severity: 最低严重度阈值，只生成高于此阈值的差距的整改建议
            top_n: 只返回前N条最严重的整改建议

        Returns:
            整改建议列表
        """
        non_compliant_gaps = [
            g for g in self.gaps
            if not g.is_compliant() and g.severity_score >= min_severity
        ]

        # 按严重度降序排序
        sorted_gaps = sorted(non_compliant_gaps, key=lambda g: g.severity_score, reverse=True)

        if top_n:
            sorted_gaps = sorted_gaps[:top_n]

        suggestions = []

        for gap in sorted_gaps:
            suggestion = self._create_suggestion(gap)
            suggestions.append(suggestion)

        self.logger.info(f"整改建议生成完成: 共 {len(suggestions)} 条")
        return suggestions

    def _create_suggestion(self, gap: GapResult) -> RemediationSuggestion:
        """
        为单个差距创建整改建议

        Args:
            gap: 差距结果

        Returns:
            整改建议实例
        """
        # 确定优先级
        if gap.severity_score >= 70:
            priority = "high"
        elif gap.severity_score >= 40:
            priority = "medium"
        else:
            priority = "low"

        # 生成整改步骤
        remediation_steps = self._generate_remediation_steps(gap)

        return RemediationSuggestion(
            metric_name=gap.metric_name,
            department=gap.department,
            clause_number=gap.clause_number,
            regulation_name=gap.regulation_name,
            problem_description=gap.gap_description,
            remediation_steps=remediation_steps,
            reference_clause=f"{gap.regulation_name} 第{gap.clause_number}条",
            severity_score=gap.severity_score,
            priority=priority
        )

    def _generate_remediation_steps(self, gap: GapResult) -> List[str]:
        """
        根据差距类型生成整改步骤

        Args:
            gap: 差距结果

        Returns:
            整改步骤列表
        """
        steps = []

        if gap.attribution == "data_missing":
            steps.append(f"核实{gap.department}是否采集{gap.metric_name}数据")
            steps.append("如已采集，检查数据是否正确上传至系统")
            steps.append("如未采集，按规定流程补充采集数据")
            steps.append("确认数据录入规范和周期")
        elif gap.attribution == "caliber_mismatch":
            steps.append(f"核实{gap.metric_name}的计算口径")
            steps.append(f"对比{gap.department}实际数据与法规要求口径是否一致")
            steps.append("如口径不一致，按法规要求调整数据采集方式")
            steps.append("建立口径对照表，确保数据可比性")
        else:  # data_not_compliant
            steps.append(f"分析{gap.department}{gap.metric_name}不达标原因")
            steps.append(f"对比实际值({gap.actual_value})与目标值({gap.threshold}{gap.unit})的差距")
            if gap.operator == ">=":
                steps.append("需要提高该指标的实际值")
            elif gap.operator == "<=":
                steps.append("需要降低该指标的实际值")
            steps.append("制定整改计划，明确责任人和完成时限")
            steps.append("定期跟踪整改进展")

        return steps

    def to_dict(self) -> Dict[str, Any]:
        """
        将报告转换为字典格式

        Returns:
            完整报告字典
        """
        return {
            "summary": self.generate_summary_report(),
            "departments": self.generate_all_department_reports(),
            "remediation_suggestions": [
                s.to_dict() for s in self.generate_remediation_suggestions()
            ]
        }

    def to_json(self) -> str:
        """
        将报告转换为JSON格式字符串

        Returns:
            JSON字符串
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def export_to_json(self, file_path: str) -> None:
        """
        导出完整报告到JSON文件

        Args:
            file_path: 输出文件路径
        """
        report = self.to_dict()
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        self.logger.info(f"报告已导出至: {file_path}")

    def export_summary_to_json(self, file_path: str) -> None:
        """
        导出汇总报告到JSON文件

        Args:
            file_path: 输出文件路径
        """
        summary = self.generate_summary_report()
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        self.logger.info(f"汇总报告已导出至: {file_path}")

    def export_department_reports_to_json(self, output_dir: str) -> None:
        """
        导出所有科室报告到JSON文件

        Args:
            output_dir: 输出目录
        """
        import os
        os.makedirs(output_dir, exist_ok=True)

        reports = self.generate_all_department_reports()
        for dept, report in reports.items():
            safe_name = dept.replace("/", "_").replace("\\", "_")
            file_path = os.path.join(output_dir, f"dept_{safe_name}.json")
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)

        self.logger.info(f"科室报告已导出至: {output_dir}")
