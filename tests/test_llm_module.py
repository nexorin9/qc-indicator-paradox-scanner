"""
LLM模块单元测试
使用 mock 测试LLM功能
"""
import pytest
from unittest.mock import patch, MagicMock
from src.llm_module import (
    LLMAnalyzer,
    LLMConfig,
    graceful_llm_fallback
)


class TestLLMConfig:
    """测试LLMConfig数据类"""

    def test_default_config(self):
        """测试默认配置"""
        config = LLMConfig()
        assert config.model == "gpt-4o"
        assert config.temperature == 0.7
        assert config.max_tokens == 1000
        assert config.api_key is None
        assert config.base_url is None

    def test_custom_config(self):
        """测试自定义配置"""
        config = LLMConfig(
            api_key="test-key",
            model="gpt-3.5-turbo",
            temperature=0.5,
            max_tokens=500,
            base_url="https://custom.api.com"
        )
        assert config.api_key == "test-key"
        assert config.model == "gpt-3.5-turbo"
        assert config.temperature == 0.5
        assert config.max_tokens == 500
        assert config.base_url == "https://custom.api.com"


class TestLLMAnalyzer:
    """测试LLMAnalyzer类"""

    def test_init_without_api_key(self):
        """测试无API key初始化"""
        analyzer = LLMAnalyzer()
        assert not analyzer.is_available

    def test_init_with_api_key(self):
        """测试带API key初始化"""
        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)
        assert analyzer.is_available

    def test_is_available_property(self):
        """测试is_available属性"""
        # 无key时不可用
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)
        assert not analyzer.is_available

        # 有key时可用
        config = LLMConfig(api_key="valid-key")
        analyzer = LLMAnalyzer(config)
        assert analyzer.is_available

    @patch('openai.OpenAI')
    def test_call_llm_success(self, mock_openai_class):
        """测试成功调用LLM"""
        # 设置mock
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "测试响应"

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        result = analyzer._call_llm("test prompt", "system prompt")

        assert result == "测试响应"
        mock_client.chat.completions.create.assert_called_once()

    def test_call_llm_not_available(self):
        """测试LLM不可用时返回None"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        result = analyzer._call_llm("test prompt", "system prompt")

        assert result is None

    def test_fallback_explain_paradox(self):
        """测试降级解释生成"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("抗菌药物使用率", "院内感染率"),
            "actual_values": {
                "抗菌药物使用率": [15.0, 16.0, 14.0],
                "院内感染率": [0.5, 0.6, 0.4]
            },
            "severity": 85,
            "description": "抗菌药物使用率极低同时院内感染率也极低",
            "relation_type": "impossible",
            "periods": ["2024-01", "2024-02", "2024-03"]
        }

        explanation = analyzer._fallback_explain_paradox(paradox)

        assert "严重悖论" in explanation
        assert "抗菌药物使用率" in explanation
        assert "院内感染率" in explanation
        assert "85" in explanation

    def test_fallback_generate_recommendations(self):
        """测试降级建议生成"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("抗菌药物使用率", "院内感染率"),
            "severity": 85,
            "relation_type": "impossible"
        }

        recommendations = analyzer._fallback_generate_recommendations(paradox)

        assert len(recommendations) > 0
        assert any("数据" in r for r in recommendations)
        # impossible类型应该有数据造假相关建议
        assert any("造假" in r for r in recommendations)

        # 高严重程度suspicious类型应该有更多建议
        high_severity_paradox = {
            "indicator_pair": ("床位使用率", "出院率"),
            "severity": 90,
            "relation_type": "suspicious"
        }
        high_recs = analyzer._fallback_generate_recommendations(high_severity_paradox)
        # suspicious类型应该有追踪来源科室的建议
        assert any("追踪" in r or "来源" in r for r in high_recs)


class TestInferHiddenRelations:
    """测试隐藏关系推断"""

    def test_infer_hidden_relations_not_available(self):
        """测试LLM不可用时返回空列表"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        indicators = ["抗菌药物使用率", "院内感染率"]
        kb_relations = []

        result = analyzer.infer_hidden_relations(indicators, kb_relations)

        assert result == []

    @patch('openai.OpenAI')
    def test_infer_hidden_relations_success(self, mock_openai_class):
        """测试成功推断隐藏关系"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '''[
            {"source_indicator": "平均住院日", "target_indicator": "患者满意度", "relation_type": "negative", "description": "平均住院日越长，患者满意度通常越低", "confidence": 0.85}
        ]'''

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        indicators = ["平均住院日", "患者满意度", "床位使用率"]
        kb_relations = [
            {"source_indicator": "抗菌药物使用率", "target_indicator": "院内感染率", "relation_type": "impossible"}
        ]

        result = analyzer.infer_hidden_relations(indicators, kb_relations)

        assert len(result) == 1
        assert result[0]["source_indicator"] == "平均住院日"
        assert result[0]["target_indicator"] == "患者满意度"
        assert result[0]["relation_type"] == "negative"

    @patch('openai.OpenAI')
    def test_infer_hidden_relations_filters_existing(self, mock_openai_class):
        """测试推断时过滤已存在的关系"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '''[
            {"source_indicator": "抗菌药物使用率", "target_indicator": "院内感染率", "relation_type": "impossible", "description": "已存在", "confidence": 0.95}
        ]'''

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        indicators = ["抗菌药物使用率", "院内感染率"]
        kb_relations = [
            {"source_indicator": "抗菌药物使用率", "target_indicator": "院内感染率", "relation_type": "impossible"}
        ]

        result = analyzer.infer_hidden_relations(indicators, kb_relations)

        # 应该过滤掉已存在的关系
        assert len(result) == 0


class TestExplainParadox:
    """测试悖论解释"""

    def test_explain_paradox_uses_fallback(self):
        """测试LLM不可用时使用降级解释"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("床位使用率", "出院率"),
            "severity": 75,
            "description": "床位使用率和出院率同时超过95%",
            "relation_type": "suspicious",
            "periods": ["2024-01"],
            "actual_values": {
                "床位使用率": [96.0],
                "出院率": [97.0]
            }
        }

        explanation = analyzer.explain_paradox(paradox)

        assert "床位使用率" in explanation
        assert "离线模式" in explanation

    @patch('openai.OpenAI')
    def test_explain_paradox_success(self, mock_openai_class):
        """测试成功生成悖论解释"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "这两个指标同时极高可能存在数据问题。"

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("床位使用率", "出院率"),
            "severity": 75,
            "description": "床位使用率和出院率同时超过95%",
            "relation_type": "suspicious",
            "periods": ["2024-01"],
            "actual_values": {
                "床位使用率": [96.0],
                "出院率": [97.0]
            }
        }

        explanation = analyzer.explain_paradox(paradox)

        assert "数据问题" in explanation


class TestGenerateRecommendations:
    """测试建议生成"""

    def test_generate_recommendations_uses_fallback(self):
        """测试LLM不可用时使用降级建议"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("抗菌药物使用率", "院内感染率"),
            "severity": 85,
            "relation_type": "impossible"
        }

        recommendations = analyzer.generate_recommendations(paradox)

        assert len(recommendations) > 0
        assert any("离线" in r or "API" in r for r in recommendations)

    @patch('openai.OpenAI')
    def test_generate_recommendations_success(self, mock_openai_class):
        """测试成功生成建议"""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '["建议1", "建议2", "建议3"]'

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_class.return_value = mock_client

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        paradox = {
            "indicator_pair": ("床位使用率", "出院率"),
            "severity": 75,
            "relation_type": "suspicious"
        }

        recommendations = analyzer.generate_recommendations(paradox)

        assert len(recommendations) == 3
        assert "建议1" in recommendations


class TestGracefulLLMFallback:
    """测试LLM降级处理"""

    def test_graceful_llm_fallback_no_llm(self):
        """测试无LLM时的降级处理"""
        paradoxes = [
            {
                "indicator_pair": ("抗菌药物使用率", "院内感染率"),
                "severity": 85,
                "relation_type": "impossible"
            }
        ]

        result = graceful_llm_fallback(paradoxes)

        assert len(result) == 1
        assert result[0]["llm_explanation"] is None
        assert len(result[0]["recommendations"]) == 0
        assert len(result[0]["rule_based_recommendations"]) > 0

    def test_graceful_llm_fallback_high_severity(self):
        """测试高严重程度的降级建议"""
        paradoxes = [
            {
                "indicator_pair": ("床位使用率", "出院率"),
                "severity": 90,
                "relation_type": "suspicious"
            }
        ]

        result = graceful_llm_fallback(paradoxes)

        assert any("高优先级" in r for r in result[0]["rule_based_recommendations"])

    def test_graceful_llm_fallback_impossible_type(self):
        """测试impossible类型的特殊建议"""
        paradoxes = [
            {
                "indicator_pair": ("抗菌药物使用率", "院内感染率"),
                "severity": 85,
                "relation_type": "impossible"
            }
        ]

        result = graceful_llm_fallback(paradoxes)

        assert any("数据造假" in r or "数据" in r for r in result[0]["rule_based_recommendations"])


class TestDirectAPICall:
    """测试直接API调用（当OpenAI SDK不可用时）"""

    @patch('requests.post')
    def test_call_llm_direct_success(self, mock_post):
        """测试直接API调用成功"""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "直接API响应"}}]
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        # 直接调用内部方法（会走到requests路径，因为模块已经加载OpenAI）
        result = analyzer._call_llm_direct("test prompt", "system prompt")
        assert result == "直接API响应"
        mock_post.assert_called_once()

    @patch('requests.post')
    def test_call_llm_direct_handles_error(self, mock_post):
        """测试直接API调用错误处理"""
        import requests
        mock_post.side_effect = requests.exceptions.Timeout("Connection timeout")

        config = LLMConfig(api_key="test-key")
        analyzer = LLMAnalyzer(config)

        result = analyzer._call_llm_direct("test prompt", "system prompt")
        assert result is None


class TestConfigValidation:
    """测试配置验证"""

    def test_config_with_all_fields(self):
        """测试完整配置"""
        config = LLMConfig(
            api_key="key-123",
            model="claude-3-5-sonnet",
            temperature=0.9,
            max_tokens=2000,
            base_url="https://api.anthropic.com"
        )
        assert config.api_key == "key-123"
        assert config.model == "claude-3-5-sonnet"
        assert config.temperature == 0.9
        assert config.max_tokens == 2000
        assert config.base_url == "https://api.anthropic.com"

    def test_analyzer_with_custom_config(self):
        """测试使用自定义配置的分析器"""
        config = LLMConfig(
            api_key="custom-key",
            model="custom-model",
            temperature=0.5,
            max_tokens=500
        )
        analyzer = LLMAnalyzer(config)
        assert analyzer.config.api_key == "custom-key"
        assert analyzer.config.model == "custom-model"
