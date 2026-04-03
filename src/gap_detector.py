"""
差距判定引擎
核心业务逻辑：根据指标规则和院内数据，自动判定合规差距，计算差距严重度评分
"""

import logging
from dataclasses import dataclass, asdict, field
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum

from .indicator_extractor import IndicatorRule, IndicatorExtractor
from .hospital_data_adapter import HospitalMetric, HospitalDataAdapter
from .logger import get_logger
from .exceptions import GapDetectionError


class GapAttribution(Enum):
    """差距归因类型"""
    DATA_MISSING = "data_missing"  # 数据缺失
    DATA_NOT_COMPLIANT = "data_not_compliant"  # 数据不达标
    CALIBER_MISMATCH = "caliber_mismatch"  # 口径不一致


@dataclass
class GapResult:
    """差距结果数据类"""
    rule_id: str
    metric_name: str
    clause_id: str
    clause_number: str
    regulation_name: str
    department: str
    actual_value: Optional[float]
    threshold: float
    operator: str
    unit: str
    severity_score: float  # 0-100，严重度评分
    compliance_status: str  # "compliant" 或 "non_compliant"
    gap_description: str
    attribution: str  # 归因类型
    period: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GapResult":
        return cls(**data)

    def is_compliant(self) -> bool:
        """判断是否合规"""
        return self.compliance_status == "compliant"


