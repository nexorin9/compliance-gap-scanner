"""
数据模型测试
测试 models.py 中定义的所有数据类和SQLiteAdapter
"""

import os
import sys
import json
import tempfile
import pytest
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import (
    Clause, Regulation, IndicatorRule, HospitalMetric, GapResult,
    ComplianceStatus, GapAttributionType, SQLiteAdapter,
    regulation_to_dict, dict_to_regulation,
    clause_to_dict, dict_to_clause,
    gap_result_to_dict, dict_to_gap_result
)


class TestClause:
    """Clause数据类测试"""

    def test_clause_creation(self):
        """测试Clause创建"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率", "≥90%"]
        )

        assert clause.id == "clause_1"
        assert clause.regulation_id == "reg_1"
        assert clause.clause_number == "第12条"
        assert clause.title == "床位使用率要求"
        assert clause.keywords == ["床位使用率", "≥90%"]

    def test_clause_to_dict(self):
        """测试Clause序列化"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率", "≥90%"]
        )

        d = clause.to_dict()
        assert d["id"] == "clause_1"
        assert d["keywords"] == ["床位使用率", "≥90%"]

    def test_clause_from_dict(self):
        """测试Clause反序列化"""
        data = {
            "id": "clause_1",
            "regulation_id": "reg_1",
            "clause_number": "第12条",
            "title": "床位使用率要求",
            "content": "三级医院床位使用率应≥90%",
            "keywords": ["床位使用率", "≥90%"]
        }

        clause = Clause.from_dict(data)
        assert clause.id == "clause_1"
        assert clause.clause_number == "第12条"

    def test_clause_from_dict_with_string_keywords(self):
        """测试Clause反序列化（keywords为字符串）"""
        data = {
            "id": "clause_1",
            "regulation_id": "reg_1",
            "clause_number": "第12条",
            "title": "床位使用率要求",
            "content": "三级医院床位使用率应≥90%",
            "keywords": '["床位使用率", "≥90%"]'
        }

        clause = Clause.from_dict(data)
        assert clause.keywords == ["床位使用率", "≥90%"]


class TestRegulation:
    """Regulation数据类测试"""

    def test_regulation_creation(self):
        """测试Regulation创建"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率"]
        )

        regulation = Regulation(
            id="reg_1",
            name="三级医院评审标准",
            source="国家卫健委",
            published_date="2024-01-01",
            file_path="/data/regulations/grade_review.json",
            clauses=[clause]
        )

        assert regulation.id == "reg_1"
        assert regulation.name == "三级医院评审标准"
        assert regulation.source == "国家卫健委"
        assert len(regulation.clauses) == 1

    def test_regulation_to_dict(self):
        """测试Regulation序列化"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率"]
        )

        regulation = Regulation(
            id="reg_1",
            name="三级医院评审标准",
            source="国家卫健委",
            published_date="2024-01-01",
            file_path="/data/regulations/grade_review.json",
            clauses=[clause]
        )

        d = regulation.to_dict()
        assert d["id"] == "reg_1"
        assert d["name"] == "三级医院评审标准"
        assert len(d["clauses"]) == 1
        assert d["clauses"][0]["clause_number"] == "第12条"

    def test_regulation_from_dict(self):
        """测试Regulation反序列化"""
        data = {
            "id": "reg_1",
            "name": "三级医院评审标准",
            "source": "国家卫健委",
            "published_date": "2024-01-01",
            "file_path": "/data/regulations/grade_review.json",
            "clauses": [
                {
                    "id": "clause_1",
                    "regulation_id": "reg_1",
                    "clause_number": "第12条",
                    "title": "床位使用率要求",
                    "content": "三级医院床位使用率应≥90%",
                    "keywords": ["床位使用率"]
                }
            ]
        }

        regulation = Regulation.from_dict(data)
        assert regulation.id == "reg_1"
        assert regulation.name == "三级医院评审标准"
        assert len(regulation.clauses) == 1
        assert regulation.clauses[0].clause_number == "第12条"


