"""
知识库自动学习模块单元测试
"""
import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import json
import tempfile

from src.auto_learner import (
    learn_from_history,
    suggest_new_relations,
    save_suggestions,
    AutoLearner,
    _infer_relation_type,
    _calculate_confidence,
)


# 测试数据：构建一个包含已知相关性的数据集
def create_test_data():
    """创建测试数据"""
    np.random.seed(42)
    periods = pd.date_range("2024-01", periods=12, freq="ME")

    data = []
    # 强正相关：指标A和指标B
    base_values = np.linspace(50, 80, 12)
    for i, period in enumerate(periods):
        data.append({"indicator_name": "指标A", "period": period, "value": base_values[i], "unit": "%", "department": "内科"})
        data.append({"indicator_name": "指标B", "period": period, "value": base_values[i] * 1.2 + np.random.normal(0, 2), "unit": "%", "department": "外科"})

    # 强负相关：指标C和指标D
    c_values = np.linspace(30, 60, 12)
    for i, period in enumerate(periods):
        data.append({"indicator_name": "指标C", "period": period, "value": c_values[i], "unit": "%", "department": "儿科"})
        data.append({"indicator_name": "指标D", "period": period, "value": 100 - c_values[i] * 1.5 + np.random.normal(0, 3), "unit": "%", "department": "儿科"})

    # 弱相关：指标E和指标F（噪声大）
    for i, period in enumerate(periods):
        data.append({"indicator_name": "指标E", "period": period, "value": 50 + np.random.normal(0, 10), "unit": "%", "department": "骨科"})
        data.append({"indicator_name": "指标F", "period": period, "value": 50 + np.random.normal(0, 10), "unit": "%", "department": "骨科"})

    return pd.DataFrame(data)


class TestLearnFromHistory:
    """测试 learn_from_history 函数"""

    def test_learn_basic(self):
        """基本功能测试"""
        df = create_test_data()
        result = learn_from_history(df)

        assert isinstance(result, list)
        # 应该发现指标A-指标B、指标C-指标D的强相关性
        assert len(result) > 0

    def test_learn_with_empty_data(self):
        """空数据测试"""
        df = pd.DataFrame(columns=["indicator_name", "period", "value"])
        result = learn_from_history(df)
        assert result == []

    def test_learn_with_missing_columns(self):
        """缺失列测试"""
        df = pd.DataFrame({"col1": [1, 2, 3]})
        result = learn_from_history(df)
        assert result == []

    def test_learn_excludes_existing_pairs(self):
        """测试排除已有关联"""
        from src.knowledge_base import KnowledgeBase

        df = create_test_data()

        # 创建知识库，包含指标A和指标B的关系
        existing_kb = KnowledgeBase([{
            "source_indicator": "指标A",
            "target_indicator": "指标B",
            "relation_type": "positive",
            "description": "已知关系",
            "confidence": 0.9
        }])

        result = learn_from_history(df, existing_kb)

        # 确保结果中不包含A-B配对
        for r in result:
            pair = {r["source_indicator"], r["target_indicator"]}
            assert pair != {"指标A", "指标B"}

    def test_learn_correlation_types(self):
        """测试相关性类型识别"""
        df = create_test_data()
        result = learn_from_history(df)

        # 查找强正相关对（指标A和指标B）
        ab_corr = next((r for r in result if r["source_indicator"] == "指标A" and r["target_indicator"] == "指标B"), None)
        if ab_corr:
            assert ab_corr["relation_type"] == "positive"
            assert ab_corr["correlation"] > 0

        # 查找强负相关对（指标C和指标D）
        cd_corr = next((r for r in result if r["source_indicator"] == "指标C" and r["target_indicator"] == "指标D"), None)
        if cd_corr:
            assert cd_corr["relation_type"] == "negative"
            assert cd_corr["correlation"] < 0


