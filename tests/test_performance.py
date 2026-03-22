"""
性能优化模块测试
测试向量化操作、滑动窗口和并行检测功能
"""
import pytest
import pandas as pd
import numpy as np
import time
from src.performance import (
    vectorized_detect_impossible_pairs,
    vectorized_detect_suspicious_pairs,
    vectorized_detect_trend_contradictions,
    parallel_detection,
    _vectorized_trend,
    _calculate_severity,
    Profiler,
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


@pytest.fixture
def large_df():
    """创建大规模测试数据（50科室×24个月）"""
    np.random.seed(42)
    indicators = [
        '抗菌药物使用率', '院内感染率', '床位使用率', '出院率',
        '平均住院日', '再入院率（30天）', '患者满意度', '手术并发症率'
    ]
    departments = [f'科室{i}' for i in range(50)]
    periods = [f'2024-{m:02d}' for m in range(1, 25)]

    data = {
        'indicator_name': [],
        'period': [],
        'value': [],
        'unit': [],
        'department': [],
    }

    for dept in departments:
        for period in periods:
            for ind in indicators:
                data['indicator_name'].append(ind)
                data['period'].append(period)
                # 生成合理的随机值
                if '使用率' in ind or '率' in ind:
                    data['value'].append(np.random.uniform(20, 100))
                elif '住院日' in ind:
                    data['value'].append(np.random.uniform(5, 15))
                elif '满意度' in ind:
                    data['value'].append(np.random.uniform(70, 95))
                else:
                    data['value'].append(np.random.uniform(0, 10))
                data['unit'].append('%' if '率' in ind or '满意度' in ind else '天' if '住院日' in ind else '%')
                data['department'].append(dept)

    return pd.DataFrame(data)


class TestVectorizedTrend:
    """测试向量化趋势计算"""

    def test_vectorized_trend_upward(self):
        """测试上升趋势"""
        values = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        trend = _vectorized_trend(values)
        assert trend > 0

    def test_vectorized_trend_downward(self):
        """测试下降趋势"""
        values = np.array([5.0, 4.0, 3.0, 2.0, 1.0])
        trend = _vectorized_trend(values)
        assert trend < 0

    def test_vectorized_trend_flat(self):
        """测试平稳趋势"""
        values = np.array([5.0, 5.0, 5.0, 5.0, 5.0])
        trend = _vectorized_trend(values)
        assert abs(trend) < 0.01

    def test_vectorized_trend_short(self):
        """测试短序列"""
        values = np.array([5.0])
        trend = _vectorized_trend(values)
        assert trend == 0.0


class TestVectorizedDetectImpossiblePairs:
    """测试向量化不可能组合检测"""

    def test_detect_impossible_pairs(self, sample_df, sample_kb):
        """测试不可能组合检测"""
        paradoxes = vectorized_detect_impossible_pairs(sample_df, sample_kb)

        assert len(paradoxes) > 0
        # 抗菌药物使用率<20% 同时 院内感染率<1% 应该被检测到
        found = False
        for p in paradoxes:
            if '抗菌药物使用率' in p['indicator_pair'] and '院内感染率' in p['indicator_pair']:
                found = True
                assert p['relation_type'] == 'impossible'
                assert p['severity'] > 0
                assert len(p['periods']) > 0
                break
        assert found, "应该检测到抗菌药物使用率和院内感染率的不可能组合"

    def test_no_false_positives(self, sample_kb):
        """测试无不可能组合时不会误报"""
        data = {
            'indicator_name': ['抗菌药物使用率', '院内感染率'],
            'period': ['2024-01', '2024-01'],
            'value': [50.0, 5.0],  # 正常值，不应该触发
            'unit': ['%', '%'],
            'department': ['全院', '全院'],
        }
        df = pd.DataFrame(data)
        paradoxes = vectorized_detect_impossible_pairs(df, sample_kb)
        # 正常值不应该被检测为不可能组合
        assert len(paradoxes) == 0


class TestVectorizedDetectSuspiciousPairs:
    """测试向量化可疑组合检测"""

    def test_detect_suspicious_pairs(self, sample_df, sample_kb):
        """测试可疑组合检测"""
        paradoxes = vectorized_detect_suspicious_pairs(sample_df, sample_kb)

        assert len(paradoxes) > 0
        # 床位使用率>95% 同时 出院率>95% 应该被检测到
        found = False
        for p in paradoxes:
            if '床位使用率' in p['indicator_pair'] and '出院率' in p['indicator_pair']:
                found = True
                assert p['relation_type'] == 'suspicious'
                assert p['severity'] > 0
                break
        assert found, "应该检测到床位使用率和出院率的可疑组合"


class TestVectorizedDetectTrendContradictions:
    """测试向量化趋势矛盾检测"""

    def test_detect_trend_contradictions(self, trend_df, sample_kb):
        """测试趋势矛盾检测"""
        contradictions = vectorized_detect_trend_contradictions(trend_df, sample_kb)

        assert len(contradictions) > 0
        # 平均住院日下降 + 再入院率上升 应该是矛盾
        found = False
        for c in contradictions:
            pair = c['indicator_pair']
            pair_str = str(pair)
            if '平均住院日' in pair_str and '再入院率' in pair_str:
                found = True
                assert c['relation_type'] == 'positive'
                assert c['source_trend'] < 0  # 平均住院日下降
                assert c['target_trend'] > 0  # 再入院率上升
                break
        assert found, "应该检测到平均住院日和再入院率的趋势矛盾"

    def test_sliding_window(self, sample_kb):
        """测试滑动窗口功能"""
        # 创建4个月的数据
        data = {
            'indicator_name': ['平均住院日'] * 4 + ['再入院率（30天）'] * 4,
            'period': ['2024-01', '2024-02', '2024-03', '2024-04'] * 2,
            'value': [8.5, 7.8, 7.0, 6.5, 5.0, 5.8, 6.5, 7.5],
            'unit': ['天', '天', '天', '天', '%', '%', '%', '%'],
            'department': ['全院'] * 8,
        }
        df = pd.DataFrame(data)

        # 使用滑动窗口检测
        contradictions = vectorized_detect_trend_contradictions(df, sample_kb, window_size=3)
        assert len(contradictions) > 0


class TestParallelDetection:
    """测试并行检测"""

    def test_parallel_detection_single_worker(self, sample_df, sample_kb):
        """测试单worker模式"""
        results = parallel_detection(sample_df, sample_kb, n_workers=1)

        assert 'impossible_pairs' in results
        assert 'suspicious_pairs' in results
        assert 'trend_contradictions' in results

    def test_parallel_detection_multi_worker(self, sample_df, sample_kb):
        """测试多worker模式"""
        results = parallel_detection(sample_df, sample_kb, n_workers=4)

        assert 'impossible_pairs' in results
        assert 'suspicious_pairs' in results
        assert 'trend_contradictions' in results

    def test_parallel_detection_large_data(self, large_df, sample_kb):
        """测试大规模数据并行处理"""
        start_time = time.time()
        results = parallel_detection(large_df, sample_kb, n_workers=4)
        elapsed = time.time() - start_time

        # 并行处理应该在合理时间内完成
        assert elapsed < 30, f"并行处理耗时过长: {elapsed:.2f}秒"
        assert 'impossible_pairs' in results
        assert 'suspicious_pairs' in results


class TestProfiler:
    """测试性能分析器"""

    def test_profiler_disabled(self):
        """测试禁用状态下的性能分析器"""
        profiler = Profiler(enabled=False)

        with profiler:
            _ = [i ** 2 for i in range(100)]

        stats = profiler.get_stats()
        assert stats == ""

    def test_profiler_enabled(self):
        """测试启用状态下的性能分析器"""
        profiler = Profiler(enabled=True)

        with profiler:
            _ = [i ** 2 for i in range(1000)]

        stats = profiler.get_stats()
        assert "performance" in stats.lower() or "cprofile" in stats.lower() or stats != ""


class TestCalculateSeverity:
    """测试严重程度计算"""

    def test_severity_calculation(self):
        """测试严重程度计算"""
        severity = _calculate_severity(confidence=0.95, suspicious_count=3, total_count=3)
        assert severity > 0
        assert severity <= 100

    def test_severity_zero_total(self):
        """测试零总数的情况"""
        severity = _calculate_severity(confidence=0.95, suspicious_count=0, total_count=0)
        assert severity == 0

    def test_severity_max(self):
        """测试最大严重程度"""
        severity = _calculate_severity(confidence=1.0, suspicious_count=10, total_count=10)
        assert severity == 100
