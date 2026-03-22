"""
知识库自动学习模块
基于历史数据分析，自动发现指标间的新关系并建议添加到知识库
"""
import logging
from typing import Any, Optional

import pandas as pd
import numpy as np
from scipy import stats as scipy_stats

from .knowledge_base import KnowledgeBase

logger = logging.getLogger(__name__)


# 关系类型推断映射
# 基于相关系数符号和强度推断关系类型
CORRELATION_THRESHOLDS = {
    "strong_positive": 0.7,   # 强正相关
    "moderate_positive": 0.4, # 中等正相关
    "strong_negative": -0.7,  # 强负相关
    "moderate_negative": -0.4, # 中等负相关
}


def learn_from_history(
    df: pd.DataFrame,
    existing_kb: Optional[KnowledgeBase] = None,
    method: str = "pearson"
) -> list[dict[str, Any]]:
    """
    从历史数据中学习，发现指标间的统计相关性

    Args:
        df: 包含指标数据的 DataFrame，需包含 indicator_name, period, value 列
        existing_kb: 可选，已有知识库，用于排除已知的指标关系
        method: 相关性计算方法，支持 'pearson' 或 'spearman'

    Returns:
        发现的相关性列表，每项包含:
        - source_indicator: 源指标
        - target_indicator: 目标指标
        - correlation: 相关系数
        - p_value: p值（统计显著性）
        - relation_type: 推断的关系类型 (positive/negative/suspicious)
        - description: 自动生成的描述
        - confidence: 置信度 (0-1)
    """
    if df is None or len(df) == 0:
        logger.warning("输入数据为空，无法进行学习")
        return []

    # 确保数据包含必需列
    required_cols = ["indicator_name", "period", "value"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logger.error(f"数据缺少必需列: {missing_cols}")
        return []

    # 获取所有指标
    indicators = df["indicator_name"].unique()
    if len(indicators) < 2:
        logger.warning("指标数量少于2个，无法计算相关性")
        return []

    logger.info(f"开始学习分析，共 {len(indicators)} 个指标")

    # 构建已有关系集合（用于排除）
    existing_pairs: set[tuple[str, str]] = set()
    if existing_kb is not None:
        for rel in existing_kb.relations:
            pair = tuple(sorted([rel["source_indicator"], rel["target_indicator"]]))
            existing_pairs.add(pair)

    # 将数据转换为宽格式（每个指标一列）
    try:
        pivot_df = df.pivot_table(
            index="period",
            columns="indicator_name",
            values="value",
            aggfunc="mean"
        )
    except Exception as e:
        logger.error(f"数据透视失败: {e}")
        return []

    # 计算两两相关性
    correlations: list[dict[str, Any]] = []
    indicator_list = list(pivot_df.columns)

    for i, ind1 in enumerate(indicator_list):
        for j, ind2 in enumerate(indicator_list):
            if i >= j:
                continue  # 只计算上三角，避免重复

            # 跳过已存在于知识库中的配对
            pair = tuple(sorted([ind1, ind2]))
            if pair in existing_pairs:
                logger.debug(f"跳过已有配对: {pair}")
                continue

            # 获取两个指标的数据
            series1 = pivot_df[ind1].dropna()
            series2 = pivot_df[ind2].dropna()

            # 找到共同的时间点
            common_idx = series1.index.intersection(series2.index)

            if len(common_idx) < 3:
                logger.debug(f"共同数据点不足，跳过 {ind1} vs {ind2}")
                continue

            s1 = series1.loc[common_idx]
            s2 = series2.loc[common_idx]

            # 计算相关性
            try:
                if method == "spearman":
                    corr, p_value = scipy_stats.spearmanr(s1, s2)
                else:
                    corr, p_value = scipy_stats.pearsonr(s1, s2)
            except Exception as e:
                logger.debug(f"相关性计算失败 {ind1} vs {ind2}: {e}")
                continue

            # 如果相关性无意义（NaN），跳过
            if np.isnan(corr):
                continue

            # 推断关系类型
            relation_type = _infer_relation_type(corr, p_value)

            # 生成描述
            description = _generate_description(ind1, ind2, corr, relation_type)

            # 计算置信度（基于相关强度和p值）
            confidence = _calculate_confidence(corr, p_value, len(common_idx))

            correlations.append({
                "source_indicator": ind1,
                "target_indicator": ind2,
                "correlation": float(corr),
                "p_value": float(p_value),
                "relation_type": relation_type,
                "description": description,
                "confidence": confidence,
                "sample_size": len(common_idx),
            })

    logger.info(f"学习分析完成，发现 {len(correlations)} 个新候选关系")
    return correlations


def suggest_new_relations(
    correlations: list[dict[str, Any]],
    threshold: float = 0.5,
    min_confidence: float = 0.6
) -> list[dict[str, Any]]:
    """
    从发现的相关性中筛选出显著的候选关系

    Args:
        correlations: learn_from_history 返回的相关性列表
        threshold: 相关系数阈值（绝对值），默认0.5
        min_confidence: 最小置信度阈值，默认0.6

    Returns:
        筛选后的候选关系列表，可直接添加到知识库
    """
    suggestions: list[dict[str, Any]] = []

    for corr in correlations:
        # 检查阈值
        if abs(corr["correlation"]) < threshold:
            logger.debug(f"相关系数低于阈值: {corr['source_indicator']} vs {corr['target_indicator']}")
            continue

        # 检查置信度
        if corr["confidence"] < min_confidence:
            logger.debug(f"置信度低于阈值: {corr['source_indicator']} vs {corr['target_indicator']}")
            continue

        # 只保留 positive, negative, suspicious 类型
        # impossible 类型需要领域专家确认，不自动建议
        if corr["relation_type"] in ["positive", "negative", "suspicious"]:
            suggestions.append({
                "source_indicator": corr["source_indicator"],
                "target_indicator": corr["target_indicator"],
                "relation_type": corr["relation_type"],
                "description": corr["description"],
                "confidence": corr["confidence"],
                "auto_learned": True,
                "correlation": corr["correlation"],
                "p_value": corr["p_value"],
                "sample_size": corr.get("sample_size", 0),
            })

    # 按置信度排序
    suggestions.sort(key=lambda x: x["confidence"], reverse=True)

    logger.info(f"筛选出 {len(suggestions)} 个候选关系（阈值: {threshold}, 最小置信度: {min_confidence}）")
    return suggestions


def _infer_relation_type(correlation: float, p_value: float) -> str:
    """
    根据相关系数和p值推断关系类型

    Args:
        correlation: 相关系数 (-1 to 1)
        p_value: 统计显著性 p 值

    Returns:
        推断的关系类型
    """
    # 如果统计不显著（p > 0.05），标记为可疑
    if p_value > 0.05:
        return "suspicious"

    abs_corr = abs(correlation)

    # 强相关
    if abs_corr >= 0.7:
        if correlation > 0:
            return "positive"
        else:
            return "negative"

    # 中等相关
    if abs_corr >= 0.4:
        return "suspicious"

    # 弱相关，标记为可疑
    return "suspicious"


def _generate_description(ind1: str, ind2: str, correlation: float, relation_type: str) -> str:
    """
    自动生成关系描述

    Args:
        ind1: 指标1名称
        ind2: 指标2名称
        correlation: 相关系数
        relation_type: 关系类型

    Returns:
        生成的关系描述
    """
    corr_direction = "正相关" if correlation > 0 else "负相关"
    corr_strength = ""

    abs_corr = abs(correlation)
    if abs_corr >= 0.9:
        corr_strength = "非常强"
    elif abs_corr >= 0.7:
        corr_strength = "强"
    elif abs_corr >= 0.5:
        corr_strength = "中等"
    elif abs_corr >= 0.3:
        corr_strength = "弱"
    else:
        corr_strength = "非常弱"

    if relation_type == "positive":
        return f"数据分析发现【{ind1}】与【{ind2}】呈{corr_strength}{corr_direction}关系，可能存在共同影响因素"
    elif relation_type == "negative":
        return f"数据分析发现【{ind1}】与【{ind2}】呈{corr_strength}{corr_direction}关系，可能存在制约或替代效应"
    else:
        return f"数据分析发现【{ind1}】与【{ind2}】存在关联（r={correlation:.2f}），但关系强度较弱或不稳定，建议进一步验证"


def _calculate_confidence(correlation: float, p_value: float, sample_size: int) -> float:
    """
    计算置信度

    基于相关强度、p值和样本量计算综合置信度

    Args:
        correlation: 相关系数
        p_value: p值
        sample_size: 样本量

    Returns:
        置信度 (0-1)
    """
    # 相关强度权重 (0-0.4)
    abs_corr = abs(correlation)
    strength_score = min(abs_corr, 1.0) * 0.4

    # p值权重 (0-0.4)
    # p值越小越好，p<0.001 满分
    if p_value < 0.001:
        p_score = 0.4
    elif p_value < 0.01:
        p_score = 0.3
    elif p_value < 0.05:
        p_score = 0.2
    else:
        p_score = 0.0

    # 样本量权重 (0-0.2)
    # 样本量 >= 30 满分
    if sample_size >= 30:
        size_score = 0.2
    elif sample_size >= 20:
        size_score = 0.15
    elif sample_size >= 10:
        size_score = 0.1
    else:
        size_score = 0.05

    confidence = strength_score + p_score + size_score
    return min(max(confidence, 0.0), 1.0)


def save_suggestions(
    suggestions: list[dict[str, Any]],
    output_path: str,
    format: str = "json"
) -> None:
    """
    保存候选关系建议到文件

    Args:
        suggestions: 候选关系列表
        output_path: 输出文件路径
        format: 输出格式，支持 'json', 'csv', 'excel'
    """
    import json
    from pathlib import Path

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if format == "json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump({
                "version": "1.0",
                "suggestions": suggestions,
                "metadata": {
                    "count": len(suggestions),
                    "generated_by": "auto_learner",
                }
            }, f, ensure_ascii=False, indent=2)
    elif format == "csv":
        df = pd.DataFrame(suggestions)
        df.to_csv(path, index=False, encoding="utf-8-sig")
    else:
        raise ValueError(f"不支持的格式: {format}")