class TestSuggestNewRelations:
    """测试 suggest_new_relations 函数"""

    def test_suggest_basic(self):
        """基本功能测试"""
        # 创建测试相关性数据
        correlations = [
            {
                "source_indicator": "A",
                "target_indicator": "B",
                "correlation": 0.9,
                "p_value": 0.001,
                "relation_type": "positive",
                "description": "测试",
                "confidence": 0.8,
                "sample_size": 12
            },
            {
                "source_indicator": "C",
                "target_indicator": "D",
                "correlation": 0.3,
                "p_value": 0.1,
                "relation_type": "suspicious",
                "description": "弱相关",
                "confidence": 0.4,
                "sample_size": 12
            }
        ]

        result = suggest_new_relations(correlations, threshold=0.5, min_confidence=0.6)

        assert len(result) == 1
        assert result[0]["source_indicator"] == "A"

    def test_suggest_empty_input(self):
        """空输入测试"""
        result = suggest_new_relations([], threshold=0.5, min_confidence=0.6)
        assert result == []

    def test_suggest_threshold_filter(self):
        """阈值过滤测试"""
        correlations = [
            {
                "source_indicator": "A",
                "target_indicator": "B",
                "correlation": 0.4,  # 低于阈值
                "p_value": 0.01,
                "relation_type": "positive",
                "description": "弱相关",
                "confidence": 0.7,
                "sample_size": 12
            }
        ]

        result = suggest_new_relations(correlations, threshold=0.5, min_confidence=0.6)
        assert len(result) == 0

    def test_suggest_sorted_by_confidence(self):
        """按置信度排序测试"""
        correlations = [
            {
                "source_indicator": "A",
                "target_indicator": "B",
                "correlation": 0.9,
                "p_value": 0.001,
                "relation_type": "positive",
                "description": "高置信度",
                "confidence": 0.6,
                "sample_size": 12
            },
            {
                "source_indicator": "C",
                "target_indicator": "D",
                "correlation": 0.95,
                "p_value": 0.0001,
                "relation_type": "positive",
                "description": "更高置信度",
                "confidence": 0.9,
                "sample_size": 12
            }
        ]

        result = suggest_new_relations(correlations, threshold=0.5, min_confidence=0.5)
        assert len(result) == 2
        assert result[0]["confidence"] >= result[1]["confidence"]


class TestInferRelationType:
    """测试 _infer_relation_type 函数"""

    def test_strong_positive(self):
        """强正相关"""
        result = _infer_relation_type(0.8, 0.001)
        assert result == "positive"

    def test_strong_negative(self):
        """强负相关"""
        result = _infer_relation_type(-0.8, 0.001)
        assert result == "negative"

    def test_moderate_correlation(self):
        """中等相关性"""
        result = _infer_relation_type(0.5, 0.01)
        assert result == "suspicious"

    def test_insignificant_pvalue(self):
        """不显著的p值"""
        result = _infer_relation_type(0.9, 0.1)
        assert result == "suspicious"


class TestCalculateConfidence:
    """测试 _calculate_confidence 函数"""

    def test_high_confidence(self):
        """高置信度"""
        confidence = _calculate_confidence(0.9, 0.001, 30)
        assert confidence > 0.8

    def test_low_confidence(self):
        """低置信度"""
        confidence = _calculate_confidence(0.3, 0.1, 5)
        assert confidence < 0.5

    def test_confidence_bounds(self):
        """置信度边界"""
        confidence = _calculate_confidence(1.0, 0.0, 100)
        assert 0 <= confidence <= 1


class TestAutoLearner:
    """测试 AutoLearner 类"""

    def test_learner_basic(self):
        """基本功能测试"""
        df = create_test_data()
        learner = AutoLearner()
        suggestions = learner.learn(df, correlation_threshold=0.5, min_confidence=0.6)

        assert isinstance(suggestions, list)
        assert len(suggestions) > 0
        assert learner.last_correlations is not None
        assert learner.last_suggestions is not None

    def test_learner_with_existing_kb(self):
        """带已有知识库的测试"""
        from src.knowledge_base import KnowledgeBase

        df = create_test_data()
        existing_kb = KnowledgeBase([{
            "source_indicator": "指标A",
            "target_indicator": "指标B",
            "relation_type": "positive",
            "description": "已知",
            "confidence": 0.9
        }])

        learner = AutoLearner(existing_kb)
        suggestions = learner.learn(df, correlation_threshold=0.5, min_confidence=0.6)

        # 确保排除A-B
        for sug in suggestions:
            pair = {sug["source_indicator"], sug["target_indicator"]}
            assert pair != {"指标A", "指标B"}


class TestSaveSuggestions:
    """测试 save_suggestions 函数"""

    def test_save_json(self):
        """JSON格式保存测试"""
        suggestions = [
            {
                "source_indicator": "A",
                "target_indicator": "B",
                "relation_type": "positive",
                "description": "测试",
                "confidence": 0.8,
                "auto_learned": True,
                "correlation": 0.9,
                "p_value": 0.001,
                "sample_size": 12
            }
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "suggestions.json"
            save_suggestions(suggestions, str(output_path), format="json")

            assert output_path.exists()

            with open(output_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            assert "suggestions" in data
            assert len(data["suggestions"]) == 1

    def test_save_csv(self):
        """CSV格式保存测试"""
        suggestions = [
            {
                "source_indicator": "A",
                "target_indicator": "B",
                "relation_type": "positive",
                "description": "测试",
                "confidence": 0.8,
                "auto_learned": True,
                "correlation": 0.9,
                "p_value": 0.001,
                "sample_size": 12
            }
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "suggestions.csv"
            save_suggestions(suggestions, str(output_path), format="csv")

            assert output_path.exists()

            df = pd.read_csv(output_path)
            assert len(df) == 1
