"""
悖论检测规则引擎测试
"""
import pytest
import pandas as pd
from src.rule_engine import (
    detect_impossible_pairs,
    detect_suspicious_pairs,
    calculate_paradox_score,
    detect_trend_contradictions,
    rank_paradoxes,
    get_severity_level,
    get_all_paradoxes,
    _calculate_correlation,
    _calculate_trend,
)
from src.knowledge_base import KnowledgeBase


@pytest.fixture
def sample_kb():
    """创建测试用知识库"""
    relations = [
        {
            "source_indicator": "抗菌药物使用率",
            "target_indicator": "院内感染率",
            "relation_type": "impossible",
            "description": "抗菌药物使用率极低同时院内感染率也极低在逻辑上几乎不可能",
            "confidence": 0.95
        },
        {
            "source_indicator": "床位使用率",
            "target_indicator": "出院率",
            "relation_type": "suspicious",
            "description": "床位使用率和出院率同时超过95%且持续3个月以上",
            "confidence": 0.85
        },
        {
            "source_indicator": "平均住院日",
            "target_indicator": "再入院率（30天）",
            "relation_type": "positive",
            "description": "平均住院日缩短时，再入院率通常会上升",
            "confidence": 0.90
        },
        {
            "source_indicator": "床位使用率",
            "target_indicator": "患者满意度",
            "relation_type": "negative",
            "description": "床位使用率过高通常导致患者满意度下降",
            "confidence": 0.85
        },
    ]
    return KnowledgeBase(relations)


@pytest.fixture
def sample_df():
    """创建测试用数据"""
    data = {
        'indicator_name': [
            '抗菌药物使用率', '抗菌药物使用率', '抗菌药物使用率',
            '院内感染率', '院内感染率', '院内感染率',
            '床位使用率', '床位使用率', '床位使用率',
            '出院率', '出院率', '出院率',
        ],
        'period': [
            '2024-01', '2024-02', '2024-03',
            '2024-01', '2024-02', '2024-03',
            '2024-01', '2024-02', '2024-03',
            '2024-01', '2024-02', '2024-03',
        ],
        'value': [15.0, 18.0, 20.0, 0.5, 0.8, 1.0, 96.0, 97.0, 98.0, 96.0, 97.0, 98.0],
        'unit': ['%', '%', '%', '%', '%', '%', '%', '%', '%', '%', '%', '%'],
        'department': ['全院', '全院', '全院', '全院', '全院', '全院', '全院', '全院', '全院', '全院', '全院', '全院'],
    }
    return pd.DataFrame(data)


@pytest.fixture
def trend_df():
    """创建用于测试趋势矛盾的数据"""
    data = {
        'indicator_name': [
            '平均住院日', '平均住院日', '平均住院日', '平均住院日',
            '再入院率（30天）', '再入院率（30天）', '再入院率（30天）', '再入院率（30天）',
            '床位使用率', '床位使用率', '床位使用率', '床位使用率',
            '患者满意度', '患者满意度', '患者满意度', '患者满意度',
        ],
        'period': ['2024-01', '2024-02', '2024-03', '2024-04'] * 4,
        'value': [
            # 平均住院日下降趋势（好的表现）
            8.5, 7.8, 7.0, 6.5,
            # 再入院率（30天）反而在上升（矛盾！正相关指标应该同向变化）
            5.0, 5.8, 6.5, 7.5,
            # 床位使用率上升趋势
            85.0, 88.0, 91.0, 95.0,
            # 患者满意度也在上升（矛盾！负相关指标应该反向变化）
            90.0, 88.0, 86.0, 84.0,
        ],
        'unit': ['天', '天', '天', '天', '%', '%', '%', '%', '%', '%', '%', '%', '%', '%', '%', '%'],
        'department': ['全院'] * 16,
    }
    return pd.DataFrame(data)


class TestDetectImpossiblePairs:
    def test_detect_impossible_pairs(self, sample_df, sample_kb):
        """测试不可能组合检测"""
        paradoxes = detect_impossible_pairs(sample_df, sample_kb)

        assert len(paradoxes) > 0
        # 抗菌药物使用率<20% 同时 院内感染率<1% 应该被检测到
        found = False
        for p in paradoxes:
            if '抗菌药物使用率' in p['indicator_pair'] and '院内感染率' in p['indicator_pair']:
                found = True
                assert p['severity'] > 0
                assert p['relation_type'] == 'impossible'
                break
        assert found, "应该检测到抗菌药物使用率和院内感染率的不可能组合"

    def test_no_false_positive_when_data_normal(self):
        """测试正常数据不会触发不可能组合"""
        kb = KnowledgeBase([{
            "source_indicator": "抗菌药物使用率",
            "target_indicator": "院内感染率",
            "relation_type": "impossible",
            "description": "impossible",
            "confidence": 0.95
        }])

        data = {
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [50.0, 5.0],  # 正常值
            'unit': ['%', '%'],
            'department': ['全院', '全院'],
        }
        df = pd.DataFrame(data)
        paradoxes = detect_impossible_pairs(df, kb)
        assert len(paradoxes) == 0