class GapDetector:
    """差距检测器：根据指标规则和院内数据判定合规差距"""

    def __init__(
        self,
        rules: List[IndicatorRule],
        hospital_data: HospitalDataAdapter,
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化差距检测器

        Args:
            rules: 指标规则列表
            hospital_data: 院内数据适配器
            logger: 日志记录器
        """
        self.rules = rules
        self.hospital_data = hospital_data
        self.logger = logger if logger else get_logger(__name__)
        self._gaps: List[GapResult] = []
        self._gaps_summary: Dict[str, Any] = {}

    def detect_gaps(
        self,
        departments: Optional[List[str]] = None,
        metric_names: Optional[List[str]] = None,
        period: Optional[str] = None
    ) -> List[GapResult]:
        """
        检测合规差距

        Args:
            departments: 要检测的科室列表，None表示全部
            metric_names: 要检测的指标列表，None表示全部
            period: 要检测的周期，None表示全部

        Returns:
            GapResult 列表
        """
        # 检查是否有规则
        if not self.rules:
            self.logger.error("没有可用的指标规则")
            raise GapDetectionError(
                message="没有可用的指标规则",
                rule_count=0,
                details={"rules": [], "error": "请先从法规文件中抽取指标规则"}
            )

        # 检查是否有院内数据
        if not self.hospital_data.metrics:
            self.logger.error("院内数据为空")
            raise GapDetectionError(
                message="院内数据为空，无法进行差距检测",
                data_count=0,
                details={"metrics": [], "error": "请先加载院内数据"}
            )

        self.logger.info(f"开始差距检测: 规则数={len(self.rules)}")

        # 确定要检测的科室
        if departments is None:
            departments = self.hospital_data.departments

        if not departments:
            self.logger.warning("没有可用的科室数据")
            raise GapDetectionError(
                message="院内数据中没有科室信息",
                data_count=len(self.hospital_data.metrics),
                details={"departments": [], "error": "请确保院内数据包含科室信息"}
            )

        # 确定要检测的指标
        if metric_names is None:
            metric_names = list(set(rule.metric_name for rule in self.rules))

        gaps: List[GapResult] = []

        for rule in self.rules:
            # 按指标名过滤
            if rule.metric_name not in metric_names:
                continue

            for dept in departments:
                # 获取该科室该指标的数据
                actual_value = self._get_metric_value(dept, rule.metric_name, period)

                # 构造差距结果
                gap = self._create_gap_result(rule, dept, actual_value, period)
                gaps.append(gap)

                self.logger.debug(
                    f"检测差距: 科室={dept}, 指标={rule.metric_name}, "
                    f"实际值={actual_value}, 阈值={rule.threshold}, "
                    f"合规状态={gap.compliance_status}"
                )

        self._gaps = gaps
        self._gaps_summary = self._compute_summary(gaps)
        self.logger.info(f"差距检测完成: 共发现 {len(gaps)} 条记录, 不合规 {sum(1 for g in gaps if not g.is_compliant())} 条")

        return gaps

    def _get_metric_value(
        self,
        department: str,
        metric_name: str,
        period: Optional[str] = None
    ) -> Optional[float]:
        """
        获取指定科室和指标的数值

        Args:
            department: 科室名称
            metric_name: 指标名称
            period: 统计周期

        Returns:
            指标值，如果不存在则返回 None
        """
        # 先尝试精确匹配
        value = self.hospital_data.get_value(department, metric_name, period or "")
        if value is not None:
            return value

        # 如果没有指定周期或找不到，尝试从所有周期中找
        if period is None:
            metrics = self.hospital_data.get_metrics_by_name(metric_name)
            for m in metrics:
                if m.department == department and m.value is not None:
                    return m.value

        return None

    def _create_gap_result(
        self,
        rule: IndicatorRule,
        department: str,
        actual_value: Optional[float],
        period: Optional[str]
    ) -> GapResult:
        """
        创建差距结果

        Args:
            rule: 指标规则
            department: 科室名称
            actual_value: 实际值
            period: 统计周期

        Returns:
            GapResult 实例
        """
        # 计算严重度评分
        severity_score = self.calculate_severity(rule, actual_value)

        # 判断合规状态
        if actual_value is None:
            compliance_status = "non_compliant"
            gap_description = f"{rule.metric_name}（{department}）：数据缺失"
        else:
            is_compliant = rule.is_compliant(actual_value)
            compliance_status = "compliant" if is_compliant else "non_compliant"
            gap_description = rule.get_gap_description(actual_value)

        # 归因分析
        attribution = self.attribute_gap(rule, department, actual_value, period)

        return GapResult(
            rule_id=rule.id,
            metric_name=rule.metric_name,
            clause_id=rule.clause_id,
            clause_number=rule.clause_number,
            regulation_name=rule.regulation_name,
            department=department,
            actual_value=actual_value,
            threshold=rule.threshold,
            operator=rule.operator,
            unit=rule.unit,
            severity_score=severity_score,
            compliance_status=compliance_status,
            gap_description=gap_description,
            attribution=attribution.value if isinstance(attribution, GapAttribution) else attribution,
            period=period or ""
        )

    def calculate_severity(
        self,
        rule: IndicatorRule,
        actual_value: Optional[float]
    ) -> float:
        """
        计算严重度评分（0-100分）

        评分规则：
        - 数据缺失：80分（中等严重）
        - 合规：0分
        - 不合规：根据偏离程度计算

        Args:
            rule: 指标规则
            actual_value: 实际值

        Returns:
            严重度评分（0-100）
        """
        if actual_value is None:
            # 数据缺失，中等严重度
            return 80.0

        if rule.is_compliant(actual_value):
            return 0.0

        # 计算偏离程度
        # 偏离率 = |实际值 - 阈值| / |阈值| * 100%
        if rule.threshold == 0:
            # 阈值是0的特殊情况
            deviation_rate = abs(actual_value) * 100 if actual_value != 0 else 0
        else:
            deviation_rate = abs(actual_value - rule.threshold) / abs(rule.threshold)

        # 根据偏离率计算严重度（上限100分）
        # 偏离率 100% = 100分
        severity = min(deviation_rate * 100, 100.0)

        # 确保不低于基础分
        severity = max(severity, 30.0)

        return round(severity, 2)

    def attribute_gap(
        self,
        rule: IndicatorRule,
        department: str,
        actual_value: Optional[float],
        period: Optional[str]
    ) -> str:
        """
        归因分析：区分「数据缺失」「数据不达标」「口径不一致」三种原因

        Args:
            rule: 指标规则
            department: 科室名称
            actual_value: 实际值
            period: 统计周期

        Returns:
            GapAttribution 枚举值
        """
        if actual_value is None:
            # 检查是否有该指标的任何数据
            metrics = self.hospital_data.get_metrics_by_name(rule.metric_name)
            dept_metrics = [m for m in metrics if m.department == department]

            if not dept_metrics:
                return GapAttribution.DATA_MISSING.value

            # 有数据但没有对应周期的数据，视为数据缺失
            return GapAttribution.DATA_MISSING.value

        # 检查是否有口径不一致的问题
        # 规则：实际值存在但差距很大（超过200%），可能是口径问题
        if rule.threshold != 0:
            ratio = actual_value / rule.threshold
            # 实际值是阈值的5倍以上或五分之一以下，可能是口径不一致
            if ratio > 5 or ratio < 0.2:
                return GapAttribution.CALIBER_MISMATCH.value

        # 数据不达标
        return GapAttribution.DATA_NOT_COMPLIANT.value

    def _compute_summary(self, gaps: List[GapResult]) -> Dict[str, Any]:
        """
        计算差距汇总统计

        Args:
            gaps: 差距结果列表

        Returns:
            汇总统计字典
        """
        if not gaps:
            return {
                "total_count": 0,
                "compliant_count": 0,
                "non_compliant_count": 0,
                "by_department": {},
                "by_metric": {},
                "by_attribution": {},
                "avg_severity": 0.0
            }

        # 按科室聚合
        by_department: Dict[str, Dict[str, Any]] = {}
        for gap in gaps:
            if gap.department not in by_department:
                by_department[gap.department] = {
                    "total": 0,
                    "compliant": 0,
                    "non_compliant": 0,
                    "avg_severity": 0.0,
                    "total_severity": 0.0,
                    "metrics": set(),
                    "non_compliant_metrics": []
                }

            dept_stats = by_department[gap.department]
            dept_stats["total"] += 1
            dept_stats["total_severity"] += gap.severity_score
            dept_stats["metrics"].add(gap.metric_name)

            if gap.is_compliant():
                dept_stats["compliant"] += 1
            else:
                dept_stats["non_compliant"] += 1
                dept_stats["non_compliant_metrics"].append(gap.metric_name)

        # 计算科室平均严重度
        for dept in by_department:
            stats = by_department[dept]
            stats["avg_severity"] = round(
                stats["total_severity"] / stats["total"], 2
            ) if stats["total"] > 0 else 0.0
            stats["metrics"] = list(stats["metrics"])
            del stats["total_severity"]  # 删除中间数据

        # 按指标聚合
        by_metric: Dict[str, Dict[str, Any]] = {}
        for gap in gaps:
            if gap.metric_name not in by_metric:
                by_metric[gap.metric_name] = {
                    "total": 0,
                    "compliant": 0,
                    "non_compliant": 0,
                    "avg_severity": 0.0,
                    "total_severity": 0.0,
                    "departments": set(),
                    "non_compliant_departments": []
                }

            metric_stats = by_metric[gap.metric_name]
            metric_stats["total"] += 1
            metric_stats["total_severity"] += gap.severity_score
            metric_stats["departments"].add(gap.department)

            if gap.is_compliant():
                metric_stats["compliant"] += 1
            else:
                metric_stats["non_compliant"] += 1
                metric_stats["non_compliant_departments"].append(gap.department)

        # 计算指标平均严重度
        for metric in by_metric:
            stats = by_metric[metric]
            stats["avg_severity"] = round(
                stats["total_severity"] / stats["total"], 2
            ) if stats["total"] > 0 else 0.0
            stats["departments"] = list(stats["departments"])
            del stats["total_severity"]

        # 按归因聚合
        by_attribution: Dict[str, int] = {}
        for gap in gaps:
            if not gap.is_compliant():
                attr = gap.attribution
                by_attribution[attr] = by_attribution.get(attr, 0) + 1

        # 总体统计
        total = len(gaps)
        compliant = sum(1 for g in gaps if g.is_compliant())
        non_compliant = total - compliant
        total_severity = sum(g.severity_score for g in gaps)
        avg_severity = round(total_severity / total, 2) if total > 0 else 0.0

        return {
            "total_count": total,
            "compliant_count": compliant,
            "non_compliant_count": non_compliant,
            "compliance_rate": round(compliant / total * 100, 2) if total > 0 else 0.0,
            "avg_severity": avg_severity,
            "by_department": by_department,
            "by_metric": by_metric,
            "by_attribution": by_attribution
        }

    @property
    def gaps_summary(self) -> Dict[str, Any]:
        """返回差距汇总统计"""
        return self._gaps_summary

    def get_gaps(
        self,
        compliance_status: Optional[str] = None,
        department: Optional[str] = None,
        metric_name: Optional[str] = None,
        min_severity: Optional[float] = None,
        attribution: Optional[str] = None
    ) -> List[GapResult]:
        """
        获取差距列表（支持过滤）

        Args:
            compliance_status: 合规状态过滤 ("compliant" 或 "non_compliant")
            department: 科室过滤
            metric_name: 指标名称过滤
            min_severity: 最低严重度过滤
            attribution: 归因类型过滤

        Returns:
            过滤后的 GapResult 列表
        """
        results = self._gaps

        if compliance_status is not None:
            results = [g for g in results if g.compliance_status == compliance_status]

        if department is not None:
            results = [g for g in results if g.department == department]

        if metric_name is not None:
            results = [g for g in results if g.metric_name == metric_name]

        if min_severity is not None:
            results = [g for g in results if g.severity_score >= min_severity]

        if attribution is not None:
            results = [g for g in results if g.attribution == attribution]

        return results

    def get_top_gaps(self, n: int = 10, only_non_compliant: bool = True) -> List[GapResult]:
        """
        获取最严重的差距列表

        Args:
            n: 返回数量
            only_non_compliant: 仅返回不合规的差距

        Returns:
            按严重度降序的 GapResult 列表
        """
        gaps = self._gaps

        if only_non_compliant:
            gaps = [g for g in gaps if not g.is_compliant()]

        # 按严重度降序排序
        sorted_gaps = sorted(gaps, key=lambda g: g.severity_score, reverse=True)

        return sorted_gaps[:n]

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        return {
            "gaps": [g.to_dict() for g in self._gaps],
            "summary": self._gaps_summary
        }
