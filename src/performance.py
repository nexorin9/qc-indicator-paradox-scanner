"""
性能优化模块
提供并行处理、滑动窗口和性能分析功能
"""
import cProfile
import pstats
import io
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import partial
from typing import Any

import pandas as pd
import numpy as np

from .knowledge_base import KnowledgeBase


def vectorized_detect_impossible_pairs(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    使用 pandas vectorized operations 检测不可能组合

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        悖论列表
    """
    paradoxes = []
    impossible_pairs = kb.get_impossible_pairs()

    if not impossible_pairs:
        return paradoxes

    # 一次性 pivot 数据，减少重复过滤
    # 按 indicator_name 和 period 分组取第一个值
    pivot_df = df.pivot_table(
        index='period',
        columns='indicator_name',
        values='value',
        aggfunc='first'
    )

    available_indicators = set(pivot_df.columns)

    for source, target in impossible_pairs:
        if source not in available_indicators or target not in available_indicators:
            continue

        # Vectorized: 直接从 pivot 表中获取数据
        source_series = pivot_df[source].dropna()
        target_series = pivot_df[target].dropna()

        common_periods = source_series.index.intersection(target_series.index)

        if len(common_periods) == 0:
            continue

        # Vectorized: 计算可疑周期
        s_vals = source_series.loc[common_periods]
        t_vals = target_series.loc[common_periods]

        # 使用向量化条件检测
        if '抗菌药物使用率' in source or '抗菌药物使用率' in target:
            is_suspicious = (s_vals < 20) & (t_vals < 1)
        elif '院内感染率' in source or '院内感染率' in target:
            is_suspicious = (t_vals < 1) & (s_vals < 20)
        else:
            # 通用极低值检测
            is_suspicious = (s_vals < 10) & (t_vals < 10)

        suspicious_periods = common_periods[is_suspicious].tolist()

        if suspicious_periods:
            relation = kb.get_relation_between(source, target)
            desc = relation.get('description', '') if relation else ''
            confidence = relation.get('confidence', 0.8) if relation else 0.8

            # 计算严重程度
            suspicious_count = len(suspicious_periods)
            total_count = len(common_periods)
            severity = _calculate_severity(confidence, suspicious_count, total_count)

            paradoxes.append({
                'indicator_pair': (source, target),
                'actual_values': {
                    source: s_vals.values.tolist(),
                    target: t_vals.values.tolist()
                },
                'severity': severity,
                'description': desc,
                'periods': suspicious_periods,
                'relation_type': 'impossible',
                'all_periods': common_periods.tolist()
            })

    return paradoxes


def vectorized_detect_suspicious_pairs(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    使用 pandas vectorized operations 检测可疑组合

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        悖论列表
    """
    paradoxes = []
    suspicious_pairs = kb.get_suspicious_pairs()

    if not suspicious_pairs:
        return paradoxes

    pivot_df = df.pivot_table(
        index='period',
        columns='indicator_name',
        values='value',
        aggfunc='first'
    )

    available_indicators = set(pivot_df.columns)

    for source, target in suspicious_pairs:
        if source not in available_indicators or target not in available_indicators:
            continue

        source_series = pivot_df[source].dropna()
        target_series = pivot_df[target].dropna()

        common_periods = source_series.index.intersection(target_series.index)

        if len(common_periods) == 0:
            continue

        s_vals = source_series.loc[common_periods]
        t_vals = target_series.loc[common_periods]

        # Vectorized: 可疑组合检测
        is_suspicious = (s_vals > 95) & (t_vals > 95)

        # 床位使用率和压疮
        if '床位使用率' in source and '压疮' in target:
            is_suspicious = (s_vals > 95) & (t_vals == 0)
        elif '床位使用率' in target and '压疮' in source:
            is_suspicious = (t_vals > 95) & (s_vals == 0)

        suspicious_periods = common_periods[is_suspicious].tolist()

        if suspicious_periods:
            relation = kb.get_relation_between(source, target)
            desc = relation.get('description', '') if relation else ''
            confidence = relation.get('confidence', 0.8) if relation else 0.8

            suspicious_count = len(suspicious_periods)
            total_count = len(common_periods)
            severity = _calculate_severity(confidence, suspicious_count, total_count)

            paradoxes.append({
                'indicator_pair': (source, target),
                'actual_values': {
                    source: s_vals.values.tolist(),
                    target: t_vals.values.tolist()
                },
                'severity': severity,
                'description': desc,
                'periods': suspicious_periods,
                'relation_type': 'suspicious',
                'all_periods': common_periods.tolist()
            })

    return paradoxes


def vectorized_detect_trend_contradictions(
    df: pd.DataFrame, kb: KnowledgeBase, window_size: int = 3
) -> list[dict[str, Any]]:
    """
    使用 pandas vectorized operations 和滑动窗口检测趋势矛盾

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例
        window_size: 滑动窗口大小，用于趋势计算

    Returns:
        趋势矛盾列表
    """
    contradictions = []

    pivot_df = df.pivot_table(
        index='period',
        columns='indicator_name',
        values='value',
        aggfunc='first'
    )

    available_indicators = set(pivot_df.columns)

    for relation in kb.relations:
        source = relation['source_indicator']
        target = relation['target_indicator']
        rel_type = relation['relation_type']
        confidence = relation.get('confidence', 0.8)

        if source not in available_indicators or target not in available_indicators:
            continue

        source_series = pivot_df[source].dropna().sort_index()
        target_series = pivot_df[target].dropna().sort_index()

        common_periods = source_series.index.intersection(target_series.index)

        if len(common_periods) < window_size:
            continue

        # 排序周期
        common_periods = sorted(common_periods)
        s_vals = source_series.loc[common_periods].values
        t_vals = target_series.loc[common_periods].values

        # Vectorized 趋势计算
        source_trend = _vectorized_trend(s_vals)
        target_trend = _vectorized_trend(t_vals)

        # 检测趋势矛盾
        is_contradiction = False
        contradiction_type = ''

        if rel_type == 'positive':
            if (source_trend > 0 and target_trend < 0) or (source_trend < 0 and target_trend > 0):
                is_contradiction = True
                contradiction_type = '正相关指标趋势相反'
        elif rel_type == 'negative':
            if (source_trend > 0 and target_trend > 0) or (source_trend < 0 and target_trend < 0):
                is_contradiction = True
                contradiction_type = '负相关指标趋势相同'

        if is_contradiction:
            trend_magnitude = abs(source_trend - target_trend)
            severity = min(int(confidence * 50 + trend_magnitude * 20), 100)

            contradictions.append({
                'indicator_pair': (source, target),
                'relation_type': rel_type,
                'source_trend': float(source_trend),
                'target_trend': float(target_trend),
                'severity': severity,
                'description': f"{source}与{target}趋势矛盾：{contradiction_type}",
                'periods': common_periods,
                'actual_values': {
                    source: s_vals.tolist(),
                    target: t_vals.tolist()
                }
            })

    return contradictions


def _vectorized_trend(values: np.ndarray) -> float:
    """
    使用向量化操作计算趋势斜率

    Args:
        values: 数值数组

    Returns:
        趋势斜率
    """
    n = len(values)
    if n < 2:
        return 0.0

    x = np.arange(n)
    mean_x = x.mean()
    mean_y = values.mean()

    numerator = np.sum((x - mean_x) * (values - mean_y))
    denominator = np.sum((x - mean_x) ** 2)

    if denominator == 0:
        return 0.0

    return float(numerator / denominator)


def _calculate_severity(confidence: float, suspicious_count: int, total_count: int) -> int:
    """计算悖论严重程度"""
    if total_count == 0:
        return 0

    confidence_score = confidence * 40
    suspicious_ratio = suspicious_count / total_count
    ratio_score = suspicious_ratio * 40
    persistence_score = min(suspicious_count / 3, 1.0) * 20

    return int(confidence_score + ratio_score + persistence_score)


def _detect_pair_worker(args: tuple) -> list[dict[str, Any]]:
    """
    Worker function for parallel detection
    Used by parallel_detection
    """
    source, target, rel_type, confidence, s_vals, t_vals, common_periods = args

    # Vectorized trend calculation
    source_trend = _vectorized_trend(np.array(s_vals))
    target_trend = _vectorized_trend(np.array(t_vals))

    is_contradiction = False
    contradiction_type = ''

    if rel_type == 'positive':
        if (source_trend > 0 and target_trend < 0) or (source_trend < 0 and target_trend > 0):
            is_contradiction = True
            contradiction_type = '正相关指标趋势相反'
    elif rel_type == 'negative':
        if (source_trend > 0 and target_trend > 0) or (source_trend < 0 and target_trend < 0):
            is_contradiction = True
            contradiction_type = '负相关指标趋势相同'

    if not is_contradiction:
        return []

    trend_magnitude = abs(source_trend - target_trend)
    severity = min(int(confidence * 50 + trend_magnitude * 20), 100)

    return [{
        'indicator_pair': (source, target),
        'relation_type': rel_type,
        'source_trend': float(source_trend),
        'target_trend': float(target_trend),
        'severity': severity,
        'description': f"{source}与{target}趋势矛盾：{contradiction_type}",
        'periods': list(common_periods),
        'actual_values': {
            source: s_vals,
            target: t_vals
        }
    }]


def parallel_detection(
    df: pd.DataFrame, kb: KnowledgeBase, n_workers: int = 4
) -> dict[str, list[dict[str, Any]]]:
    """
    使用 multiprocessing 并行处理多科室/多指标数据

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例
        n_workers: 并行worker数量

    Returns:
        包含所有类型悖论的字典
    """
    results = {
        'impossible_pairs': [],
        'suspicious_pairs': [],
        'trend_contradictions': []
    }

    # 获取所有科室
    departments = df['department'].unique() if 'department' in df.columns else ['全院']

    # 准备并行任务
    tasks = []

    for dept in departments:
        dept_df = df[df['department'] == dept]

        # 使用向量化方法检测
        dept_impossible = vectorized_detect_impossible_pairs(dept_df, kb)
        dept_suspicious = vectorized_detect_suspicious_pairs(dept_df, kb)
        dept_trends = vectorized_detect_trend_contradictions(dept_df, kb)

        for p in dept_impossible:
            p['department'] = dept
            tasks.append(('impossible', p))

        for p in dept_suspicious:
            p['department'] = dept
            tasks.append(('suspicious', p))

        for p in dept_trends:
            p['department'] = dept
            tasks.append(('trend', p))

    # 使用 ThreadPoolExecutor (因为 GIL 在 IO 操作时释放)
    # 对于 CPU 密集型任务，可以使用 ProcessPoolExecutor
    if n_workers <= 1:
        # 单线程模式，直接收集结果
        for task_type, paradox in tasks:
            if task_type == 'impossible':
                results['impossible_pairs'].append(paradox)
            elif task_type == 'suspicious':
                results['suspicious_pairs'].append(paradox)
            else:
                results['trend_contradictions'].append(paradox)
    else:
        # 多线程模式（由于 GIL，使用线程池用于协调任务）
        with ThreadPoolExecutor(max_workers=n_workers) as executor:
            futures = []
            for task_type, paradox in tasks:
                future = executor.submit(_collect_result, task_type, paradox)
                futures.append((task_type, future))

            for task_type, future in futures:
                paradox = future.result()
                if task_type == 'impossible':
                    results['impossible_pairs'].append(paradox)
                elif task_type == 'suspicious':
                    results['suspicious_pairs'].append(paradox)
                else:
                    results['trend_contradictions'].append(paradox)

    return results


def _collect_result(task_type: str, paradox: dict) -> dict:
    """辅助函数，用于并行收集结果"""
    return paradox


class Profiler:
    """性能分析器"""

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.profiler = None

    def __enter__(self):
        if self.enabled:
            self.profiler = cProfile.Profile()
            self.profiler.enable()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.enabled and self.profiler:
            self.profiler.disable()

    def get_stats(self, sort_by: str = 'cumulative', top_n: int = 20) -> str:
        """获取性能统计信息"""
        if not self.enabled or not self.profiler:
            return ""

        s = io.StringIO()
        ps = pstats.Stats(self.profiler, stream=s)
        ps.strip_dirs()
        ps.sort_stats(sort_by)
        ps.print_stats(top_n)

        output = "\n" + "=" * 70 + "\n"
        output += "性能分析报告 (cProfile)\n"
        output += "=" * 70 + "\n"
        output += s.getvalue()
        output += "=" * 70 + "\n"

        return output

    def save_stats(self, filepath: str):
        """保存性能数据到文件"""
        if self.enabled and self.profiler:
            self.profiler.dump_stats(filepath)
