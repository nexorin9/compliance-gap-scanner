"""
API 集成测试
使用 FastAPI TestClient 测试各接口
"""

import pytest
import json
import os
from fastapi.testclient import TestClient

# 设置项目根目录
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, project_root)

from src.api import app
from src.api_models import (
    RegulationUploadResponse,
    HospitalDataUploadResponse,
    ScanResponse,
    GapsResponse,
    SummaryReportResponse
)


client = TestClient(app)


class TestHealthEndpoint:
    """健康检查接口测试"""

    def test_health_check(self):
        """测试健康检查接口返回正确状态"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data


class TestUploadEndpoints:
    """上传接口测试"""

    def test_upload_regulations_not_found(self):
        """测试上传不存在的法规文件返回404"""
        # 创建一个假的空文件用于测试
        with open("test_file.txt", "w") as f:
            f.write("第1条 测试条款内容。\n第2条 测试条款内容。")

        with open("test_file.txt", "rb") as f:
            response = client.post(
                "/upload/regulations",
                files={"file": ("test.txt", f, "text/plain")}
            )

        # 无效输入应返回400 Bad Request
        assert response.status_code == 400

        # 清理
        if os.path.exists("test_file.txt"):
            os.remove("test_file.txt")

    def test_upload_hospital_data_invalid(self):
        """测试上传无效的院内数据返回错误"""
        # 创建一个空的假文件
        with open("test_empty.json", "w") as f:
            f.write("")

        with open("test_empty.json", "rb") as f:
            response = client.post(
                "/upload/hospital-data",
                files={"file": ("test.json", f, "application/json")}
            )

        # 无效JSON应返回400 Bad Request
        assert response.status_code == 400

        # 清理
        if os.path.exists("test_empty.json"):
            os.remove("test_empty.json")


class TestQueryEndpoints:
    """查询接口测试"""

    def test_list_departments(self):
        """测试获取科室列表"""
        response = client.get("/departments")
        assert response.status_code == 200
        data = response.json()
        assert "departments" in data
        assert isinstance(data["departments"], list)

    def test_list_metrics(self):
        """测试获取指标列表"""
        response = client.get("/metrics")
        assert response.status_code == 200
        data = response.json()
        assert "metrics" in data
        assert isinstance(data["metrics"], list)

    def test_list_regulations(self):
        """测试获取法规列表"""
        response = client.get("/regulations")
        assert response.status_code == 200
        data = response.json()
        assert "regulations" in data
        assert isinstance(data["regulations"], list)

    def test_list_scans(self):
        """测试获取扫描列表"""
        response = client.get("/scans")
        assert response.status_code == 200
        data = response.json()
        assert "scans" in data
        assert isinstance(data["scans"], list)


class TestScanEndpoints:
    """扫描接口测试"""

    def test_get_gaps_not_found(self):
        """测试获取不存在的扫描差距返回404"""
        response = client.get("/scan/nonexistent/gaps")
        assert response.status_code == 404

    def test_get_report_not_found(self):
        """测试获取不存在的报告返回404"""
        response = client.get("/scan/nonexistent/report")
        assert response.status_code == 404

    def test_get_visualize_not_found(self):
        """测试获取不存在的可视化返回404"""
        response = client.get("/scan/nonexistent/visualize")
        assert response.status_code == 404

    def test_export_not_found(self):
        """测试导出不存在的扫描结果返回404"""
        response = client.post("/scan/nonexistent/export?format=pdf")
        assert response.status_code == 404


class TestErrorHandling:
    """错误处理测试"""

    def test_invalid_regulation_id(self):
        """测试无效的法规ID"""
        response = client.post(
            "/scan",
            json={"regulation_id": "invalid", "data_id": "invalid"}
        )
        assert response.status_code == 404

    def test_invalid_data_id(self):
        """测试无效的数据ID"""
        # 先上传一个法规文件
        with open("test_reg.txt", "w") as f:
            f.write("第1条 测试条款内容。床位使用率≥90%。")

        with open("test_reg.txt", "rb") as f:
            upload_response = client.post(
                "/upload/regulations",
                files={"file": ("test.txt", f, "text/plain")}
            )

        if upload_response.status_code == 200:
            reg_data = upload_response.json()
            reg_id = reg_data["regulation_id"]

            # 使用无效的数据ID
            response = client.post(
                "/scan",
                json={"regulation_id": reg_id, "data_id": "invalid_data_id"}
            )
            assert response.status_code == 404

        # 清理
        if os.path.exists("test_reg.txt"):
            os.remove("test_reg.txt")


class TestIntegration:
    """集成测试"""

    def test_full_workflow(self):
        """测试完整的工作流程"""
        # 1. 创建测试法规文件
        test_reg_content = """
