"""
测试差距可视化模块
"""

import pytest
import json
import os
from pathlib import Path

# 确保项目根目录在路径中
sys_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys_path not in __import__('sys').path:
    __import__('sys').path.insert(0, sys_path)

try:
    import plotly.graph_objects as go
    from src.gap_visualizer import GapVisualizer
    from src.gap_detector import GapResult
    PLOTLY_AVAILABLE = True
except ImportError as e:
    PLOTLY_AVAILABLE = False
    pytest.skip(f"plotly not available: {e}", allow_module_level=True)


@pytest.fixture
def sample_gaps():
    """创建示例差距数据"""
    gaps = [
        GapResult(
            rule_id="rule_1",
            metric_name="床位使用率",
            clause_id="clause_1",
            clause_number="3.1.1",
            regulation_name="三级医院评审标准",
            department="内科",
            actual_value=92.5,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=0.0,
            compliance_status="compliant",
            gap_description="",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_2",
            metric_name="平均住院日",
            clause_id="clause_1",
            clause_number="3.1.2",
            regulation_name="三级医院评审标准",
            department="内科",
            actual_value=8.2,
            threshold=10.0,
            operator="<=",
            unit="天",
            severity_score=0.0,
            compliance_status="compliant",
            gap_description="",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_3",
            metric_name="药占比",
            clause_id="clause_2",
            clause_number="3.2.1",
            regulation_name="医保管理规范",
            department="内科",
            actual_value=35.5,
            threshold=30.0,
            operator="<=",
            unit="%",
            severity_score=55.0,
            compliance_status="non_compliant",
            gap_description="药占比超标",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_4",
            metric_name="床位使用率",
            clause_id="clause_1",
            clause_number="3.1.1",
            regulation_name="三级医院评审标准",
            department="外科",
            actual_value=88.3,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=30.0,
            compliance_status="non_compliant",
            gap_description="床位使用率未达标",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_5",
            metric_name="ICU床位使用率",
            clause_id="clause_1",
            clause_number="3.1.1",
            regulation_name="三级医院评审标准",
            department="ICU",
            actual_value=None,
            threshold=85.0,
            operator=">=",
            unit="%",
            severity_score=80.0,
            compliance_status="non_compliant",
            gap_description="ICU床位使用率：数据缺失",
            attribution="data_missing",
            period="2024Q1"
        ),
    ]
    return gaps


@pytest.fixture
def sample_summary():
    """创建示例汇总数据"""
    return {
        "total_count": 5,
        "compliant_count": 2,
        "non_compliant_count": 3,
        "compliance_rate": 40.0,
        "avg_severity": 33.0,
        "by_department": {
            "内科": {"total": 3, "compliant": 2, "non_compliant": 1, "avg_severity": 18.3},
            "外科": {"total": 1, "compliant": 0, "non_compliant": 1, "avg_severity": 30.0},
            "ICU": {"total": 1, "compliant": 0, "non_compliant": 1, "avg_severity": 80.0}
        },
        "by_metric": {
            "床位使用率": {"total": 2, "compliant": 1, "non_compliant": 1, "avg_severity": 15.0},
            "平均住院日": {"total": 1, "compliant": 1, "non_compliant": 0, "avg_severity": 0.0},
            "药占比": {"total": 1, "compliant": 0, "non_compliant": 1, "avg_severity": 55.0},
            "ICU床位使用率": {"total": 1, "compliant": 0, "non_compliant": 1, "avg_severity": 80.0}
        },
        "by_attribution": {
            "data_not_compliant": 2,
            "data_missing": 1
        }
    }


@pytest.fixture
def visualizer(sample_gaps, sample_summary):
    """创建可视化器实例"""
    return GapVisualizer(sample_gaps, sample_summary)


