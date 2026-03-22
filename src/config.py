"""
配置管理模块 - 质控指标悖论扫描器
支持 YAML 配置文件加载和访问
"""
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import yaml


class Config:
    """
    配置管理类

    提供配置文件的加载、访问和验证功能
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器

        Args:
            config_path: 配置文件路径（YAML 格式），如果为 None 则使用默认配置
        """
        self._config: Dict[str, Any] = {}
        self._config_path: Optional[str] = config_path
        self._loaded: bool = False

        if config_path is not None:
            self.load_config(config_path)

    def load_config(self, config_path: str) -> None:
        """
        从 YAML 文件加载配置

        Args:
            config_path: 配置文件路径

        Raises:
            FileNotFoundError: 配置文件不存在
            yaml.YAMLError: YAML 解析错误
        """
        path = Path(config_path)

        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(path, 'r', encoding='utf-8') as f:
            self._config = yaml.safe_load(f) or {}

        self._config_path = config_path
        self._loaded = True

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        支持点号分隔的嵌套键，如 "llm.openai.model"

        Args:
            key: 配置键（支持嵌套，如 "llm.openai.model"）
            default: 默认值（当键不存在时返回）

        Returns:
            配置值或默认值
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def set(self, key: str, value: Any) -> None:
        """
        设置配置值

        支持点号分隔的嵌套键，如 "llm.openai.model"

        Args:
            key: 配置键（支持嵌套，如 "llm.openai.model"）
            value: 配置值
        """
        keys = key.split('.')
        config = self._config

        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        config[keys[-1]] = value

    def validate(self) -> List[str]:
        """
        验证配置完整性

        检查必需字段是否存在

        Returns:
            错误列表（空列表表示验证通过）
        """
        errors: List[str] = []

        # 必需字段检查
        required_fields = [
            "knowledge_base.path",
            "llm.provider",
            "detection.impossible.enabled",
            "detection.suspicious.enabled",
            "detection.trend.enabled",
            "report.default_format",
            "validation.enabled",
        ]

        for field in required_fields:
            if self.get(field) is None:
                errors.append(f"缺少必需配置: {field}")

        # LLM provider 验证
        provider = self.get("llm.provider")
        if provider not in ["openai", "anthropic", "local"]:
            errors.append(f"无效的 LLM provider: {provider}，应为 openai/anthropic/local")

        # 数值范围检查
        workers = self.get("performance.workers")
        if workers is not None and workers < 0:
            errors.append("performance.workers 必须为非负整数")

        port = self.get("api.port")
        if port is not None and (not isinstance(port, int) or port < 1 or port > 65535):
            errors.append("api.port 必须在 1-65535 范围内")

        return errors

    def is_loaded(self) -> bool:
        """检查配置是否已加载"""
        return self._loaded

    def get_config_path(self) -> Optional[str]:
        """获取配置文件路径"""
        return self._config_path

    def get_all(self) -> Dict[str, Any]:
        """获取完整配置字典"""
        return self._config.copy()

    def merge(self, other_config: Dict[str, Any]) -> None:
        """
        合并其他配置到当前配置

        Args:
            other_config: 要合并的配置字典
        """
        self._config = self._deep_merge(self._config, other_config)

    @staticmethod
    def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """
        深度合并两个字典

        Args:
            base: 基础配置
            override: 覆盖配置

        Returns:
            合并后的配置
        """
        result = base.copy()

        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = Config._deep_merge(result[key], value)
            else:
                result[key] = value

        return result

    def __repr__(self) -> str:
        return f"Config(path={self._config_path}, loaded={self._loaded})"


def load_config(config_path: str) -> Config:
    """
    便捷函数：加载配置文件

    Args:
        config_path: 配置文件路径

    Returns:
        Config 对象
    """
    config = Config()
    config.load_config(config_path)
    return config


def get_default_config_path() -> str:
    """
    获取默认配置文件路径

    Returns:
        默认配置文件路径
    """
    # 优先从环境变量读取
    if os.getenv("QC_SCANNER_CONFIG"):
        return os.getenv("QC_SCANNER_CONFIG")

    # 相对于项目根目录
    project_root = Path(__file__).parent.parent
    default_path = project_root / "config" / "default_config.yaml"

    return str(default_path)


def load_default_config() -> Config:
    """
    加载默认配置

    Returns:
        Config 对象（使用默认配置）
    """
    default_path = get_default_config_path()

    try:
        config = Config()
        config.load_config(default_path)
        return config
    except FileNotFoundError:
        # 如果默认配置不存在，返回空配置
        return Config()
