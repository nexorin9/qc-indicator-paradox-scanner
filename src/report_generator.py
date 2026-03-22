"""
报告生成模块
生成 Markdown 和 HTML 格式的悖论报告
"""
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

import jinja2

from .rule_engine import get_severity_level, rank_paradoxes
from .visualization import plot_paradox_heatmap, plot_indicator_trends, plot_risk_distribution


def generate_summary_stats(paradoxes: list[dict[str, Any]]) -> dict[str, Any]:
    """
    生成统计摘要

    Args:
        paradoxes: 悖论列表

    Returns:
        包含统计信息的字典
    """
    if not paradoxes:
        return {
            'total_count': 0,
            'by_severity': {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0},
            'by_type': {},
            'involved_indicators': set(),
            'max_severity': 0
        }

    by_severity = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 0}
    by_type: dict[str, int] = {}
    involved_indicators = set()
    max_severity = 0

    for p in paradoxes:
        severity = p.get('severity', 0)
        level = get_severity_level(severity)
        by_severity[level] += 1

        rel_type = p.get('relation_type', 'unknown')
        by_type[rel_type] = by_type.get(rel_type, 0) + 1

        # 记录涉及的指标
        pair = p.get('indicator_pair', ())
        if isinstance(pair, tuple) and len(pair) == 2:
            involved_indicators.add(pair[0])
            involved_indicators.add(pair[1])
        elif isinstance(pair, list):
            for ind in pair:
                involved_indicators.add(ind)

        if severity > max_severity:
            max_severity = severity

    return {
        'total_count': len(paradoxes),
        'by_severity': by_severity,
        'by_type': by_type,
        'involved_indicators': involved_indicators,
        'max_severity': max_severity
    }