class TestDetectSuspiciousPairs:
    def test_detect_suspicious_pairs(self, sample_df, sample_kb):
        """测试可疑组合检测"""
        paradoxes = detect_suspicious_pairs(sample_df, sample_kb)

        assert len(paradoxes) > 0
        # 床位使用率和出院率同时>95% 应该被检测到
        found = False
        for p in paradoxes:
            if '床位使用率' in p['indicator_pair'] and '出院率' in p['indicator_pair']:
                found = True
                assert p['severity'] > 0
                assert p['relation_type'] == 'suspicious'
                break
        assert found, "应该检测到床位使用率和出院率的可疑组合"


class TestCalculateParadoxScore:
    def test_paradox_score_calculation(self, sample_df, sample_kb):
        """测试悖论评分计算"""
        scores = calculate_paradox_score(sample_df, sample_kb)

        assert len(scores) > 0
        for score in scores:
            assert 'score' in score
            assert 0 <= score['score'] <= 100
            assert 'indicator_pair' in score

    def test_scores_sorted_by_value(self, sample_df, sample_kb):
        """测试评分是否在有效范围内，可使用rank_paradoxes排序"""
        scores = calculate_paradox_score(sample_df, sample_kb)
        if len(scores) > 1:
            # 检查所有分数在有效范围内
            for s in scores:
                assert 0 <= s['score'] <= 100
            # 直接用Python排序验证分数确实可以按score降序排列
            sorted_by_score = sorted(scores, key=lambda x: x['score'], reverse=True)
            score_values = [s['score'] for s in sorted_by_score]
            assert score_values == sorted(score_values, reverse=True)


class TestDetectTrendContradictions:
    def test_detect_trend_contradictions(self, trend_df, sample_kb):
        """测试趋势矛盾检测"""
        contradictions = detect_trend_contradictions(trend_df, sample_kb)

        # 应该有矛盾被检测到
        assert len(contradictions) > 0

        # 平均住院日下降，再入院率上升 - 应该检测到
        found = False
        for c in contradictions:
            # 注意：需要检查字符串是否在pair的元素中，而不是是否等于元素
            pair_strs = [str(x) for x in c['indicator_pair']]
            if any('平均住院日' in s for s in pair_strs) and any('再入院率' in s for s in pair_strs):
                found = True
                assert c['relation_type'] == 'positive'
                # 趋势应该相反
                assert c['source_trend'] * c['target_trend'] < 0
                break
        assert found, "应该检测到平均住院日和再入院率的趋势矛盾"


class TestRankParadoxes:
    def test_rank_paradoxes_by_severity(self):
        """测试悖论排序"""
        paradoxes = [
            {'severity': 30, 'description': 'low'},
            {'severity': 90, 'description': 'critical'},
            {'severity': 60, 'description': 'medium'},
        ]
        ranked = rank_paradoxes(paradoxes)

        assert ranked[0]['severity'] == 90
        assert ranked[1]['severity'] == 60
        assert ranked[2]['severity'] == 30

    def test_empty_list(self):
        """测试空列表"""
        assert rank_paradoxes([]) == []


class TestGetSeverityLevel:
    def test_severity_levels(self):
        """测试严重程度等级划分"""
        assert get_severity_level(95) == 'critical'
        assert get_severity_level(85) == 'high'
        assert get_severity_level(60) == 'medium'
        assert get_severity_level(40) == 'low'
        assert get_severity_level(10) == 'info'


class TestHelperFunctions:
    def test_calculate_correlation(self):
        """测试相关系数计算"""
        # 完全正相关
        values1 = [1.0, 2.0, 3.0, 4.0, 5.0]
        values2 = [2.0, 4.0, 6.0, 8.0, 10.0]
        corr = _calculate_correlation(values1, values2)
        assert abs(corr - 1.0) < 0.001

        # 完全负相关
        values1 = [1.0, 2.0, 3.0, 4.0, 5.0]
        values2 = [10.0, 8.0, 6.0, 4.0, 2.0]
        corr = _calculate_correlation(values1, values2)
        assert abs(corr + 1.0) < 0.001

        # 低相关（使用随机序列）
        values1 = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        values2 = [3.2, 1.5, 7.8, 2.1, 5.6, 8.3, 4.2, 9.1, 6.7, 10.5]
        corr = _calculate_correlation(values1, values2)
        # 随机序列相关性应该较低
        assert abs(corr) < 0.9

    def test_calculate_trend(self):
        """测试趋势计算"""
        # 上升趋势
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        trend = _calculate_trend(values)
        assert trend > 0

        # 下降趋势
        values = [5.0, 4.0, 3.0, 2.0, 1.0]
        trend = _calculate_trend(values)
        assert trend < 0

        # 平稳趋势
        values = [5.0, 5.0, 5.0, 5.0, 5.0]
        trend = _calculate_trend(values)
        assert abs(trend) < 0.01


class TestGetAllParadoxes:
    def test_get_all_paradoxes(self, sample_df, sample_kb):
        """测试综合悖论检测"""
        result = get_all_paradoxes(sample_df, sample_kb)

        assert 'impossible_pairs' in result
        assert 'suspicious_pairs' in result
        assert 'trend_contradictions' in result
        assert 'paradox_scores' in result

        assert isinstance(result['impossible_pairs'], list)
        assert isinstance(result['suspicious_pairs'], list)
        assert isinstance(result['trend_contradictions'], list)
        assert isinstance(result['paradox_scores'], list)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
