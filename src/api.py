"""
FastAPI 服务接口
提供法规上传、数据上传、扫描执行、报告获取、可视化预览等 REST API 接口
"""

import os
import uuid
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile

# 导入项目模块
from .regulation_parser import RegulationParser
from .indicator_extractor import IndicatorExtractor
from .hospital_data_adapter import HospitalDataAdapter, HospitalMetric
from .gap_detector import GapDetector, GapResult
from .gap_report_generator import GapReportGenerator
from .gap_visualizer import GapVisualizer
from .pdf_exporter import PDFExporter
from .models import SQLiteAdapter, Regulation, GapResult as ModelGapResult
from .gap_detector import GapResult as DetectorGapResult
from .exceptions import (
    ComplianceScannerError,
    RegulationParseError,
    DataNotFoundError,
    GapDetectionError,
    ExportError,
    error_to_api_response
)

from .api_models import (
    RegulationUploadResponse,
    HospitalDataUploadResponse,
    ScanRequest,
    ScanResponse,
    GapsResponse,
    GapResultModel,
    SummaryReportResponse,
    DepartmentReportResponse,
    FullReportResponse,
    RemediationSuggestionModel,
    VisualizeResponse,
    ExportRequest,
    ExportResponse,
    HealthResponse,
    ErrorResponse
)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建 FastAPI 应用
app = FastAPI(
    title="合规差距扫描台账 API",
    description="录入监管法规清单，对接院内运行数据，自动检查合规差距并输出整改建议清单",
    version="1.0.0"
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============ 内存存储（生产环境应使用数据库） ============

class Store:
    """简单的内存存储（用于 API 演示）"""
    regulations: Dict[str, Dict[str, Any]] = {}
    hospital_data: Dict[str, Dict[str, Any]] = {}
    scan_results: Dict[str, Dict[str, Any]] = {}

store = Store()

# ============ 辅助函数 ============

def save_upload_file(upload_file: UploadFile, subdir: str = "uploads") -> str:
    """保存上传的文件"""
    # 创建临时目录
    temp_dir = Path(tempfile.gettempdir()) / "compliance_gap_scanner" / subdir
    temp_dir.mkdir(parents=True, exist_ok=True)

    # 生成唯一文件名
    file_id = str(uuid.uuid4())
    original_name = upload_file.filename or "unknown"
    ext = Path(original_name).suffix
    file_path = temp_dir / f"{file_id}{ext}"

    # 保存文件
    with open(file_path, "wb") as f:
        content = upload_file.file.read()
        f.write(content)

    return str(file_path), original_name, file_id


def generate_id() -> str:
    """生成唯一ID"""
    return str(uuid.uuid4())[:8]


# ============ API 路由 ============

@app.get("/health", response_model=HealthResponse, tags=["健康检查"])
async def health_check():
    """健康检查接口"""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.now().isoformat()
    )