def generate_markdown_report(
    paradoxes: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None
) -> str:
    """
    生成 Markdown 格式报告

    Args:
        paradoxes: 悖论列表
        metadata: 报告元数据（可选），包含:
            - title: 报告标题
            - hospital_name: 医院名称
            - analysis_period: 分析期间
            - data_source: 数据来源
            - generated_at: 生成时间

    Returns:
        Markdown 格式的报告字符串
    """
    if metadata is None:
        metadata = {}

    # 排序悖论
    sorted_paradoxes = rank_paradoxes(paradoxes)
    stats = generate_summary_stats(sorted_paradoxes)

    # 构建报告
    lines = []

    # 标题
    title = metadata.get('title', '质控指标悖论分析报告')
    lines.append(f"# {title}")
    lines.append("")

    # 元数据
    lines.append("## 基本信息")
    lines.append("")
    lines.append(f"- **医院名称**: {metadata.get('hospital_name', '未知')}")
    lines.append(f"- **分析期间**: {metadata.get('analysis_period', '未知')}")
    lines.append(f"- **数据来源**: {metadata.get('data_source', '未知')}")
    lines.append(f"- **报告生成时间**: {metadata.get('generated_at', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))}")
    lines.append("")

    # 执行摘要
    lines.append("## 执行摘要")
    lines.append("")
    lines.append(f"本报告共检测到 **{stats['total_count']}** 个悖论，")
    lines.append(f"涉及 **{len(stats['involved_indicators'])}** 个指标。")
    lines.append("")

    # 严重程度分布
    lines.append("### 严重程度分布")
    lines.append("")
    severity_order = ['critical', 'high', 'medium', 'low', 'info']
    severity_labels = {
        'critical': '🔴 严重（Critical）',
        'high': '🟠 高（High）',
        'medium': '🟡 中（Medium）',
        'low': '🟢 低（Low）',
        'info': '⚪ 信息（Info）'
    }

    for level in severity_order:
        count = stats['by_severity'].get(level, 0)
        if count > 0:
            lines.append(f"- {severity_labels[level]}: {count} 个")
    lines.append("")

    # 悖论类型分布
    lines.append("### 悖论类型分布")
    lines.append("")
    for rel_type, count in stats['by_type'].items():
        type_labels = {
            'impossible': '不可能组合',
            'suspicious': '可疑组合',
            'positive': '正相关异常',
            'negative': '负相关异常',
            'unknown': '未知类型'
        }
        label = type_labels.get(rel_type, rel_type)
        lines.append(f"- **{label}**: {count} 个")
    lines.append("")

    # 悖论详情
    lines.append("## 悖论详情")
    lines.append("")

    if not sorted_paradoxes:
        lines.append("*未检测到悖论。*")
    else:
        for i, paradox in enumerate(sorted_paradoxes, 1):
            lines.append(f"### {i}. {paradox.get('indicator_pair', ('未知', '未知'))[0]} ↔ {paradox.get('indicator_pair', ('未知', '未知'))[1]}")
            lines.append("")

            severity = paradox.get('severity', 0)
            level = get_severity_level(severity)
            level_labels = {
                'critical': '🔴 严重',
                'high': '🟠 高',
                'medium': '🟡 中',
                'low': '🟢 低',
                'info': '⚪ 信息'
            }

            lines.append(f"- **严重程度**: {level_labels.get(level, level)} ({severity}分)")
            lines.append(f"- **悖论类型**: {paradox.get('relation_type', 'unknown')}")

            # 描述
            desc = paradox.get('description', '')
            if desc:
                lines.append(f"- **说明**: {desc}")

            # 可疑周期
            periods = paradox.get('periods', [])
            if periods:
                lines.append(f"- **可疑周期**: {', '.join(periods)}")

            # 实际值
            actual_values = paradox.get('actual_values', {})
            if actual_values:
                lines.append("- **实际值**:")
                for ind, vals in actual_values.items():
                    if isinstance(vals, list) and len(vals) > 0:
                        avg = sum(vals) / len(vals)
                        lines.append(f"  - {ind}: 平均 {avg:.2f} (共{len(vals)}个周期)")

            lines.append("")

    # 建议
    lines.append("## 整改建议")
    lines.append("")
    lines.append("1. 针对检测到的悖论，建议相关部门进行自查")
    lines.append("2. 重点关注严重程度为「严重」和「高」的悖论")
    lines.append("3. 如对数据有疑问，请核实数据来源和统计口径")
    lines.append("4. 建议在飞行检查前完成整改")
    lines.append("")

    # 页脚
    lines.append("---")
    lines.append("")
    lines.append("*本报告由质控指标悖论扫描器自动生成*")

    return "\n".join(lines)


