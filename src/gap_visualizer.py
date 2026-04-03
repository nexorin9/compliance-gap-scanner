"""
差距可视化模块
使用plotly生成交互式可视化图表：科室级差距热力图、指标类型分布柱状图、严重度散点图
"""

import logging
import json
from typing import List, Dict, Any, Optional
from pathlib import Path

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    import plotly.express as px
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

from .gap_detector import GapResult


class GapVisualizer:
    """差距可视化器：生成交互式图表"""

    def __init__(
        self,
        gaps: List[GapResult],
        summary: Dict[str, Any],
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化可视化器

        Args:
            gaps: 差距结果列表
            summary: 差距汇总统计
            logger: 日志记录器
        """
        if not PLOTLY_AVAILABLE:
            raise ImportError("plotly is required for GapVisualizer. Install with: pip install plotly")

        self.gaps = gaps
        self.summary = summary
        self.gaps_summary = summary  # 别名，保持兼容性
        self.logger = logger or logging.getLogger(__name__)

        # 颜色配置
        self.colors = {
            "compliant": "#2ecc71",      # 绿色
            "non_compliant": "#e74c3c", # 红色
            "severe": "#c0392b",        # 深红
            "medium": "#f39c12",        # 橙色
            "low": "#3498db",           # 蓝色
            "background": "#ffffff",
            "text": "#2c3e50"
        }

    def plot_department_heatmap(self) -> go.Figure:
        """
        生成科室×指标类型热力图
        颜色深浅表示差距数量

        Returns:
            Plotly Figure 对象
        """
        self.logger.info("生成科室×指标热力图")

        # 获取所有科室和指标
        departments = sorted(set(g.department for g in self.gaps))
        metrics = sorted(set(g.metric_name for g in self.gaps))

        # 构建差距矩阵（仅不合规的差距）
        non_compliant_gaps = [g for g in self.gaps if not g.is_compliant()]
        z_data = []
        for dept in departments:
            row = []
            for metric in metrics:
                count = sum(
                    1 for g in non_compliant_gaps
                    if g.department == dept and g.metric_name == metric
                )
                row.append(count)
            z_data.append(row)

        # 创建热力图
        fig = go.Figure(data=go.Heatmap(
            z=z_data,
            x=metrics,
            y=departments,
            colorscale="Reds",
            reversescale=False,
            colorbar=dict(
                title=dict(text="不合规差距数量")
            ),
            hovertemplate="科室: %{y}<br>指标: %{x}<br>差距数量: %{z}<extra></extra>"
        ))

        fig.update_layout(
            title=dict(
                text="科室×指标差距热力图",
                font=dict(size=18, color=self.colors["text"])
            ),
            xaxis=dict(
                title="指标",
                tickangle=-45,
                tickfont=dict(size=10)
            ),
            yaxis=dict(
                title="科室",
                tickfont=dict(size=10)
            ),
            margin=dict(l=150, r=50, t=80, b=100),
            plot_bgcolor=self.colors["background"],
            paper_bgcolor=self.colors["background"],
            height=600,
            width=900
        )

        self.logger.info("热力图生成完成")
        return fig

    def plot_severity_distribution(self) -> go.Figure:
        """
        生成严重度评分分布直方图

        Returns:
            Plotly Figure 对象
        """
        self.logger.info("生成严重度分布直方图")

        # 获取不合规差距的严重度分数
        non_compliant_gaps = [g for g in self.gaps if not g.is_compliant()]
        severity_scores = [g.severity_score for g in non_compliant_gaps]

        if not severity_scores:
            # 无数据时返回空图
            fig = go.Figure()
            fig.update_layout(
                title=dict(text="严重度评分分布（无数据）", font=dict(size=18)),
                xaxis=dict(title="严重度评分"),
                yaxis=dict(title="差距数量"),
                plot_bgcolor=self.colors["background"],
                paper_bgcolor=self.colors["background"]
            )
            return fig

        # 创建直方图，按严重度分组着色
        colors = []
        for score in severity_scores:
            if score >= 70:
                colors.append(self.colors["severe"])
            elif score >= 40:
                colors.append(self.colors["medium"])
            else:
                colors.append(self.colors["low"])

        fig = go.Figure(data=[go.Histogram(
            x=severity_scores,
            xbins=dict(size=10),
            marker_color=colors,
            hovertemplate="严重度区间: %{x}<br>差距数量: %{y}<extra></extra>"
        )])

        fig.update_layout(
            title=dict(
                text="差距严重度评分分布",
                font=dict(size=18, color=self.colors["text"])
            ),
            xaxis=dict(
                title="严重度评分 (0-100)",
                range=[0, 100],
                dtick=10
            ),
            yaxis=dict(title="差距数量"),
            showlegend=False,
            margin=dict(l=50, r=50, t=80, b=60),
            plot_bgcolor=self.colors["background"],
            paper_bgcolor=self.colors["background"],
            height=400,
            width=700,
            annotations=[
                dict(
                    x=85, y=0.95, xref="paper", yref="paper",
                    text="红色: 高严重度(≥70) | 橙色: 中严重度(40-69) | 蓝色: 低严重度(<40)",
                    showarrow=False, font=dict(size=10, color=self.colors["text"])
                )
            ]
        )

        self.logger.info("严重度分布直方图生成完成")
        return fig

    def plot_metric_compliance_rate(self) -> go.Figure:
        """
        生成各指标合规率柱状图

        Returns:
            Plotly Figure 对象
        """
        self.logger.info("生成指标合规率柱状图")

        # 按指标计算合规率
        metrics = sorted(set(g.metric_name for g in self.gaps))
        compliance_rates = []
        colors = []

        for metric in metrics:
            metric_gaps = [g for g in self.gaps if g.metric_name == metric]
            total = len(metric_gaps)
            compliant = sum(1 for g in metric_gaps if g.is_compliant())
            rate = (compliant / total * 100) if total > 0 else 0
            compliance_rates.append(rate)

            # 根据合规率着色
            if rate >= 80:
                colors.append(self.colors["compliant"])
            elif rate >= 50:
                colors.append(self.colors["medium"])
            else:
                colors.append(self.colors["non_compliant"])

        # 创建水平柱状图
        fig = go.Figure(data=[go.Bar(
            y=metrics,
            x=compliance_rates,
            orientation='h',
            marker_color=colors,
            hovertemplate="指标: %{y}<br>合规率: %{x:.1f}%<extra></extra>"
        )])

        # 添加参考线
        fig.add_vline(x=80, line_dash="dash", line_color="gray", annotation_text="80%基准线")

        fig.update_layout(
            title=dict(
                text="各指标合规率",
                font=dict(size=18, color=self.colors["text"])
            ),
            xaxis=dict(
                title="合规率 (%)",
                range=[0, 105],
                dtick=10
            ),
            yaxis=dict(
                title="指标",
                tickfont=dict(size=10)
            ),
            showlegend=False,
            margin=dict(l=150, r=50, t=80, b=50),
            plot_bgcolor=self.colors["background"],
            paper_bgcolor=self.colors["background"],
            height=max(400, len(metrics) * 30),
            width=800,
            annotations=[
                dict(
                    x=0.98, y=1.05, xref="paper", yref="paper",
                    text="绿色: ≥80% | 橙色: 50-79% | 红色: <50%",
                    showarrow=False, font=dict(size=10, color=self.colors["text"]),
                    xanchor="right"
                )
            ]
        )

        self.logger.info("指标合规率柱状图生成完成")
        return fig

    def plot_gap_trend(self, historical_data: Optional[List[Dict[str, Any]]] = None) -> go.Figure:
        """
        生成差距数量趋势图（如果有多次扫描结果）

        Args:
            historical_data: 历史扫描结果列表，每项包含 timestamp 和 gaps 列表

        Returns:
            Plotly Figure 对象
        """
        self.logger.info("生成差距趋势图")

        if not historical_data:
            # 无历史数据，返回提示图
            fig = go.Figure()
            fig.add_annotation(
                text="无历史数据<br>无法生成趋势图",
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=16, color="gray")
            )
            fig.update_layout(
                title=dict(text="差距数量趋势", font=dict(size=18)),
                xaxis=dict(title="时间"),
                yaxis=dict(title="差距数量"),
                plot_bgcolor=self.colors["background"],
                paper_bgcolor=self.colors["background"]
            )
            return fig

        # 提取趋势数据
        timestamps = [d.get("timestamp", f"Scan {i+1}") for i, d in enumerate(historical_data)]
        total_gaps = [d.get("total_gaps", 0) for d in historical_data]
        non_compliant_gaps = [d.get("non_compliant_count", 0) for d in historical_data]

        fig = go.Figure()

        # 添加总差距趋势线
        fig.add_trace(go.Scatter(
            x=timestamps,
            y=total_gaps,
            mode="lines+markers",
            name="总差距数",
            line=dict(color=self.colors["text"], width=2),
            marker=dict(size=8),
            hovertemplate="时间: %{x}<br>总差距: %{y}<extra></extra>"
        ))

        # 添加不合规差距趋势线
        fig.add_trace(go.Scatter(
            x=timestamps,
            y=non_compliant_gaps,
            mode="lines+markers",
            name="不合规差距",
            line=dict(color=self.colors["non_compliant"], width=2),
            marker=dict(size=8),
            hovertemplate="时间: %{x}<br>不合规差距: %{y}<extra></extra>"
        ))

        fig.update_layout(
            title=dict(
                text="差距数量趋势",
                font=dict(size=18, color=self.colors["text"])
            ),
            xaxis=dict(title="扫描时间"),
            yaxis=dict(title="差距数量"),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="center",
                x=0.5
            ),
            margin=dict(l=50, r=50, t=80, b=50),
            plot_bgcolor=self.colors["background"],
            paper_bgcolor=self.colors["background"],
            height=400,
            width=800
        )

        self.logger.info("差距趋势图生成完成")
        return fig

    def plot_department_compliance_radar(self, department: str) -> go.Figure:
        """
        生成指定科室的合规雷达图

        Args:
            department: 科室名称

        Returns:
            Plotly Figure 对象
        """
        self.logger.info(f"生成科室合规雷达图: {department}")

        dept_gaps = [g for g in self.gaps if g.department == department]
        metrics = sorted(set(g.metric_name for g in dept_gaps))

        if not metrics:
            fig = go.Figure()
            fig.add_annotation(
                text=f"科室 {department} 无数据",
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=16, color="gray")
            )
            fig.update_layout(
                title=dict(text=f"科室 {department} 合规雷达图"),
                plot_bgcolor=self.colors["background"],
                paper_bgcolor=self.colors["background"]
            )
            return fig

        # 计算各指标的合规状态（0-100分数）
        scores = []
        for metric in metrics:
            metric_gaps = [g for g in dept_gaps if g.metric_name == metric]
            compliant = sum(1 for g in metric_gaps if g.is_compliant())
            score = (compliant / len(metric_gaps) * 100) if metric_gaps else 0
            scores.append(score)

        # 雷达图
        fig = go.Figure()

        fig.add_trace(go.Scatterpolar(
            r=scores + [scores[0]],  # 闭合
            theta=metrics + [metrics[0]],  # 闭合
            fill='toself',
            fillcolor='rgba(46, 204, 113, 0.3)',
            line=dict(color=self.colors["compliant"], width=2),
            name="合规率",
            hovertemplate="指标: %{theta}<br>合规率: %{r:.1f}%<extra></extra>"
        ))

        fig.update_layout(
            title=dict(
                text=f"科室 {department} 合规雷达图",
                font=dict(size=18, color=self.colors["text"])
            ),
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )
            ),
            showlegend=False,
            margin=dict(l=80, r=80, t=80, b=80),
            height=500,
            width=600
        )

        self.logger.info("科室合规雷达图生成完成")
        return fig

    def plot_attribution_distribution(self) -> go.Figure:
        """
        生成差距归因分布饼图

        Returns:
            Plotly Figure 对象
        """
        self.logger.info("生成归因分布饼图")

        non_compliant_gaps = [g for g in self.gaps if not g.is_compliant()]
        attribution_counts: Dict[str, int] = {}

        for gap in non_compliant_gaps:
            attr = gap.attribution
            attribution_counts[attr] = attribution_counts.get(attr, 0) + 1

        if not attribution_counts:
            fig = go.Figure()
            fig.add_annotation(
                text="无不合规差距",
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=16, color="gray")
            )
            fig.update_layout(
                title=dict(text="差距归因分布"),
                plot_bgcolor=self.colors["background"],
                paper_bgcolor=self.colors["background"]
            )
            return fig

        # 归因类型中文映射
        attribution_labels = {
            "data_missing": "数据缺失",
            "data_not_compliant": "数据不达标",
            "caliber_mismatch": "口径不一致"
        }

        labels = [attribution_labels.get(k, k) for k in attribution_counts.keys()]
        values = list(attribution_counts.values())
        colors = [self.colors["low"], self.colors["medium"], self.colors["severe"]]

        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            marker=dict(colors=colors),
            textinfo='label+percent',
            hovertemplate='归因: %{label}<br>数量: %{value}<br>占比: %{percent}<extra></extra>'
        )])

        fig.update_layout(
            title=dict(
                text="差距归因分布",
                font=dict(size=18, color=self.colors["text"])
            ),
            margin=dict(l=50, r=50, t=80, b=50),
            height=450,
            width=600
        )

        self.logger.info("归因分布饼图生成完成")
        return fig

    def generate_dashboard(self, historical_data: Optional[List[Dict[str, Any]]] = None) -> go.Figure:
        """
        将多个图表组合成一个HTML仪表板

        Args:
            historical_data: 可选的历史数据用于趋势图

        Returns:
            组合后的 Plotly Figure 对象
        """
        self.logger.info("生成综合仪表板")

        # 创建子图布局
        fig = make_subplots(
            rows=3, cols=2,
            specs=[
                [{"type": "heatmap", "colspan": 2}, None],
                [{"type": "bar"}, {"type": "pie"}],
                [{"type": "histogram", "colspan": 2}, None]
            ],
            subplot_titles=(
                "科室×指标差距热力图",
                "各指标合规率",
                "差距归因分布",
                "差距严重度分布"
            ),
            row_heights=[0.4, 0.3, 0.3],
            vertical_spacing=0.12,
            horizontal_spacing=0.1
        )

        # 1. 热力图（占据整个第一行）
        departments = sorted(set(g.department for g in self.gaps))
        metrics = sorted(set(g.metric_name for g in self.gaps))
        non_compliant_gaps = [g for g in self.gaps if not g.is_compliant()]

        z_data = []
        for dept in departments:
            row = []
            for metric in metrics:
                count = sum(
                    1 for g in non_compliant_gaps
                    if g.department == dept and g.metric_name == metric
                )
                row.append(count)
            z_data.append(row)

        fig.add_trace(
            go.Heatmap(
                z=z_data,
                x=metrics,
                y=departments,
                colorscale="Reds",
                colorbar=dict(title=dict(text="差距数量"), len=0.4, y=0.8),
                hovertemplate="科室: %{y}<br>指标: %{x}<br>差距数量: %{z}<extra></extra>"
            ),
            row=1, col=1
        )

        # 2. 合规率柱状图
        compliance_rates = []
        colors = []
        for metric in metrics:
            metric_gaps = [g for g in self.gaps if g.metric_name == metric]
            total = len(metric_gaps)
            compliant = sum(1 for g in metric_gaps if g.is_compliant())
            rate = (compliant / total * 100) if total > 0 else 0
            compliance_rates.append(rate)
            colors.append(self.colors["compliant"] if rate >= 80 else self.colors["medium"] if rate >= 50 else self.colors["non_compliant"])

        fig.add_trace(
            go.Bar(
                y=metrics,
                x=compliance_rates,
                orientation='h',
                marker_color=colors,
                hovertemplate="指标: %{y}<br>合规率: %{x:.1f}%<extra></extra>",
                showlegend=False
            ),
            row=2, col=1
        )

        # 3. 归因饼图
        attribution_counts: Dict[str, int] = {}
        for gap in non_compliant_gaps:
            attr = gap.attribution
            attribution_counts[attr] = attribution_counts.get(attr, 0) + 1

        attribution_labels = {"data_missing": "数据缺失", "data_not_compliant": "数据不达标", "caliber_mismatch": "口径不一致"}
        labels = [attribution_labels.get(k, k) for k in attribution_counts.keys()]
        values = list(attribution_counts.values())
        pie_colors = [self.colors["low"], self.colors["medium"], self.colors["severe"]]

        fig.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                marker=dict(colors=pie_colors),
                textinfo='label+percent',
                showlegend=True,
                legendgroup="attribution"
            ),
            row=2, col=2
        )

        # 4. 严重度分布直方图
        severity_scores = [g.severity_score for g in non_compliant_gaps]
        hist_colors = []
        for score in severity_scores:
            if score >= 70:
                hist_colors.append(self.colors["severe"])
            elif score >= 40:
                hist_colors.append(self.colors["medium"])
            else:
                hist_colors.append(self.colors["low"])

        fig.add_trace(
            go.Histogram(
                x=severity_scores,
                xbins=dict(size=10),
                marker_color=hist_colors,
                hovertemplate="严重度区间: %{x}<br>差距数量: %{y}<extra></extra>",
                showlegend=False
            ),
            row=3, col=1
        )

        # 更新布局
        fig.update_layout(
            title=dict(
                text="合规差距扫描综合仪表板",
                font=dict(size=20, color=self.colors["text"]),
                x=0.5
            ),
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=-0.15,
                xanchor="center",
                x=0.75
            ),
            margin=dict(l=80, r=50, t=80, b=120),
            plot_bgcolor=self.colors["background"],
            paper_bgcolor=self.colors["background"],
            height=1000,
            width=1100
        )

        # 更新坐标轴标签
        fig.update_xaxes(title_text="指标", row=2, col=1)
        fig.update_xaxes(title_text="严重度评分 (0-100)", row=3, col=1)
        fig.update_xaxes(title_text="差距数量", row=3, col=1)

        self.logger.info("综合仪表板生成完成")
        return fig

    def export_to_html(self, figure: go.Figure, file_path: str) -> None:
        """
        导出图表为HTML文件

        Args:
            figure: Plotly Figure 对象
            file_path: 输出文件路径
        """
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        figure.write_html(file_path, include_plotlyjs=True, full_html=True)
        self.logger.info(f"HTML图表已导出至: {file_path}")

    def export_to_json(self, file_path: str) -> None:
        """
        导出可视化配置到JSON文件

        Args:
            file_path: 输出文件路径
        """
        config = {
            "total_gaps": len(self.gaps),
            "non_compliant_count": len([g for g in self.gaps if not g.is_compliant()]),
            "department_count": len(set(g.department for g in self.gaps)),
            "metric_count": len(set(g.metric_name for g in self.gaps)),
            "summary": self.summary
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        self.logger.info(f"可视化配置已导出至: {file_path}")


def load_gap_results(file_path: str) -> tuple:
    """
    从JSON文件加载差距结果（用于测试和演示）

    Args:
        file_path: 差距结果JSON文件路径

    Returns:
        (gaps, summary) 元组
    """
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    gaps = [GapResult.from_dict(g) for g in data.get("gaps", [])]
    summary = data.get("summary", {})

    return gaps, summary