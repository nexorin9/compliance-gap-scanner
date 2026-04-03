"""
差距报告生成器测试
"""

import json
import os
import pytest
from typing import List
from src.gap_report_generator import GapReportGenerator, RemediationSuggestion
from src.gap_detector import GapResult, GapAttribution


def create_sample_gaps() -> List[GapResult]:
    """创建示例差距数据"""
    return [
        GapResult(
            rule_id="rule_001",
            metric_name="床位使用率",
            clause_id="clause_001",
            clause_number="3.1.1",
            regulation_name="三级医院评审标准",
            department="内科",
            actual_value=85.0,
            threshold=90.0,
            operator=">=",
            unit="%",
            severity_score=55.5,
            compliance_status="non_compliant",
            gap_description="床位使用率（内科）：实际值85%，目标值≥90%，不达标",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_002",
            metric_name="平均住院日",
            clause_id="clause_002",
            clause_number="3.2.1",
            regulation_name="三级医院评审标准",
            department="外科",
            actual_value=12.0,
            threshold=10.0,
            operator="<=",
            unit="天",
            severity_score=80.0,
            compliance_status="non_compliant",
            gap_description="平均住院日（外科）：实际值12天，目标值≤10天，不达标",
            attribution="data_not_compliant",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_003",
            metric_name="院感发生率",
            clause_id="clause_003",
            clause_number="5.1.1",
            regulation_name="院感控制标准",
            department="ICU",
            actual_value=None,
            threshold=1.0,
            operator="<=",
            unit="%",
            severity_score=80.0,
            compliance_status="non_compliant",
            gap_description="院感发生率（ICU）：数据缺失",
            attribution="data_missing",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_004",
            metric_name="处方合格率",
            clause_id="clause_004",
            clause_number="4.1.2",
            regulation_name="医保管理规范",
            department="内科",
            actual_value=95.0,
            threshold=95.0,
            operator=">=",
            unit="%",
            severity_score=0.0,
            compliance_status="compliant",
            gap_description="",
            attribution="",
            period="2024Q1"
        ),
        GapResult(
            rule_id="rule_005",
            metric_name="大型检查阳性率",
            clause_id="clause_005",
            clause_number="3.5.1",
            regulation_name="三级医院评审标准",
            department="放射科",
            actual_value=30.0,
            threshold=60.0,
            operator=">=",
            unit="%",
            severity_score=100.0,
            compliance_status="non_compliant",
            gap_description="大型检查阳性率（放射科）：实际值30%，目标值≥60%，不达标",
            attribution="caliber_mismatch",
            period="2024Q1"
        ),
    ]


def create_sample_summary() -> dict:
    """创建示例汇总数据"""
    return {
        "total_count": 5,
        "compliant_count": 1,
        "non_compliant_count": 4,
        "compliance_rate": 20.0,
        "avg_severity": 63.1,
        "by_department": {
            "内科": {
                "total": 2,
                "compliant": 1,
                "non_compliant": 1,
                "avg_severity": 27.75,
                "metrics": ["床位使用率", "处方合格率"]
            },
            "外科": {
                "total": 1,
                "compliant": 0,
                "non_compliant": 1,
                "avg_severity": 80.0,
                "metrics": ["平均住院日"]
            },
            "ICU": {
                "total": 1,
                "compliant": 0,
                "non_compliant": 1,
                "avg_severity": 80.0,
                "metrics": ["院感发生率"]
            },
            "放射科": {
                "total": 1,
                "compliant": 0,
                "non_compliant": 1,
                "avg_severity": 100.0,
                "metrics": ["大型检查阳性率"]
            }
        },
        "by_metric": {
            "床位使用率": {
                "total": 1,
                "compliant": 0,
                "non_compliant": 1,
                "avg_severity": 55.5
            },
            "平均住院日": {
                "total": 1,
                "compliant": 0,
                "non_compliant": 1,
                "avg_severity": 80.0
            }
        },
        "by_attribution": {
            "data_not_compliant": 2,
            "data_missing": 1,
            "caliber_mismatch": 1
        }
    }


