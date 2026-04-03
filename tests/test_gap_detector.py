"""
差距判定引擎测试
"""

import pytest
import json
import os
from src.gap_detector import GapDetector, GapResult, GapAttribution
from src.indicator_extractor import IndicatorRule, IndicatorExtractor
from src.hospital_data_adapter import HospitalDataAdapter, HospitalMetric


class TestGapResult:
    """GapResult 数据类测试"""

    def test_gap_result_creation(self):
        """测试 GapResult 创建"""
        gap = GapResult(
            rule_id="rule_1",
            metric_name="床位使用率",
            clause_id="clause_1",
            clause_number="4.2.1",
            regulation_name="三级医院评审标准",
            department="内科",
            actual_value=85.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=55.6,
            compliance_status="non_compliant",
            gap_description="床位使用率实际值85.0%，要求>=90.0%，不合规",
            attribution="data_not_compliant",
            period="2024Q1"
        )

        assert gap.rule_id == "rule_1"
        assert gap.metric_name == "床位使用率"
        assert gap.actual_value == 85.0
        assert gap.threshold == 90.0
        assert gap.severity_score == 55.6
        assert gap.compliance_status == "non_compliant"
        assert not gap.is_compliant()

    def test_gap_result_to_dict(self):
        """测试 GapResult 序列化"""
        gap = GapResult(
            rule_id="rule_1",
            metric_name="床位使用率",
            clause_id="clause_1",
            clause_number="4.2.1",
            regulation_name="三级医院评审标准",
            department="内科",
            actual_value=85.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=55.6,
            compliance_status="non_compliant",
            gap_description="床位使用率实际值85.0%，要求>=90.0%，不合规",
            attribution="data_not_compliant"
        )

        gap_dict = gap.to_dict()
        assert isinstance(gap_dict, dict)
        assert gap_dict["rule_id"] == "rule_1"
        assert gap_dict["metric_name"] == "床位使用率"


