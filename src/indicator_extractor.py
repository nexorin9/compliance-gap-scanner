"""
指标抽取与规则定义模块
从已解析的法规条款中抽取可量化的指标，建立指标-阈值-合规条件映射规则
"""

import json
import re
import os
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from pathlib import Path

from .logger import get_logger


@dataclass
class IndicatorRule:
    """指标规则数据类"""
    id: str
    clause_id: str
    metric_name: str
    threshold: float
    operator: str  # ">=", "<=", ">", "<", "==", "!="
    unit: str
    description: str
    regulation_name: str
    clause_number: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IndicatorRule":
        return cls(**data)

    def is_compliant(self, actual_value: float) -> bool:
        """判断实际值是否满足合规条件"""
        if self.operator == ">=":
            return actual_value >= self.threshold
        elif self.operator == "<=":
            return actual_value <= self.threshold
        elif self.operator == ">":
            return actual_value > self.threshold
        elif self.operator == "<":
            return actual_value < self.threshold
        elif self.operator == "==":
            return actual_value == self.threshold
        elif self.operator == "!=":
            return actual_value != self.threshold
        return False

    def get_gap_description(self, actual_value: float) -> str:
        """获取差距描述"""
        status = "合规" if self.is_compliant(actual_value) else "不合规"
        return f"{self.metric_name}实际值{actual_value}{self.unit}，要求{self.operator}{self.threshold}{self.unit}，{status}"


