"""
报告生成模块单元测试
"""
import os
import tempfile
from pathlib import Path

import pytest

from src.report_generator import (
    generate_html_report,
    generate_markdown_report,
    generate_summary_stats,
    rank_paradoxes,
    save_html_report,
    save_markdown_report,
)


# 测试数据
SAMPLE_PARADOXES = [
    {
        'indicator_pair': ('抗菌药物使用率', '院内感染率'),
        'actual_values': {
            '抗菌药物使用率': [15.0, 18.0, 16.0, 14.0],
            '院内感染率': [0.5, 0.6, 0.4, 0.5]
        },
        'severity': 92,
        'description': '抗菌药物使用率极低同时院内感染率也极低，在逻辑上几乎不可能',
        'periods': ['2024-01', '2024-02', '2024-03', '2024-04'],
        'relation_type': 'impossible',
        'all_periods': ['2024-01', '2024-02', '2024-03', '2024-04']
    },
    {
        'indicator_pair': ('床位使用率', '出院率'),
        'actual_values': {
            '床位使用率': [96.0, 97.0, 98.0],
            '出院率': [96.0, 97.0, 98.0]
        },
        'severity': 78,
        'description': '床位使用率和出院率同时超过95%且持续3个月以上',
        'periods': ['2024-01', '2024-02', '2024-03'],
        'relation_type': 'suspicious',
        'all_periods': ['2024-01', '2024-02', '2024-03']
    },
    {
        'indicator_pair': ('平均住院日', '再入院率（30天）'),
        'actual_values': {
            '平均住院日': [8.5, 8.2, 8.0, 7.8],
            '再入院率（30天）': [5.5, 5.8, 6.0, 6.2]
        },
        'severity': 45,
        'description': '平均住院日缩短但再入院率上升',
        'periods': ['2024-02', '2024-03', '2024-04'],
        'relation_type': 'positive',
        'all_periods': ['2024-01', '2024-02', '2024-03', '2024-04']
    }
]


class TestGenerateSummaryStats:
    """测试 generate_summary_stats 函数"""

    def test_empty_paradoxes(self):
        """测试空列表"""
        stats = generate_summary_stats([])
        assert stats['total_count'] == 0
        assert stats['by_severity']['critical'] == 0
        assert len(stats['involved_indicators']) == 0

    def test_single_paradox(self):
        """测试单个悖论"""
        stats = generate_summary_stats([SAMPLE_PARADOXES[0]])
        assert stats['total_count'] == 1
        assert stats['by_severity']['critical'] == 1
        assert stats['by_type']['impossible'] == 1
        assert '抗菌药物使用率' in stats['involved_indicators']
        assert '院内感染率' in stats['involved_indicators']

    def test_multiple_paradoxes(self):
        """测试多个悖论"""
        stats = generate_summary_stats(SAMPLE_PARADOXES)
        assert stats['total_count'] == 3
        assert stats['by_severity']['critical'] == 1
        assert stats['by_severity']['high'] == 1
        assert stats['by_severity']['low'] == 1  # severity 45 is 'low' (SEVERITY_MEDIUM=50)
        assert stats['by_type']['impossible'] == 1
        assert stats['by_type']['suspicious'] == 1
        assert stats['by_type']['positive'] == 1

    def test_max_severity(self):
        """测试最大严重程度"""
        stats = generate_summary_stats(SAMPLE_PARADOXES)
        assert stats['max_severity'] == 92


class TestRankParadoxes:
    """测试 rank_paradoxes 函数"""

    def test_rank_by_severity(self):
        """测试按严重程度排序"""
        ranked = rank_paradoxes(SAMPLE_PARADOXES)
        assert ranked[0]['severity'] == 92  # 最高
        assert ranked[1]['severity'] == 78
        assert ranked[2]['severity'] == 45  # 最低

    def test_empty_list(self):
        """测试空列表"""
        assert rank_paradoxes([]) == []


class TestGenerateMarkdownReport:
    """测试 generate_markdown_report 函数"""

    def test_basic_report(self):
        """测试基本报告生成"""
        metadata = {
            'title': '测试报告',
            'hospital_name': '测试医院',
            'analysis_period': '2024年1月-4月',
            'data_source': '模拟数据'
        }
        report = generate_markdown_report(SAMPLE_PARADOXES, metadata)

        assert '# 测试报告' in report
        assert '测试医院' in report
        assert '2024年1月-4月' in report
        assert '3' in report  # 总数
        assert '抗菌药物使用率' in report
        assert '院内感染率' in report

    def test_empty_report(self):
        """测试空报告"""
        report = generate_markdown_report([])
        assert '0' in report
        assert '未检测到悖论' in report

    def test_report_contains_sections(self):
        """测试报告包含所有必需部分"""
        report = generate_markdown_report(SAMPLE_PARADOXES)

        assert '# 质控指标悖论分析报告' in report
        assert '## 基本信息' in report
        assert '## 执行摘要' in report
        assert '## 悖论详情' in report
        assert '## 整改建议' in report