def generate_html_report(
    paradoxes: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
    df: pd.DataFrame | None = None,
    output_dir: str | Path | None = None
) -> str:
    """
    生成 HTML 格式报告

    Args:
        paradoxes: 悖论列表
        metadata: 报告元数据
        df: 可选的原始数据 DataFrame，用于生成趋势图表
        output_dir: 可选的输出目录，用于保存图表文件

    Returns:
        HTML 格式的报告字符串
    """
    # 获取模板路径
    template_dir = Path(__file__).parent.parent / "templates"
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(template_dir)),
        autoescape=jinja2.select_autoescape(['html', 'xml'])
    )

    try:
        template = env.get_template('report_template.html')
    except jinja2.exceptions.TemplateNotFound:
        # 如果模板不存在，使用内置模板
        template = jinja2.Template(_DEFAULT_HTML_TEMPLATE)

    # 排序悖论
    sorted_paradoxes = rank_paradoxes(paradoxes)
    stats = generate_summary_stats(sorted_paradoxes)

    # 严重程度颜色映射
    severity_colors = {
        'critical': '#dc2626',
        'high': '#ea580c',
        'medium': '#ca8a04',
        'low': '#16a34a',
        'info': '#6b7280'
    }

    severity_labels = {
        'critical': '严重',
        'high': '高',
        'medium': '中',
        'low': '低',
        'info': '信息'
    }

    # 处理悖论数据，添加颜色和标签
    for p in sorted_paradoxes:
        severity = p.get('severity', 0)
        level = get_severity_level(severity)
        p['_severity_level'] = level
        p['_severity_color'] = severity_colors.get(level, '#6b7280')
        p['_severity_label'] = severity_labels.get(level, level)

        # 格式化实际值
        actual_values = p.get('actual_values', {})
        formatted_values = []
        for ind, vals in actual_values.items():
            if isinstance(vals, list) and len(vals) > 0:
                avg = sum(vals) / len(vals)
                formatted_values.append({
                    'indicator': ind,
                    'average': f"{avg:.2f}",
                    'count': len(vals),
                    'val_list': [f"{v:.2f}" for v in vals]
                })
        p['_formatted_values'] = formatted_values

    # 生成图表
    chart_paths = {}
    if output_dir is not None:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # 生成悖论热力图
        heatmap_path = output_path / 'paradox_heatmap.png'
        plot_paradox_heatmap(sorted_paradoxes, heatmap_path)
        chart_paths['heatmap'] = 'paradox_heatmap.png'

        # 生成风险分布饼图
        dist_path = output_path / 'risk_distribution.png'
        plot_risk_distribution(sorted_paradoxes, dist_path)
        chart_paths['distribution'] = 'risk_distribution.png'

        # 如果有原始数据，生成趋势对比图
        if df is not None and not df.empty:
            # 选取前两个悖论指标对进行趋势展示
            if sorted_paradoxes:
                first_pair = sorted_paradoxes[0].get('indicator_pair', ())
                if isinstance(first_pair, tuple) and len(first_pair) == 2:
                    trends_path = output_path / 'indicator_trends.png'
                    plot_indicator_trends(df, list(first_pair), trends_path)
                    chart_paths['trends'] = 'indicator_trends.png'

    # 渲染模板
    return template.render(
        paradoxes=sorted_paradoxes,
        stats=stats,
        metadata=metadata or {},
        generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        severity_colors=severity_colors,
        chart_paths=chart_paths
    )


def save_markdown_report(
    content: str,
    output_path: str | Path
) -> None:
    """
    保存 Markdown 报告到文件

    Args:
        content: Markdown 内容
        output_path: 输出文件路径
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def save_html_report(
    content: str,
    output_path: str | Path
) -> None:
    """
    保存 HTML 报告到文件

    Args:
        content: HTML 内容
        output_path: 输出文件路径
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