@app.post("/upload/regulations", response_model=RegulationUploadResponse, tags=["上传"])
async def upload_regulations(file: UploadFile = File(...)):
    """
    上传法规文件

    支持 TXT、MD、PDF、DOCX 格式
    返回法规ID，用于后续扫描
    """
    try:
        # 保存上传的文件
        file_path, original_name, file_id = save_upload_file(file, "regulations")

        # 解析法规文件
        parser = RegulationParser()
        regulation = parser.parse_file(file_path)

        # 生成法规ID
        regulation_id = generate_id()

        # 存储法规信息
        store.regulations[regulation_id] = {
            "id": regulation_id,
            "name": regulation.name or original_name,
            "source": regulation.source,
            "file_path": file_path,
            "original_name": original_name,
            "clause_count": len(regulation.clauses),
            "clauses": [c.to_dict() for c in regulation.clauses],
            "upload_time": datetime.now().isoformat()
        }

        logger.info(f"法规上传成功: {regulation_id}, 条款数: {len(regulation.clauses)}")

        return RegulationUploadResponse(
            regulation_id=regulation_id,
            name=regulation.name or original_name,
            file_name=original_name,
            clause_count=len(regulation.clauses)
        )

    except ComplianceScannerError as e:
        logger.error(f"法规上传失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"法规上传失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.post("/upload/hospital-data", response_model=HospitalDataUploadResponse, tags=["上传"])
async def upload_hospital_data(file: UploadFile = File(...)):
    """
    上传院内运行数据

    支持 JSON、CSV 格式
    返回数据ID，用于后续扫描
    """
    try:
        # 保存上传的文件
        file_path, original_name, file_id = save_upload_file(file, "hospital_data")

        # 加载数据
        adapter = HospitalDataAdapter()

        if file_path.endswith('.csv'):
            adapter.load_from_csv(file_path)
        else:
            adapter.load_from_json(file_path)

        data_id = generate_id()

        # 存储数据信息
        store.hospital_data[data_id] = {
            "id": data_id,
            "file_path": file_path,
            "original_name": original_name,
            "department_count": len(adapter.departments),
            "metric_count": len(adapter.metrics),
            "departments": adapter.departments,
            "metric_names": adapter.metric_names,
            "upload_time": datetime.now().isoformat()
        }

        logger.info(f"院内数据上传成功: {data_id}, 科室数: {len(adapter.departments)}, 指标数: {len(adapter.metrics)}")

        return HospitalDataUploadResponse(
            data_id=data_id,
            file_name=original_name,
            department_count=len(adapter.departments),
            metric_count=len(adapter.metrics)
        )

    except ComplianceScannerError as e:
        logger.error(f"院内数据上传失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"院内数据上传失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.post("/scan", response_model=ScanResponse, tags=["扫描"])
async def create_scan(request: ScanRequest):
    """
    执行差距扫描

    根据法规ID和院内数据ID执行差距扫描，返回扫描ID
    """
    try:
        # 获取法规信息
        regulation_info = store.regulations.get(request.regulation_id)
        if not regulation_info:
            raise HTTPException(status_code=404, detail=f"法规不存在: {request.regulation_id}")

        # 获取院内数据信息
        data_info = store.hospital_data.get(request.data_id)
        if not data_info:
            raise HTTPException(status_code=404, detail=f"院内数据不存在: {request.data_id}")

        # 加载法规和抽取指标规则
        parser = RegulationParser()
        regulation = parser.parse_file(regulation_info["file_path"])

        extractor = IndicatorExtractor()
        clauses = [c.to_dict() for c in regulation.clauses]
        rules = extractor.build_rule_mapping(clauses, regulation.name or regulation_info["name"])

        # 加载院内数据
        adapter = HospitalDataAdapter()
        adapter.load_from_json(data_info["file_path"])

        # 执行差距检测
        detector = GapDetector(rules, adapter)
        gaps = detector.detect_gaps(
            departments=request.departments,
            metric_names=request.metric_names,
            period=request.period
        )

        # 生成报告
        report_gen = GapReportGenerator(gaps, detector.gaps_summary)
        summary = report_gen.generate_summary_report()

        # 生成扫描ID
        scan_id = generate_id()

        # 存储扫描结果
        store.scan_results[scan_id] = {
            "id": scan_id,
            "regulation_id": request.regulation_id,
            "data_id": request.data_id,
            "gaps": [g.to_dict() for g in gaps],
            "summary": summary,
            "departments": list(set(g.department for g in gaps)),
            "created_time": datetime.now().isoformat()
        }

        logger.info(f"扫描完成: {scan_id}, 差距总数: {len(gaps)}, 不合规: {summary['non_compliant_count']}")

        return ScanResponse(
            scan_id=scan_id,
            status="completed",
            total_gaps=len(gaps),
            non_compliant_count=summary["non_compliant_count"],
            compliance_rate=summary["compliance_rate"]
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"扫描失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"扫描失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/scan/{scan_id}/gaps", response_model=GapsResponse, tags=["差距"])
async def get_scan_gaps(
    scan_id: str,
    department: Optional[str] = Query(None, description="科室过滤"),
    metric_name: Optional[str] = Query(None, description="指标名称过滤"),
    min_severity: Optional[float] = Query(None, description="最低严重度"),
    compliance_status: Optional[str] = Query(None, description="合规状态过滤")
):
    """
    获取扫描差距列表

    支持按科室、指标名称、严重度、合规状态过滤
    """
    try:
        scan_result = store.scan_results.get(scan_id)
        if not scan_result:
            raise HTTPException(status_code=404, detail=f"扫描结果不存在: {scan_id}")

        gaps = scan_result["gaps"]

        # 应用过滤
        if department:
            gaps = [g for g in gaps if g["department"] == department]
        if metric_name:
            gaps = [g for g in gaps if g["metric_name"] == metric_name]
        if min_severity is not None:
            gaps = [g for g in gaps if g["severity_score"] >= min_severity]
        if compliance_status:
            gaps = [g for g in gaps if g["compliance_status"] == compliance_status]

        non_compliant_count = sum(1 for g in gaps if g["compliance_status"] == "non_compliant")

        return GapsResponse(
            scan_id=scan_id,
            total_count=len(gaps),
            non_compliant_count=non_compliant_count,
            gaps=[GapResultModel(**g) for g in gaps]
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"获取差距列表失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"获取差距列表失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/scan/{scan_id}/report", response_model=SummaryReportResponse, tags=["报告"])
async def get_scan_report(scan_id: str):
    """
    获取扫描报告摘要

    返回差距汇总统计信息
    """
    try:
        scan_result = store.scan_results.get(scan_id)
        if not scan_result:
            raise HTTPException(status_code=404, detail=f"扫描结果不存在: {scan_id}")

        summary = scan_result["summary"]

        return SummaryReportResponse(
            scan_id=scan_id,
            report_time=summary.get("report_time", scan_result["created_time"]),
            total_gaps=summary["total_gaps"],
            compliant_count=summary["compliant_count"],
            non_compliant_count=summary["non_compliant_count"],
            compliance_rate=summary["compliance_rate"],
            avg_severity=summary["avg_severity"],
            department_coverage=summary.get("department_coverage", {}),
            metric_distribution=summary.get("metric_distribution", {}),
            attribution_distribution=summary.get("attribution_distribution", {}),
            high_severity_count=summary.get("high_severity_count", 0),
            top_severity_gaps=summary.get("top_severity_gaps", [])
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"获取报告失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"获取报告失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/scan/{scan_id}/report/full", response_model=FullReportResponse, tags=["报告"])
async def get_full_report(scan_id: str):
    """
    获取完整报告

    包含汇总报告、科室报告、整改建议
    """
    try:
        scan_result = store.scan_results.get(scan_id)
        if not scan_result:
            raise HTTPException(status_code=404, detail=f"扫描结果不存在: {scan_id}")

        gaps = [GapResult(**g) for g in scan_result["gaps"]]
        summary = scan_result["summary"]

        report_gen = GapReportGenerator(gaps, summary)

        # 生成所有科室报告
        all_dept_reports = report_gen.generate_all_department_reports()

        # 生成整改建议
        suggestions = report_gen.generate_remediation_suggestions()

        return FullReportResponse(
            scan_id=scan_id,
            summary=SummaryReportResponse(
                scan_id=scan_id,
                report_time=summary.get("report_time", scan_result["created_time"]),
                total_gaps=summary["total_gaps"],
                compliant_count=summary["compliant_count"],
                non_compliant_count=summary["non_compliant_count"],
                compliance_rate=summary["compliance_rate"],
                avg_severity=summary["avg_severity"],
                department_coverage=summary.get("department_coverage", {}),
                metric_distribution=summary.get("metric_distribution", {}),
                attribution_distribution=summary.get("attribution_distribution", {}),
                high_severity_count=summary.get("high_severity_count", 0),
                top_severity_gaps=summary.get("top_severity_gaps", [])
            ),
            departments={
                dept: DepartmentReportResponse(
                    scan_id=scan_id,
                    report_time=dept_report.get("report_time", ""),
                    department=dept_report["department"],
                    total_gaps=dept_report["total_gaps"],
                    compliant_count=dept_report["compliant_count"],
                    non_compliant_count=dept_report["non_compliant_count"],
                    compliance_rate=dept_report["compliance_rate"],
                    avg_severity=dept_report["avg_severity"],
                    metrics=dept_report.get("metrics", {}),
                    attribution_distribution=dept_report.get("attribution_distribution", {}),
                    non_compliant_gaps=[GapResultModel(**g) for g in dept_report.get("non_compliant_gaps", [])]
                )
                for dept, dept_report in all_dept_reports.items()
            },
            remediation_suggestions=[
                RemediationSuggestionModel(
                    metric_name=s.metric_name,
                    department=s.department,
                    clause_number=s.clause_number,
                    regulation_name=s.regulation_name,
                    problem_description=s.problem_description,
                    remediation_steps=s.remediation_steps,
                    reference_clause=s.reference_clause,
                    severity_score=s.severity_score,
                    priority=s.priority
                )
                for s in suggestions
            ]
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"获取完整报告失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"获取完整报告失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/scan/{scan_id}/visualize", response_model=VisualizeResponse, tags=["可视化"])
async def get_visualization(scan_id: str):
    """
    获取可视化HTML

    返回交互式可视化仪表板HTML
    """
    try:
        scan_result = store.scan_results.get(scan_id)
        if not scan_result:
            raise HTTPException(status_code=404, detail=f"扫描结果不存在: {scan_id}")

        gaps = [GapResult(**g) for g in scan_result["gaps"]]
        summary = scan_result["summary"]

        # 生成可视化
        visualizer = GapVisualizer(gaps=gaps, summary=summary)
        fig = visualizer.generate_dashboard()
        html_content = fig.to_html(include_plotlyjs=True, full_html=True)

        return VisualizeResponse(
            scan_id=scan_id,
            html_content=html_content
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"生成可视化失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"生成可视化失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.post("/scan/{scan_id}/export", response_model=ExportResponse, tags=["导出"])
async def export_scan(
    scan_id: str,
    format: str = Query("pdf", description="导出格式：pdf 或 json"),
    department: Optional[str] = Query(None, description="科室筛选，None表示全院")
):
    """
    导出扫描结果

    支持 PDF 和 JSON 格式导出
    """
    try:
        scan_result = store.scan_results.get(scan_id)
        if not scan_result:
            raise HTTPException(status_code=404, detail=f"扫描结果不存在: {scan_id}")

        # 创建导出目录
        export_dir = Path(tempfile.gettempdir()) / "compliance_gap_scanner" / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)

        gaps = [GapResult(**g) for g in scan_result["gaps"]]
        summary = scan_result["summary"]

        if format.lower() == "json":
            # 导出为 JSON
            file_name = f"scan_{scan_id}_{department or 'all'}.json"
            file_path = export_dir / file_name

            report_gen = GapReportGenerator(gaps, summary)
            report_gen.export_to_json(str(file_path))

            return ExportResponse(
                scan_id=scan_id,
                format="json",
                file_path=str(file_path)
            )

        else:
            # 导出为 PDF
            file_name = f"scan_{scan_id}_{department or 'all'}.pdf"
            file_path = export_dir / file_name

            # 创建临时输出目录
            temp_output_dir = export_dir / "pdf_temp"
            temp_output_dir.mkdir(parents=True, exist_ok=True)

            exporter = PDFExporter(gap_results=gaps, summary=summary, output_dir=str(temp_output_dir))

            if department:
                # 导出单科室 PDF
                exporter.export_department_pdf(
                    department=department,
                    file_path=str(file_path)
                )
            else:
                # 导出全院汇总 PDF
                exporter.export_summary_pdf(
                    file_path=str(file_path)
                )

            return ExportResponse(
                scan_id=scan_id,
                format="pdf",
                file_path=str(file_path)
            )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"导出失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"导出失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/scan/{scan_id}/export/file", tags=["导出"])
async def download_export_file(
    scan_id: str,
    format: str = Query("pdf", description="导出格式：pdf 或 json"),
    department: Optional[str] = Query(None, description="科室筛选")
):
    """
    下载导出的文件
    """
    try:
        export_dir = Path(tempfile.gettempdir()) / "compliance_gap_scanner" / "exports"
        file_name = f"scan_{scan_id}_{department or 'all'}.{format.lower()}"

        # 如果文件不存在，先生成
        file_path = export_dir / file_name
        if not file_path.exists():
            # 触发导出
            await export_scan(scan_id, format, department)

        if not file_path.exists():
            raise HTTPException(status_code=404, detail="导出文件不存在")

        return FileResponse(
            path=str(file_path),
            filename=file_name,
            media_type="application/octet-stream"
        )

    except HTTPException:
        raise
    except ComplianceScannerError as e:
        logger.error(f"下载文件失败: {e.message}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=400, detail=error_response)
    except Exception as e:
        logger.error(f"下载文件失败: {str(e)}")
        error_response = error_to_api_response(e)
        raise HTTPException(status_code=500, detail=error_response)


@app.get("/departments", tags=["查询"])
async def list_departments():
    """获取所有已上传数据的科室列表"""
    departments = set()
    for data_info in store.hospital_data.values():
        departments.update(data_info.get("departments", []))
    return {"departments": sorted(list(departments))}


@app.get("/metrics", tags=["查询"])
async def list_metrics():
    """获取所有已上传数据的指标列表"""
    metrics = set()
    for data_info in store.hospital_data.values():
        metrics.update(data_info.get("metric_names", []))
    return {"metrics": sorted(list(metrics))}


@app.get("/regulations", tags=["查询"])
async def list_regulations():
    """获取所有已上传的法规列表"""
    regulations = []
    for reg_info in store.regulations.values():
        regulations.append({
            "regulation_id": reg_info["id"],
            "name": reg_info["name"],
            "clause_count": reg_info["clause_count"],
            "upload_time": reg_info["upload_time"]
        })
    return {"regulations": regulations}


@app.get("/scans", tags=["查询"])
async def list_scans():
    """获取所有扫描记录"""
    scans = []
    for scan_info in store.scan_results.values():
        scans.append({
            "scan_id": scan_info["id"],
            "regulation_id": scan_info["regulation_id"],
            "data_id": scan_info["data_id"],
            "gap_count": len(scan_info["gaps"]),
            "created_time": scan_info["created_time"]
        })
    return {"scans": scans}


# ============ 启动信息 ============

@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化"""
    logger.info("合规差距扫描台账 API 服务已启动")
    logger.info("API 文档地址: http://localhost:8000/docs")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)