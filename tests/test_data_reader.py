"""
数据读取模块单元测试
"""
import pytest
import pandas as pd
import os
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from data_reader import (
    read_csv,
    read_excel,
    standardize_dataframe,
    validate_data,
    load_data
)


class TestReadCSV:
    """测试 read_csv 函数"""

    def test_read_csv_normal(self, tmp_path):
        """测试正常 CSV 文件读取"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("indicator_name,period,value,unit\n抗菌药物使用率,2024-01,45.5,%\n院内感染率,2024-01,2.1,%")

        df = read_csv(str(csv_file))
        assert len(df) == 2
        assert 'indicator_name' in df.columns

    def test_read_csv_missing_file(self):
        """测试读取不存在的文件"""
        with pytest.raises(FileNotFoundError):
            read_csv("nonexistent_file.csv")


class TestReadExcel:
    """测试 read_excel 函数"""

    def test_read_excel_normal(self, tmp_path):
        """测试正常 Excel 文件读取"""
        excel_file = tmp_path / "test.xlsx"
        df_original = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [45.5, 2.1],
            'unit': ['%', '%']
        })
        df_original.to_excel(excel_file, index=False)

        df = read_excel(str(excel_file), sheet_name=0)
        assert len(df) == 2
        assert 'indicator_name' in df.columns


class TestStandardizeDataframe:
    """测试 standardize_dataframe 函数"""

    def test_standardize_columns(self):
        """测试列名标准化"""
        df = pd.DataFrame({
            'indicator': ['抗菌药物使用率', '院内感染率'],
            'time': ['2024-01', '2024-01'],
            'val': [45.5, 2.1],
            'u': ['%', '%'],
            'dept': ['内科', '内科']
        })

        result = standardize_dataframe(df)
        assert 'indicator_name' in result.columns
        assert 'period' in result.columns
        assert 'value' in result.columns
        assert 'unit' in result.columns
        assert 'department' in result.columns

    def test_standardize_adds_defaults(self):
        """测试添加默认值"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率'],
            'period': ['2024-01'],
            'value': [45.5]
        })

        result = standardize_dataframe(df)
        assert result['unit'].iloc[0] == ''
        assert result['department'].iloc[0] == '全院'

    def test_standardize_missing_required_column(self):
        """测试缺少必需列"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率'],
            # 缺少 period 和 value
        })

        with pytest.raises(ValueError, match="缺少必需列"):
            standardize_dataframe(df)

    def test_value_to_numeric(self):
        """测试值转换为数值类型"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率'],
            'period': ['2024-01'],
            'value': ['45.5']  # 字符串
        })

        result = standardize_dataframe(df)
        assert pd.api.types.is_numeric_dtype(result['value'])


class TestValidateData:
    """测试 validate_data 函数"""

    def test_validate_valid_data(self):
        """测试有效数据验证"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [45.5, 2.1],
            'unit': ['%', '%'],
            'department': ['全院', '全院']
        })

        result = validate_data(df)
        assert result['valid'] is True
        assert len(result['errors']) == 0

    def test_validate_missing_indicator_name(self):
        """测试缺失指标名称"""
        df = pd.DataFrame({
            'indicator_name': [None, '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [45.5, 2.1],
            'unit': ['%', '%'],
            'department': ['全院', '全院']
        })

        result = validate_data(df)
        assert result['valid'] is False
        assert any('缺失指标名称' in e for e in result['errors'])

    def test_validate_missing_period(self):
        """测试缺失时间周期"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': [None, '2024-01'],
            'value': [45.5, 2.1],
            'unit': ['%', '%'],
            'department': ['全院', '全院']
        })

        result = validate_data(df)
        assert result['valid'] is False
        assert any('缺失时间周期' in e for e in result['errors'])

    def test_validate_missing_value(self):
        """测试缺失指标值"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [None, 2.1],
            'unit': ['%', '%'],
            'department': ['全院', '全院']
        })

        result = validate_data(df)
        assert result['valid'] is False
        assert any('缺失指标值' in e for e in result['errors'])

    def test_validate_empty_dataframe(self):
        """测试空数据集"""
        df = pd.DataFrame({
            'indicator_name': [],
            'period': [],
            'value': []
        })

        result = validate_data(df)
        assert result['valid'] is False
        assert any('空' in e for e in result['errors'])

    def test_validate_stats(self):
        """测试统计信息"""
        df = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '院内感染率', '平均住院日'],
            'period': ['2024-01', '2024-01', '2024-01'],
            'value': [45.5, 2.1, 7.2],
            'unit': ['%', '%', '天'],
            'department': ['全院', '全院', '全院']
        })

        result = validate_data(df)
        assert result['stats']['total_rows'] == 3
        assert result['stats']['unique_indicators'] == 3
        assert result['stats']['unique_periods'] == 1


class TestLoadData:
    """测试 load_data 便捷函数"""

    def test_load_csv(self, tmp_path):
        """测试加载 CSV 文件"""
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("indicator_name,period,value,unit\n抗菌药物使用率,2024-01,45.5,%")

        df = load_data(str(csv_file))
        assert 'indicator_name' in df.columns
        assert 'period' in df.columns
        assert 'value' in df.columns

    def test_load_excel(self, tmp_path):
        """测试加载 Excel 文件"""
        excel_file = tmp_path / "test.xlsx"
        df_original = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率'],
            'period': ['2024-01'],
            'value': [45.5],
            'unit': ['%']
        })
        df_original.to_excel(excel_file, index=False)

        df = load_data(str(excel_file))
        assert 'indicator_name' in df.columns

    def test_load_unsupported_format(self):
        """测试不支持的文件格式"""
        with pytest.raises(ValueError, match="不支持的文件格式"):
            load_data("test.txt")
