"""
数据读取模块 - 支持从 CSV 和 Excel 文件读取质控指标时序数据
"""
import pandas as pd
from pathlib import Path
from typing import Any, Optional


def read_csv(filepath: str) -> pd.DataFrame:
    """
    使用 pandas 读取 CSV 文件

    Args:
        filepath: CSV 文件路径

    Returns:
        DataFrame 对象
    """
    # 尝试多种编码
    encodings = ['utf-8', 'gbk', 'gb2312', 'latin1']
    for encoding in encodings:
        try:
            return pd.read_csv(filepath, encoding=encoding)  # type: ignore[return-value]
        except UnicodeDecodeError:
            continue
    # 最后尝试不指定编码，让 pandas 处理
    return pd.read_csv(filepath, encoding='utf-8', errors='ignore')  # type: ignore[return-value]


def read_excel(filepath: str, sheet_name: Optional[str | int] = 0) -> pd.DataFrame:
    """
    使用 pandas 读取 Excel 文件（.xlsx），支持多 sheet

    Args:
        filepath: Excel 文件路径
        sheet_name: sheet 名称，默认为 0（读取第一个 sheet）
                   如果指定 sheet 名称，则只读取该 sheet
                   如果为 None，读取所有 sheet 返回字典

    Returns:
        DataFrame 对象（单 sheet）或 字典（多 sheet）
    """
    if sheet_name is not None:
        return pd.read_excel(filepath, sheet_name=sheet_name)  # type: ignore[return-value]
    else:
        # 读取所有 sheet，返回字典
        return pd.read_excel(filepath, sheet_name=None)  # type: ignore[return-value]


def standardize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    将不同格式的数据标准化为统一格式

    统一格式 columns:
    - indicator_name: 指标名称
    - period: 时间周期（如 2024-01）
    - value: 指标值
    - unit: 单位（如 %、天、次）
    - department: 科室/部门（可选）

    Args:
        df: 原始 DataFrame

    Returns:
        标准化后的 DataFrame
    """
    result = df.copy()

    # 定义可能的列名映射
    indicator_mappings = {
        'indicator_name': ['indicator_name', 'indicator', 'name', '指标名称', '指标'],
        'period': ['period', 'time', 'date', 'month', 'year', '时间', '月份', '日期', '统计周期'],
        'value': ['value', 'val', 'result', '数值', '值'],
        'unit': ['unit', 'u', '单位'],
        'department': ['department', 'dept', '科室', '部门', '科室名称'],
    }

    # 标准化 indicator_name 列
    for target_col, possible_cols in indicator_mappings.items():
        if target_col not in result.columns:
            for col in possible_cols:
                if col in result.columns:
                    result.rename(columns={col: target_col}, inplace=True)
                    break

    # 确保必需列存在
    required_cols = ['indicator_name', 'period', 'value']
    for col in required_cols:
        if col not in result.columns:
            raise ValueError(f"缺少必需列: {col}")

    # 转换 value 列为数值类型
    result['value'] = pd.to_numeric(result['value'], errors='coerce')

    # 确保 period 为字符串格式
    result['period'] = result['period'].astype(str)

    # 如果没有 unit 列，添加默认值
    if 'unit' not in result.columns:
        result['unit'] = ''

    # 如果没有 department 列，添加默认值
    if 'department' not in result.columns:
        result['department'] = '全院'

    return result


def validate_data(
    df: pd.DataFrame,
    known_indicators: Optional[list[str]] = None,
    skip_value_range_check: bool = False
) -> dict[str, Any]:
    """
    检查数据完整性

    检查项:
    - 是否有缺失指标名/时间/值
    - 值是否在合理范围（百分比类指标应在 0-100 之间）
    - 指标名称是否为已知指标（如果提供了 known_indicators）

    Args:
        df: 标准化后的 DataFrame
        known_indicators: 可选的已知指标名称列表，用于检查数据中的指标是否为已知指标
        skip_value_range_check: 是否跳过值范围检查（用于非标准数据格式）

    Returns:
        包含验证结果的字典:
        {
            'valid': bool,
            'errors': list[str],
            'warnings': list[str],
            'stats': dict
        }
    """
    errors = []
    warnings = []
    stats = {
        'total_rows': len(df),
        'missing_indicator_name': int(df['indicator_name'].isna().sum()),
        'missing_period': int(df['period'].isna().sum()),
        'missing_value': int(df['value'].isna().sum()),
        'unique_indicators': df['indicator_name'].nunique(),
        'unique_periods': df['period'].nunique(),
    }

    # 检查缺失值
    if stats['missing_indicator_name'] > 0:
        errors.append(f"发现 {stats['missing_indicator_name']} 行缺失指标名称")

    if stats['missing_period'] > 0:
        errors.append(f"发现 {stats['missing_period']} 行缺失时间周期")

    if stats['missing_value'] > 0:
        errors.append(f"发现 {stats['missing_value']} 行缺失指标值")

    # 检查未知指标名称
    if known_indicators is not None:
        data_indicators = set(df['indicator_name'].dropna().unique())
        known_set = set(known_indicators)
        unknown_indicators = data_indicators - known_set
        if unknown_indicators:
            # 只警告，不作为错误，因为可能数据中有知识库未收录的指标
            warnings.append(
                f"发现 {len(unknown_indicators)} 个未知指标（知识库中无相关规则）: "
                f"{', '.join(sorted(unknown_indicators))}"
            )

    # 检查值是否在合理范围（百分比类指标应在 0-100 之间）
    if not skip_value_range_check:
        percentage_indicators = ['使用率', '率', '%', 'proportion', 'rate']
        for idx, row in df.iterrows():
            if pd.notna(row['value']):
                # 检查是否是百分比类指标
                is_percentage = any(p in str(row.get('indicator_name', '')) for p in percentage_indicators)
                if is_percentage and (row['value'] < 0 or row['value'] > 100):
                    warnings.append(f"指标 '{row['indicator_name']}' 的值 {row['value']} 超出 0-100 范围")

    # 检查是否为空数据集
    if stats['total_rows'] == 0:
        errors.append("数据集为空")

    valid = len(errors) == 0

    return {
        'valid': valid,
        'errors': errors,
        'warnings': warnings,
        'stats': stats
    }


def load_data(filepath: str, sheet_name: Optional[str | int] = 0) -> pd.DataFrame:
    """
    便捷函数：自动识别文件类型并加载数据

    Args:
        filepath: 文件路径（CSV 或 Excel）
        sheet_name: Excel sheet 名称或索引（仅对 Excel 有效），默认为 0（第一个 sheet）

    Returns:
        标准化后的 DataFrame
    """
    path = Path(filepath)
    suffix = path.suffix.lower()

    if suffix == '.csv':
        df = read_csv(filepath)
    elif suffix in ['.xlsx', '.xls']:
        df = read_excel(filepath, sheet_name)
        # read_excel 可能返回字典（当 sheet_name=None 时）或 DataFrame
        if isinstance(df, dict):
            # 取第一个 sheet
            df = list(df.values())[0]
    else:
        raise ValueError(f"不支持的文件格式: {suffix}，仅支持 CSV 和 Excel")

    return standardize_dataframe(df)
