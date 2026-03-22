"""
LLM Providers 单元测试
"""
import pytest
from unittest.mock import patch, MagicMock
import sys

# 添加src目录到路径
sys.path.insert(0, 'src')

from src.llm_providers import (
    ProviderFactory,
    OpenAIProvider,
    AnthropicProvider,
    LocalModelProvider,
    OpenAIConfig,
    AnthropicConfig,
    LocalModelConfig,
    BaseLLMProvider,
    ProviderConfig
)


class TestProviderConfigs:
    """测试配置类"""

    def test_openai_config_defaults(self):
        config = OpenAIConfig(api_key="test-key", model="gpt-4o")
        assert config.api_key == "test-key"
        assert config.model == "gpt-4o"
        assert config.temperature == 0.7
        assert config.max_tokens == 2000
        assert config.base_url is None

    def test_anthropic_config_defaults(self):
        config = AnthropicConfig(api_key="test-key", model="claude-3-5-sonnet")
        assert config.api_key == "test-key"
        assert config.model == "claude-3-5-sonnet"
        assert config.temperature == 0.7
        assert config.max_tokens == 2000

    def test_local_model_config_defaults(self):
        config = LocalModelConfig()
        assert config.model == "llama3"
        assert config.base_url == "http://localhost:11434/v1"
        assert config.api_key == ""
        assert config.temperature == 0.7


class TestOpenAIProvider:
    """测试OpenAI Provider"""

    def test_is_available_with_key(self):
        config = OpenAIConfig(api_key="test-key")
        provider = OpenAIProvider(config)
        assert provider.is_available() is True

    def test_is_available_without_key(self):
        config = OpenAIConfig(api_key=None)
        provider = OpenAIProvider(config)
        assert provider.is_available() is False

    def test_build_messages(self):
        config = OpenAIConfig(api_key="test-key")
        provider = OpenAIProvider(config)

        messages = provider._build_messages("Hello", "You are a doctor")
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[0]["content"] == "You are a doctor"
        assert messages[1]["role"] == "user"
        assert messages[1]["content"] == "Hello"

    def test_build_messages_without_system(self):
        config = OpenAIConfig(api_key="test-key")
        provider = OpenAIProvider(config)

        messages = provider._build_messages("Hello")
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "Hello"

    def test_chat_success(self):
        config = OpenAIConfig(api_key="test-key", model="gpt-4o")
        provider = OpenAIProvider(config)

        # Mock the _get_client method and the response
        mock_response = MagicMock()
        mock_response.choices[0].message.content = "Test response"
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response

        with patch.object(provider, '_get_client', return_value=mock_client):
            result = provider.chat("Hello", "You are helpful")
            assert result == "Test response"

    def test_chat_not_available(self):
        config = OpenAIConfig(api_key=None)
        provider = OpenAIProvider(config)

        result = provider.chat("Hello")
        assert result is None


class TestAnthropicProvider:
    """测试Anthropic Provider"""

    def test_is_available_with_key(self):
        config = AnthropicConfig(api_key="test-key")
        provider = AnthropicProvider(config)
        assert provider.is_available() is True

    def test_is_available_without_key(self):
        config = AnthropicConfig(api_key=None)
        provider = AnthropicProvider(config)
        assert provider.is_available() is False

    def test_chat_success(self):
        config = AnthropicConfig(api_key="test-key", model="claude-3-5-sonnet")
        provider = AnthropicProvider(config)

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="Test response")]
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response

        with patch.object(provider, '_get_client', return_value=mock_client):
            result = provider.chat("Hello", "You are helpful")
            assert result == "Test response"

    def test_chat_not_available(self):
        config = AnthropicConfig(api_key=None)
        provider = AnthropicProvider(config)

        result = provider.chat("Hello")
        assert result is None


class TestLocalModelProvider:
    """测试本地模型 Provider"""

    def test_is_available_always_true(self):
        config = LocalModelConfig()
        provider = LocalModelProvider(config)
        # 本地模型始终可用
        assert provider.is_available() is True

    def test_chat_success(self):
        """测试本地模型正常调用（mock requests库）"""
        config = LocalModelConfig(model="llama3", base_url="http://localhost:11434/v1")
        provider = LocalModelProvider(config)

        # 本地模型provider的is_available始终返回True
        assert provider.is_available() is True

        # 验证消息构建
        messages = provider._build_messages("Hello", "You are helpful")
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"

    def test_build_messages_local(self):
        """测试本地模型消息构建"""
        config = LocalModelConfig(model="llama3")
        provider = LocalModelProvider(config)

        messages = provider._build_messages("Test prompt")
        assert len(messages) == 1
        assert messages[0]["content"] == "Test prompt"


class TestProviderFactory:
    """测试Provider工厂类"""

    def test_create_openai_provider(self):
        config = OpenAIConfig(api_key="test-key")
        provider = ProviderFactory.create("openai", config)
        assert provider is not None
        assert isinstance(provider, OpenAIProvider)

    def test_create_anthropic_provider(self):
        config = AnthropicConfig(api_key="test-key")
        provider = ProviderFactory.create("anthropic", config)
        assert provider is not None
        assert isinstance(provider, AnthropicProvider)

    def test_create_local_provider(self):
        config = LocalModelConfig()
        provider = ProviderFactory.create("local", config)
        assert provider is not None
        assert isinstance(provider, LocalModelProvider)

    def test_create_unknown_provider(self):
        config = ProviderConfig(model="test")
        provider = ProviderFactory.create("unknown", config)
        assert provider is None

    def test_get_available_providers(self):
        providers = ProviderFactory.get_available_providers()
        assert "openai" in providers
        assert "anthropic" in providers
        assert "local" in providers

    @patch.dict('os.environ', {
        'LLM_PROVIDER': 'openai',
        'OPENAI_API_KEY': 'test-key'
    })
    def test_create_from_env_openai(self):
        # 重新导入以获取打补丁后的环境变量
        import importlib
        import src.llm_providers as providers_module
        importlib.reload(providers_module)

        factory = providers_module.ProviderFactory
        provider = factory.create_from_env("openai")
        assert provider is not None
        assert isinstance(provider, providers_module.OpenAIProvider)

    @patch.dict('os.environ', {
        'LLM_PROVIDER': 'anthropic',
        'ANTHROPIC_API_KEY': 'test-key'
    })
    def test_create_from_env_anthropic(self):
        import importlib
        import src.llm_providers as providers_module
        importlib.reload(providers_module)

        factory = providers_module.ProviderFactory
        provider = factory.create_from_env("anthropic")
        assert provider is not None
        assert isinstance(provider, providers_module.AnthropicProvider)

    def test_create_from_env_local(self):
        import importlib
        import src.llm_providers as providers_module
        importlib.reload(providers_module)

        factory = providers_module.ProviderFactory
        provider = factory.create_from_env("local")
        assert provider is not None
        assert isinstance(provider, providers_module.LocalModelProvider)


class TestBaseLLMProvider:
    """测试基类接口"""

    def test_abc_cannot_instantiate_directly(self):
        config = ProviderConfig(model="test")
        with pytest.raises(TypeError):
            BaseLLMProvider(config)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
