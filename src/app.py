"""
Streamlit Web 前端 - 合规差距扫描台账
支持上传法规文件、查看差距热力图、导出PDF
"""

import streamlit as st
import json
import os
import sys
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.gap_detector import GapResult
from src.gap_visualizer import GapVisualizer
from src.pdf_exporter import PDFExporter


def load_gap_results_from_json(data: Dict[str, Any]) -> tuple:
    """从JSON数据加载差距结果"""
    gaps = [GapResult.from_dict(g) for g in data.get("gaps", [])]
    summary = data.get("summary", {})
    return gaps, summary


def filter_gaps(
    gaps: List[GapResult],
    department: Optional[str] = None,
    min_severity: Optional[float] = None,
    compliance_status: Optional[str] = None,
    metric_name: Optional[str] = None
) -> List[GapResult]:
    """过滤差距结果"""
    filtered = gaps

    if department and department != "全部":
        filtered = [g for g in filtered if g.department == department]

    if min_severity is not None and min_severity > 0:
        filtered = [g for g in filtered if g.severity_score >= min_severity]

    if compliance_status and compliance_status != "全部":
        filtered = [g for g in filtered if g.compliance_status == compliance_status]

    if metric_name and metric_name != "全部":
        filtered = [g for g in filtered if g.metric_name == metric_name]

    return filtered


def get_unique_values(gaps: List[GapResult], attr: str) -> List[str]:
    """获取差距结果中指定属性的唯一值列表"""
    values = set()
    for gap in gaps:
        value = getattr(gap, attr)
        if value:
            values.add(value)
    return sorted(list(values))


def create_gap_dataframe(gaps: List[GapResult]) -> List[Dict[str, Any]]:
    """将差距结果转换为DataFrame可用的字典列表"""
    return [
        {
            "指标名称": gap.metric_name,
            "科室": gap.department,
            "条款编号": gap.clause_number,
            "法规名称": gap.regulation_name,
            "实际值": gap.actual_value if gap.actual_value is not None else "缺失",
            "阈值": f"{gap.threshold}{gap.unit}",
            "严重度": gap.severity_score,
            "合规状态": "合规" if gap.is_compliant() else "不合规",
            "差距描述": gap.gap_description,
            "归因": {
                "data_missing": "数据缺失",
                "data_not_compliant": "数据不达标",
                "caliber_mismatch": "口径不一致"
            }.get(gap.attribution, gap.attribution)
        }
        for gap in gaps
    ]