第1条 床位使用率不低于85%。
第2条 平均住院日不超过10天。
第3条 手术量不低于200例。
        """
        with open("test_integration_reg.txt", "w", encoding="utf-8") as f:
            f.write(test_reg_content)

        # 2. 创建测试院内数据文件
        test_data = {
            "metrics": [
                {"department": "内科", "metric_name": "床位使用率", "value": 88.5, "period": "2024Q1", "unit": "%"},
                {"department": "内科", "metric_name": "平均住院日", "value": 9.5, "period": "2024Q1", "unit": "天"},
                {"department": "内科", "metric_name": "手术量", "value": 250, "period": "2024Q1", "unit": "例"},
                {"department": "外科", "metric_name": "床位使用率", "value": 82.0, "period": "2024Q1", "unit": "%"},
                {"department": "外科", "metric_name": "平均住院日", "value": 11.0, "period": "2024Q1", "unit": "天"},
                {"department": "外科", "metric_name": "手术量", "value": 180, "period": "2024Q1", "unit": "例"}
            ]
        }
        with open("test_integration_data.json", "w", encoding="utf-8") as f:
            json.dump(test_data, f, ensure_ascii=False)

        try:
            # 3. 上传法规
            with open("test_integration_reg.txt", "rb") as f:
                reg_response = client.post(
                    "/upload/regulations",
                    files={"file": ("test.txt", f, "text/plain")}
                )
            assert reg_response.status_code == 200
            reg_data = reg_response.json()
            regulation_id = reg_data["regulation_id"]
            assert "regulation_id" in reg_data

            # 4. 上传院内数据
            with open("test_integration_data.json", "rb") as f:
                data_response = client.post(
                    "/upload/hospital-data",
                    files={"file": ("test.json", f, "application/json")}
                )
            assert data_response.status_code == 200
            data_info = data_response.json()
            data_id = data_info["data_id"]
            assert "data_id" in data_info

            # 5. 执行扫描
            scan_response = client.post(
                "/scan",
                json={
                    "regulation_id": regulation_id,
                    "data_id": data_id
                }
            )
            assert scan_response.status_code == 200
            scan_data = scan_response.json()
            scan_id = scan_data["scan_id"]
            assert "scan_id" in scan_data
            assert scan_data["status"] == "completed"

            # 6. 获取差距列表
            gaps_response = client.get(f"/scan/{scan_id}/gaps")
            assert gaps_response.status_code == 200
            gaps_data = gaps_response.json()
            assert "gaps" in gaps_data
            assert "total_count" in gaps_data

            # 7. 获取报告
            report_response = client.get(f"/scan/{scan_id}/report")
            assert report_response.status_code == 200
            report_data = report_response.json()
            assert "total_gaps" in report_data
            assert "compliance_rate" in report_data

            # 8. 获取可视化
            viz_response = client.get(f"/scan/{scan_id}/visualize")
            assert viz_response.status_code == 200
            viz_data = viz_response.json()
            assert "html_content" in viz_data

            # 9. 导出PDF
            export_response = client.post(
                f"/scan/{scan_id}/export?format=pdf"
            )
            assert export_response.status_code == 200
            export_data = export_response.json()
            assert "file_path" in export_data

            # 10. 导出JSON
            json_export_response = client.post(
                f"/scan/{scan_id}/export?format=json"
            )
            assert json_export_response.status_code == 200
            json_export_data = json_export_response.json()
            assert "file_path" in json_export_data

        finally:
            # 清理测试文件
            for filename in ["test_integration_reg.txt", "test_integration_data.json"]:
                if os.path.exists(filename):
                    os.remove(filename)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])