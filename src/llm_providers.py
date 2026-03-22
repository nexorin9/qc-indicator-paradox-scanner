"""
LLM Providers Module
支持多个 LLM API 提供商（OpenAI、Anthropic、本地模型），实现灵活切换
"""
import os
import logging
from abc import ABC, abstractmethod
from typing import Optional, Any
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class ProviderConfig:
    """Provider配置基类"""
    model: str
    temperature: float = 0.7
    max_tokens: int = 2000
    api_key: Optional[str] = None
    base_url: Optional[str] = None


@dataclass
class OpenAIConfig(ProviderConfig):
    """OpenAI配置"""
    model: str = "gpt-4o"
    api_key: Optional[str] = None
    base_url: Optional[str] = None


@dataclass
class AnthropicConfig(ProviderConfig):
    """Anthropic配置"""
    model: str = "claude-3-5-sonnet"
    api_key: Optional[str] = None


@dataclass
class LocalModelConfig(ProviderConfig):
    """本地模型配置"""
    model: str = "llama3"
    api_key: Optional[str] = ""
    base_url: str = "http://localhost:11434/v1"


class BaseLLMProvider(ABC):
    """LLM Provider抽象基类"""

    def __init__(self, config: ProviderConfig):
        self.config = config

    @abstractmethod
    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False
    ) -> Optional[str]:
        """
        发送聊天请求

        Args:
            prompt: 用户提示
            system_prompt: 系统提示
            stream: 是否使用流式输出

        Returns:
            LLM响应内容，失败时返回None
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """检查provider是否可用"""
        pass

    def _build_messages(
        self,
        prompt: str,
        system_prompt: Optional[str] = None
    ) -> list[dict[str, str]]:
        """构建消息列表"""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API Provider"""

    def __init__(self, config: OpenAIConfig):
        super().__init__(config)
        self._client = None

    def _get_client(self):
        """延迟初始化OpenAI客户端"""
        if self._client is None:
            try:
                from openai import OpenAI
                client_params = {"api_key": self.config.api_key}
                if self.config.base_url:
                    client_params["base_url"] = self.config.base_url
                self._client = OpenAI(**client_params)
            except ImportError:
                logger.error("OpenAI SDK未安装，请运行: pip install openai")
                return None
            except Exception as e:
                logger.error(f"初始化OpenAI客户端失败: {e}")
                return None
        return self._client

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False
    ) -> Optional[str]:
        """发送聊天请求到OpenAI API"""
        if not self.is_available():
            return None

        client = self._get_client()
        if client is None:
            return None

        try:
            messages = self._build_messages(prompt, system_prompt)

            response = client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                stream=stream
            )

            if stream:
                full_content = ""
                for chunk in response:
                    if hasattr(chunk.choices[0], 'delta') and chunk.choices[0].delta.content:
                        full_content += chunk.choices[0].delta.content
                return full_content
            else:
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"OpenAI API调用失败: {e}")
            return None

    def is_available(self) -> bool:
        """检查OpenAI是否可用"""
        return bool(self.config.api_key)


class AnthropicProvider(BaseLLMProvider):
    """Anthropic API Provider (Claude)"""

    def __init__(self, config: AnthropicConfig):
        super().__init__(config)
        self._client = None

    def _get_client(self):
        """延迟初始化Anthropic客户端"""
        if self._client is None:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self.config.api_key)
            except ImportError:
                logger.error("Anthropic SDK未安装，请运行: pip install anthropic")
                return None
            except Exception as e:
                logger.error(f"初始化Anthropic客户端失败: {e}")
                return None
        return self._client

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False
    ) -> Optional[str]:
        """发送聊天请求到Anthropic API"""
        if not self.is_available():
            return None

        client = self._get_client()
        if client is None:
            return None

        try:
            # Anthropic使用不同的API格式
            extra_kwargs = {
                "model": self.config.model,
                "max_tokens": self.config.max_tokens,
                "temperature": self.config.temperature,
            }

            if system_prompt:
                extra_kwargs["system"] = system_prompt

            if stream:
                full_content = ""
                with client.messages.stream(
                    messages=[{"role": "user", "content": prompt}],
                    **extra_kwargs
                ) as stream_response:
                    for chunk in stream_response.text_stream:
                        full_content += chunk
                return full_content
            else:
                response = client.messages.create(
                    messages=[{"role": "user", "content": prompt}],
                    **extra_kwargs
                )
                return response.content[0].text

        except Exception as e:
            logger.error(f"Anthropic API调用失败: {e}")
            return None

    def is_available(self) -> bool:
        """检查Anthropic是否可用"""
        return bool(self.config.api_key)