def main():
    """Streamlit 应用主函数"""
    st.set_page_config(
        page_title="合规差距扫描台账",
        page_icon="📋",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 标题
    st.title("📋 合规差距扫描台账")
    st.markdown("**录入监管法规清单，对接院内运行数据，自动检查合规差距**")

    # 初始化 session state
    if "gaps" not in st.session_state:
        st.session_state.gaps = []
    if "summary" not in st.session_state:
        st.session_state.summary = {}
    if "data_loaded" not in st.session_state:
        st.session_state.data_loaded = False
    if "scan_results" not in st.session_state:
        st.session_state.scan_results = None

    # 侧边栏 - 数据上传
    st.sidebar.header("📁 数据上传")

    # 上传扫描结果文件
    uploaded_file = st.sidebar.file_uploader(
        "上传扫描结果 (JSON)",
        type=["json"],
        help="上传之前生成的扫描结果JSON文件"
    )

    # 尝试加载示例数据
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    sample_gap_path = os.path.join(data_dir, "sample_gap_results.json")

    use_sample_data = False
    if not uploaded_file and os.path.exists(sample_gap_path):
        use_sample_data = st.sidebar.checkbox("使用示例数据", value=True)

    # 加载数据
    if uploaded_file:
        try:
            data = json.load(uploaded_file)
            st.session_state.gaps, st.session_state.summary = load_gap_results_from_json(data)
            st.session_state.data_loaded = True
            st.session_state.scan_results = data
            st.sidebar.success("✅ 扫描结果加载成功")
        except Exception as e:
            st.sidebar.error(f"❌ 数据加载失败: {str(e)}")
            st.session_state.data_loaded = False

    elif use_sample_data and os.path.exists(sample_gap_path):
        try:
            with open(sample_gap_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            st.session_state.gaps, st.session_state.summary = load_gap_results_from_json(data)
            st.session_state.data_loaded = True
            st.session_state.scan_results = data
            st.sidebar.success("✅ 示例数据加载成功")
        except Exception as e:
            st.sidebar.error(f"❌ 示例数据加载失败: {str(e)}")
            st.session_state.data_loaded = False

    # 主页面
    if st.session_state.data_loaded and st.session_state.gaps:
        gaps = st.session_state.gaps
        summary = st.session_state.summary

        # 统计概览
        st.header("📊 统计概览")

        col1, col2, col3, col4, col5 = st.columns(5)

        total_count = summary.get("total_count", len(gaps))
        non_compliant_count = summary.get("non_compliant_count", len([g for g in gaps if not g.is_compliant()]))
        compliant_count = summary.get("compliant_count", len([g for g in gaps if g.is_compliant()]))
        compliance_rate = summary.get("compliance_rate", (compliant_count / total_count * 100) if total_count > 0 else 0)
        avg_severity = summary.get("avg_severity", sum(g.severity_score for g in gaps) / len(gaps) if gaps else 0)

        col1.metric("总检测项", total_count)
        col2.metric("不合规项", non_compliant_count, delta_color="inverse")
        col3.metric("合规项", compliant_count, delta_color="normal")
        col4.metric("合规率", f"{compliance_rate:.1f}%")
        col5.metric("平均严重度", f"{avg_severity:.1f}分")

        st.divider()

        # 筛选器
        st.header("🔍 筛选条件")

        col1, col2, col3, col4 = st.columns(4)

        # 获取唯一值
        departments = ["全部"] + get_unique_values(gaps, "department")
        metrics = ["全部"] + get_unique_values(gaps, "metric_name")

        with col1:
            selected_dept = st.selectbox("科室", departments, index=0)

        with col2:
            selected_metric = st.selectbox("指标", metrics, index=0)

        with col3:
            severity_options = ["全部", "高(≥70)", "中(40-69)", "低(<40)"]
            selected_severity = st.selectbox("严重度", severity_options, index=0)

        with col4:
            status_options = ["全部", "合规", "不合规"]
            selected_status = st.selectbox("合规状态", status_options, index=0)

        # 应用筛选
        min_severity = None
        if selected_severity == "高(≥70)":
            min_severity = 70
        elif selected_severity == "中(40-69)":
            min_severity = 40

        status_filter = None
        if selected_status == "合规":
            status_filter = "compliant"
        elif selected_status == "不合规":
            status_filter = "non_compliant"

        dept_filter = None if selected_dept == "全部" else selected_dept
        metric_filter = None if selected_metric == "全部" else selected_metric

        filtered_gaps = filter_gaps(
            gaps,
            department=dept_filter,
            min_severity=min_severity,
            compliance_status=status_filter,
            metric_name=metric_filter
        )

        st.divider()

        # 可视化区域
        st.header("📈 可视化分析")

        tab1, tab2, tab3, tab4 = st.tabs(["热力图", "合规率", "严重度分布", "归因分析"])

        with tab1:
            st.subheader("科室×指标差距热力图")

            if filtered_gaps:
                try:
                    visualizer = GapVisualizer(filtered_gaps, summary)
                    fig = visualizer.plot_department_heatmap()
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"热力图生成失败: {str(e)}")
            else:
                st.info("当前筛选条件下无数据")

        with tab2:
            st.subheader("各指标合规率")

            if filtered_gaps:
                try:
                    visualizer = GapVisualizer(filtered_gaps, summary)
                    fig = visualizer.plot_metric_compliance_rate()
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"合规率图表生成失败: {str(e)}")
            else:
                st.info("当前筛选条件下无数据")

        with tab3:
            st.subheader("差距严重度分布")

            if filtered_gaps:
                try:
                    visualizer = GapVisualizer(filtered_gaps, summary)
                    fig = visualizer.plot_severity_distribution()
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"严重度分布图生成失败: {str(e)}")
            else:
                st.info("当前筛选条件下无数据")

        with tab4:
            st.subheader("差距归因分析")

            if filtered_gaps:
                try:
                    visualizer = GapVisualizer(filtered_gaps, summary)
                    fig = visualizer.plot_attribution_distribution()
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"归因分析图生成失败: {str(e)}")
            else:
                st.info("当前筛选条件下无数据")

        st.divider()

        # 差距列表
        st.header("📋 差距清单")
        st.markdown(f"当前筛选条件下共有 **{len(filtered_gaps)}** 条记录")

        # 导出PDF按钮
        col1, col2 = st.columns([1, 3])
        with col1:
            # 生成PDF
            if st.button("📄 生成PDF报告", type="primary"):
                with st.spinner("正在生成PDF..."):
                    try:
                        # 创建临时目录用于PDF输出
                        temp_dir = tempfile.mkdtemp()
                        pdf_exporter = PDFExporter(
                            filtered_gaps,
                            summary,
                            output_dir=temp_dir
                        )

                        # 生成PDF
                        pdf_path = pdf_exporter.export_summary_pdf(
                            hospital_name="某医院",
                            scan_period=summary.get("period", "未知")
                        )

                        # 读取PDF内容
                        with open(pdf_path, "rb") as f:
                            pdf_bytes = f.read()

                        st.session_state.pdf_bytes = pdf_bytes
                        st.session_state.pdf_filename = f"gap_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
                        st.success("✅ PDF报告已生成，点击下方下载")

                    except Exception as e:
                        st.error(f"PDF生成失败: {str(e)}")

        with col2:
            # PDF下载按钮
            if "pdf_bytes" in st.session_state:
                st.download_button(
                    label="⬇️ 下载PDF报告",
                    data=st.session_state.pdf_bytes,
                    file_name=st.session_state.pdf_filename,
                    mime="application/pdf",
                    type="primary"
                )

        # 差距表格
        st.subheader("详细差距列表")

        if filtered_gaps:
            # 转换为DataFrame格式
            gap_data = create_gap_dataframe(filtered_gaps)

            # 显示表格（使用st.dataframe实现可排序和筛选）
            st.dataframe(
                gap_data,
                column_config={
                    "指标名称": st.column_config.TextColumn("指标名称", width="medium"),
                    "科室": st.column_config.TextColumn("科室", width="small"),
                    "条款编号": st.column_config.TextColumn("条款编号", width="small"),
                    "法规名称": st.column_config.TextColumn("法规名称", width="medium"),
                    "实际值": st.column_config.TextColumn("实际值", width="small"),
                    "阈值": st.column_config.TextColumn("阈值", width="small"),
                    "严重度": st.column_config.NumberColumn(
                        "严重度",
                        format="%.1f",
                        width="small"
                    ),
                    "合规状态": st.column_config.TextColumn("合规状态", width="small"),
                    "差距描述": st.column_config.TextColumn("差距描述", width="large"),
                    "归因": st.column_config.TextColumn("归因", width="small"),
                },
                hide_index=True,
                height=400,
                use_container_width=True
            )

            # 高严重度差距
            st.subheader("⚠️ 高严重度差距 (Top 10)")

            non_compliant_gaps = [g for g in filtered_gaps if not g.is_compliant()]
            top_gaps = sorted(non_compliant_gaps, key=lambda x: x.severity_score, reverse=True)[:10]

            if top_gaps:
                top_gap_data = create_gap_dataframe(top_gaps)
                st.dataframe(
                    top_gap_data,
                    column_config={
                        "指标名称": st.column_config.TextColumn("指标名称", width="medium"),
                        "科室": st.column_config.TextColumn("科室", width="small"),
                        "条款编号": st.column_config.TextColumn("条款编号", width="small"),
                        "法规名称": st.column_config.TextColumn("法规名称", width="medium"),
                        "实际值": st.column_config.TextColumn("实际值", width="small"),
                        "阈值": st.column_config.TextColumn("阈值", width="small"),
                        "严重度": st.column_config.NumberColumn(
                            "严重度",
                            format="%.1f",
                            width="small"
                        ),
                        "合规状态": st.column_config.TextColumn("合规状态", width="small"),
                        "差距描述": st.column_config.TextColumn("差距描述", width="large"),
                        "归因": st.column_config.TextColumn("归因", width="small"),
                    },
                    hide_index=True,
                    height=300,
                    use_container_width=True
                )
        else:
            st.info("当前筛选条件下无差距记录")

        st.divider()

        # 科室详情
        st.header("🏥 科室详情")

        if selected_dept and selected_dept != "全部":
            dept_gaps = [g for g in gaps if g.department == selected_dept]
            dept_non_compliant = [g for g in dept_gaps if not g.is_compliant()]

            col1, col2, col3 = st.columns(3)
            col1.metric("科室总检测项", len(dept_gaps))
            col2.metric("科室不合规项", len(dept_non_compliant))
            dept_compliance_rate = ((len(dept_gaps) - len(dept_non_compliant)) / len(dept_gaps) * 100) if dept_gaps else 0
            col3.metric("科室合规率", f"{dept_compliance_rate:.1f}%")

            # 科室雷达图
            try:
                visualizer = GapVisualizer(dept_gaps, summary)
                fig = visualizer.plot_department_compliance_radar(selected_dept)
                st.plotly_chart(fig, use_container_width=True)
            except Exception as e:
                st.error(f"科室雷达图生成失败: {str(e)}")
        else:
            st.info("请在筛选条件中选择特定科室以查看科室详情")

    else:
        # 初始状态 - 未加载数据
        st.info("👆 请在侧边栏上传扫描结果JSON文件或使用示例数据进行演示")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("总检测项", "-")
        with col2:
            st.metric("不合规项", "-")
        with col3:
            st.metric("合规率", "-")

        st.divider()

        st.header("📈 可视化分析")
        st.info("加载数据后将在此处显示可视化图表")

        st.divider()

        st.header("📋 差距清单")
        st.info("加载数据后将在此处显示差距列表")

    # 页脚
    st.divider()
    st.caption("合规差距扫描台账 v1.0 | 基于 Plotly + Streamlit 构建")


if __name__ == "__main__":
    main()
