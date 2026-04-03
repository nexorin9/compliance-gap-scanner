"""
FastAPI 请求/响应数据模型
定义 API 使用的 Pydantic 模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


# ============ 上传相关模型 ============

class RegulationUploadResponse(BaseModel):
    """法规上传响应"""
    regulation_id: str
    name: str
    file_name: str
    clause_count: int
    message: str = "法规上传成功"


class HospitalDataUploadResponse(BaseModel):
    """院内数据上传响应"""
    data_id: str
    file_name: str
    department_count: int
    metric_count: int
    message: str = "院内数据上传成功"


# ============ 扫描相关模型 ============

class ScanRequest(BaseModel):
    """差距扫描请求"""
    regulation_id: str = Field(..., description="法规ID")
    data_id: str = Field(..., description="院内数据ID")
    departments: Optional[List[str]] = Field(None, description="要检测的科室列表，None表示全部")
    metric_names: Optional[List[str]] = Field(None, description="要检测的指标列表，None表示全部")
    period: Optional[str] = Field(None, description="统计周期")


class ScanResponse(BaseModel):
    """差距扫描响应"""
    scan_id: str
    status: str = "completed"
    total_gaps: int
    non_compliant_count: int
    compliance_rate: float
    message: str = "扫描完成"


# ============ 差距相关模型 ============

class GapResultModel(BaseModel):
    """差距结果模型"""
    id: str = ""
    rule_id: str
    department: str
    metric_name: str
    actual_value: Optional[float] = None
    threshold: float
    operator: str
    unit: str
    severity_score: float
    compliance_status: str
    gap_description: str
    attribution: str
    clause_id: str = ""
    clause_number: str = ""
    regulation_name: str = ""
    period: str = ""

    model_config = {"from_attributes": True}


class GapsResponse(BaseModel):
    """差距列表响应"""
    scan_id: str
    total_count: int
    non_compliant_count: int
    gaps: List[GapResultModel]


# ============ 报告相关模型 ============

class SummaryReportResponse(BaseModel):
    """汇总报告响应"""
    scan_id: str
    report_time: str
    total_gaps: int
    compliant_count: int
    non_compliant_count: int
    compliance_rate: float
    avg_severity: float
    department_coverage: Dict[str, int]
    metric_distribution: Dict[str, int]
    attribution_distribution: Dict[str, int]
    high_severity_count: int
    top_severity_gaps: List[Dict[str, Any]]


class DepartmentReportResponse(BaseModel):
    """科室报告响应"""
    scan_id: str
    report_time: str
    department: str
    total_gaps: int
    compliant_count: int
    non_compliant_count: int
    compliance_rate: float
    avg_severity: float
    metrics: Dict[str, Any]
    attribution_distribution: Dict[str, int]
    non_compliant_gaps: List[GapResultModel]


class RemediationSuggestionModel(BaseModel):
    """整改建议模型"""
    metric_name: str
    department: str
    clause_number: str
    regulation_name: str
    problem_description: str
    remediation_steps: List[str]
    reference_clause: str
    severity_score: float
    priority: str


class FullReportResponse(BaseModel):
    """完整报告响应"""
    scan_id: str
    summary: SummaryReportResponse
    departments: Dict[str, DepartmentReportResponse]
    remediation_suggestions: List[RemediationSuggestionModel]


# ============ 可视化相关模型 ============

class VisualizeResponse(BaseModel):
    """可视化响应"""
    scan_id: str
    html_content: str
    dashboard_url: Optional[str] = None


# ============ 导出相关模型 ============

class ExportRequest(BaseModel):
    """导出请求"""
    format: str = Field("pdf", description="导出格式：pdf 或 json")
    department: Optional[str] = Field(None, description="科室筛选，None表示全院")


class ExportResponse(BaseModel):
    """导出响应"""
    scan_id: str
    format: str
    file_path: str
    message: str = "导出成功"


# ============ 健康检查模型 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "healthy"
    version: str = "1.0.0"
    timestamp: str


# ============ 错误响应模型 ============

class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())