class TestGapVisualizer:
    """测试GapVisualizer类"""

    def test_init(self, visualizer):
        """测试初始化"""
        assert visualizer is not None
        assert len(visualizer.gaps) == 5
        assert visualizer.gaps_summary["non_compliant_count"] == 3

    def test_plot_department_heatmap(self, visualizer):
        """测试热力图生成"""
        fig = visualizer.plot_department_heatmap()
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1
        assert "heatmap" in str(fig.data[0].type)

    def test_plot_severity_distribution(self, visualizer):
        """测试严重度分布图"""
        fig = visualizer.plot_severity_distribution()
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1
        assert "histogram" in str(fig.data[0].type)

    def test_plot_metric_compliance_rate(self, visualizer):
        """测试指标合规率柱状图"""
        fig = visualizer.plot_metric_compliance_rate()
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1
        assert "bar" in str(fig.data[0].type)

    def test_plot_gap_trend_no_history(self, visualizer):
        """测试无历史数据的趋势图"""
        fig = visualizer.plot_gap_trend()
        assert isinstance(fig, go.Figure)
        # 无历史数据时应显示提示信息

    def test_plot_gap_trend_with_history(self, visualizer):
        """测试有历史数据的趋势图"""
        historical_data = [
            {"timestamp": "2024-01", "total_gaps": 10, "non_compliant_count": 5},
            {"timestamp": "2024-02", "total_gaps": 8, "non_compliant_count": 3},
            {"timestamp": "2024-03", "total_gaps": 5, "non_compliant_count": 3}
        ]
        fig = visualizer.plot_gap_trend(historical_data)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2  # 两条线

    def test_plot_attribution_distribution(self, visualizer):
        """测试归因分布饼图"""
        fig = visualizer.plot_attribution_distribution()
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 1
        assert "pie" in str(fig.data[0].type)

    def test_plot_department_compliance_radar(self, visualizer):
        """测试科室合规雷达图"""
        fig = visualizer.plot_department_compliance_radar("内科")
        assert isinstance(fig, go.Figure)

    def test_generate_dashboard(self, visualizer):
        """测试综合仪表板"""
        fig = visualizer.generate_dashboard()
        assert isinstance(fig, go.Figure)
        # 综合仪表板应有多个子图

    def test_export_to_html(self, visualizer, tmp_path):
        """测试HTML导出"""
        fig = visualizer.plot_department_heatmap()
        output_path = tmp_path / "test_heatmap.html"
        visualizer.export_to_html(fig, str(output_path))
        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_export_to_json(self, visualizer, tmp_path):
        """测试JSON导出"""
        output_path = tmp_path / "test_config.json"
        visualizer.export_to_json(str(output_path))
        assert output_path.exists()

        # 验证JSON内容
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["total_gaps"] == 5
        assert data["non_compliant_count"] == 3


class TestLoadGapResults:
    """测试加载差距结果"""

    def test_load_gap_results_from_json(self, tmp_path):
        """测试从JSON文件加载"""
        # 创建测试数据
        gaps_data = [
            {
                "rule_id": "rule_1",
                "metric_name": "床位使用率",
                "clause_id": "clause_1",
                "clause_number": "3.1.1",
                "regulation_name": "三级医院评审标准",
                "department": "内科",
                "actual_value": 92.5,
                "threshold": 90.0,
                "operator": ">=",
                "unit": "%",
                "severity_score": 0.0,
                "compliance_status": "compliant",
                "gap_description": "",
                "attribution": "data_not_compliant",
                "period": "2024Q1"
            }
        ]

        test_data = {
            "gaps": gaps_data,
            "summary": {"total_count": 1, "non_compliant_count": 0}
        }

        # 写入临时文件
        test_file = tmp_path / "test_gaps.json"
        with open(test_file, "w", encoding="utf-8") as f:
            json.dump(test_data, f)

        # 加载数据
        from src.gap_visualizer import load_gap_results
        gaps, summary = load_gap_results(str(test_file))

        assert len(gaps) == 1
        assert gaps[0].metric_name == "床位使用率"
        assert summary["total_count"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])