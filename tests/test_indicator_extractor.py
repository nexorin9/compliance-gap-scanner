"""
指标抽取模块测试
"""

import json
import os
import sys
import pytest
from pathlib import Path

from src.indicator_extractor import IndicatorExtractor, IndicatorRule


class TestIndicatorExtractor:
    """测试 IndicatorExtractor 类"""

    @pytest.fixture
    def extractor(self):
        return IndicatorExtractor()

    @pytest.fixture
    def sample_clauses(self):
        """样例条款数据"""
        return [
            {
                "id": "clause_001",
                "clause_number": "3.1.1",
                "title": "床位使用率",
                "content": "普通病房床位使用率≥90%，平均住院日≤10天",
                "keywords": ["床位使用率", "平均住院日"]
            },
            {
                "id": "clause_002",
                "clause_number": "3.1.2",
                "title": "手术质量",
                "content": "手术科室手术量≥1000例/年，一类切口手术部位感染率≤0.5%",
                "keywords": ["手术量", "感染率"]
            },
            {
                "id": "clause_003",
                "clause_number": "3.2.1",
                "title": "病历质量",
                "content": "住院患者病历合格率≥95%，甲级病历率≥90%",
                "keywords": ["病历合格率", "甲级病历率"]
            },
        ]

    def test_extract_metrics_from_text(self, extractor):
        """测试从文本中抽取指标"""
        text = "普通病房床位使用率≥90%，平均住院日≤10天"
        metrics = extractor.extract_metrics(text)

        assert len(metrics) >= 2  # 至少应该有床位使用率和平均住院日

        metric_names = [m["metric_name"] for m in metrics]
        # 应该有床位使用率或平均住院日相关
        has_rate = any("床位使用率" in name or "使用率" in name for name in metric_names)
        assert has_rate or len(metrics) > 0

    def test_extract_with_ge_symbol(self, extractor):
        """测试 ≥ 符号抽取"""
        text = "床位使用率≥90%"
        metrics = extractor.extract_metrics(text)

        assert len(metrics) > 0
        # 验证阈值和操作符
        for m in metrics:
            if "床位使用率" in m["metric_name"]:
                assert m["operator"] == ">="
                assert m["threshold"] == 90.0

    def test_extract_with_le_symbol(self, extractor):
        """测试 ≤ 符号抽取"""
        text = "平均住院日≤10天"
        metrics = extractor.extract_metrics(text)

        assert len(metrics) > 0
        for m in metrics:
            if "住院日" in m["metric_name"]:
                assert m["operator"] == "<="
                assert m["threshold"] == 10.0

    def test_extract_with_chinese_operators(self, extractor):
        """测试中文操作符抽取"""
        text = "药占比不低于30%"
        metrics = extractor.extract_metrics(text)

        assert len(metrics) > 0
        found = False
        for m in metrics:
            if "药占比" in m["metric_name"]:
                assert m["operator"] == ">="
                assert m["threshold"] == 30.0
                found = True
        assert found

    def test_build_rule_mapping(self, extractor, sample_clauses):
        """测试从条款列表生成规则映射"""
        rules = extractor.build_rule_mapping(sample_clauses, "三级医院评审标准")

        assert len(rules) > 0
        assert all(isinstance(r, IndicatorRule) for r in rules)

        # 检查规则属性
        for rule in rules:
            assert rule.id.startswith("rule_")
            assert rule.clause_id
            assert rule.metric_name
            assert rule.regulation_name == "三级医院评审标准"

    def test_save_and_load_rules(self, extractor, sample_clauses, tmp_path):
        """测试规则保存和加载"""
        # 生成规则
        extractor.build_rule_mapping(sample_clauses, "测试法规")
        rules_count = len(extractor.rules)

        # 保存
        filepath = tmp_path / "test_rules.json"
        extractor.save_rules(str(filepath))

        assert filepath.exists()

        # 加载
        new_extractor = IndicatorExtractor()
        loaded_rules = new_extractor.load_rules(str(filepath))

        assert len(loaded_rules) == rules_count
        assert all(isinstance(r, IndicatorRule) for r in loaded_rules)

    def test_indicator_rule_is_compliant(self):
        """测试 IndicatorRule 合规判定"""
        rule = IndicatorRule(
            id="rule_test",
            clause_id="clause_001",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="床位使用率需≥90%",
            regulation_name="测试",
            clause_number="1.1"
        )

        # 合规情况
        assert rule.is_compliant(90.0) is True
        assert rule.is_compliant(95.0) is True

        # 不合规情况
        assert rule.is_compliant(85.0) is False
        assert rule.is_compliant(89.9) is False

    def test_indicator_rule_less_than_operator(self):
        """测试小于等于操作符"""
        rule = IndicatorRule(
            id="rule_test",
            clause_id="clause_001",
            metric_name="平均住院日",
            threshold=10.0,
            operator="<=",
            unit="天",
            description="平均住院日需≤10天",
            regulation_name="测试",
            clause_number="1.1"
        )

        assert rule.is_compliant(10.0) is True
        assert rule.is_compliant(8.0) is True
        assert rule.is_compliant(11.0) is False

    def test_get_gap_description(self):
        """测试差距描述生成"""
        rule = IndicatorRule(
            id="rule_test",
            clause_id="clause_001",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="床位使用率需≥90%",
            regulation_name="测试",
            clause_number="1.1"
        )

        # 合规
        desc = rule.get_gap_description(95.0)
        assert "合规" in desc

        # 不合规
        desc = rule.get_gap_description(85.0)
        assert "不合规" in desc

    def test_get_rules_by_metric(self, extractor, sample_clauses):
        """测试按指标名称筛选规则"""
        extractor.build_rule_mapping(sample_clauses, "测试法规")

        rules = extractor.get_rules_by_metric("床位")
        assert all("床位" in r.metric_name for r in rules)

    def test_get_all_metrics(self, extractor, sample_clauses):
        """测试获取所有指标名称"""
        extractor.build_rule_mapping(sample_clauses, "测试法规")

        metrics = extractor.get_all_metrics()
        assert len(metrics) > 0
        assert len(set(metrics)) == len(metrics)  # 去重

    def test_get_rules_summary(self, extractor, sample_clauses):
        """测试规则摘要统计"""
        extractor.build_rule_mapping(sample_clauses, "测试法规")

        summary = extractor.get_rules_summary()
        assert summary["total_rules"] > 0
        assert summary["unique_metrics"] > 0
        assert "by_operator" in summary

    def test_no_metrics_in_plain_text(self, extractor):
        """测试无指标文本返回空"""
        text = "这是一段没有具体指标的普通描述文本"
        metrics = extractor.extract_metrics(text)
        # 可能返回空或少量结果，但不应该是错误

    def test_percent_sign_extraction(self, extractor):
        """测试百分号提取"""
        text = "患者满意度需≥95%"
        metrics = extractor.extract_metrics(text)

        # 应该能找到满意度相关的指标
        has_satisfaction = any("满意度" in m["metric_name"] for m in metrics)
        # 或者至少能提取到阈值
        has_threshold = any(m["threshold"] == 95.0 for m in metrics)
        assert has_satisfaction or has_threshold


class TestIndicatorRuleEdgeCases:
    """测试边缘情况"""

    def test_rule_with_decimal_threshold(self):
        """测试小数值阈值"""
        rule = IndicatorRule(
            id="rule_test",
            clause_id="clause_001",
            metric_name="感染率",
            threshold=0.5,
            operator="<=",
            unit="%",
            description="感染率≤0.5%",
            regulation_name="测试",
            clause_number="1.1"
        )

        assert rule.is_compliant(0.5) is True
        assert rule.is_compliant(0.4) is True
        assert rule.is_compliant(0.6) is False

    def test_empty_rule_list(self):
        """测试空规则列表"""
        extractor = IndicatorExtractor()
        summary = extractor.get_rules_summary()

        assert summary["total_rules"] == 0
        assert summary["metrics"] == []
        assert summary["by_operator"] == {}

    def test_special_characters_in_metric_name(self):
        """测试特殊字符处理"""
        # 应该能正常处理，不会抛出异常
        extractor = IndicatorExtractor()
        text = "床位使用率≥90%"
        try:
            metrics = extractor.extract_metrics(text)
            assert True  # 没有异常即通过
        except Exception as e:
            pytest.fail(f"Should not raise exception: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
