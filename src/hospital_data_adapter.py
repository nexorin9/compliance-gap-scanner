"""
院内数据适配器与模拟数据生成器
建立院内运行数据的数据模型，支持数据加载、标准化和模拟生成
"""

import json
import random
import os
import csv
from dataclasses import dataclass, asdict, field
from typing import List, Optional, Dict, Any
from pathlib import Path
from datetime import datetime, timedelta

from .logger import get_logger, log_error_with_traceback
from .exceptions import DataNotFoundError

# 获取模块日志记录器
logger = get_logger(__name__)


@dataclass
class HospitalMetric:
    """院内指标数据类"""
    department: str  # 科室名称
    metric_name: str  # 指标名称
    value: float  # 指标值
    period: str  # 统计周期，如 "2024Q1", "2024-01", "2024年"
    period_start: Optional[str] = None  # 周期开始日期
    period_end: Optional[str] = None  # 周期结束日期
    source: str = "hospital_data"  # 数据来源
    unit: str = ""  # 单位

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HospitalMetric":
        return cls(**data)


class HospitalDataAdapter:
    """院内数据适配器：加载和标准化院内运行数据"""

    def __init__(self):
        self.metrics: List[HospitalMetric] = []
        self.departments: List[str] = []
        self.metric_names: List[str] = []
        self.logger = get_logger(__name__)

    def load_from_json(self, filepath: str) -> List[HospitalMetric]:
        """
        从 JSON 文件加载院内数据

        Args:
            filepath: JSON 文件路径

        Returns:
            HospitalMetric 列表
        """
        self.logger.info(f"从JSON文件加载院内数据: {filepath}")

        if not os.path.exists(filepath):
            self.logger.error(f"文件不存在: {filepath}")
            raise DataNotFoundError(
                message=f"院内数据文件不存在: {filepath}",
                file_path=filepath,
                data_type="hospital_metrics"
            )

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON文件解析失败: {filepath}")
            raise DataNotFoundError(
                message=f"JSON文件格式错误，无法解析: {e}",
                file_path=filepath,
                data_type="hospital_metrics",
                details={"json_error": str(e)}
            )

        metrics = []
        if isinstance(data, list):
            # 直接是指标列表
            for item in data:
                metric = HospitalMetric(
                    department=item.get("department", ""),
                    metric_name=self.normalize_metric_name(item.get("metric_name", "")),
                    value=float(item.get("value", 0)),
                    period=item.get("period", ""),
                    period_start=item.get("period_start"),
                    period_end=item.get("period_end"),
                    source=item.get("source", "hospital_data"),
                    unit=item.get("unit", "")
                )
                metrics.append(metric)
        elif isinstance(data, dict) and "metrics" in data:
            # 是包含 metrics 键的字典
            for item in data.get("metrics", []):
                metric = HospitalMetric(
                    department=item.get("department", ""),
                    metric_name=self.normalize_metric_name(item.get("metric_name", "")),
                    value=float(item.get("value", 0)),
                    period=item.get("period", ""),
                    period_start=item.get("period_start"),
                    period_end=item.get("period_end"),
                    source=item.get("source", "hospital_data"),
                    unit=item.get("unit", "")
                )
                metrics.append(metric)

        if not metrics:
            raise DataNotFoundError(
                message="数据文件中未找到有效的指标数据",
                file_path=filepath,
                data_type="hospital_metrics",
                details={"metrics_count": 0}
            )

        self.metrics = metrics
        self._update_index()
        self.logger.info(
            f"JSON数据加载完成: 共 {len(metrics)} 条指标, "
            f"{len(self.departments)} 个科室, {len(self.metric_names)} 种指标"
        )
        return metrics

    def load_from_csv(self, filepath: str) -> List[HospitalMetric]:
        """
        从 CSV 文件加载院内数据

        Args:
            filepath: CSV 文件路径

        Returns:
            HospitalMetric 列表
        """
        self.logger.info(f"从CSV文件加载院内数据: {filepath}")

        if not os.path.exists(filepath):
            self.logger.error(f"文件不存在: {filepath}")
            raise DataNotFoundError(
                message=f"院内数据文件不存在: {filepath}",
                file_path=filepath,
                data_type="hospital_metrics"
            )

        try:
            metrics = []
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    metric = HospitalMetric(
                        department=row.get("department", ""),
                        metric_name=self.normalize_metric_name(row.get("metric_name", "")),
                        value=float(row.get("value", 0)),
                        period=row.get("period", ""),
                        period_start=row.get("period_start"),
                        period_end=row.get("period_end"),
                        source=row.get("source", "hospital_data"),
                        unit=row.get("unit", "")
                    )
                    metrics.append(metric)
        except (csv.Error, ValueError) as e:
            self.logger.error(f"CSV文件解析失败: {filepath}")
            raise DataNotFoundError(
                message=f"CSV文件格式错误: {e}",
                file_path=filepath,
                data_type="hospital_metrics",
                details={"csv_error": str(e)}
            )

        if not metrics:
            raise DataNotFoundError(
                message="数据文件中未找到有效的指标数据",
                file_path=filepath,
                data_type="hospital_metrics",
                details={"metrics_count": 0}
            )

        self.metrics = metrics
        self._update_index()
        self.logger.info(
            f"CSV数据加载完成: 共 {len(metrics)} 条指标, "
            f"{len(self.departments)} 个科室, {len(self.metric_names)} 种指标"
        )
        return metrics

    def _update_index(self):
        """更新索引（科室列表和指标名称列表）"""
        self.departments = list(set(m.department for m in self.metrics if m.department))
        self.departments.sort()
        self.metric_names = list(set(m.metric_name for m in self.metrics if m.metric_name))
        self.metric_names.sort()

    def normalize_metric_name(self, metric_name: str) -> str:
        """
        指标名称标准化：处理不同叫法

        Args:
            metric_name: 原始指标名称

        Returns:
            标准化后的指标名称
        """
        # 常见的别名映射
        alias_map = {
            "床位使用率": "床位使用率",
            "床位利用率": "床位使用率",
            "病床使用率": "床位使用率",
            "病床利用率": "床位使用率",
            "平均住院日": "平均住院日",
            "平均住院天数": "平均住院日",
            "住院平均天数": "平均住院日",
            "床位周转次数": "床位周转次数",
            "床位周转次": "床位周转次数",
            "病床周转次数": "床位周转次数",
            "手术量": "手术量",
            "手术例数": "手术量",
            "手术次数": "手术量",
            "门诊量": "门诊量",
            "门诊人次": "门诊量",
            "门诊人次数": "门诊量",
            "急诊量": "急诊量",
            "急诊人次": "急诊量",
            "急诊人次数": "急诊量",
            "感染发生率": "感染发生率",
            "院内感染率": "感染发生率",
            "感染率": "感染发生率",
            "死亡率": "死亡率",
            "住院死亡率": "死亡率",
            "入院死亡率": "死亡率",
            "抢救成功率": "抢救成功率",
            "抢救成功次数": "抢救成功率",
            "药占比": "药占比",
            "药品占比": "药占比",
            "耗材占比": "耗材占比",
            "耗占比": "耗材占比",
            "检查占比": "检查占比",
            "检查费用占比": "检查占比",
            "甲级病历率": "甲级病历率",
            "甲级病历合格率": "甲级病历率",
            "病历合格率": "病历合格率",
            "病历甲级率": "甲级病历率",
            "处方合格率": "处方合格率",
            "护理合格率": "护理合格率",
            "患者满意度": "满意度",
            "患者满意率": "满意度",
            "满意率": "满意度",
            "响应时间": "响应时间",
            "平均响应时间": "响应时间",
            "等待时间": "等待时间",
            "平均等待时间": "等待时间",
            "完成率": "完成率",
            "任务完成率": "完成率",
            "及时率": "及时率",
            "及时完成率": "及时率",
            "准确率": "准确率",
            "数据准确率": "准确率",
            "覆盖率": "覆盖率",
            "服务覆盖率": "覆盖率",
            "参保率": "参保率",
            "医保参保率": "参保率",
            "报销率": "报销率",
            "医保报销率": "报销率",
            "次均费用": "次均费用",
            "次均医疗费用": "次均费用",
            "人均费用": "人均费用",
            "人均医疗费用": "人均费用",
            "医疗费用": "次均费用",
            "耗占比": "耗占比",
            "人力配比": "人力配比",
            "人员配比": "人力配比",
            "护床比": "护床比",
            "护士床位比": "护床比",
            "ICU床位使用率": "ICU床位使用率",
            "ICU床位使用率": "ICU床位使用率",
            "ICU占用率": "ICU床位使用率",
            "手术并发症发生率": "手术并发症发生率",
            "并发症发生率": "手术并发症发生率",
            "输血反应发生率": "输血反应发生率",
            "输血反应率": "输血反应发生率",
            "医嘱合格率": "医嘱合格率",
            "医嘱准确率": "医嘱合格率",
            "病案首页完整率": "病案首页完整率",
            "首页完整率": "病案首页完整率",
            "病案质量合格率": "病案质量合格率",
            "病案合格率": "病案质量合格率",
        }

        # 精确匹配
        if metric_name in alias_map:
            return alias_map[metric_name]

        # 模糊匹配：检查是否包含某个已知的指标名
        for alias, canonical in alias_map.items():
            # 只有当 metric_name 非空时才进行模糊匹配
            if metric_name and (alias in metric_name or metric_name in alias):
                return canonical

        # 返回原始名称（未匹配到）
        return metric_name

    def get_metrics_by_department(self, department: str) -> List[HospitalMetric]:
        """获取指定科室的所有指标"""
        return [m for m in self.metrics if m.department == department]

    def get_metrics_by_name(self, metric_name: str) -> List[HospitalMetric]:
        """获取指定指标名称的所有数据"""
        normalized = self.normalize_metric_name(metric_name)
        return [m for m in self.metrics if m.metric_name == normalized]

    def get_metrics_by_period(self, period: str) -> List[HospitalMetric]:
        """获取指定周期的所有指标"""
        return [m for m in self.metrics if m.period == period]

    def get_value(self, department: str, metric_name: str, period: str) -> Optional[float]:
        """获取指定科室、指标、周期的值"""
        normalized = self.normalize_metric_name(metric_name)
        for m in self.metrics:
            if m.department == department and m.metric_name == normalized and m.period == period:
                return m.value
        return None

    def get_all_periods(self) -> List[str]:
        """获取所有统计周期"""
        return list(set(m.period for m in self.metrics if m.period))

    def get_department_summary(self, department: str) -> Dict[str, Any]:
        """获取科室汇总信息"""
        dept_metrics = self.get_metrics_by_department(department)
        return {
            "department": department,
            "metric_count": len(dept_metrics),
            "metrics": list(set(m.metric_name for m in dept_metrics)),
            "periods": list(set(m.period for m in dept_metrics))
        }

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        return {
            "metrics": [m.to_dict() for m in self.metrics],
            "departments": self.departments,
            "metric_names": self.metric_names
        }

    def save_to_json(self, filepath: str):
        """保存到 JSON 文件"""
        self.logger.info(f"保存院内数据到JSON文件: {filepath}")
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        self.logger.info(f"数据已保存: {filepath}")


