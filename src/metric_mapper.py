"""
指标口径配置工具
处理院内数据指标名与法规指标名的对应关系，实现指标名称标准化和别名映射
"""

import json
import os
import difflib
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

try:
    from .logger import get_logger
except ImportError:
    # 兼容直接运行时的导入
    from logger import get_logger

# 获取模块日志记录器
logger = get_logger(__name__)


@dataclass
class MetricMapping:
    """指标映射数据类"""
    alias: str  # 别名/原始名称
    canonical_name: str  # 标准名称
    source: str = "manual"  # 映射来源：manual（手动添加）/predefined（预置）
    description: str = ""  # 映射说明

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MetricMapping":
        return cls(**data)


class MetricMapper:
    """
    指标口径映射器：处理院内数据指标名与法规指标名的对应关系

    支持功能：
    - 预置常见指标别名映射（20+条）
    - 添加自定义映射规则
    - 使用字符串相似度匹配近似指标名
    - 批量导入/导出映射规则
    """

    # 预置指标别名映射（覆盖常见的中文指标名称差异）
    PREDEFINED_MAPPINGS: List[MetricMapping] = [
        # 床位相关
        MetricMapping("床位使用率", "床位使用率", "predefined", "标准名称"),
        MetricMapping("床位利用率", "床位使用率", "predefined", ""),
        MetricMapping("病床使用率", "床位使用率", "predefined", ""),
        MetricMapping("病床利用率", "床位使用率", "predefined", ""),

        # 住院日相关
        MetricMapping("平均住院日", "平均住院日", "predefined", "标准名称"),
        MetricMapping("平均住院天数", "平均住院日", "predefined", ""),
        MetricMapping("住院平均天数", "平均住院日", "predefined", ""),

        # 床位周转相关
        MetricMapping("床位周转次数", "床位周转次数", "predefined", "标准名称"),
        MetricMapping("床位周转次", "床位周转次数", "predefined", ""),
        MetricMapping("病床周转次数", "床位周转次数", "predefined", ""),

        # 手术相关
        MetricMapping("手术量", "手术量", "predefined", "标准名称"),
        MetricMapping("手术例数", "手术量", "predefined", ""),
        MetricMapping("手术次数", "手术量", "predefined", ""),

        # 门诊相关
        MetricMapping("门诊量", "门诊量", "predefined", "标准名称"),
        MetricMapping("门诊人次", "门诊量", "predefined", ""),
        MetricMapping("门诊人次数", "门诊量", "predefined", ""),

        # 急诊相关
        MetricMapping("急诊量", "急诊量", "predefined", "标准名称"),
        MetricMapping("急诊人次", "急诊量", "predefined", ""),
        MetricMapping("急诊人次数", "急诊量", "predefined", ""),

        # 感染相关
        MetricMapping("感染发生率", "感染发生率", "predefined", "标准名称"),
        MetricMapping("院内感染率", "感染发生率", "predefined", ""),
        MetricMapping("感染率", "感染发生率", "predefined", ""),

        # 死亡相关
        MetricMapping("死亡率", "死亡率", "predefined", "标准名称"),
        MetricMapping("住院死亡率", "死亡率", "predefined", ""),
        MetricMapping("入院死亡率", "死亡率", "predefined", ""),

        # 抢救相关
        MetricMapping("抢救成功率", "抢救成功率", "predefined", "标准名称"),
        MetricMapping("抢救成功次数", "抢救成功率", "predefined", ""),

        # 药占比相关
        MetricMapping("药占比", "药占比", "predefined", "标准名称"),
        MetricMapping("药品占比", "药占比", "predefined", ""),

        # 耗材相关
        MetricMapping("耗材占比", "耗材占比", "predefined", "标准名称"),
        MetricMapping("耗占比", "耗材占比", "predefined", ""),

        # 检查相关
        MetricMapping("检查占比", "检查占比", "predefined", "标准名称"),
        MetricMapping("检查费用占比", "检查占比", "predefined", ""),

        # 病历相关
        MetricMapping("甲级病历率", "甲级病历率", "predefined", "标准名称"),
        MetricMapping("甲级病历合格率", "甲级病历率", "predefined", ""),
        MetricMapping("病历合格率", "病历合格率", "predefined", ""),
        MetricMapping("病历甲级率", "甲级病历率", "predefined", ""),
        MetricMapping("处方合格率", "处方合格率", "predefined", ""),
        MetricMapping("护理合格率", "护理合格率", "predefined", ""),

        # 满意度相关
        MetricMapping("患者满意度", "满意度", "predefined", ""),
        MetricMapping("患者满意率", "满意度", "predefined", ""),
        MetricMapping("满意率", "满意度", "predefined", ""),

        # 时间相关
        MetricMapping("响应时间", "响应时间", "predefined", "标准名称"),
        MetricMapping("平均响应时间", "响应时间", "predefined", ""),
        MetricMapping("等待时间", "等待时间", "predefined", ""),
        MetricMapping("平均等待时间", "等待时间", "predefined", ""),

        # 完成率相关
        MetricMapping("完成率", "完成率", "predefined", "标准名称"),
        MetricMapping("任务完成率", "完成率", "predefined", ""),
        MetricMapping("及时率", "及时率", "predefined", ""),
        MetricMapping("及时完成率", "及时率", "predefined", ""),

        # 准确率相关
        MetricMapping("准确率", "准确率", "predefined", "标准名称"),
        MetricMapping("数据准确率", "准确率", "predefined", ""),

        # 覆盖率相关
        MetricMapping("覆盖率", "覆盖率", "predefined", "标准名称"),
        MetricMapping("服务覆盖率", "覆盖率", "predefined", ""),

        # 医保相关
        MetricMapping("参保率", "参保率", "predefined", "标准名称"),
        MetricMapping("医保参保率", "参保率", "predefined", ""),
        MetricMapping("报销率", "报销率", "predefined", "标准名称"),
        MetricMapping("医保报销率", "报销率", "predefined", ""),

        # 费用相关
        MetricMapping("次均费用", "次均费用", "predefined", "标准名称"),
        MetricMapping("次均医疗费用", "次均费用", "predefined", ""),
        MetricMapping("人均费用", "人均费用", "predefined", ""),
        MetricMapping("人均医疗费用", "人均费用", "predefined", ""),
        MetricMapping("医疗费用", "次均费用", "predefined", ""),

        # 人力相关
        MetricMapping("人力配比", "人力配比", "predefined", "标准名称"),
        MetricMapping("人员配比", "人力配比", "predefined", ""),
        MetricMapping("护床比", "护床比", "predefined", "标准名称"),
        MetricMapping("护士床位比", "护床比", "predefined", ""),

        # ICU相关
        MetricMapping("ICU床位使用率", "ICU床位使用率", "predefined", "标准名称"),
        MetricMapping("ICU占用率", "ICU床位使用率", "predefined", ""),

        # 并发症相关
        MetricMapping("手术并发症发生率", "手术并发症发生率", "predefined", "标准名称"),
        MetricMapping("并发症发生率", "手术并发症发生率", "predefined", ""),
        MetricMapping("输血反应发生率", "输血反应发生率", "predefined", "标准名称"),
        MetricMapping("输血反应率", "输血反应发生率", "predefined", ""),

        # 医嘱相关
        MetricMapping("医嘱合格率", "医嘱合格率", "predefined", "标准名称"),
        MetricMapping("医嘱准确率", "医嘱合格率", "predefined", ""),

        # 病案相关
        MetricMapping("病案首页完整率", "病案首页完整率", "predefined", "标准名称"),
        MetricMapping("首页完整率", "病案首页完整率", "predefined", ""),
        MetricMapping("病案质量合格率", "病案质量合格率", "predefined", "标准名称"),
        MetricMapping("病案合格率", "病案质量合格率", "predefined", ""),
    ]

    def __init__(self):
        """初始化指标映射器"""
        self.logger = get_logger(__name__)
        # 构建映射字典用于快速查找
        self._alias_to_canonical: Dict[str, str] = {}
        # 存储所有映射（用于反向查询）
        self._canonical_to_aliases: Dict[str, List[str]] = {}
        # 加载预置映射
        self._load_predefined_mappings()
        self.logger.info(f"指标映射器初始化完成，预置映射 {len(self._alias_to_canonical)} 条")

    def _load_predefined_mappings(self):
        """加载预置映射"""
        for mapping in self.PREDEFINED_MAPPINGS:
            self._add_mapping_to_internal_structures(mapping)

    def _add_mapping_to_internal_structures(self, mapping: MetricMapping):
        """将映射添加到内部数据结构"""
        self._alias_to_canonical[mapping.alias] = mapping.canonical_name
        if mapping.canonical_name not in self._canonical_to_aliases:
            self._canonical_to_aliases[mapping.canonical_name] = []
        if mapping.alias not in self._canonical_to_aliases[mapping.canonical_name]:
            self._canonical_to_aliases[mapping.canonical_name].append(mapping.alias)

    def add_mapping(self, alias: str, canonical_name: str, description: str = "") -> MetricMapping:
        """
        添加自定义映射规则

        Args:
            alias: 别名/原始名称
            canonical_name: 标准名称
            description: 映射说明

        Returns:
            新创建的 MetricMapping 对象
        """
        mapping = MetricMapping(
            alias=alias,
            canonical_name=canonical_name,
            source="manual",
            description=description
        )
        self._add_mapping_to_internal_structures(mapping)
        self.logger.info(f"添加指标映射: {alias} -> {canonical_name}")
        return mapping

    def add_mappings(self, mappings: List[MetricMapping]):
        """
        批量添加映射规则

        Args:
            mappings: MetricMapping 列表
        """
        for mapping in mappings:
            self._add_mapping_to_internal_structures(mapping)
        self.logger.info(f"批量添加 {len(mappings)} 条指标映射")

    def load_mappings(self, filepath: str) -> List[MetricMapping]:
        """
        从 JSON 文件加载映射规则

        Args:
            filepath: JSON 文件路径

        Returns:
            加载的映射列表
        """
        self.logger.info(f"从文件加载映射: {filepath}")

        if not os.path.exists(filepath):
            self.logger.warning(f"映射文件不存在: {filepath}")
            return []

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        mappings = []
        if isinstance(data, list):
            for item in data:
                mapping = MetricMapping.from_dict(item)
                mappings.append(mapping)
                self._add_mapping_to_internal_structures(mapping)
        elif isinstance(data, dict) and "mappings" in data:
            for item in data.get("mappings", []):
                mapping = MetricMapping.from_dict(item)
                mappings.append(mapping)
                self._add_mapping_to_internal_structures(mapping)

        self.logger.info(f"成功加载 {len(mappings)} 条映射规则")
        return mappings

    def save_mappings(self, filepath: str, mappings: Optional[List[MetricMapping]] = None):
        """
        保存映射规则到 JSON 文件

        Args:
            filepath: 输出文件路径
            mappings: 要保存的映射列表，None 时保存所有手动添加的映射
        """
        self.logger.info(f"保存映射到文件: {filepath}")

        if mappings is None:
            # 保存所有手动添加的映射
            mappings = [m for m in self.get_all_mappings() if m.source == "manual"]

        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)

        data = {
            "version": "1.0",
            "mapping_count": len(mappings),
            "mappings": [m.to_dict() for m in mappings]
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"已保存 {len(mappings)} 条映射规则到 {filepath}")

    def fuzzy_match(self, metric_name: str, threshold: float = 0.6) -> List[Tuple[str, str, float]]:
        """
        使用字符串相似度匹配近似指标名

        Args:
            metric_name: 待匹配的指标名称
            threshold: 相似度阈值（0-1），低于此值的结果会被过滤

        Returns:
            匹配结果列表，每项为 (原始名称, 匹配到的标准名称, 相似度)
        """
        # 空字符串不匹配任何内容
        if not metric_name or not metric_name.strip():
            return []

        results = []
        all_canonical_names = list(self._canonical_to_aliases.keys())

        for canonical in all_canonical_names:
            # 计算相似度
            ratio = difflib.SequenceMatcher(None, metric_name, canonical).ratio()
            if ratio >= threshold:
                results.append((metric_name, canonical, ratio))

            # 也检查反向匹配（canonical 是否在 metric_name 中）
            if metric_name in canonical:
                results.append((metric_name, canonical, 0.8))

            # 检查别名是否包含输入
            for alias in self._canonical_to_aliases.get(canonical, []):
                if alias != metric_name:
                    ratio = difflib.SequenceMatcher(None, metric_name, alias).ratio()
                    if ratio >= threshold:
                        results.append((metric_name, canonical, ratio))

        # 按相似度降序排序
        results.sort(key=lambda x: x[2], reverse=True)

        # 去重：如果同一个标准名出现多次，保留最高相似度
        seen = {}
        unique_results = []
        for metric_name_orig, canonical, score in results:
            if canonical not in seen:
                seen[canonical] = True
                unique_results.append((metric_name_orig, canonical, score))

        return unique_results

    def get_canonical_name(self, metric_name: str) -> str:
        """
        获取指标的标准名称

        Args:
            metric_name: 原始指标名称

        Returns:
            标准化的指标名称，如果找不到则返回原始名称
        """
        # 精确匹配
        if metric_name in self._alias_to_canonical:
            canonical = self._alias_to_canonical[metric_name]
            self.logger.debug(f"精确匹配: {metric_name} -> {canonical}")
            return canonical

        # 模糊匹配
        matches = self.fuzzy_match(metric_name, threshold=0.6)
        if matches:
            best_match = matches[0]
            self.logger.debug(f"模糊匹配: {metric_name} -> {best_match[1]} (相似度: {best_match[2]:.2f})")
            return best_match[1]

        # 返回原始名称（未匹配到）
        self.logger.debug(f"未匹配到映射: {metric_name}")
        return metric_name

    def get_all_canonical_names(self) -> List[str]:
        """
        获取所有标准指标名称列表

        Returns:
            标准指标名称列表
        """
        return list(self._canonical_to_aliases.keys())

    def get_aliases(self, canonical_name: str) -> List[str]:
        """
        获取指定标准名称的所有别名

        Args:
            canonical_name: 标准名称

        Returns:
            别名列表
        """
        return self._canonical_to_aliases.get(canonical_name, [])

    def get_all_mappings(self) -> List[MetricMapping]:
        """
        获取所有映射（预置+手动添加）

        Returns:
            所有映射的列表
        """
        # 重建映射列表
        mappings = []
        seen = set()

        for alias, canonical in self._alias_to_canonical.items():
            key = (alias, canonical)
            if key not in seen:
                seen.add(key)
                # 判断来源
                predefined = any(
                    m.alias == alias and m.canonical_name == canonical
                    for m in self.PREDEFINED_MAPPINGS
                )
                source = "predefined" if predefined else "manual"
                mapping = MetricMapping(
                    alias=alias,
                    canonical_name=canonical,
                    source=source,
                    description=""
                )
                mappings.append(mapping)

        return mappings

    def get_mapping_stats(self) -> Dict[str, Any]:
        """
        获取映射统计信息

        Returns:
            统计信息字典
        """
        all_mappings = self.get_all_mappings()
        manual_count = sum(1 for m in all_mappings if m.source == "manual")
        predefined_count = sum(1 for m in all_mappings if m.source == "predefined")

        return {
            "total_mappings": len(all_mappings),
            "manual_mappings": manual_count,
            "predefined_mappings": predefined_count,
            "unique_canonical_names": len(self._canonical_to_aliases),
            "canonical_names": list(self._canonical_to_aliases.keys())
        }

    def remove_mapping(self, alias: str) -> bool:
        """
        移除指定的映射规则（仅能移除手动添加的）

        Args:
            alias: 要移除的别名

        Returns:
            是否成功移除
        """
        if alias not in self._alias_to_canonical:
            return False

        # 检查是否是预置映射
        is_predefined = any(
            m.alias == alias
            for m in self.PREDEFINED_MAPPINGS
        )

        if is_predefined:
            self.logger.warning(f"无法移除预置映射: {alias}")
            return False

        canonical = self._alias_to_canonical[alias]
        del self._alias_to_canonical[alias]

        # 从反向索引中移除
        if canonical in self._canonical_to_aliases:
            if alias in self._canonical_to_aliases[canonical]:
                self._canonical_to_aliases[canonical].remove(alias)

        self.logger.info(f"已移除映射: {alias}")
        return True

    def clear_manual_mappings(self):
        """清除所有手动添加的映射（保留预置映射）"""
        manual_aliases = [
            alias for alias, canonical in self._alias_to_canonical.items()
            if not any(m.alias == alias and m.canonical_name == canonical
                      for m in self.PREDEFINED_MAPPINGS)
        ]

        for alias in manual_aliases:
            self.remove_mapping(alias)

        self.logger.info(f"已清除 {len(manual_aliases)} 条手动映射")


# 便捷函数
def normalize_metric_name(metric_name: str) -> str:
    """
    标准化指标名称的便捷函数

    Args:
        metric_name: 原始指标名称

    Returns:
        标准化后的指标名称
    """
    mapper = MetricMapper()
    return mapper.get_canonical_name(metric_name)


def batch_normalize(metric_names: List[str]) -> List[str]:
    """
    批量标准化指标名称

    Args:
        metric_names: 原始指标名称列表

    Returns:
        标准化后的指标名称列表
    """
    mapper = MetricMapper()
    return [mapper.get_canonical_name(name) for name in metric_names]