class TestIndicatorRule:
    """IndicatorRule数据类测试"""

    def test_indicator_rule_creation(self):
        """测试IndicatorRule创建"""
        rule = IndicatorRule(
            id="rule_1",
            clause_id="clause_1",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="三级医院床位使用率应≥90%",
            regulation_name="三级医院评审标准",
            clause_number="第12条"
        )

        assert rule.metric_name == "床位使用率"
        assert rule.threshold == 90.0
        assert rule.operator == ">="

    def test_is_compliant(self):
        """测试合规判断"""
        rule = IndicatorRule(
            id="rule_1",
            clause_id="clause_1",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="三级医院床位使用率应≥90%"
        )

        assert rule.is_compliant(95.0) is True
        assert rule.is_compliant(90.0) is True
        assert rule.is_compliant(85.0) is False

    def test_get_gap_description(self):
        """测试差距描述生成"""
        rule = IndicatorRule(
            id="rule_1",
            clause_id="clause_1",
            metric_name="床位使用率",
            threshold=90.0,
            operator=">=",
            unit="%",
            description="三级医院床位使用率应≥90%"
        )

        desc = rule.get_gap_description(85.0)
        assert "床位使用率" in desc
        assert "85.0" in desc
        assert ">=" in desc
        assert "90.0" in desc
        assert "不合规" in desc


class TestHospitalMetric:
    """HospitalMetric数据类测试"""

    def test_hospital_metric_creation(self):
        """测试HospitalMetric创建"""
        metric = HospitalMetric(
            department="内科",
            metric_name="床位使用率",
            value=92.5,
            period="2024Q1",
            period_start="2024-01-01",
            period_end="2024-03-31",
            source="hospital_data",
            unit="%"
        )

        assert metric.department == "内科"
        assert metric.metric_name == "床位使用率"
        assert metric.value == 92.5
        assert metric.period == "2024Q1"

    def test_hospital_metric_to_dict(self):
        """测试HospitalMetric序列化"""
        metric = HospitalMetric(
            department="内科",
            metric_name="床位使用率",
            value=92.5,
            period="2024Q1",
            source="hospital_data",
            unit="%"
        )

        d = metric.to_dict()
        assert d["department"] == "内科"
        assert d["value"] == 92.5


class TestGapResult:
    """GapResult数据类测试"""

    def test_gap_result_creation(self):
        """测试GapResult创建"""
        gap = GapResult(
            id="gap_1",
            rule_id="rule_1",
            department="内科",
            metric_name="床位使用率",
            actual_value=85.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=55.5,
            compliance_status="non_compliant",
            gap_description="床位使用率实际值85.0%，要求≥90.0%，不合规",
            attribution="data_not_compliant",
            clause_id="clause_1",
            clause_number="第12条",
            regulation_name="三级医院评审标准",
            period="2024Q1"
        )

        assert gap.department == "内科"
        assert gap.actual_value == 85.0
        assert gap.severity_score == 55.5
        assert gap.is_compliant() is False

    def test_gap_result_compliant(self):
        """测试合规的GapResult"""
        gap = GapResult(
            id="gap_1",
            rule_id="rule_1",
            department="内科",
            metric_name="床位使用率",
            actual_value=95.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=0.0,
            compliance_status="compliant",
            gap_description="床位使用率实际值95.0%，要求≥90.0%，合规",
            attribution="",
            clause_id="clause_1",
            clause_number="第12条",
            regulation_name="三级医院评审标准",
            period="2024Q1"
        )

        assert gap.is_compliant() is True