class MockDataGenerator:
    """模拟数据生成器：根据规则配置生成模拟院内数据"""

    # 科室列表
    DEPARTMENTS = [
        "内科", "外科", "妇产科", "儿科", "急诊科",
        "ICU", "手术室", "检验科", "影像科", "药剂科",
        "麻醉科", "骨科", "神经科", "心内科", "呼吸科",
        "消化科", "肿瘤科", "眼科", "耳鼻喉科", "皮肤科"
    ]

    # 指标配置：名称、默认值范围、均值、标准差、单位
    METRIC_CONFIGS = {
        "床位使用率": {"min": 85, "max": 98, "unit": "%"},
        "平均住院日": {"min": 6, "max": 12, "unit": "天"},
        "床位周转次数": {"min": 25, "max": 45, "unit": "次"},
        "手术量": {"min": 200, "max": 800, "unit": "例"},
        "门诊量": {"min": 5000, "max": 20000, "unit": "人次"},
        "急诊量": {"min": 1000, "max": 5000, "unit": "人次"},
        "感染发生率": {"min": 0.5, "max": 3, "unit": "%"},
        "死亡率": {"min": 0.1, "max": 1.5, "unit": "%"},
        "抢救成功率": {"min": 85, "max": 99, "unit": "%"},
        "药占比": {"min": 25, "max": 45, "unit": "%"},
        "耗材占比": {"min": 15, "max": 35, "unit": "%"},
        "检查占比": {"min": 8, "max": 20, "unit": "%"},
        "甲级病历率": {"min": 85, "max": 98, "unit": "%"},
        "病历合格率": {"min": 90, "max": 99, "unit": "%"},
        "处方合格率": {"min": 95, "max": 99.9, "unit": "%"},
        "护理合格率": {"min": 92, "max": 99, "unit": "%"},
        "满意度": {"min": 85, "max": 98, "unit": "%"},
        "响应时间": {"min": 5, "max": 30, "unit": "分钟"},
        "等待时间": {"min": 10, "max": 45, "unit": "分钟"},
        "完成率": {"min": 90, "max": 99, "unit": "%"},
        "及时率": {"min": 88, "max": 98, "unit": "%"},
        "准确率": {"min": 95, "max": 99.5, "unit": "%"},
        "覆盖率": {"min": 90, "max": 100, "unit": "%"},
        "参保率": {"min": 95, "max": 100, "unit": "%"},
        "报销率": {"min": 70, "max": 90, "unit": "%"},
        "次均费用": {"min": 800, "max": 5000, "unit": "元"},
        "人均费用": {"min": 5000, "max": 25000, "unit": "元"},
        "耗占比": {"min": 20, "max": 40, "unit": "%"},
        "人力配比": {"min": 1.5, "max": 3, "unit": "人/床"},
        "护床比": {"min": 0.4, "max": 0.8, "unit": ""},
        "ICU床位使用率": {"min": 75, "max": 95, "unit": "%"},
        "手术并发症发生率": {"min": 0.5, "max": 3, "unit": "%"},
        "输血反应发生率": {"min": 0.01, "max": 0.5, "unit": "%"},
        "医嘱合格率": {"min": 90, "max": 99, "unit": "%"},
        "病案首页完整率": {"min": 95, "max": 99.9, "unit": "%"},
        "病案质量合格率": {"min": 90, "max": 99, "unit": "%"},
    }

    def __init__(self, seed: Optional[int] = None):
        """
        初始化模拟数据生成器

        Args:
            seed: 随机种子，用于复现
        """
        self.logger = get_logger(__name__)
        if seed is not None:
            random.seed(seed)
            self.logger.debug(f"随机种子设置为: {seed}")
        self.departments = self.DEPARTMENTS.copy()

    def generate_metrics(
        self,
        departments: Optional[List[str]] = None,
        metrics: Optional[List[str]] = None,
        periods: Optional[List[str]] = None,
        compliance_bias: float = 0.7
    ) -> List[HospitalMetric]:
        """
        生成模拟指标数据

        Args:
            departments: 科室列表，默认使用全部
            metrics: 指标列表，默认使用全部
            periods: 统计周期列表，默认 ["2024Q1", "2024Q2", "2024Q3", "2024Q4"]
            compliance_bias: 合规倾向（0-1），值越高数据越合规

        Returns:
            HospitalMetric 列表
        """
        if departments is None:
            departments = self.departments
        if metrics is None:
            metrics = list(self.METRIC_CONFIGS.keys())
        if periods is None:
            periods = ["2024Q1", "2024Q2", "2024Q3", "2024Q4"]

        generated_metrics = []

        for dept in departments:
            for metric_name in metrics:
                if metric_name not in self.METRIC_CONFIGS:
                    continue

                config = self.METRIC_CONFIGS[metric_name]
                min_val = config["min"]
                max_val = config["max"]

                for period in periods:
                    # 生成基础值
                    base_value = random.uniform(min_val, max_val)

                    # 根据合规倾向调整：如果指标倾向于合规，将均值向合规方向偏移
                    # 这模拟了真实医院数据通常有一定合规性的特点
                    if compliance_bias > 0.5:
                        # 计算中间值（合规边界附近）
                        mid_point = (min_val + max_val) / 2
                        # 偏向合规：将值向合规方向移动
                        adjustment = (compliance_bias - 0.5) * 2 * (max_val - mid_point)
                        base_value = min(base_value + adjustment * 0.3, max_val)

                    # 添加一些随机波动
                    noise = random.gauss(0, (max_val - min_val) * 0.05)
                    value = max(min_val, min(max_val, base_value + noise))

                    metric = HospitalMetric(
                        department=dept,
                        metric_name=metric_name,
                        value=round(value, 2),
                        period=period,
                        period_start=self._get_period_start(period),
                        period_end=self._get_period_end(period),
                        source="mock_data",
                        unit=config["unit"]
                    )
                    generated_metrics.append(metric)

        return generated_metrics

    def _get_period_start(self, period: str) -> str:
        """获取周期的开始日期"""
        period_map = {
            "2024Q1": "2024-01-01",
            "2024Q2": "2024-04-01",
            "2024Q3": "2024-07-01",
            "2024Q4": "2024-10-01",
        }
        return period_map.get(period, "2024-01-01")

    def _get_period_end(self, period: str) -> str:
        """获取周期的结束日期"""
        period_map = {
            "2024Q1": "2024-03-31",
            "2024Q2": "2024-06-30",
            "2024Q3": "2024-09-30",
            "2024Q4": "2024-12-31",
        }
        return period_map.get(period, "2024-03-31")

    def generate_and_save(
        self,
        filepath: str,
        departments: Optional[List[str]] = None,
        metrics: Optional[List[str]] = None,
        periods: Optional[List[str]] = None,
        compliance_bias: float = 0.7
    ):
        """
        生成模拟数据并保存到文件

        Args:
            filepath: 输出文件路径
            departments: 科室列表
            metrics: 指标列表
            periods: 统计周期列表
            compliance_bias: 合规倾向
        """
        self.logger.info(f"生成模拟数据并保存到: {filepath}")
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)

        metrics_list = self.generate_metrics(
            departments=departments,
            metrics=metrics,
            periods=periods,
            compliance_bias=compliance_bias
        )

        data = {
            "generated_at": datetime.now().isoformat(),
            "departments": list(set(m.department for m in metrics_list)),
            "metric_names": list(set(m.metric_name for m in metrics_list)),
            "periods": list(set(m.period for m in metrics_list)),
            "metrics": [m.to_dict() for m in metrics_list]
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


# 便捷函数
def load_hospital_data(filepath: str) -> List[HospitalMetric]:
    """加载院内数据的便捷函数"""
    adapter = HospitalDataAdapter()
    if filepath.endswith('.csv'):
        return adapter.load_from_csv(filepath)
    else:
        return adapter.load_from_json(filepath)


def generate_mock_data(
    filepath: str,
    departments: Optional[List[str]] = None,
    metrics: Optional[List[str]] = None,
    periods: Optional[List[str]] = None
):
    """生成模拟数据的便捷函数"""
    generator = MockDataGenerator(seed=42)
    generator.generate_and_save(
        filepath=filepath,
        departments=departments,
        metrics=metrics,
        periods=periods
    )