"""
可视化模块测试
"""
import os
import tempfile
from pathlib import Path

import pytest
import pandas as pd

from src.visualization import (
    plot_paradox_heatmap,
    plot_indicator_trends,
    plot_risk_distribution,
    get_chart_paths
)


class TestPlotParadoxHeatmap:
    """测试悖论热力图生成"""

    def test_empty_paradoxes(self):
        """测试空悖论列表"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'heatmap.png'
            plot_paradox_heatmap([], output_path)
            assert output_path.exists()

    def test_with_valid_paradoxes(self):
        """测试有效悖论数据"""
        paradoxes = [
            {
                'indicator_pair': ('抗菌药物使用率', '院内感染率'),
                'severity': 85,
                'periods': ['2024-01', '2024-02'],
                'actual_values': {
                    '抗菌药物使用率': [15.0, 18.0],
                    '院内感染率': [0.5, 0.6]
                }
            },
            {
                'indicator_pair': ('床位使用率', '出院率'),
                'severity': 72,
                'periods': ['2024-01', '2024-02'],
                'actual_values': {
                    '床位使用率': [96.0, 97.0],
                    '出院率': [96.5, 97.5]
                }
            }
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'heatmap.png'
            plot_paradox_heatmap(paradoxes, output_path)
            assert output_path.exists()
            # 验证文件大小大于0
            assert output_path.stat().st_size > 0


class TestPlotIndicatorTrends:
    """测试指标趋势对比图"""

    def test_empty_indicators(self):
        """测试空指标列表"""
        df = pd.DataFrame(columns=['indicator_name', 'period', 'value'])

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'trends.png'
            plot_indicator_trends(df, [], output_path)
            assert output_path.exists()

    def test_single_indicator(self):
        """测试单个指标"""
        df = pd.DataFrame(columns=['indicator_name', 'period', 'value'])

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'trends.png'
            plot_indicator_trends(df, ['抗菌药物使用率'], output_path)
            assert output_path.exists()

    def test_with_valid_data(self):
        """测试有效数据"""
        df = pd.DataFrame({
            'indicator_name': [
                '抗菌药物使用率', '抗菌药物使用率', '抗菌药物使用率',
                '院内感染率', '院内感染率', '院内感染率'
            ],
            'period': ['2024-01', '2024-02', '2024-03'] * 2,
            'value': [18.5, 19.2, 20.1, 0.8, 0.9, 1.0],
            'unit': ['%', '%', '%', '%', '%', '%'],
            'department': ['全院', '全院', '全院', '全院', '全院', '全院']
        })

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'trends.png'
            plot_indicator_trends(df, ['抗菌药物使用率', '院内感染率'], output_path)
            assert output_path.exists()
            assert output_path.stat().st_size > 0


class TestPlotRiskDistribution:
    """测试风险分布饼图"""

    def test_empty_paradoxes(self):
        """测试空悖论列表"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'distribution.png'
            plot_risk_distribution([], output_path)
            assert output_path.exists()

    def test_with_valid_paradoxes(self):
        """测试有效悖论数据"""
        paradoxes = [
            {'severity': 95, 'relation_type': 'impossible'},
            {'severity': 85, 'relation_type': 'impossible'},
            {'severity': 65, 'relation_type': 'suspicious'},
            {'severity': 45, 'relation_type': 'suspicious'},
            {'severity': 25, 'relation_type': 'positive'},
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / 'distribution.png'
            plot_risk_distribution(paradoxes, output_path)
            assert output_path.exists()
            assert output_path.stat().st_size > 0


class TestGetChartPaths:
    """测试获取图表路径"""

    def test_returns_correct_paths(self):
        """测试返回正确的路径字典"""
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = get_chart_paths(tmpdir)
            assert 'heatmap' in paths
            assert 'trends' in paths
            assert 'distribution' in paths
            assert paths['heatmap'].name == 'paradox_heatmap.png'
            assert paths['trends'].name == 'indicator_trends.png'
            assert paths['distribution'].name == 'risk_distribution.png'
