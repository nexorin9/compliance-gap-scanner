"""
PDF导出模块
使用reportlab生成专业PDF格式差距报告，支持分科室导出和全院汇总导出
"""

import os
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import asdict

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether, ListFlowable, ListItem
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

from .gap_detector import GapResult
from .gap_report_generator import GapReportGenerator, RemediationSuggestion
from .exceptions import ExportError


class PDFExporter:
    """PDF导出器：生成专业格式的差距报告PDF"""

    # 颜色定义
    COLOR_PRIMARY = colors.HexColor("#1a5276")      # 深蓝色
    COLOR_SECONDARY = colors.HexColor("#2980b9")   # 蓝色
    COLOR_ACCENT = colors.HexColor("#e74c3c")     # 红色（警示）
    COLOR_SUCCESS = colors.HexColor("#27ae60")     # 绿色
    COLOR_WARNING = colors.HexColor("#f39c12")     # 橙色
    COLOR_GRAY = colors.HexColor("#7f8c8d")        # 灰色
    COLOR_LIGHT_GRAY = colors.HexColor("#ecf0f1")  # 浅灰色
    COLOR_WHITE = colors.white

    # 严重度颜色映射
    SEVERITY_COLORS = {
        "high": colors.HexColor("#e74c3c"),      # 红色
        "medium": colors.HexColor("#f39c12"),    # 橙色
        "low": colors.HexColor("#3498db"),       # 蓝色
    }

    def __init__(
        self,
        gap_results: List[GapResult],
        summary: Dict[str, Any],
        output_dir: str = "output",
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化PDF导出器

        Args:
            gap_results: 差距结果列表
            summary: 差距汇总统计
            output_dir: 输出目录
            logger: 日志记录器
        """
        self.gap_results = gap_results
        self.summary = summary
        self.output_dir = output_dir
        self.logger = logger or logging.getLogger(__name__)

        # 初始化报告生成器
        self.report_generator = GapReportGenerator(gap_results, summary, logger)

        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)

        # 初始化样式
        self.styles = self._create_styles()

        # 尝试注册中文字体
        self._register_fonts()

    def _register_fonts(self) -> None:
        """注册中文字体"""
        try:
            # 尝试使用系统中的中文字体
            font_paths = [
                # Windows
                "C:/Windows/Fonts/simhei.ttf",
                "C:/Windows/Fonts/msyh.ttc",
                # Linux
                "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                # macOS
                "/System/Library/Fonts/PingFang.ttc",
            ]

            for font_path in font_paths:
                if os.path.exists(font_path):
                    if font_path.endswith('.ttc'):
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path, subfontIndex=0))
                    else:
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    self.font_name = 'ChineseFont'
                    self.logger.info(f"成功加载中文字体: {font_path}")
                    return

            # 如果找不到中文字体，使用默认字体
            self.font_name = 'Helvetica'
            self.logger.warning("未找到中文字体，PDF中文可能无法正确显示")

        except Exception as e:
            self.font_name = 'Helvetica'
            self.logger.warning(f"字体加载失败: {e}")

    def _create_styles(self) -> Dict[str, ParagraphStyle]:
        """创建自定义样式"""
        styles = getSampleStyleSheet()

        font = self.font_name if hasattr(self, 'font_name') else 'Helvetica'

        custom_styles = {
            'Title': ParagraphStyle(
                'CustomTitle',
                parent=styles['Title'],
                fontName=font,
                fontSize=24,
                textColor=self.COLOR_PRIMARY,
                spaceAfter=20,
                alignment=TA_CENTER,
            ),
            'Heading1': ParagraphStyle(
                'CustomHeading1',
                parent=styles['Heading1'],
                fontName=font,
                fontSize=16,
                textColor=self.COLOR_PRIMARY,
                spaceAfter=12,
                spaceBefore=12,
            ),
            'Heading2': ParagraphStyle(
                'CustomHeading2',
                parent=styles['Heading2'],
                fontName=font,
                fontSize=14,
                textColor=self.COLOR_SECONDARY,
                spaceAfter=10,
                spaceBefore=10,
            ),
            'Heading3': ParagraphStyle(
                'CustomHeading3',
                parent=styles['Heading3'],
                fontName=font,
                fontSize=12,
                textColor=self.COLOR_PRIMARY,
                spaceAfter=8,
                spaceBefore=8,
            ),
            'Normal': ParagraphStyle(
                'CustomNormal',
                parent=styles['Normal'],
                fontName=font,
                fontSize=10,
                spaceAfter=6,
            ),
            'Small': ParagraphStyle(
                'CustomSmall',
                parent=styles['Normal'],
                fontName=font,
                fontSize=8,
                textColor=self.COLOR_GRAY,
            ),
            'TableHeader': ParagraphStyle(
                'TableHeader',
                parent=styles['Normal'],
                fontName=font,
                fontSize=9,
                textColor=self.COLOR_WHITE,
                alignment=TA_CENTER,
            ),
            'TableCell': ParagraphStyle(
                'TableCell',
                parent=styles['Normal'],
                fontName=font,
                fontSize=9,
            ),
        }

        return custom_styles

    def _get_severity_level(self, severity_score: float) -> str:
        """获取严重度等级"""
        if severity_score >= 70:
            return "high"
        elif severity_score >= 40:
            return "medium"
        else:
            return "low"

    def _format_severity(self, severity_score: float) -> str:
        """格式化严重度分数"""
        level = self._get_severity_level(severity_score)
        level_text = {"high": "高", "medium": "中", "low": "低"}[level]
        return f"{severity_score:.1f}分({level_text})"

    def _create_table_style(self, row_count: int, header_color=None) -> TableStyle:
        """创建表格样式"""
        if header_color is None:
            header_color = self.COLOR_PRIMARY

        return TableStyle([
            # 表头样式
            ('BACKGROUND', (0, 0), (-1, 0), header_color),
            ('TEXTCOLOR', (0, 0), (-1, 0), self.COLOR_WHITE),
            ('FONTNAME', (0, 0), (-1, 0), self.font_name),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 0), (-1, 0), 8),

            # 数据行样式
            ('FONTNAME', (0, 1), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
            ('TOPPADDING', (0, 1), (-1, -1), 6),

            # 对齐方式
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

            # 边框
            ('GRID', (0, 0), (-1, -1), 0.5, self.COLOR_GRAY),
            ('BOX', (0, 0), (-1, -1), 1, header_color),

            # 交替行颜色
            *[('BACKGROUND', (0, i), (-1, i), self.COLOR_LIGHT_GRAY if i % 2 == 0 else self.COLOR_WHITE)
              for i in range(1, row_count)],
        ])

    def _create_gap_table_data(self, gaps: List[GapResult], include_compliant: bool = False) -> List[List]:
        """创建差距表格数据"""
        # 表头
        headers = ["指标名称", "科室", "条款编号", "严重度", "实际值", "阈值", "差距描述"]

        rows = [headers]

        # 过滤不合规差距
        filtered_gaps = gaps if include_compliant else [g for g in gaps if not g.is_compliant()]

        for gap in filtered_gaps:
            severity_text = self._format_severity(gap.severity_score)
            actual_text = f"{gap.actual_value}" if gap.actual_value is not None else "缺失"
            threshold_text = f"{gap.threshold}{gap.unit}"

            row = [
                gap.metric_name,
                gap.department,
                gap.clause_number,
                severity_text,
                actual_text,
                threshold_text,
                gap.gap_description[:50] + "..." if len(gap.gap_description) > 50 else gap.gap_description
            ]
            rows.append(row)

        return rows

    def export_summary_pdf(
        self,
        file_path: Optional[str] = None,
        hospital_name: str = "某医院",
        scan_period: str = ""
    ) -> str:
        """
        导出全院差距汇总PDF

        Args:
            file_path: 输出文件路径，None则自动生成
            hospital_name: 医院名称
            scan_period: 扫描周期

        Returns:
            生成的文件路径
        """
        if file_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(self.output_dir, f"summary_report_{timestamp}.pdf")

        self.logger.info(f"开始生成汇总PDF: {file_path}")

        # 检查输出目录是否存在且可写
        output_dir = os.path.dirname(file_path)
        if output_dir and not os.path.exists(output_dir):
            try:
                os.makedirs(output_dir, exist_ok=True)
            except OSError as e:
                raise ExportError(
                    message=f"无法创建输出目录: {output_dir}",
                    output_path=file_path,
                    details={"error": str(e)}
                )

        try:
            # 创建文档
            doc = SimpleDocTemplate(
                file_path,
                pagesize=A4,
                rightMargin=2*cm,
                leftMargin=2*cm,
                topMargin=2*cm,
                bottomMargin=2*cm
            )
        except Exception as e:
            self.logger.error(f"PDF文档创建失败: {e}")
            raise ExportError(
                message=f"PDF文档创建失败: {e}",
                output_path=file_path,
                export_format="pdf"
            )

        # 构建文档内容
        story = []

        # ===== 封面 =====
        story.append(Spacer(1, 3*cm))
        story.append(Paragraph("合规差距扫描报告", self.styles['Title']))
        story.append(Spacer(1, 1*cm))

        # 封面信息
        cover_info = [
            ["医院名称", hospital_name],
            ["扫描周期", scan_period or self.summary.get("period", "未知")],
            ["生成时间", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ]

        cover_table = Table(cover_info, colWidths=[4*cm, 10*cm])
        cover_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), self.COLOR_GRAY),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ]))
        story.append(cover_table)
        story.append(PageBreak())

        # ===== 汇总概览 =====
        story.append(Paragraph("一、汇总概览", self.styles['Heading1']))
        story.append(Spacer(1, 0.5*cm))

        # 关键指标卡片
        total = self.summary.get("total_count", 0)
        non_compliant = self.summary.get("non_compliant_count", 0)
        compliant = self.summary.get("compliant_count", 0)
        compliance_rate = self.summary.get("compliance_rate", 0)
        avg_severity = self.summary.get("avg_severity", 0)

        summary_stats = [
            ["总检测项", "不合规项", "合规项", "合规率", "平均严重度"],
            [str(total), str(non_compliant), str(compliant), f"{compliance_rate}%", f"{avg_severity:.1f}分"]
        ]

        stats_table = Table(summary_stats, colWidths=[3*cm] * 5)
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLOR_SECONDARY),
            ('TEXTCOLOR', (0, 0), (-1, 0), self.COLOR_WHITE),
            ('BACKGROUND', (0, 1), (-1, 1), self.COLOR_LIGHT_GRAY),
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 1, self.COLOR_SECONDARY),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 12),
        ]))
        story.append(stats_table)
        story.append(Spacer(1, 0.5*cm))

        # ===== 高严重度差距 =====
        story.append(Paragraph("二、前10项高严重度差距", self.styles['Heading2']))

        # 获取高严重度差距
        summary_report = self.report_generator.generate_summary_report()
        top_gaps = summary_report.get("top_severity_gaps", [])

        if top_gaps:
            # 创建表格数据
            table_data = [["排名", "指标名称", "科室", "严重度", "差距描述"]]

            for i, gap in enumerate(top_gaps, 1):
                severity = gap.get("severity_score", 0)
                severity_text = self._format_severity(severity)
                level = self._get_severity_level(severity)

                table_data.append([
                    str(i),
                    gap.get("metric_name", ""),
                    gap.get("department", ""),
                    severity_text,
                    gap.get("gap_description", "")[:40] + "..." if len(gap.get("gap_description", "")) > 40 else gap.get("gap_description", "")
                ])

            gap_table = Table(table_data, colWidths=[1.5*cm, 3.5*cm, 2.5*cm, 3*cm, 6*cm])
            gap_table.setStyle(self._create_table_style(len(table_data)))

            # 为严重度列添加颜色
            for i, gap in enumerate(top_gaps, 1):
                severity = gap.get("severity_score", 0)
                level = self._get_severity_level(severity)
                bg_color = self.SEVERITY_COLORS[level]
                gap_table.setStyle(TableStyle([
                    ('BACKGROUND', (3, i), (3, i), bg_color),
                    ('TEXTCOLOR', (3, i), (3, i), self.COLOR_WHITE),
                ]))

            story.append(gap_table)
        else:
            story.append(Paragraph("无高严重度差距", self.styles['Normal']))

        story.append(Spacer(1, 0.5*cm))

        # ===== 科室分布 =====
        story.append(Paragraph("三、科室差距分布", self.styles['Heading2']))

        by_dept = self.summary.get("by_department", {})
        if by_dept:
            dept_data = [["科室", "总项数", "不合规", "合规率", "平均严重度"]]
            for dept, stats in sorted(by_dept.items(), key=lambda x: x[1].get("avg_severity", 0), reverse=True):
                rate = (stats.get("compliant", 0) / stats.get("total", 1)) * 100 if stats.get("total", 0) > 0 else 0
                dept_data.append([
                    dept,
                    str(stats.get("total", 0)),
                    str(stats.get("non_compliant", 0)),
                    f"{rate:.1f}%",
                    f"{stats.get('avg_severity', 0):.1f}分"
                ])

            dept_table = Table(dept_data, colWidths=[3.5*cm, 2.5*cm, 2.5*cm, 2.5*cm, 3*cm])
            dept_table.setStyle(self._create_table_style(len(dept_data)))
            story.append(dept_table)

        story.append(Spacer(1, 0.5*cm))

        # ===== 指标分布 =====
        story.append(Paragraph("四、指标类型分布", self.styles['Heading2']))

        by_metric = self.summary.get("by_metric", {})
        if by_metric:
            metric_data = [["指标名称", "总项数", "不合规", "合规率", "平均严重度"]]
            for metric, stats in sorted(by_metric.items(), key=lambda x: x[1].get("avg_severity", 0), reverse=True):
                rate = (stats.get("compliant", 0) / stats.get("total", 1)) * 100 if stats.get("total", 0) > 0 else 0
                metric_data.append([
                    metric,
                    str(stats.get("total", 0)),
                    str(stats.get("non_compliant", 0)),
                    f"{rate:.1f}%",
                    f"{stats.get('avg_severity', 0):.1f}分"
                ])

            metric_table = Table(metric_data, colWidths=[3.5*cm, 2.5*cm, 2.5*cm, 2.5*cm, 3*cm])
            metric_table.setStyle(self._create_table_style(len(metric_data)))
            story.append(metric_table)

        story.append(PageBreak())

        # ===== 整改建议 =====
        story.append(Paragraph("五、整改建议", self.styles['Heading1']))
        story.append(Spacer(1, 0.5*cm))

        suggestions = self.report_generator.generate_remediation_suggestions(min_severity=30, top_n=10)

        for i, suggestion in enumerate(suggestions, 1):
            level = self._get_severity_level(suggestion.severity_score)

            # 建议标题
            title_text = f"{i}. {suggestion.metric_name} - {suggestion.department}"
            story.append(Paragraph(title_text, self.styles['Heading3']))

            # 严重度和优先级
            priority_color = self.SEVERITY_COLORS[level]
            priority_text = {"high": "高优先级", "medium": "中优先级", "low": "低优先级"}[level]

            meta_info = f"严重度: {self._format_severity(suggestion.severity_score)} | 优先级: {priority_text} | 条款: {suggestion.clause_number}"
            story.append(Paragraph(meta_info, self.styles['Small']))

            # 问题描述
            story.append(Paragraph(f"<b>问题描述:</b> {suggestion.problem_description}", self.styles['Normal']))

            # 整改步骤
            story.append(Paragraph("<b>整改步骤:</b>", self.styles['Normal']))
            for step in suggestion.remediation_steps:
                story.append(Paragraph(f"• {step}", self.styles['Normal']))

            # 参考条款
            story.append(Paragraph(f"<b>参考条款:</b> {suggestion.reference_clause}", self.styles['Small']))

            story.append(Spacer(1, 0.3*cm))

        # ===== 页脚 =====
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(
            f"报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            self.styles['Small']
        ))
        story.append(Paragraph(
            "本报告由合规差距扫描系统自动生成",
            self.styles['Small']
        ))

        # 生成PDF
        try:
            doc.build(story)
        except Exception as e:
            self.logger.error(f"PDF生成失败: {e}")
            raise ExportError(
                message=f"PDF文件生成失败: {e}",
                output_path=file_path,
                export_format="pdf",
                details={"error": str(e)}
            )
        self.logger.info(f"汇总PDF生成完成: {file_path}")

        return file_path

    def export_department_pdf(
        self,
        department: str,
        file_path: Optional[str] = None,
        hospital_name: str = "某医院"
    ) -> str:
        """
        导出单科室差距报告PDF

        Args:
            department: 科室名称
            file_path: 输出文件路径，None则自动生成
            hospital_name: 医院名称

        Returns:
            生成的文件路径
        """
        if file_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_dept = department.replace("/", "_").replace("\\", "_")
            file_path = os.path.join(self.output_dir, f"dept_{safe_dept}_{timestamp}.pdf")

        self.logger.info(f"开始生成科室PDF: {department} -> {file_path}")

        # 获取科室报告
        dept_report = self.report_generator.generate_department_report(department)

        if "error" in dept_report:
            raise ValueError(f"科室不存在: {department}")

        # 创建文档
        doc = SimpleDocTemplate(
            file_path,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )

        story = []

        # ===== 科室基本信息 =====
        story.append(Paragraph(f"科室差距报告: {department}", self.styles['Title']))
        story.append(Spacer(1, 0.5*cm))

        # 基本信息表
        basic_info = [
            ["医院名称", hospital_name],
            ["科室名称", department],
            ["报告生成时间", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ]

        basic_table = Table(basic_info, colWidths=[4*cm, 10*cm])
        basic_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('TEXTCOLOR', (0, 0), (0, -1), self.COLOR_GRAY),
        ]))
        story.append(basic_table)
        story.append(Spacer(1, 0.5*cm))

        # ===== 科室统计 =====
        story.append(Paragraph("一、科室统计概览", self.styles['Heading1']))

        stats_data = [
            ["总检测项", "不合规项", "合规率", "平均严重度"],
            [
                str(dept_report.get("total_gaps", 0)),
                str(dept_report.get("non_compliant_count", 0)),
                f"{dept_report.get('compliance_rate', 0)}%",
                f"{dept_report.get('avg_severity', 0):.1f}分"
            ]
        ]

        stats_table = Table(stats_data, colWidths=[4*cm] * 4)
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.COLOR_SECONDARY),
            ('TEXTCOLOR', (0, 0), (-1, 0), self.COLOR_WHITE),
            ('BACKGROUND', (0, 1), (-1, 1), self.COLOR_LIGHT_GRAY),
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 1, self.COLOR_SECONDARY),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(stats_table)
        story.append(Spacer(1, 0.5*cm))

        # ===== 差距清单 =====
        story.append(Paragraph("二、差距清单", self.styles['Heading1']))

        non_compliant_gaps = dept_report.get("non_compliant_gaps", [])
        if non_compliant_gaps:
            # 创建表格
            table_data = [["指标名称", "条款编号", "严重度", "实际值", "阈值", "差距描述"]]

            for gap in non_compliant_gaps:
                actual_value = gap.get("actual_value")
                actual_text = f"{actual_value}" if actual_value is not None else "缺失"
                threshold = gap.get("threshold", 0)
                unit = gap.get("unit", "")

                table_data.append([
                    gap.get("metric_name", ""),
                    gap.get("clause_number", ""),
                    self._format_severity(gap.get("severity_score", 0)),
                    actual_text,
                    f"{threshold}{unit}",
                    gap.get("gap_description", "")[:40] + "..." if len(gap.get("gap_description", "")) > 40 else gap.get("gap_description", "")
                ])

            gap_table = Table(table_data, colWidths=[3*cm, 2*cm, 2.5*cm, 2*cm, 2*cm, 5*cm])
            gap_table.setStyle(self._create_table_style(len(table_data)))
            story.append(gap_table)
        else:
            story.append(Paragraph("该科室无不合规差距", self.styles['Normal']))

        story.append(Spacer(1, 0.5*cm))

        # ===== 整改建议 =====
        story.append(Paragraph("三、整改建议", self.styles['Heading1']))

        dept_gaps = [g for g in self.gap_results if g.department == department and not g.is_compliant()]
        suggestions = self.report_generator.generate_remediation_suggestions(min_severity=0)
        dept_suggestions = [s for s in suggestions if s.department == department]

        if dept_suggestions:
            for i, suggestion in enumerate(dept_suggestions, 1):
                level = self._get_severity_level(suggestion.severity_score)

                story.append(Paragraph(f"{i}. {suggestion.metric_name}", self.styles['Heading3']))

                priority_text = {"high": "高优先级", "medium": "中优先级", "low": "低优先级"}[level]
                story.append(Paragraph(
                    f"严重度: {self._format_severity(suggestion.severity_score)} | 优先级: {priority_text}",
                    self.styles['Small']
                ))

                story.append(Paragraph(f"<b>问题:</b> {suggestion.problem_description}", self.styles['Normal']))

                story.append(Paragraph("<b>整改步骤:</b>", self.styles['Normal']))
                for step in suggestion.remediation_steps:
                    story.append(Paragraph(f"• {step}", self.styles['Normal']))

                story.append(Spacer(1, 0.2*cm))
        else:
            story.append(Paragraph("该科室无需整改", self.styles['Normal']))

        # ===== 页脚 =====
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(
            f"报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            self.styles['Small']
        ))

        # 生成PDF
        doc.build(story)
        self.logger.info(f"科室PDF生成完成: {file_path}")

        return file_path

    def export_all_departments_pdf(
        self,
        output_dir: Optional[str] = None,
        hospital_name: str = "某医院"
    ) -> List[str]:
        """
        批量导出所有科室PDF

        Args:
            output_dir: 输出目录，None则使用默认目录
            hospital_name: 医院名称

        Returns:
            生成的文件路径列表
        """
        if output_dir is None:
            output_dir = self.output_dir

        os.makedirs(output_dir, exist_ok=True)

        self.logger.info("开始批量导出科室PDF...")

        # 获取所有科室
        departments = set(g.department for g in self.gap_results)
        generated_files = []

        for dept in sorted(departments):
            try:
                # 为每个科室生成单独的PDF
                file_path = os.path.join(output_dir, f"dept_{dept}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
                safe_dept = dept.replace("/", "_").replace("\\", "_")
                file_path = os.path.join(output_dir, f"dept_{safe_dept}.pdf")

                self.export_department_pdf(dept, file_path, hospital_name)
                generated_files.append(file_path)

            except Exception as e:
                self.logger.error(f"科室PDF生成失败 {dept}: {e}")

        self.logger.info(f"批量导出完成: {len(generated_files)}/{len(departments)} 个科室")
        return generated_files

    def export_combined_pdf(
        self,
        file_path: Optional[str] = None,
        hospital_name: str = "某医院",
        scan_period: str = ""
    ) -> str:
        """
        导出包含全院汇总和所有科室报告的合并PDF

        Args:
            file_path: 输出文件路径
            hospital_name: 医院名称
            scan_period: 扫描周期

        Returns:
            生成的文件路径
        """
        if file_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(self.output_dir, f"combined_report_{timestamp}.pdf")

        self.logger.info(f"开始生成合并PDF: {file_path}")

        # 创建文档
        doc = SimpleDocTemplate(
            file_path,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )

        story = []

        # ===== 第一部分：全院汇总 =====
        story.append(Paragraph("全院合规差距扫描报告", self.styles['Title']))
        story.append(Spacer(1, 0.5*cm))

        # 汇总信息
        total = self.summary.get("total_count", 0)
        non_compliant = self.summary.get("non_compliant_count", 0)
        compliant = self.summary.get("compliant_count", 0)
        compliance_rate = self.summary.get("compliance_rate", 0)

        summary_data = [
            ["医院名称", hospital_name],
            ["扫描周期", scan_period or "未知"],
            ["生成时间", datetime.now().strftime("%Y-%m-%d %H:%M")],
            ["总检测项", str(total)],
            ["不合规项", str(non_compliant)],
            ["合规率", f"{compliance_rate}%"],
        ]

        summary_table = Table(summary_data, colWidths=[4*cm, 10*cm])
        summary_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('TEXTCOLOR', (0, 0), (0, -1), self.COLOR_GRAY),
        ]))
        story.append(summary_table)
        story.append(PageBreak())

        # ===== 各科室详细报告 =====
        departments = set(g.department for g in self.gap_results)

        for dept in sorted(departments):
            story.append(Paragraph(f"科室报告: {dept}", self.styles['Heading1']))
            story.append(Spacer(1, 0.3*cm))

            dept_report = self.report_generator.generate_department_report(dept)

            if "error" not in dept_report:
                # 科室统计
                stats_data = [
                    ["总检测项", "不合规项", "合规率", "平均严重度"],
                    [
                        str(dept_report.get("total_gaps", 0)),
                        str(dept_report.get("non_compliant_count", 0)),
                        f"{dept_report.get('compliance_rate', 0)}%",
                        f"{dept_report.get('avg_severity', 0):.1f}分"
                    ]
                ]

                stats_table = Table(stats_data, colWidths=[4*cm] * 4)
                stats_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), self.COLOR_SECONDARY),
                    ('TEXTCOLOR', (0, 0), (-1, 0), self.COLOR_WHITE),
                    ('FONTNAME', (0, 0), (-1, -1), self.font_name),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('GRID', (0, 0), (-1, -1), 0.5, self.COLOR_GRAY),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                ]))
                story.append(stats_table)
                story.append(Spacer(1, 0.3*cm))

                # 差距列表
                non_compliant_gaps = dept_report.get("non_compliant_gaps", [])
                if non_compliant_gaps:
                    table_data = [["指标", "条款", "严重度", "差距描述"]]

                    for gap in non_compliant_gaps[:5]:  # 最多显示5条
                        table_data.append([
                            gap.get("metric_name", ""),
                            gap.get("clause_number", ""),
                            self._format_severity(gap.get("severity_score", 0)),
                            gap.get("gap_description", "")[:50] + "..." if len(gap.get("gap_description", "")) > 50 else gap.get("gap_description", "")
                        ])

                    gap_table = Table(table_data, colWidths=[3*cm, 2*cm, 2.5*cm, 8*cm])
                    gap_table.setStyle(self._create_table_style(len(table_data)))
                    story.append(gap_table)

            story.append(PageBreak())

        # 生成PDF
        doc.build(story)
        self.logger.info(f"合并PDF生成完成: {file_path}")

        return file_path


def create_pdf_exporter_from_json(
    gap_results_json_path: str,
    output_dir: str = "output"
) -> PDFExporter:
    """
    从JSON文件创建PDF导出器

    Args:
        gap_results_json_path: 差距结果JSON文件路径
        output_dir: 输出目录

    Returns:
        PDFExporter实例
    """
    with open(gap_results_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 解析差距结果
    gaps = [GapResult.from_dict(g) for g in data.get("gaps", [])]

    # 提取summary
    summary = data.get("summary", {})

    return PDFExporter(gaps, summary, output_dir)