class IndicatorExtractor:
    """指标抽取器：从条款文本中抽取指标和阈值"""

    # 指标名称的常见模式
    METRIC_PATTERNS = [
        r"([\u4e00-\u9fa5]{2,8}?)(?:使用率|覆盖率|合格率|完成率|比例|比值|日|次|人|例|床)",
        r"([\u4e00-\u9fa5]{2,6}?)(?:数|量|额|率|比|次|人|床)",
        r"(?:平均|总|累计)?([\u4e00-\u9fa5]{2,6}?)(?:床位|住院|手术|门诊|急诊|感染|死亡|抢救|成功)",
    ]

    # 阈值和单位的模式
    THRESHOLD_PATTERNS = [
        r"(?:≥|>=|大于等于|不低于|不低于|不少于|以上|以上)(\d+\.?\d*)",
        r"(?:≤|<=|小于等于|不超过|不多于|以下|以下)(\d+\.?\d*)",
        r"(?:>|大于|高于|超过|多于)(\d+\.?\d*)",
        r"(?:<|小于|低于|少于)(\d+\.?\d*)",
        r"(?:=|等于|为)(\d+\.?\d*)",
    ]

    # 单位模式
    UNIT_PATTERNS = [
        r"(?:%|％|百分之)",
        r"(?:天|日)",
        r"(?:次/人|次/人次)",
        r"(?:人|人员|人次数)",
        r"(?:床|张)",
        r"(?:例|病例|患者|人)",
        r"(?:元|万元|亿元)",
        r"(?:小时|分钟|秒)",
        r"(?:分|分值)",
        r"(?:分/分)",
    ]

    def __init__(self):
        self.rules: List[IndicatorRule] = []
        self.logger = get_logger(__name__)

    def extract_metrics(self, clause_text: str) -> List[Dict[str, Any]]:
        """
        从条款文本中抽取指标信息
        返回: List[{"metric_name": str, "threshold": float, "operator": str, "unit": str, "description": str}]
        """
        results = []

        # 抽取所有阈值信息
        thresholds = self._extract_thresholds(clause_text)

        # 抽取单位
        units = self._extract_units(clause_text)

        # 尝试抽取指标名称（基于上下文）
        metric_names = self._extract_metric_names(clause_text)

        # 组合匹配
        for threshold_info in thresholds:
            metric_info = self._find_nearest_metric(clause_text, threshold_info["position"])
            unit = self._find_nearest_unit(clause_text, threshold_info["position"], units)

            if metric_info:
                result = {
                    "metric_name": metric_info["name"],
                    "threshold": threshold_info["value"],
                    "operator": threshold_info["operator"],
                    "unit": unit,
                    "description": f"{metric_info['name']}需满足{threshold_info['operator']}{threshold_info['value']}{unit}",
                }
                results.append(result)

        # 如果没找到具体阈值，但有指标名称，也尝试提取
        if not results:
            for metric_name in metric_names:
                # 查找是否有关于该指标的百分比要求
                percent_match = re.search(rf"({metric_name}[^。]*(?:≥|>=|≤|<=|>|≈|约)?\d+\.?\d*%?)", clause_text)
                if percent_match:
                    threshold_info = self._parse_threshold_from_text(percent_match.group(1))
                    if threshold_info:
                        result = {
                            "metric_name": metric_name,
                            "threshold": threshold_info["value"],
                            "operator": threshold_info["operator"],
                            "unit": "%",
                            "description": f"{metric_name}需满足{threshold_info['operator']}{threshold_info['value']}%",
                        }
                        results.append(result)

        return results

    def _extract_thresholds(self, text: str) -> List[Dict[str, Any]]:
        """抽取阈值信息"""
        thresholds = []
        patterns = [
            (r"≥(\d+\.?\d*)", ">="),
            (r">=(\d+\.?\d*)", ">="),
            (r"≤(\d+\.?\d*)", "<="),
            (r"<=(\d+\.?\d*)", "<="),
            (r">(\d+\.?\d*)", ">"),
            (r"<(?!=)(\d+\.?\d*)", "<"),
            (r"=(\d+\.?\d*)", "=="),
            (r"等于(\d+\.?\d*)", "=="),
            (r"不低于(\d+\.?\d*)", ">="),
            (r"不超过(\d+\.?\d*)", "<="),
            (r"不低于(\d+\.?\d*)%?", ">="),
            (r"不超过(\d+\.?\d*)%?", "<="),
            (r"不少于(\d+\.?\d*)", ">="),
            (r"不多于(\d+\.?\d*)", "<="),
            (r"以上", ">="),
            (r"以下", "<="),
        ]

        for pattern, operator in patterns:
            for match in re.finditer(pattern, text):
                value_str = match.group(1) if match.lastindex else match.group(0)
                try:
                    value = float(value_str)
                    thresholds.append({
                        "value": value,
                        "operator": operator,
                        "position": match.start(),
                        "text": match.group(0)
                    })
                except ValueError:
                    continue

        return thresholds

    def _extract_units(self, text: str) -> List[Dict[str, Any]]:
        """抽取单位信息"""
        units = []
        unit_map = {
            r"%": "%",
            r"％": "%",
            r"百分之": "%",
            r"天": "天",
            r"日": "天",
            r"人": "人",
            r"人次": "人次",
            r"床": "床",
            r"张": "张",
            r"例": "例",
            r"次": "次",
            r"元": "元",
            r"万元": "万元",
            r"分": "分",
            r"小时": "小时",
            r"分钟": "分钟",
        }

        for pattern, unit in unit_map.items():
            for match in re.finditer(pattern, text):
                units.append({
                    "unit": unit,
                    "position": match.start()
                })

        return units

    def _extract_metric_names(self, text: str) -> List[str]:
        """抽取指标名称"""
        metric_names = []

        # 常见指标名称词库
        common_metrics = [
            "床位使用率", "床位利用率", "病床使用率", "病床利用率",
            "平均住院日", "平均床位周转次数", "床位周转次数",
            "手术量", "门诊量", "急诊量", "住院量",
            "感染发生率", "院内感染率", "感染率",
            "死亡率", "住院死亡率", "入院死亡率",
            "抢救成功率", "抢救成功次数", "成功抢救",
            "药占比", "耗材占比", "检查占比",
            "甲级病历率", "病历合格率", "处方合格率",
            "处方合格率", "护理合格率",
            "满意度", "患者满意度", "员工满意度",
            "响应时间", "等待时间", "办理时间",
            "完成率", "及时率", "准确率",
            "覆盖率", "参保率", "报销率",
            "次均费用", "人均费用", "医疗费用",
            "耗占比", "人力配比", "护床比",
        ]

        for metric in common_metrics:
            if metric in text:
                metric_names.append(metric)

        return metric_names

    def _find_nearest_metric(self, text: str, threshold_pos: int) -> Optional[Dict[str, Any]]:
        """找到阈值最近的指标名称"""
        metric_names = self._extract_metric_names(text)

        if not metric_names:
            # 尝试从上下文中提取
            context_start = max(0, threshold_pos - 50)
            context_end = min(len(text), threshold_pos + 50)
            context = text[context_start:context_end]

            # 尝试提取"XXX率"、"XXX比"等模式
            match = re.search(r"([\u4e00-\u9fa5]{2,6}(?:率|比|日|次|数|额|量))", context)
            if match:
                return {"name": match.group(1), "position": threshold_pos}
            return None

        # 找最近的
        nearest = None
        min_distance = float('inf')

        for metric in metric_names:
            pos = text.find(metric, max(0, threshold_pos - 100), threshold_pos + 100)
            if pos >= 0:
                distance = abs(pos - threshold_pos)
                if distance < min_distance:
                    min_distance = distance
                    nearest = metric

        if nearest:
            return {"name": nearest, "position": threshold_pos}
        return None

    def _find_nearest_unit(self, text: str, threshold_pos: int, units: List[Dict[str, Any]]) -> str:
        """找到最近的单位"""
        if not units:
            return "%"

        nearest_unit = "%"
        min_distance = float('inf')

        for unit_info in units:
            distance = abs(unit_info["position"] - threshold_pos)
            if distance < min_distance:
                min_distance = distance
                nearest_unit = unit_info["unit"]

        return nearest_unit

    def _parse_threshold_from_text(self, text: str) -> Optional[Dict[str, Any]]:
        """从文本中解析阈值信息"""
        patterns = [
            (r"([<>]=?|=)(\d+\.?\d*)", "simple"),
            (r"(\d+\.?\d*)%?", "number_only"),
        ]

        for pattern, ptype in patterns:
            match = re.search(pattern, text)
            if match:
                if ptype == "simple":
                    operator = match.group(1)
                    value = float(match.group(2))
                    if operator == "=":
                        operator = "=="
                    return {"value": value, "operator": operator}
                else:
                    value_str = match.group(1)
                    try:
                        value = float(value_str)
                        return {"value": value, "operator": ">="}
                    except ValueError:
                        continue
        return None

    def build_rule_mapping(self, clauses: List[Dict[str, Any]], regulation_name: str = "") -> List[IndicatorRule]:
        """
        从条款列表生成指标规则列表

        Args:
            clauses: 条款列表，每个条款包含 id, clause_number, title, content, keywords
            regulation_name: 法规名称

        Returns:
            IndicatorRule 列表
        """
        self.logger.info(f"开始从条款生成指标规则，共 {len(clauses)} 条条款")
        rules = []
        rule_id = 1

        for clause in clauses:
            clause_id = clause.get("id", "")
            clause_number = clause.get("clause_number", "")
            clause_content = clause.get("content", "")
            clause_title = clause.get("title", "")
            clause_keywords = clause.get("keywords", [])

            # 合并标题和内容进行指标抽取
            full_text = f"{clause_title} {clause_content}"

            extracted_metrics = self.extract_metrics(full_text)

            for metric_info in extracted_metrics:
                rule = IndicatorRule(
                    id=f"rule_{rule_id}",
                    clause_id=clause_id,
                    metric_name=metric_info["metric_name"],
                    threshold=metric_info["threshold"],
                    operator=metric_info["operator"],
                    unit=metric_info["unit"],
                    description=metric_info["description"],
                    regulation_name=regulation_name,
                    clause_number=clause_number,
                )
                rules.append(rule)
                rule_id += 1

        self.rules = rules
        self.logger.info(f"指标规则生成完成，共 {len(rules)} 条规则")
        return rules

    def save_rules(self, filepath: str) -> None:
        """保存规则到JSON文件"""
        self.logger.info(f"保存指标规则到: {filepath}")
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)

        rules_data = [rule.to_dict() for rule in self.rules]

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({
                "rules": rules_data,
                "count": len(rules_data)
            }, f, ensure_ascii=False, indent=2)

        self.logger.info(f"已保存 {len(rules_data)} 条规则")

    def load_rules(self, filepath: str) -> List[IndicatorRule]:
        """从JSON文件加载规则"""
        self.logger.info(f"从文件加载指标规则: {filepath}")
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        rules_data = data.get("rules", [])
        self.rules = [IndicatorRule.from_dict(r) for r in rules_data]
        return self.rules

    def get_rules_by_metric(self, metric_name: str) -> List[IndicatorRule]:
        """根据指标名称筛选规则"""
        return [r for r in self.rules if metric_name in r.metric_name]

    def get_rules_by_department(self, department: str) -> List[IndicatorRule]:
        """根据科室筛选规则（如果规则包含科室信息）"""
        return [r for r in self.rules if department in r.description]

    def get_all_metrics(self) -> List[str]:
        """获取所有指标名称（去重）"""
        return list(set(r.metric_name for r in self.rules))

    def get_rules_summary(self) -> Dict[str, Any]:
        """获取规则摘要统计"""
        if not self.rules:
            return {"total_rules": 0, "metrics": [], "by_operator": {}}

        metrics = self.get_all_metrics()
        by_operator = {}
        for rule in self.rules:
            op = rule.operator
            by_operator[op] = by_operator.get(op, 0) + 1

        return {
            "total_rules": len(self.rules),
            "unique_metrics": len(metrics),
            "metrics": metrics[:20],  # 限制显示前20个
            "by_operator": by_operator,
        }
