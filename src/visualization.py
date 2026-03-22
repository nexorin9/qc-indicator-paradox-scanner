"""
可视化模块 - 生成悖论热力图、指标趋势对比图、风险分布图
"""
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Any

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


def plot_paradox_heatmap(paradoxes: list[dict[str, Any]], output_path: str | Path) -> None:
    """
    生成悖论严重程度热力图

    Args:
        paradoxes: 悖论列表
        output_path: 输出图片路径
    """
    if not paradoxes:
        # 创建空图
        fig, ax = plt.subplots(figsize=(8, 6))
        ax.text(0.5, 0.5, '无悖论数据', ha='center', va='center', fontsize=16)
        ax.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    # 构建热力图数据矩阵
    # 收集所有指标和时间周期
    all_indicators = set()
    all_periods = set()
    for p in paradoxes:
        pair = p.get('indicator_pair', ())
        if isinstance(pair, tuple) and len(pair) == 2:
            all_indicators.add(pair[0])
            all_indicators.add(pair[1])
        periods = p.get('periods', [])
        all_periods.update(periods)

    if not all_indicators or not all_periods:
        fig, ax = plt.subplots(figsize=(8, 6))
        ax.text(0.5, 0.5, '数据不足', ha='center', va='center', fontsize=16)
        ax.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    indicators = sorted(all_indicators)
    periods = sorted(all_periods)

    # 创建指标-周期严重程度矩阵
    matrix = np.full((len(indicators), len(periods)), np.nan)

    for p in paradoxes:
        severity = p.get('severity', 0)
        pair = p.get('indicator_pair', ())
        if not isinstance(pair, tuple) or len(pair) != 2:
            continue
        p_periods = p.get('periods', [])
        for period in p_periods:
            if period in periods:
                for i, ind in enumerate(indicators):
                    if ind == pair[0] or ind == pair[1]:
                        idx = periods.index(period)
                        if np.isnan(matrix[i, idx]):
                            matrix[i, idx] = severity
                        else:
                            matrix[i, idx] = max(matrix[i, idx], severity)

    # 绘制热力图
    fig, ax = plt.subplots(figsize=(max(10, len(periods) * 1.5), max(6, len(indicators) * 0.8)))

    # 使用掩码数组处理 NaN
    masked_matrix = np.ma.masked_invalid(matrix)

    # 颜色映射：绿->黄->红
    cmap = plt.cm.YlOrRd
    im = ax.imshow(masked_matrix, cmap=cmap, aspect='auto', vmin=0, vmax=100)

    # 设置坐标轴
    ax.set_xticks(np.arange(len(periods)))
    ax.set_yticks(np.arange(len(indicators)))
    ax.set_xticklabels(periods, rotation=45, ha='right', fontsize=10)
    ax.set_yticklabels(indicators, fontsize=10)

    # 添加颜色条
    cbar = plt.colorbar(im, ax=ax, shrink=0.8)
    cbar.set_label('严重程度', fontsize=12)

    # 在每个格子中显示数值
    for i in range(len(indicators)):
        for j in range(len(periods)):
            val = matrix[i, j]
            if not np.isnan(val):
                text_color = 'white' if val > 60 else 'black'
                ax.text(j, i, f'{int(val)}', ha='center', va='center',
                        color=text_color, fontsize=9)

    ax.set_title('悖论严重程度热力图', fontsize=14, fontweight='bold', pad=10)
    ax.set_xlabel('时间周期', fontsize=12)
    ax.set_ylabel('指标', fontsize=12)

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