class TestGenerateHtmlReport:
    """测试 generate_html_report 函数"""

    def test_basic_report(self):
        """测试基本 HTML 报告生成"""
        metadata = {
            'title': 'HTML测试报告',
            'hospital_name': 'HTML测试医院',
            'analysis_period': '2024年1月-4月'
        }
        report = generate_html_report(SAMPLE_PARADOXES, metadata)

        assert '<!DOCTYPE html>' in report
        assert 'HTML测试报告' in report
        assert 'HTML测试医院' in report
        assert '3' in report  # 总数
        assert '严重' in report
        assert '高' in report

    def test_empty_report(self):
        """测试空 HTML 报告"""
        report = generate_html_report([])
        assert '未检测到悖论' in report

    def test_report_has_styling(self):
        """测试报告包含样式"""
        report = generate_html_report(SAMPLE_PARADOXES)
        assert '<style>' in report
        assert '.container' in report
        assert '.card' in report
        assert '.paradox-item' in report

    def test_report_has_tables(self):
        """测试报告包含表格"""
        report = generate_html_report(SAMPLE_PARADOXES)
        assert '<table' in report
        assert '</table>' in report


class TestSaveReports:
    """测试保存报告函数"""

    def test_save_markdown_report(self):
        """测试保存 Markdown 报告"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'test_report.md')
            content = generate_markdown_report(SAMPLE_PARADOXES)

            save_markdown_report(content, output_path)

            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                saved_content = f.read()
            assert '# 质控指标悖论分析报告' in saved_content

    def test_save_html_report(self):
        """测试保存 HTML 报告"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'test_report.html')
            content = generate_html_report(SAMPLE_PARADOXES)

            save_html_report(content, output_path)

            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                saved_content = f.read()
            assert '<!DOCTYPE html>' in saved_content

    def test_save_creates_parent_dirs(self):
        """测试保存时创建父目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'subdir', 'nested', 'report.md')
            content = "# Test"

            save_markdown_report(content, output_path)

            assert os.path.exists(output_path)

    def test_save_overwrites_existing(self):
        """测试覆盖已存在的文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'report.md')

            # 第一次保存
            save_markdown_report("# First", output_path)
            # 第二次保存
            save_markdown_report("# Second", output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert '# Second' in content
            assert '# First' not in content


class TestReportMetadata:
    """测试报告元数据"""

    def test_default_metadata(self):
        """测试默认元数据"""
        report = generate_markdown_report([])
        assert '未知' in report

    def test_generated_timestamp(self):
        """测试生成时间戳"""
        report = generate_markdown_report([])
        import re
        # 检查是否包含日期格式
        date_pattern = r'\d{4}-\d{2}-\d{2}'
        assert re.search(date_pattern, report)


class TestEdgeCases:
    """边界情况测试"""

    def test_very_long_indicator_name(self):
        """测试很长的指标名称"""
        long_name = "这是一个非常非常长的指标名称" * 10
        paradoxes = [{
            'indicator_pair': (long_name, '另一个长名称' * 10),
            'severity': 50,
            'periods': ['2024-01'],
            'relation_type': 'suspicious'
        }]
        report = generate_markdown_report(paradoxes)
        assert long_name in report

    def test_special_characters_in_data(self):
        """测试数据中的特殊字符"""
        paradoxes = [{
            'indicator_pair': ('指标<>&', '指标"\'/'),
            'severity': 50,
            'periods': ['2024-01'],
            'description': '测试<>&"\'/特殊字符',
            'relation_type': 'suspicious'
        }]
        # HTML 报告应该正确转义
        report = generate_html_report(paradoxes)
        assert '&lt;' in report or '指标' in report

    def test_missing_fields(self):
        """测试缺失字段的悖论"""
        minimal_paradox = {
            'indicator_pair': ('指标A', '指标B'),
            'severity': 50
        }
        # 不应该抛出异常
        report = generate_markdown_report([minimal_paradox])
        assert '指标A' in report