class TestSQLiteAdapter:
    """SQLiteAdapter测试"""

    @pytest.fixture
    def temp_db(self):
        """创建临时数据库"""
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        yield path
        if os.path.exists(path):
            os.unlink(path)

    @pytest.fixture
    def adapter(self, temp_db):
        """创建SQLiteAdapter实例"""
        return SQLiteAdapter(temp_db)

    def test_save_and_load_regulation(self, adapter):
        """测试保存和加载法规"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率"]
        )

        regulation = Regulation(
            id="reg_1",
            name="三级医院评审标准",
            source="国家卫健委",
            published_date="2024-01-01",
            file_path="/data/regulations/grade_review.json",
            clauses=[clause]
        )

        # 保存
        adapter.save_regulation(regulation)

        # 加载
        loaded = adapter.load_regulation("reg_1")
        assert loaded is not None
        assert loaded.id == "reg_1"
        assert loaded.name == "三级医院评审标准"
        assert len(loaded.clauses) == 1
        assert loaded.clauses[0].clause_number == "第12条"

    def test_load_nonexistent_regulation(self, adapter):
        """测试加载不存在的法规"""
        loaded = adapter.load_regulation("nonexistent")
        assert loaded is None

    def test_save_and_load_gap_results(self, adapter):
        """测试保存和加载差距结果"""
        gaps = [
            GapResult(
                id="gap_1",
                rule_id="rule_1",
                department="内科",
                metric_name="床位使用率",
                actual_value=85.0,
                threshold=90.0,
                operator=">=",
                unit="%",
                severity_score=55.5,
                compliance_status="non_compliant",
                gap_description="床位使用率不合规",
                attribution="data_not_compliant",
                clause_id="clause_1",
                clause_number="第12条",
                regulation_name="三级医院评审标准",
                period="2024Q1"
            ),
            GapResult(
                id="gap_2",
                rule_id="rule_2",
                department="外科",
                metric_name="平均住院日",
                actual_value=12.0,
                threshold=10.0,
                operator="<=",
                unit="天",
                severity_score=40.0,
                compliance_status="non_compliant",
                gap_description="平均住院日不合规",
                attribution="data_not_compliant",
                clause_id="clause_2",
                clause_number="第13条",
                regulation_name="三级医院评审标准",
                period="2024Q1"
            )
        ]

        # 保存
        count = adapter.save_gap_results(gaps)
        assert count == 2

        # 加载全部
        loaded = adapter.load_gap_results()
        assert len(loaded) == 2

        # 按科室过滤
        loaded = adapter.load_gap_results(department="内科")
        assert len(loaded) == 1
        assert loaded[0].department == "内科"

        # 按严重度过滤
        loaded = adapter.load_gap_results(min_severity=50.0)
        assert len(loaded) == 1
        assert loaded[0].severity_score >= 50.0

    def test_delete_regulation(self, adapter):
        """测试删除法规"""
        clause = Clause(
            id="clause_1",
            regulation_id="reg_1",
            clause_number="第12条",
            title="床位使用率要求",
            content="三级医院床位使用率应≥90%",
            keywords=["床位使用率"]
        )

        regulation = Regulation(
            id="reg_1",
            name="三级医院评审标准",
            source="国家卫健委",
            clauses=[clause]
        )

        # 保存
        adapter.save_regulation(regulation)

        # 验证存在
        loaded = adapter.load_regulation("reg_1")
        assert loaded is not None

        # 删除
        result = adapter.delete_regulation("reg_1")
        assert result is True

        # 验证已删除
        loaded = adapter.load_regulation("reg_1")
        assert loaded is None


class TestConvenienceFunctions:
    """便捷函数测试"""

    def test_regulation_to_dict(self):
        """测试regulation_to_dict"""
        regulation = Regulation(
            id="reg_1",
            name="三级医院评审标准",
            source="国家卫健委"
        )
        d = regulation_to_dict(regulation)
        assert d["id"] == "reg_1"

    def test_dict_to_regulation(self):
        """测试dict_to_regulation"""
        data = {
            "id": "reg_1",
            "name": "三级医院评审标准",
            "source": "国家卫健委",
            "clauses": []
        }
        reg = dict_to_regulation(data)
        assert reg.id == "reg_1"

    def test_gap_result_to_dict(self):
        """测试gap_result_to_dict"""
        gap = GapResult(
            id="gap_1",
            rule_id="rule_1",
            department="内科",
            metric_name="床位使用率",
            actual_value=85.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=55.5,
            compliance_status="non_compliant",
            gap_description="不合规",
            attribution="data_not_compliant"
        )
        d = gap_result_to_dict(gap)
        assert d["id"] == "gap_1"
        assert d["actual_value"] == 85.0

    def test_dict_to_gap_result(self):
        """测试dict_to_gap_result"""
        data = {
            "id": "gap_1",
            "rule_id": "rule_1",
            "department": "内科",
            "metric_name": "床位使用率",
            "actual_value": 85.0,
            "threshold": 90.0,
            "operator": ">=",
            "unit": "%",
            "severity_score": 55.5,
            "compliance_status": "non_compliant",
            "gap_description": "不合规",
            "attribution": "data_not_compliant",
            "clause_id": "",
            "clause_number": "",
            "regulation_name": "",
            "period": ""
        }
        gap = dict_to_gap_result(data)
        assert gap.id == "gap_1"
        assert gap.actual_value == 85.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
