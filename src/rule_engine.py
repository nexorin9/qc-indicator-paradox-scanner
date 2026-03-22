"""
悖论检测规则引擎模块
核心的悖论检测逻辑：检测指标间的逻辑悖论、趋势矛盾等
"""
import pandas as pd
import numpy as np
from typing import Any

from .knowledge_base import KnowledgeBase


# 严重程度阈值
SEVERITY_CRITICAL = 90
SEVERITY_HIGH = 70
SEVERITY_MEDIUM = 50
SEVERITY_LOW = 30


def detect_impossible_pairs(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    检测已知不可能组合的指标对

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        悖论列表，每个悖论包含:
        - indicator_pair: tuple[str, str]
        - actual_values: dict (indicator -> value)
        - severity: int (0-100)
        - description: str
        - periods: list[str] (异常发生的周期)
    """
    paradoxes = []
    impossible_pairs = kb.get_impossible_pairs()

    # 按指标分组获取数据
    indicator_data = {}
    for indicator in df['indicator_name'].unique():
        ind_df = df[df['indicator_name'] == indicator]
        indicator_data[indicator] = ind_df

    for source, target in impossible_pairs:
        # 检查这两个指标是否都在数据中
        if source not in indicator_data or target not in indicator_data:
            continue

        source_df = indicator_data[source]
        target_df = indicator_data[target]

        # 获取共同的时间周期
        common_periods = set(source_df['period'].unique()) & set(target_df['period'].unique())

        suspicious_periods = []
        source_values = []
        target_values = []

        for period in common_periods:
            s_val = source_df[source_df['period'] == period]['value'].values
            t_val = target_df[target_df['period'] == period]['value'].values

            if len(s_val) == 0 or len(t_val) == 0:
                continue

            s_val = float(s_val[0])
            t_val = float(t_val[0])

            source_values.append(s_val)
            target_values.append(t_val)

            # 检测"抗菌药物使用率极低(如<20%)同时院内感染率也极低(如<1%)"
            # 对于 impossible 关系，我们检查是否同时"表现太好"
            # 这里用简化逻辑：同时低于各自的中位数阈值视为可疑
            is_suspicious = False

            if '抗菌药物使用率' in source and s_val < 20 and t_val < 1:
                is_suspicious = True
            elif '院内感染率' in source and s_val < 1 and t_val < 20:
                is_suspicious = True
            elif '抗菌药物使用率' in target and t_val < 20 and s_val < 1:
                is_suspicious = True
            elif '院内感染率' in target and t_val < 1 and s_val < 20:
                is_suspicious = True
            else:
                # 通用逻辑：两个指标值都很低（对于率类指标）
                if _is_very_low_rate(s_val) and _is_very_low_rate(t_val):
                    is_suspicious = True

            if is_suspicious:
                suspicious_periods.append(period)

        if suspicious_periods:
            # 获取关系描述
            relation = kb.get_relation_between(source, target)
            desc = relation.get('description', '') if relation else ''
            confidence = relation.get('confidence', 0.8) if relation else 0.8

            # 计算严重程度：基于置信度、持续时间
            severity = _calculate_severity(confidence, len(suspicious_periods), len(common_periods))

            paradoxes.append({
                'indicator_pair': (source, target),
                'actual_values': {
                    source: source_values,
                    target: target_values
                },
                'severity': severity,
                'description': desc,
                'periods': suspicious_periods,
                'relation_type': 'impossible',
                'all_periods': list(common_periods)
            })

    return paradoxes


def detect_suspicious_pairs(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    检测可疑组合（如两个互斥指标同时极端值）

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        悖论列表
    """
    paradoxes = []
    suspicious_pairs = kb.get_suspicious_pairs()

    # 按指标分组获取数据
    indicator_data = {}
    for indicator in df['indicator_name'].unique():
        ind_df = df[df['indicator_name'] == indicator]
        indicator_data[indicator] = ind_df

    for source, target in suspicious_pairs:
        if source not in indicator_data or target not in indicator_data:
            continue

        source_df = indicator_data[source]
        target_df = indicator_data[target]

        common_periods = set(source_df['period'].unique()) & set(target_df['period'].unique())

        suspicious_periods = []
        source_values = []
        target_values = []

        for period in common_periods:
            s_val = source_df[source_df['period'] == period]['value'].values
            t_val = target_df[target_df['period'] == period]['value'].values

            if len(s_val) == 0 or len(t_val) == 0:
                continue

            s_val = float(s_val[0])
            t_val = float(t_val[0])

            source_values.append(s_val)
            target_values.append(t_val)

            # 检测可疑组合
            is_suspicious = _detect_suspicious_combination(source, target, s_val, t_val)

            if is_suspicious:
                suspicious_periods.append(period)

        if suspicious_periods:
            relation = kb.get_relation_between(source, target)
            desc = relation.get('description', '') if relation else ''
            confidence = relation.get('confidence', 0.8) if relation else 0.8

            severity = _calculate_severity(confidence, len(suspicious_periods), len(common_periods))

            paradoxes.append({
                'indicator_pair': (source, target),
                'actual_values': {
                    source: source_values,
                    target: target_values
                },
                'severity': severity,
                'description': desc,
                'periods': suspicious_periods,
                'relation_type': 'suspicious',
                'all_periods': list(common_periods)
            })

    return paradoxes


def _detect_suspicious_combination(source: str, target: str, s_val: float, t_val: float) -> bool:
    """检测特定的可疑组合"""
    # 床位使用率和出院率同时>95%
    if '床位使用率' in source and '出院率' in target:
        return s_val > 95 and t_val > 95
    elif '出院率' in source and '床位使用率' in target:
        return s_val > 95 and t_val > 95

    # 床位使用率和压疮发生率
    if '床位使用率' in source and '压疮' in target:
        return s_val > 95 and t_val == 0
    elif '压疮' in source and '床位使用率' in target:
        return s_val == 0 and t_val > 95

    # 通用逻辑：两个率类指标同时超过95%
    if _is_very_high_rate(s_val) and _is_very_high_rate(t_val):
        return True

    # 两个指标同时为0（对于非零指标的异常）
    if s_val == 0 and t_val == 0 and _is_rate_indicator(source) and _is_rate_indicator(target):
        return True

    return False


def _is_very_low_rate(val: float, threshold: float = 10.0) -> bool:
    """判断是否为极低率值"""
    return val < threshold


def _is_very_high_rate(val: float, threshold: float = 95.0) -> bool:
    """判断是否为极高率值"""
    return val > threshold


def _is_rate_indicator(name: str) -> bool:
    """判断是否为率类指标"""
    rate_keywords = ['率', '%', '使用率', '发生率', '合格率']
    return any(k in name for k in rate_keywords)


def _calculate_severity(confidence: float, suspicious_count: int, total_count: int) -> int:
    """
    计算悖论严重程度评分 (0-100)

    基于:
    - 知识库置信度 (权重 40%)
    - 可疑周期占比 (权重 40%)
    - 持续性 (权重 20%)
    """
    if total_count == 0:
        return 0

    # 置信度分数
    confidence_score = confidence * 40

    # 可疑周期占比
    suspicious_ratio = suspicious_count / total_count
    ratio_score = suspicious_ratio * 40

    # 持续性分数（可疑周期越多，持续性越高）
    # 3个月以上持续异常给予满分
    persistence_score = min(suspicious_count / 3, 1.0) * 20

    return int(confidence_score + ratio_score + persistence_score)


def calculate_paradox_score(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    综合计算每对指标的悖论评分（0-100）

    对数据中的所有指标对进行评估，不仅是知识库中已知的组合

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        所有指标对的悖论评分列表
    """
    all_scores = []

    # 获取数据中所有指标
    indicators = df['indicator_name'].unique()

    # 获取知识库中的关系
    kb_relations = kb.relations
    kb_pairs = set()
    for rel in kb_relations:
        pair = tuple(sorted([rel['source_indicator'], rel['target_indicator']]))
        kb_pairs.add(pair)

    # 构建指标数据字典
    indicator_data = {}
    for indicator in indicators:
        ind_df = df[df['indicator_name'] == indicator]
        indicator_data[indicator] = ind_df.set_index('period')['value'].to_dict()

    # 对所有可能的指标对进行评估
    for i, ind1 in enumerate(indicators):
        for ind2 in indicators[i+1:]:
            pair = tuple(sorted([ind1, ind2]))
            common_periods = set(indicator_data[ind1].keys()) & set(indicator_data[ind2].keys())

            if len(common_periods) < 2:  # 至少需要2个周期来评估趋势
                continue

            # 获取实际值
            values1 = [indicator_data[ind1][p] for p in common_periods]
            values2 = [indicator_data[ind2][p] for p in common_periods]

            # 计算统计相关性
            correlation = _calculate_correlation(values1, values2)

            # 检查知识库中是否有已知关系
            known_relation = kb.get_relation_between(ind1, ind2)

            if known_relation:
                relation_type = known_relation['relation_type']
                confidence = known_relation['confidence']
            else:
                # 根据相关性推断关系类型
                relation_type, confidence = _infer_relation_type(correlation, ind1, ind2)
                if relation_type is None:
                    continue

            # 计算悖论分数
            score = _compute_pair_paradox_score(
                values1, values2, relation_type, confidence, correlation
            )

            if score > 0:
                all_scores.append({
                    'indicator_pair': pair,
                    'score': score,
                    'relation_type': relation_type,
                    'correlation': correlation,
                    'confidence': confidence,
                    'values': {
                        ind1: values1,
                        ind2: values2
                    },
                    'periods': list(common_periods)
                })

    return all_scores


def _calculate_correlation(values1: list[float], values2: list[float]) -> float:
    """计算皮尔逊相关系数"""
    if len(values1) != len(values2) or len(values1) < 2:
        return 0.0

    n = len(values1)
    mean1 = sum(values1) / n
    mean2 = sum(values2) / n

    numerator = sum((v1 - mean1) * (v2 - mean2) for v1, v2 in zip(values1, values2))
    denom1 = sum((v1 - mean1) ** 2 for v1 in values1) ** 0.5
    denom2 = sum((v2 - mean2) ** 2 for v2 in values2) ** 0.5

    if denom1 == 0 or denom2 == 0:
        return 0.0

    result = numerator / (denom1 * denom2)
    return float(result)


def _infer_relation_type(correlation: float, ind1: str, ind2: str) -> tuple[str | None, float]:
    """根据相关性推断关系类型"""
    if abs(correlation) < 0.3:
        return None, 0.0  # 相关性太弱，不考虑

    if correlation > 0.5:
        return 'positive', abs(correlation)
    elif correlation < -0.5:
        return 'negative', abs(correlation)
    else:
        return None, 0.0


def _compute_pair_paradox_score(
    values1: list[float],
    values2: list[float],
    relation_type: str,
    confidence: float,
    correlation: float
) -> int:
    """
    计算指标对的悖论分数
    """
    if not values1 or not values2:
        return 0

    # 检测趋势
    trend1 = _calculate_trend(values1)
    trend2 = _calculate_trend(values2)

    base_score = 0

    # 检测趋势矛盾
    if relation_type == 'positive' and trend1 * trend2 < 0:
        # 正相关指标趋势相反
        base_score += 40
    elif relation_type == 'negative' and trend1 * trend2 > 0:
        # 负相关指标趋势相同
        base_score += 40

    # 检测极端值组合
    avg1 = sum(values1) / len(values1)
    avg2 = sum(values2) / len(values2)

    if _is_very_high_rate(avg1) and _is_very_high_rate(avg2):
        if relation_type in ('positive', 'suspicious'):
            base_score += 20  # 同时极高可能有问题

    if _is_very_low_rate(avg1) and _is_very_low_rate(avg2):
        if relation_type in ('positive', 'impossible'):
            base_score += 30  # 同时极低对于某些正相关指标是可疑的

    # impossible 和 suspicious 关系类型本身就有较高的基础分数
    if relation_type == 'impossible':
        base_score += 35
    elif relation_type == 'suspicious':
        base_score += 25

    # 知识库置信度加权
    final_score = int(base_score * confidence)

    return min(final_score, 100)


def _calculate_trend(values: list[float]) -> float:
    """
    计算趋势斜率
    正值表示上升趋势，负值表示下降趋势
    """
    if len(values) < 2:
        return 0.0

    n = len(values)
    x = list(range(n))
    mean_x = sum(x) / n
    mean_y = sum(values) / n

    numerator = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, values))
    denominator = sum((xi - mean_x) ** 2 for xi in x)

    if denominator == 0:
        return 0.0

    return numerator / denominator


def detect_trend_contradictions(
    df: pd.DataFrame, kb: KnowledgeBase
) -> list[dict[str, Any]]:
    """
    检测趋势矛盾

    检测场景：
    - A指标持续下降但B指标（理应正相关）也下降
    - A指标上升但B指标（理应负相关）也上升

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        趋势矛盾列表
    """
    contradictions = []

    # 按指标分组
    indicator_data = {}
    for indicator in df['indicator_name'].unique():
        ind_df = df[df['indicator_name'] == indicator].sort_values('period')
        indicator_data[indicator] = ind_df

    # 获取知识库中所有关系
    for relation in kb.relations:
        source = relation['source_indicator']
        target = relation['target_indicator']
        rel_type = relation['relation_type']
        confidence = relation.get('confidence', 0.8)

        if source not in indicator_data or target not in indicator_data:
            continue

        source_df = indicator_data[source]
        target_df = indicator_data[target]

        # 获取共同周期
        common_periods = sorted(set(source_df['period'].unique()) & set(target_df['period'].unique()))

        if len(common_periods) < 3:  # 至少需要3个周期来判断趋势
            continue

        # 获取值序列
        source_values = [source_df[source_df['period'] == p]['value'].values[0] for p in common_periods]
        target_values = [target_df[target_df['period'] == p]['value'].values[0] for p in common_periods]

        # 计算趋势
        source_trend = _calculate_trend(source_values)
        target_trend = _calculate_trend(target_values)

        # 检测趋势矛盾
        is_contradiction = False
        contradiction_type = ''

        if rel_type == 'positive':
            # 正相关指标应该同向变化
            if (source_trend > 0 and target_trend < 0) or (source_trend < 0 and target_trend > 0):
                is_contradiction = True
                contradiction_type = '正相关指标趋势相反'
        elif rel_type == 'negative':
            # 负相关指标应该反向变化
            if (source_trend > 0 and target_trend > 0) or (source_trend < 0 and target_trend < 0):
                is_contradiction = True
                contradiction_type = '负相关指标趋势相同'

        if is_contradiction:
            # 计算矛盾严重程度
            # 基于相关性强度和趋势差异
            trend_magnitude = abs(source_trend - target_trend)
            severity = min(int(confidence * 50 + trend_magnitude * 20), 100)

            contradictions.append({
                'indicator_pair': (source, target),
                'relation_type': rel_type,
                'source_trend': source_trend,
                'target_trend': target_trend,
                'severity': severity,
                'description': f"{source}与{target}趋势矛盾：{contradiction_type}",
                'periods': common_periods,
                'actual_values': {
                    source: source_values,
                    target: target_values
                }
            })

    return contradictions


def rank_paradoxes(paradoxes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    对检测到的悖论按严重程度排序

    Args:
        paradoxes: 悖论列表

    Returns:
        按严重程度降序排列的悖论列表
    """
    return sorted(paradoxes, key=lambda x: x.get('severity', 0), reverse=True)


def get_severity_level(severity: int) -> str:
    """
    将数值严重程度转换为等级标签

    Args:
        severity: 严重程度分数 (0-100)

    Returns:
        等级标签: critical, high, medium, low, info
    """
    if severity >= SEVERITY_CRITICAL:
        return 'critical'
    elif severity >= SEVERITY_HIGH:
        return 'high'
    elif severity >= SEVERITY_MEDIUM:
        return 'medium'
    elif severity >= SEVERITY_LOW:
        return 'low'
    else:
        return 'info'


def get_all_paradoxes(df: pd.DataFrame, kb: KnowledgeBase) -> dict[str, list[dict[str, Any]]]:
    """
    综合检测所有类型的悖论

    Args:
        df: 标准化后的 DataFrame
        kb: 知识库实例

    Returns:
        包含所有类型悖论的字典:
        {
            'impossible_pairs': [...],
            'suspicious_pairs': [...],
            'trend_contradictions': [...],
            'paradox_scores': [...]
        }
    """
    return {
        'impossible_pairs': detect_impossible_pairs(df, kb),
        'suspicious_pairs': detect_suspicious_pairs(df, kb),
        'trend_contradictions': detect_trend_contradictions(df, kb),
        'paradox_scores': calculate_paradox_score(df, kb)
    }
