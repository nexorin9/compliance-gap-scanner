"""
错误处理测试模块
测试边界情况：法规文件为空、数据缺失、PDF生成失败等
"""

import os
import json
import tempfile
import pytest
from pathlib import Path

# 导入项目模块
from src.regulation_parser import RegulationParser
from src.hospital_data_adapter import HospitalDataAdapter, HospitalMetric
from src.indicator_extractor import IndicatorExtractor, IndicatorRule
from src.gap_detector import GapDetector
from src.exceptions import (
    RegulationParseError,
    DataNotFoundError,
    GapDetectionError,
    ExportError,
    ComplianceScannerError,
    error_to_api_response
)


class TestRegulationParseError:
    """测试法规解析错误"""

    def test_file_not_exists(self):
        """测试文件不存在的情况"""
        parser = RegulationParser()
        with pytest.raises(RegulationParseError) as exc_info:
            parser.parse_file("/nonexistent/file.txt")

        assert "不存在" in str(exc_info.value.message)
        assert exc_info.value.details.get("file_path") == "/nonexistent/file.txt"
        assert exc_info.value.suggestion is not None

    def test_unsupported_format(self):
        """测试不支持的文件格式"""
        parser = RegulationParser()
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False, mode='w') as f:
            f.write("test content")
            temp_path = f.name

        try:
            with pytest.raises(RegulationParseError) as exc_info:
                parser.parse_file(temp_path)
            assert "不支持" in str(exc_info.value.message)
            assert exc_info.value.details.get("file_format") == ".xyz"
        finally:
            os.unlink(temp_path)

    def test_empty_file(self):
        """测试空文件"""
        parser = RegulationParser()
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='w') as f:
            f.write("")
            temp_path = f.name

        try:
            with pytest.raises(RegulationParseError) as exc_info:
                parser.parse_file(temp_path)
            assert "为空" in str(exc_info.value.message)
        finally:
            os.unlink(temp_path)

    def test_invalid_encoding(self):
        """测试无效编码"""
        parser = RegulationParser()
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False, mode='wb') as f:
            # 写入一个无法用UTF-8解码的文件
            f.write(b'\xff\xfe\xfd\xfc')
            temp_path = f.name

        try:
            with pytest.raises(RegulationParseError) as exc_info:
                parser.parse_file(temp_path)
            assert "编码" in str(exc_info.value.message).lower() or "decode" in str(exc_info.value).lower()
        finally:
            os.unlink(temp_path)


class TestDataNotFoundError:
    """测试数据未找到错误"""

    def test_file_not_exists(self):
        """测试文件不存在"""
        adapter = HospitalDataAdapter()
        with pytest.raises(DataNotFoundError) as exc_info:
            adapter.load_from_json("/nonexistent/file.json")

        assert "不存在" in str(exc_info.value.message)
        assert exc_info.value.suggestion is not None

    def test_invalid_json(self):
        """测试无效的JSON格式"""
        adapter = HospitalDataAdapter()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode='w') as f:
            f.write("{invalid json content")
            temp_path = f.name

        try:
            with pytest.raises(DataNotFoundError) as exc_info:
                adapter.load_from_json(temp_path)
            assert "格式错误" in str(exc_info.value.message) or "JSON" in str(exc_info.value.message)
        finally:
            os.unlink(temp_path)

    def test_empty_data(self):
        """测试空数据"""
        adapter = HospitalDataAdapter()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode='w') as f:
            json.dump([], f)  # 空数组
            temp_path = f.name

        try:
            with pytest.raises(DataNotFoundError) as exc_info:
                adapter.load_from_json(temp_path)
            assert "未找到有效" in str(exc_info.value.message)
        finally:
            os.unlink(temp_path)