class TestGapDetector:
    """GapDetector 测试"""

    @pytest.fixture
    def sample_rules(self):
        """创建示例规则"""
        return [
            IndicatorRule(
                id="rule_1",
                clause_id="clause_1",
                metric_name="床位使用率",
                threshold=90.0,
                operator=">=",
                unit="%",
                description="床位使用率需满足>=90%",
                regulation_name="三级医院评审标准",
                clause_number="4.2.1"
            ),
            IndicatorRule(
                id="rule_2",
                clause_id="clause_2",
                metric_name="平均住院日",
                threshold=10.0,
                operator="<=",
                unit="天",
                description="平均住院日需满足<=10天",
                regulation_name="三级医院评审标准",
                clause_number="4.2.2"
            ),
            IndicatorRule(
                id="rule_3",
                clause_id="clause_3",
                metric_name="感染发生率",
                threshold=2.0,
                operator="<=",
                unit="%",
                description="感染发生率需满足<=2%",
                regulation_name="院感控制标准",
                clause_number="5.1.1"
            ),
        ]

    @pytest.fixture
    def sample_hospital_data(self):
        """创建示例院内数据"""
        metrics = [
            # 内科数据
            HospitalMetric(department="内科", metric_name="床位使用率", value=92.0, period="2024Q1", unit="%"),
            HospitalMetric(department="内科", metric_name="平均住院日", value=8.5, period="2024Q1", unit="天"),
            HospitalMetric(department="内科", metric_name="感染发生率", value=1.5, period="2024Q1", unit="%"),
            # 外科数据
            HospitalMetric(department="外科", metric_name="床位使用率", value=85.0, period="2024Q1", unit="%"),
            HospitalMetric(department="外科", metric_name="平均住院日", value=11.0, period="2024Q1", unit="天"),
            HospitalMetric(department="外科", metric_name="感染发生率", value=2.5, period="2024Q1", unit="%"),
            # 急诊科数据（部分缺失）
            HospitalMetric(department="急诊科", metric_name="床位使用率", value=95.0, period="2024Q1", unit="%"),
        ]
        return metrics

    @pytest.fixture
    def hospital_adapter(self, sample_hospital_data, tmp_path):
        """创建院内数据适配器"""
        # 保存到临时文件
        data_file = tmp_path / "test_hospital_data.json"
        data = {
            "metrics": [m.to_dict() for m in sample_hospital_data]
        }
        with open(data_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        adapter = HospitalDataAdapter()
        adapter.load_from_json(str(data_file))
        return adapter

    def test_detector_init(self, sample_rules, hospital_adapter):
        """测试检测器初始化"""
        detector = GapDetector(sample_rules, hospital_adapter)

        assert detector.rules == sample_rules
        assert detector.hospital_data == hospital_adapter
        assert detector._gaps == []

    def test_detect_gaps_basic(self, sample_rules, hospital_adapter):
        """测试基本差距检测"""
        detector = GapDetector(sample_rules, hospital_adapter)
        gaps = detector.detect_gaps()

        # 总共应该有 3个科室 * 3个指标 = 9 条记录
        assert len(gaps) == 9

        # 检查是否有不合规记录
        non_compliant = [g for g in gaps if not g.is_compliant()]
        assert len(non_compliant) > 0

    def test_detect_gaps_by_department(self, sample_rules, hospital_adapter):
        """测试按科室过滤"""
        detector = GapDetector(sample_rules, hospital_adapter)
        gaps = detector.detect_gaps(departments=["内科"])

        # 内科只有1个科室
        assert len(gaps) == 3  # 3个指标

    def test_detect_gaps_by_metric(self, sample_rules, hospital_adapter):
        """测试按指标过滤"""
        detector = GapDetector(sample_rules, hospital_adapter)
        gaps = detector.detect_gaps(metric_names=["床位使用率"])

        # 3个科室，每个1条
        assert len(gaps) == 3

    def test_calculate_severity(self, sample_rules, hospital_adapter):
        """测试严重度计算"""
        detector = GapDetector(sample_rules, hospital_adapter)

        # 合规情况
        rule = sample_rules[0]  # 床位使用率 >= 90
        severity = detector.calculate_severity(rule, 92.0)
        assert severity == 0.0

        # 不合规情况（85 vs 90，偏离约5.6%）
        severity = detector.calculate_severity(rule, 85.0)
        assert severity > 0
        assert severity <= 100

        # 数据缺失
        severity = detector.calculate_severity(rule, None)
        assert severity == 80.0

    def test_attribute_gap(self, sample_rules, hospital_adapter):
        """测试差距归因"""
        detector = GapDetector(sample_rules, hospital_adapter)
        rule = sample_rules[0]  # 床位使用率 >= 90

        # 数据不达标
        attr = detector.attribute_gap(rule, "外科", 85.0, "2024Q1")
        assert attr == GapAttribution.DATA_NOT_COMPLIANT.value

        # 数据缺失
        attr = detector.attribute_gap(rule, "不存在的科室", None, "2024Q1")
        assert attr == GapAttribution.DATA_MISSING.value

        # 口径不一致（实际值远超阈值）
        attr = detector.attribute_gap(rule, "内科", 500.0, "2024Q1")
        assert attr == GapAttribution.CALIBER_MISMATCH.value

    def test_gaps_summary(self, sample_rules, hospital_adapter):
        """测试汇总统计"""
        detector = GapDetector(sample_rules, hospital_adapter)
        detector.detect_gaps()

        summary = detector.gaps_summary

        assert "total_count" in summary
        assert "compliant_count" in summary
        assert "non_compliant_count" in summary
        assert "by_department" in summary
        assert "by_metric" in summary
        assert summary["total_count"] == 9

    def test_get_gaps_filter(self, sample_rules, hospital_adapter):
        """测试差距列表过滤"""
        detector = GapDetector(sample_rules, hospital_adapter)
        detector.detect_gaps()

        # 只获取不合规的
        non_compliant = detector.get_gaps(compliance_status="non_compliant")
        assert all(not g.is_compliant() for g in non_compliant)

        # 按科室过滤
        internal_gaps = detector.get_gaps(department="内科")
        assert all(g.department == "内科" for g in internal_gaps)

        # 按指标过滤
        bed_gaps = detector.get_gaps(metric_name="床位使用率")
        assert all(g.metric_name == "床位使用率" for g in bed_gaps)

    def test_get_top_gaps(self, sample_rules, hospital_adapter):
        """测试获取最严重的差距"""
        detector = GapDetector(sample_rules, hospital_adapter)
        detector.detect_gaps()

        top_gaps = detector.get_top_gaps(n=5)
        assert len(top_gaps) <= 5

        # 验证是按严重度降序
        if len(top_gaps) > 1:
            for i in range(len(top_gaps) - 1):
                assert top_gaps[i].severity_score >= top_gaps[i + 1].severity_score

    def test_detect_gaps_with_period(self, sample_rules, hospital_adapter):
        """测试指定周期的差距检测"""
        detector = GapDetector(sample_rules, hospital_adapter)
        gaps = detector.detect_gaps(period="2024Q1")

        # 所有数据都是2024Q1
        assert len(gaps) > 0


class TestIndicatorRuleCompliance:
    """IndicatorRule 合规判断测试"""

    def test_greater_than_or_equal(self):
        """测试 >= 运算符"""
        rule = IndicatorRule(
            id="test",
            clause_id="test",
            metric_name="测试",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="",
            regulation_name="",
            clause_number=""
        )

        assert rule.is_compliant(90.0) is True
        assert rule.is_compliant(95.0) is True
        assert rule.is_compliant(85.0) is False

    def test_less_than_or_equal(self):
        """测试 <= 运算符"""
        rule = IndicatorRule(
            id="test",
            clause_id="test",
            metric_name="测试",
            threshold=10.0,
            operator="<=",
            unit="天",
            description="",
            regulation_name="",
            clause_number=""
        )

        assert rule.is_compliant(10.0) is True
        assert rule.is_compliant(8.0) is True
        assert rule.is_compliant(12.0) is False

    def test_gap_description(self):
        """测试差距描述"""
        rule = IndicatorRule(
            id="test",
            clause_id="test",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="",
            regulation_name="三级医院评审",
            clause_number="4.2.1"
        )

        desc = rule.get_gap_description(85.0)
        assert "床位使用率" in desc
        assert "85.0" in desc
        assert "90.0" in desc
        assert "不合规" in desc


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