class AutoLearner:
    """知识库自动学习器"""

    def __init__(self, existing_kb: Optional[KnowledgeBase] = None):
        self.existing_kb = existing_kb
        self.last_correlations: list[dict[str, Any]] = []
        self.last_suggestions: list[dict[str, Any]] = []

    def learn(
        self,
        df: pd.DataFrame,
        correlation_threshold: float = 0.5,
        min_confidence: float = 0.6,
        method: str = "pearson"
    ) -> list[dict[str, Any]]:
        """
        执行完整的学习流程

        Args:
            df: 指标数据
            correlation_threshold: 相关系数阈值
            min_confidence: 最小置信度
            method: 相关性计算方法

        Returns:
            候选关系列表
        """
        logger.info("开始自动学习...")
        self.last_correlations = learn_from_history(df, self.existing_kb, method)
        self.last_suggestions = suggest_new_relations(
            self.last_correlations,
            threshold=correlation_threshold,
            min_confidence=min_confidence
        )
        logger.info(f"自动学习完成，发现 {len(self.last_suggestions)} 个候选关系")
        return self.last_suggestions

    def get_suggestions_json(self) -> str:
        """获取建议的 JSON 表示"""
        import json
        return json.dumps(self.last_suggestions, ensure_ascii=False, indent=2)