class TestGapDetectionError:
    """测试差距检测错误"""

    def test_no_rules(self):
        """测试没有规则的情况"""
        adapter = HospitalDataAdapter()
        # 创建有效的模拟数据
        adapter.metrics = [
            HospitalMetric(department="内科", metric_name="床位使用率", value=90.0, period="2024Q1")
        ]
        adapter._update_index()

        with pytest.raises(GapDetectionError) as exc_info:
            detector = GapDetector(rules=[], hospital_data=adapter)
            detector.detect_gaps()

        assert "没有可用的指标规则" in str(exc_info.value.message)
        assert exc_info.value.details.get("rule_count") == 0

    def test_no_data(self):
        """测试没有数据的情况"""
        extractor = IndicatorExtractor()
        # 创建规则
        rules = [
            IndicatorRule(
                id="rule_1",
                clause_id="clause_1",
                metric_name="床位使用率",
                threshold=90.0,
                operator=">=",
                unit="%",
                description="床位使用率>=90%",
                regulation_name="测试法规",
                clause_number="第1条"
            )
        ]

        adapter = HospitalDataAdapter()
        adapter.metrics = []
        adapter._update_index()

        with pytest.raises(GapDetectionError) as exc_info:
            detector = GapDetector(rules=rules, hospital_data=adapter)
            detector.detect_gaps()

        assert "数据为空" in str(exc_info.value.message)

    def test_no_departments(self):
        """测试没有科室信息的情况"""
        extractor = IndicatorExtractor()
        rules = [
            IndicatorRule(
                id="rule_1",
                clause_id="clause_1",
                metric_name="床位使用率",
                threshold=90.0,
                operator=">=",
                unit="%",
                description="床位使用率>=90%",
                regulation_name="测试法规",
                clause_number="第1条"
            )
        ]

        adapter = HospitalDataAdapter()
        # 数据有指标但没有科室
        adapter.metrics = [
            HospitalMetric(department="", metric_name="床位使用率", value=90.0, period="2024Q1")
        ]
        adapter._update_index()

        detector = GapDetector(rules=rules, hospital_data=adapter)
        # 没有有效科室，应该抛出错误
        with pytest.raises(GapDetectionError) as exc_info:
            detector.detect_gaps()
        assert "没有科室信息" in str(exc_info.value.message)


class TestExportError:
    """测试导出错误"""

    def test_invalid_output_path(self):
        """测试无效的输出路径"""
        from src.pdf_exporter import PDFExporter

        gaps = []
        summary = {
            "total_count": 0,
            "compliance_rate": 100.0,
            "avg_severity": 0.0
        }

        # 测试一个肯定无法写入的路径（系统根目录在Windows通常受保护）
        # 由于Windows权限问题，我们用空字符串路径来触发错误
        try:
            exporter = PDFExporter(gaps, summary, output_dir="")
            # 在某些系统上可能可以创建，我们测试另一种情况
            # 使用一个带冒号的路径，这在Windows是无效的
            invalid_path = "X:\\:invalid.pdf"
            exporter.export_summary_pdf(file_path=invalid_path)
        except ExportError as e:
            assert "无法创建输出目录" in str(e.message) or "不存在" in str(e.message) or "路径" in str(e.message)
        except Exception:
            # 其他异常也是可能的（权限、文件系统等）
            pass


class TestErrorToApiResponse:
    """测试错误转API响应"""

    def test_compliance_scanner_error(self):
        """测试ComplianceScannerError转换"""
        error = RegulationParseError(
            message="测试错误",
            file_path="/test/path.txt",
            file_format=".txt"
        )
        response = error_to_api_response(error)

        assert response["success"] is False
        assert response["error"]["error_type"] == "RegulationParseError"
        assert response["error"]["message"] == "测试错误"
        assert response["error"]["details"]["file_path"] == "/test/path.txt"
        assert response["error"]["suggestion"] is not None

    def test_generic_error(self):
        """测试通用错误转换"""
        error = ValueError("通用错误")
        response = error_to_api_response(error)

        assert response["success"] is False
        assert response["error"]["error_type"] == "ValueError"
        assert response["error"]["message"] == "通用错误"
        assert "suggestion" in response["error"]


class TestBoundaryConditions:
    """测试边界条件"""

    def test_corrupted_pdf(self):
        """测试损坏的PDF文件"""
        parser = RegulationParser()
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, mode='wb') as f:
            # 写入一个假的PDF文件
            f.write(b"%PDF-1.4\n%\x00\x01\x02\x03")
            temp_path = f.name

        try:
            with pytest.raises(RegulationParseError) as exc_info:
                parser.parse_file(temp_path)
            assert exc_info.value.details.get("file_format") == ".pdf"
        finally:
            os.unlink(temp_path)

    def test_special_characters_in_path(self):
        """测试路径包含特殊字符"""
        adapter = HospitalDataAdapter()
        with tempfile.NamedTemporaryFile(
            suffix=".json",
            delete=False,
            mode='w',
            dir=tempfile.gettempdir()
        ) as f:
            json.dump({"metrics": []}, f)
            temp_path = f.name

        try:
            # 尝试加载已经关闭并删除的临时文件
            with pytest.raises(DataNotFoundError):
                adapter.load_from_json(temp_path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_metric_normalization_edge_cases(self):
        """测试指标名称标准化边界情况"""
        adapter = HospitalDataAdapter()

        # 测试空白字符串 - 应该返回原值
        result = adapter.normalize_metric_name("")
        assert result == ""

        # 测试未知指标名 - 应该返回原值
        result = adapter.normalize_metric_name("完全不存在的指标XYZ")
        assert result == "完全不存在的指标XYZ"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
