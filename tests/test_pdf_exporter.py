"""
PDF导出模块测试
"""

import os
import json
import pytest
from typing import List

from src.pdf_exporter import PDFExporter, create_pdf_exporter_from_json
from src.gap_detector import GapResult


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


class TestPDFExporter:
    """测试 PDFExporter 类"""

    def test_init(self, tmp_path):
        """测试初始化"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        output_dir = str(tmp_path / "output")

        exporter = PDFExporter(gaps, summary, output_dir)

        assert exporter.gap_results == gaps
        assert exporter.summary == summary
        assert exporter.output_dir == output_dir
        assert os.path.exists(output_dir)

    def test_get_severity_level(self, tmp_path):
        """测试严重度等级获取"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        assert exporter._get_severity_level(80.0) == "high"
        assert exporter._get_severity_level(50.0) == "medium"
        assert exporter._get_severity_level(30.0) == "low"

    def test_format_severity(self, tmp_path):
        """测试严重度格式化"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        assert "100.0分" in exporter._format_severity(100.0)
        assert "高" in exporter._format_severity(80.0)
        assert "中" in exporter._format_severity(50.0)
        assert "低" in exporter._format_severity(30.0)

    def test_create_gap_table_data(self, tmp_path):
        """测试创建差距表格数据"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        table_data = exporter._create_gap_table_data(gaps)

        # 验证表头
        assert table_data[0] == ["指标名称", "科室", "条款编号", "严重度", "实际值", "阈值", "差距描述"]

        # 验证数据行（只包含不合规差距）
        # 不合规差距有4条
        assert len(table_data) == 5  # 1行表头 + 4行数据

    def test_export_summary_pdf(self, tmp_path):
        """测试导出全院汇总PDF"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        output_dir = str(tmp_path / "output")

        exporter = PDFExporter(gaps, summary, output_dir)

        file_path = exporter.export_summary_pdf(
            hospital_name="测试医院",
            scan_period="2024Q1"
        )

        assert os.path.exists(file_path)
        assert file_path.endswith(".pdf")
        # 验证文件非空
        assert os.path.getsize(file_path) > 0

    def test_export_department_pdf(self, tmp_path):
        """测试导出单科室PDF"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        output_dir = str(tmp_path / "output")

        exporter = PDFExporter(gaps, summary, output_dir)

        file_path = exporter.export_department_pdf(
            department="内科",
            hospital_name="测试医院"
        )

        assert os.path.exists(file_path)
        assert file_path.endswith(".pdf")
        assert os.path.getsize(file_path) > 0

    def test_export_department_pdf_not_found(self, tmp_path):
        """测试导出不存在科室的PDF"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        with pytest.raises(ValueError, match="科室不存在"):
            exporter.export_department_pdf(department="不存在的科室")

    def test_export_all_departments_pdf(self, tmp_path):
        """测试批量导出所有科室PDF"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        output_dir = str(tmp_path / "output")

        exporter = PDFExporter(gaps, summary, output_dir)

        generated_files = exporter.export_all_departments_pdf(output_dir)

        # 应该有4个科室的PDF
        assert len(generated_files) == 4
        for file_path in generated_files:
            assert os.path.exists(file_path)
            assert file_path.endswith(".pdf")

    def test_export_combined_pdf(self, tmp_path):
        """测试导出合并PDF"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        output_dir = str(tmp_path / "output")

        exporter = PDFExporter(gaps, summary, output_dir)

        file_path = exporter.export_combined_pdf(
            hospital_name="测试医院",
            scan_period="2024Q1"
        )

        assert os.path.exists(file_path)
        assert file_path.endswith(".pdf")
        assert os.path.getsize(file_path) > 0


class TestCreatePDFExporterFromJSON:
    """测试从JSON文件创建PDF导出器"""

    def test_create_from_json(self, tmp_path):
        """测试从JSON文件创建导出器"""
        # 创建测试JSON文件
        json_data = {
            "gaps": [g.to_dict() for g in create_sample_gaps()],
            "summary": create_sample_summary()
        }

        json_path = tmp_path / "gap_results.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(json_data, f)

        output_dir = str(tmp_path / "output")

        exporter = create_pdf_exporter_from_json(str(json_path), output_dir)

        assert len(exporter.gap_results) == 5
        assert exporter.summary["total_count"] == 5


class TestPDFExporterStyles:
    """测试PDF样式"""

    def test_colors_defined(self, tmp_path):
        """测试颜色定义"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        assert exporter.COLOR_PRIMARY is not None
        assert exporter.COLOR_SECONDARY is not None
        assert exporter.COLOR_ACCENT is not None
        assert exporter.COLOR_SUCCESS is not None
        assert exporter.COLOR_WARNING is not None

    def test_severity_colors_defined(self, tmp_path):
        """测试严重度颜色映射"""
        gaps = create_sample_gaps()
        summary = create_sample_summary()
        exporter = PDFExporter(gaps, summary, str(tmp_path / "output"))

        assert "high" in exporter.SEVERITY_COLORS
        assert "medium" in exporter.SEVERITY_COLORS
        assert "low" in exporter.SEVERITY_COLORS


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