def plot_indicator_trends(
    df: pd.DataFrame,
    indicators: list[str],
    output_path: str | Path
) -> None:
    """
    生成指定指标对的时间趋势对比图（双Y轴）

    Args:
        df: 标准化后的 DataFrame
        indicators: 要对比的指标名称列表（支持2个或更多）
        output_path: 输出图片路径
    """
    if len(indicators) < 2:
        fig, ax = plt.subplots(figsize=(8, 6))
        ax.text(0.5, 0.5, '需要至少2个指标进行对比', ha='center', va='center', fontsize=14)
        ax.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    # 获取指标数据
    plot_indicators = indicators[:2]  # 只取前两个指标做双Y轴
    colors = ['#2d5a87', '#dc2626', '#16a34a', '#ca8a04']

    fig, ax1 = plt.subplots(figsize=(12, 6))

    # 第一个指标
    ind1 = plot_indicators[0]
    data1 = df[df['indicator_name'] == ind1].sort_values('period')
    if data1.empty:
        ax1.text(0.5, 0.5, f'未找到指标: {ind1}', ha='center', va='center', fontsize=14)
        ax1.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    periods = data1['period'].tolist()
    values1 = data1['value'].tolist()

    ax1.set_xlabel('时间周期', fontsize=12)
    ax1.set_ylabel(ind1, color=colors[0], fontsize=12)
    line1, = ax1.plot(periods, values1, color=colors[0], marker='o', linewidth=2, label=ind1)
    ax1.tick_params(axis='y', labelcolor=colors[0])
    ax1.grid(True, alpha=0.3)

    # 第二个指标 - 双Y轴
    ind2 = plot_indicators[1]
    data2 = df[df['indicator_name'] == ind2].sort_values('period')

    if not data2.empty:
        ax2 = ax1.twinx()
        values2 = data2['value'].tolist()

        ax2.set_ylabel(ind2, color=colors[1], fontsize=12)
        line2, = ax2.plot(periods, values2, color=colors[1], marker='s', linewidth=2, linestyle='--', label=ind2)
        ax2.tick_params(axis='y', labelcolor=colors[1])

    # 旋转x轴标签
    plt.xticks(rotation=45, ha='right')

    # 图例
    lines = [line1]
    labels = [ind1]
    if not data2.empty:
        lines.append(line2)
        labels.append(ind2)

    ax1.legend(lines, labels, loc='upper left', fontsize=10)

    plt.title(f'指标趋势对比: {ind1} vs {ind2}', fontsize=14, fontweight='bold', pad=10)
    plt.tight_layout()

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


def plot_risk_distribution(paradoxes: list[dict[str, Any]], output_path: str | Path) -> None:
    """
    生成悖论风险等级分布饼图

    Args:
        paradoxes: 悖论列表
        output_path: 输出图片路径
    """
    if not paradoxes:
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.text(0.5, 0.5, '无悖论数据', ha='center', va='center', fontsize=16)
        ax.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    # 统计各风险等级数量
    from .rule_engine import get_severity_level

    severity_counts = {
        'critical': 0,
        'high': 0,
        'medium': 0,
        'low': 0,
        'info': 0
    }

    for p in paradoxes:
        severity = p.get('severity', 0)
        level = get_severity_level(severity)
        severity_counts[level] += 1

    # 过滤掉数量为0的等级
    labels = []
    sizes = []
    colors = []
    color_map = {
        'critical': '#dc2626',
        'high': '#ea580c',
        'medium': '#ca8a04',
        'low': '#16a34a',
        'info': '#6b7280'
    }
    label_map = {
        'critical': '严重',
        'high': '高',
        'medium': '中',
        'low': '低',
        'info': '信息'
    }

    for level, count in severity_counts.items():
        if count > 0:
            labels.append(f'{label_map[level]} ({count})')
            sizes.append(count)
            colors.append(color_map[level])

    if not sizes:
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.text(0.5, 0.5, '无有效数据', ha='center', va='center', fontsize=16)
        ax.axis('off')
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        return

    # 绘制饼图
    fig, ax = plt.subplots(figsize=(10, 8))

    # 突出显示严重等级
    explode = [0.05 if c == '#dc2626' else 0 for c in colors]

    wedges, texts, autotexts = ax.pie(
        sizes,
        explode=explode,
        labels=labels,
        colors=colors,
        autopct='%1.1f%%',
        startangle=90,
        textprops={'fontsize': 12}
    )

    # 设置百分比文字颜色
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontweight('bold')

    # 添加标题
    ax.set_title('悖论风险等级分布', fontsize=14, fontweight='bold', pad=20)

    # 添加图例
    legend_patches = [
        mpatches.Patch(color=color_map[level], label=f'{label_map[level]}: {severity_counts[level]}个')
        for level in severity_counts if severity_counts[level] > 0
    ]
    ax.legend(handles=legend_patches, loc='lower right', fontsize=10)

    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


def get_chart_paths(output_dir: str | Path) -> dict[str, Path]:
    """
    获取图表文件的路径字典

    Args:
        output_dir: 输出目录

    Returns:
        包含各图表路径的字典
    """
    output_path = Path(output_dir)
    return {
        'heatmap': output_path / 'paradox_heatmap.png',
        'trends': output_path / 'indicator_trends.png',
        'distribution': output_path / 'risk_distribution.png'
    }