# 内置默认 HTML 模板（当模板文件不存在时使用）
_DEFAULT_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ metadata.get('title', '质控指标悖论分析报告') }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; line-height: 1.6; color: #333; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .header { background: linear-gradient(135deg, #1e3a5f 0%, #2d5a87 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 20px; }
        .header h1 { font-size: 28px; margin-bottom: 10px; }
        .header .meta { opacity: 0.9; font-size: 14px; }
        .card { background: white; border-radius: 10px; padding: 20px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .card h2 { color: #1e3a5f; border-bottom: 2px solid #2d5a87; padding-bottom: 10px; margin-bottom: 15px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; }
        .stat-item { text-align: center; padding: 15px; border-radius: 8px; }
        .stat-value { font-size: 32px; font-weight: bold; }
        .stat-label { font-size: 14px; color: #666; }
        .stat-critical { background: #fef2f2; }
        .stat-critical .stat-value { color: #dc2626; }
        .stat-high { background: #fff7ed; }
        .stat-high .stat-value { color: #ea580c; }
        .stat-medium { background: #fefce8; }
        .stat-medium .stat-value { color: #ca8a04; }
        .stat-low { background: #f0fdf4; }
        .stat-low .stat-value { color: #16a34a; }
        .stat-info { background: #f9fafb; }
        .stat-info .stat-value { color: #6b7280; }
        .paradox-list { list-style: none; }
        .paradox-item { border-left: 4px solid; padding: 15px 20px; margin-bottom: 15px; background: #fafafa; border-radius: 0 8px 8px 0; }
        .paradox-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .paradox-title { font-size: 18px; font-weight: 600; }
        .severity-badge { padding: 4px 12px; border-radius: 20px; color: white; font-size: 12px; font-weight: 600; }
        .paradox-meta { font-size: 14px; color: #666; margin-bottom: 10px; }
        .paradox-desc { background: white; padding: 10px; border-radius: 5px; margin-top: 10px; }
        .values-table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        .values-table th, .values-table td { padding: 8px; text-align: left; border-bottom: 1px solid #eee; }
        .values-table th { background: #f5f5f5; font-weight: 600; }
        .footer { text-align: center; color: #999; font-size: 12px; padding: 20px; }
        .no-paradox { text-align: center; padding: 40px; color: #16a34a; font-size: 18px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{{ metadata.get('title', '质控指标悖论分析报告') }}</h1>
            <div class="meta">
                <div>{{ metadata.get('hospital_name', '未知医院') }}</div>
                <div>分析期间: {{ metadata.get('analysis_period', '未知') }}</div>
                <div>生成时间: {{ generated_at }}</div>
            </div>
        </div>

        <div class="card">
            <h2>执行摘要</h2>
            <div class="stats-grid">
                <div class="stat-item stat-critical">
                    <div class="stat-value">{{ stats.by_severity.critical }}</div>
                    <div class="stat-label">严重</div>
                </div>
                <div class="stat-item stat-high">
                    <div class="stat-value">{{ stats.by_severity.high }}</div>
                    <div class="stat-label">高</div>
                </div>
                <div class="stat-item stat-medium">
                    <div class="stat-value">{{ stats.by_severity.medium }}</div>
                    <div class="stat-label">中</div>
                </div>
                <div class="stat-item stat-low">
                    <div class="stat-value">{{ stats.by_severity.low }}</div>
                    <div class="stat-label">低</div>
                </div>
                <div class="stat-item stat-info">
                    <div class="stat-value">{{ stats.total_count }}</div>
                    <div class="stat-label">总计</div>
                </div>
            </div>
        </div>

        <div class="card">
            <h2>悖论详情</h2>
            {% if not paradoxes %}
                <div class="no-paradox">✓ 未检测到悖论</div>
            {% else %}
                <ul class="paradox-list">
                {% for p in paradoxes %}
                    <li class="paradox-item" style="border-left-color: {{ p._severity_color }};">
                        <div class="paradox-header">
                            <span class="paradox-title">{{ p.indicator_pair[0] }} ↔ {{ p.indicator_pair[1] }}</span>
                            <span class="severity-badge" style="background: {{ p._severity_color }};">
                                {{ p._severity_label }} ({{ p.severity }}分)
                            </span>
                        </div>
                        <div class="paradox-meta">
                            类型: <strong>{{ p.relation_type }}</strong> |
                            可疑周期: {{ p.periods|join(', ') if p.periods else '无' }}
                        </div>
                        {% if p.description %}
                        <div class="paradox-desc">{{ p.description }}</div>
                        {% endif %}
                        {% if p._formatted_values %}
                        <table class="values-table">
                            <thead>
                                <tr>
                                    <th>指标</th>
                                    <th>平均值</th>
                                    <th>周期数</th>
                                    <th>各周期值</th>
                                </tr>
                            </thead>
                            <tbody>
                            {% for v in p._formatted_values %}
                                <tr>
                                    <td>{{ v.indicator }}</td>
                                    <td>{{ v.average }}</td>
                                    <td>{{ v.count }}</td>
                                    <td>{{ v.val_list|join(', ') }}</td>
                                </tr>
                            {% endfor %}
                            </tbody>
                        </table>
                        {% endif %}
                    </li>
                {% endfor %}
                </ul>
            {% endif %}
        </div>

        <div class="footer">
            <p>本报告由质控指标悖论扫描器自动生成</p>
        </div>
    </div>
</body>
</html>"""