class TestGapReportGenerator:
    """测试 GapReportGenerator 类"""

    def test_init(self):
        """测试初始化"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)
        assert generator.gaps == gaps
        assert generator.summary == summary

    def test_generate_summary_report(self):
        """测试生成汇总报告"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        report = generator.generate_summary_report()

        assert report["total_gaps"] == 5
        assert report["compliant_count"] == 1
        assert report["non_compliant_count"] == 4
        assert report["compliance_rate"] == 20.0
        assert report["high_severity_count"] == 3  # 3个差距的severity >= 70
        assert "metric_distribution" in report
        assert "attribution_distribution" in report
        assert len(report["top_severity_gaps"]) == 4  # 只有4条不合规差距

    def test_generate_department_report(self):
        """测试生成科室报告"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        report = generator.generate_department_report("内科")

        assert report["department"] == "内科"
        assert report["total_gaps"] == 2
        assert report["compliant_count"] == 1
        assert report["non_compliant_count"] == 1
        assert report["compliance_rate"] == 50.0
        assert "metrics" in report
        assert "床位使用率" in report["metrics"]

    def test_generate_department_report_not_found(self):
        """测试生成不存在的科室报告"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        report = generator.generate_department_report("不存在的科室")

        assert "error" in report

    def test_generate_all_department_reports(self):
        """测试生成所有科室报告"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        reports = generator.generate_all_department_reports()

        assert len(reports) == 4  # 4个科室
        assert "内科" in reports
        assert "外科" in reports
        assert "ICU" in reports
        assert "放射科" in reports

    def test_generate_remediation_suggestions(self):
        """测试生成整改建议"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        suggestions = generator.generate_remediation_suggestions()

        # 不合规差距有4条
        assert len(suggestions) == 4

        # 按严重度降序排列
        for i in range(len(suggestions) - 1):
            assert suggestions[i].severity_score >= suggestions[i + 1].severity_score

    def test_generate_remediation_suggestions_with_min_severity(self):
        """测试带最低严重度阈值的整改建议生成"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        suggestions = generator.generate_remediation_suggestions(min_severity=70.0)

        # severity >= 70 的差距有3条
        assert len(suggestions) == 3
        for s in suggestions:
            assert s.severity_score >= 70.0

    def test_generate_remediation_suggestions_with_top_n(self):
        """测试带 top_n 限制的整改建议生成"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        suggestions = generator.generate_remediation_suggestions(top_n=2)

        assert len(suggestions) == 2
        # 应该是最严重的2条
        assert suggestions[0].severity_score >= suggestions[1].severity_score

    def test_suggestion_priority(self):
        """测试整改建议优先级"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        suggestions = generator.generate_remediation_suggestions()

        for s in suggestions:
            if s.severity_score >= 70:
                assert s.priority == "high"
            elif s.severity_score >= 40:
                assert s.priority == "medium"
            else:
                assert s.priority == "low"

    def test_suggestion_remediation_steps(self):
        """测试整改步骤生成"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        suggestions = generator.generate_remediation_suggestions()

        for s in suggestions:
            assert len(s.remediation_steps) > 0
            for step in s.remediation_steps:
                assert isinstance(step, str)
                assert len(step) > 0

    def test_to_dict(self):
        """测试转换为字典"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        report_dict = generator.to_dict()

        assert "summary" in report_dict
        assert "departments" in report_dict
        assert "remediation_suggestions" in report_dict

    def test_to_json(self):
        """测试转换为JSON"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        json_str = generator.to_json()

        assert isinstance(json_str, str)
        # 验证是有效的JSON
        parsed = json.loads(json_str)
        assert "summary" in parsed

    def test_export_to_json(self, tmp_path):
        """测试导出到JSON文件"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        file_path = tmp_path / "report.json"
        generator.export_to_json(str(file_path))

        assert file_path.exists()

        # 验证文件内容
        with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
        assert "summary" in content
        assert "departments" in content

    def test_export_summary_to_json(self, tmp_path):
        """测试导出汇总报告到JSON文件"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        file_path = tmp_path / "summary.json"
        generator.export_summary_to_json(str(file_path))

        assert file_path.exists()

        with open(file_path, "r", encoding="utf-8") as f:
            content = json.load(f)
        assert content["total_gaps"] == 5

    def test_export_department_reports_to_json(self, tmp_path):
        """测试导出科室报告到JSON文件"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        generator = GapReportGenerator(gaps, summary)

        output_dir = tmp_path / "departments"
        generator.export_department_reports_to_json(str(output_dir))

        assert os.path.exists(output_dir)
        # 应该为每个科室生成一个文件
        assert len(list(output_dir.glob("*.json"))) == 4


class TestRemediationSuggestion:
    """测试 RemediationSuggestion 数据类"""

    def test_to_dict(self):
        """测试转换为字典"""
        suggestion = RemediationSuggestion(
            metric_name="床位使用率",
            department="内科",
            clause_number="3.1.1",
            regulation_name="三级医院评审标准",
            problem_description="床位使用率不达标",
            remediation_steps=["步骤1", "步骤2"],
            reference_clause="三级医院评审标准 第3.1.1条",
            severity_score=55.5,
            priority="medium"
        )

        d = suggestion.to_dict()

        assert d["metric_name"] == "床位使用率"
        assert d["department"] == "内科"
        assert d["severity_score"] == 55.5
        assert d["priority"] == "medium"
        assert len(d["remediation_steps"]) == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