class LocalModelProvider(BaseLLMProvider):
    """本地模型 Provider (如 Ollama)"""

    def __init__(self, config: LocalModelConfig):
        super().__init__(config)

    def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False
    ) -> Optional[str]:
        """发送聊天请求到本地模型"""
        if not self.is_available():
            return None

        try:
            import requests

            base_url = self.config.base_url or "http://localhost:11434/v1/chat/completions"

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            headers = {}
            if self.config.api_key:
                headers["Authorization"] = f"Bearer {self.config.api_key}"

            data = {
                "model": self.config.model,
                "messages": messages,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "stream": stream
            }

            response = requests.post(
                base_url,
                headers=headers,
                json=data,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()

            if stream:
                # 流式响应需要逐行解析
                full_content = ""
                for line in response.iter_lines():
                    if line:
                        try:
                            import json
                            chunk_data = json.loads(line.decode('utf-8'))
                            if 'choices' in chunk_data:
                                delta = chunk_data['choices'][0].get('delta', {})
                                content = delta.get('content', '')
                                full_content += content
                        except (json.JSONDecodeError, KeyError):
                            continue
                return full_content
            else:
                return result["choices"][0]["message"]["content"]

        except ImportError:
            logger.error("requests库未安装")
            return None
        except Exception as e:
            logger.error(f"本地模型API调用失败: {e}")
            return None

    def is_available(self) -> bool:
        """检查本地模型是否可用"""
        # 本地模型始终可用（即使没有配置api_key）
        return True


class ProviderFactory:
    """LLM Provider工厂类"""

    _PROVIDERS = {
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "local": LocalModelProvider,
    }

    @classmethod
    def create(
        cls,
        provider_name: str,
        config: ProviderConfig
    ) -> Optional[BaseLLMProvider]:
        """
        根据配置创建对应的LLM provider

        Args:
            provider_name: provider名称 ("openai" | "anthropic" | "local")
            config: provider配置

        Returns:
            对应的provider实例，失败时返回None
        """
        provider_class = cls._PROVIDERS.get(provider_name.lower())
        if provider_class is None:
            logger.error(f"未知的provider: {provider_name}")
            return None

        return provider_class(config)

    @classmethod
    def create_from_env(cls, provider_name: Optional[str] = None) -> Optional[BaseLLMProvider]:
        """
        从环境变量创建provider

        Args:
            provider_name: provider名称，如果为None则从环境变量读取

        Returns:
            对应的provider实例
        """
        if provider_name is None:
            provider_name = os.getenv("LLM_PROVIDER", "openai")

        provider_name = provider_name.lower()

        if provider_name == "openai":
            config = OpenAIConfig(
                api_key=os.getenv("OPENAI_API_KEY"),
                model=os.getenv("OPENAI_MODEL", "gpt-4o"),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2000")),
                base_url=os.getenv("OPENAI_API_BASE") or None
            )
        elif provider_name == "anthropic":
            config = AnthropicConfig(
                api_key=os.getenv("ANTHROPIC_API_KEY"),
                model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet"),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2000"))
            )
        elif provider_name == "local":
            config = LocalModelConfig(
                model=os.getenv("LOCAL_MODEL", "llama3"),
                api_key=os.getenv("LOCAL_API_KEY") or "",
                base_url=os.getenv("LOCAL_API_BASE", "http://localhost:11434/v1"),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2000"))
            )
        else:
            logger.error(f"未知的provider: {provider_name}")
            return None

        return cls.create(provider_name, config)

    @classmethod
    def get_available_providers(cls) -> list[str]:
        """获取所有可用的provider名称"""
        return list(cls._PROVIDERS.keys())
