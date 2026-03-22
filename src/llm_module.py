"""
LLM模块
用于调用 LLM 推断指标间隐藏关系和生成悖论解释
"""
import os
import logging
from typing import Any, Optional
from dataclasses import dataclass
from dotenv import load_dotenv

# 尝试加载 .env 文件
load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    """LLM配置"""
    api_key: Optional[str] = None
    model: str = "gpt-4o"
    temperature: float = 0.7
    max_tokens: int = 1000
    base_url: Optional[str] = None


class LLMAnalyzer:
    """LLM分析器类，用于调用LLM进行指标关系推断和悖论解释"""

    def __init__(self, config: Optional[LLMConfig] = None):
        """
        初始化LLM分析器

        Args:
            config: LLM配置，如果为None则从环境变量读取
        """
        if config is None:
            config = LLMConfig(
                api_key=os.getenv("OPENAI_API_KEY"),
                model=os.getenv("LLM_MODEL", "gpt-4o"),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "1000")),
                base_url=os.getenv("LLM_BASE_URL")
            )
        self.config = config
        self._available = bool(config.api_key)

    @property
    def is_available(self) -> bool:
        """检查LLM是否可用（是否有API key）"""
        return self._available

    def infer_hidden_relations(
        self,
        indicators: list[str],
        kb_relations: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        让 LLM 从指标名称和描述中推断潜在关系，扩展知识库

        Args:
            indicators: 指标名称列表
            kb_relations: 知识库中已有的关系列表

        Returns:
            推断出的新关系列表
        """
        if not self.is_available:
            logger.warning("LLM不可用，跳过隐藏关系推断")
            return []

        # 构建已有关系集合
        existing_pairs = set()
        for rel in kb_relations:
            pair = tuple(sorted([rel["source_indicator"], rel["target_indicator"]]))
            existing_pairs.add(pair)

        # 构建指标列表
        indicator_list = "\n".join(f"- {ind}" for ind in indicators)

        # 构建已有关系列表
        known_relations = []
        for rel in kb_relations:
            known_relations.append(
                f"- {rel['source_indicator']} ↔ {rel['target_indicator']} "
                f"({rel['relation_type']}): {rel.get('description', '')}"
            )
        known_relations_text = "\n".join(known_relations) if known_relations else "（暂无）"

        system_prompt = """你是一个医院质控专家，擅长分析医疗指标之间的逻辑关系。
根据给定的指标列表，推断它们之间可能存在的逻辑关系。
关注以下关系类型：
- positive: 正相关（一个上升，另一个也上升）
- negative: 负相关（一个上升，另一个下降）
- impossible: 不可能同时出现的情况
- suspicious: 可疑组合

只返回你确实能推断出合理关系的指标对，不要过度推断。"""

        user_prompt = f"""已知指标列表：
{indicator_list}

已有的指标关系：
{known_relations_text}

请推断上述指标之间可能存在的、尚未在知识库中记录的新关系。
对于每对新关系，返回JSON数组格式：
[{{"source_indicator": "指标A", "target_indicator": "指标B", "relation_type": "类型", "description": "关系描述", "confidence": 0.8}}]

只返回JSON数组，不要包含其他文字。"""

        response = self._call_llm(user_prompt, system_prompt)

        if not response:
            return []

        # 解析JSON响应
        try:
            import json
            new_relations = json.loads(response)

            # 过滤掉已存在的关系
            filtered_relations = []
            for rel in new_relations:
                pair = tuple(sorted([rel.get("source_indicator", ""), rel.get("target_indicator", "")]))
                if pair not in existing_pairs:
                    filtered_relations.append(rel)

            return filtered_relations
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"解析LLM响应失败: {e}")
            return []

    def explain_paradox(
        self,
        paradox: dict[str, Any],
        context: Optional[dict[str, Any]] = None
    ) -> str:
        """
        让 LLM 生成人类可读的悖论解释

        Args:
            paradox: 悖论信息字典，包含:
                - indicator_pair: tuple (两个指标名称)
                - actual_values: dict (指标 -> 值列表)
                - severity: int (严重程度)
                - description: str (悖论描述)
                - periods: list[str] (异常发生的周期)
            context: 额外的上下文信息

        Returns:
            人类可读的悖论解释
        """
        if not self.is_available:
            return self._fallback_explain_paradox(paradox)

        ind1, ind2 = paradox.get("indicator_pair", ("未知指标1", "未知指标2"))
        description = paradox.get("description", "")
        severity = paradox.get("severity", 0)
        periods = paradox.get("periods", [])

        values1 = paradox.get("actual_values", {}).get(ind1, [])
        values2 = paradox.get("actual_values", {}).get(ind2, [])

        # 构建值摘要
        values_summary = f"{ind1}: {values1}\n{ind2}: {values2}"

        system_prompt = """你是一个医院质控专家，擅长解释医疗指标之间的逻辑悖论。
你的解释应该：
1. 清晰说明这两个指标为什么同时出现是异常的
2. 指出可能的合理解释（如数据造假、统计口径不一致、系统问题等）
3. 用非技术人员也能理解的语言解释"""

        user_prompt = f"""请解释以下质控指标悖论：

悖论指标对：{ind1} vs {ind2}
悖论描述：{description}
严重程度：{severity}/100
异常发生周期：{', '.join(periods) if periods else '未知'}

具体数值：
{values_summary}

请生成一段清晰、专业的解释，说明：
1. 这两个指标同时出现为什么是异常的
2. 可能的原因是什么"""

        response = self._call_llm(user_prompt, system_prompt)
        return response if response else self._fallback_explain_paradox(paradox)

    def generate_recommendations(self, paradox: dict[str, Any]) -> list[str]:
        """
        让 LLM 生成整改建议

        Args:
            paradox: 悖论信息字典

        Returns:
            整改建议列表
        """
        if not self.is_available:
            return self._fallback_generate_recommendations(paradox)

        ind1, ind2 = paradox.get("indicator_pair", ("未知指标1", "未知指标2"))
        description = paradox.get("description", "")
        severity = paradox.get("severity", 0)
        relation_type = paradox.get("relation_type", "unknown")

        system_prompt = """你是一个医院质控管理专家，擅长提供切实可行的整改建议。
对于每个悖论，提供3-5条具体的、可操作的整改建议。
建议应该：
1. 具体且可执行
2. 符合医院实际情况
3. 专注于解决数据异常的根本原因"""

        user_prompt = f"""针对以下质控指标悖论，请提供整改建议：

悖论指标对：{ind1} vs {ind2}
关系类型：{relation_type}
悖论描述：{description}
严重程度：{severity}/100

请提供3-5条具体的整改建议。返回JSON数组格式：
["建议1", "建议2", "建议3"]"""

        response = self._call_llm(user_prompt, system_prompt)

        if not response:
            return self._fallback_generate_recommendations(paradox)

        try:
            import json
            recommendations = json.loads(response)
            if isinstance(recommendations, list):
                return [str(r) for r in recommendations]
        except (json.JSONDecodeError, TypeError):
            pass

        return self._fallback_generate_recommendations(paradox)

    def _call_llm(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        stream: bool = False
    ) -> Optional[str]:
        """
        封装API调用

        Args:
            prompt: 用户提示
            system_prompt: 系统提示
            stream: 是否使用流式输出

        Returns:
            LLM响应内容，失败时返回None
        """
        if not self.is_available:
            return None

        try:
            # 优先使用 OpenAI SDK
            try:
                from openai import OpenAI
            except ImportError:
                # 如果没有 OpenAI SDK，尝试使用 requests 直接调用
                return self._call_llm_direct(prompt, system_prompt)

            api_key = self.config.api_key
            base_url = self.config.base_url

            client_params = {"api_key": api_key}
            if base_url:
                client_params["base_url"] = base_url

            client = OpenAI(**client_params)  # type: ignore[arg-type]

            messages: list[dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            if stream:
                # 流式输出
                response = client.chat.completions.create(
                    model=self.config.model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    stream=True
                )
                full_content = ""
                for chunk in response:  # type: ignore[misc, union-attr]
                    if hasattr(chunk.choices[0], 'delta') and chunk.choices[0].delta.content:  # type: ignore[union-attr]
                        full_content += str(chunk.choices[0].delta.content)  # type: ignore[union-attr]
                return full_content
            else:
                response = client.chat.completions.create(
                    model=self.config.model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=self.config.temperature,
                    max_tokens=self.config.max_tokens,
                    stream=False
                )
                return response.choices[0].message.content  # type: ignore[union-attr]

        except Exception as e:
            logger.error(f"LLM API调用失败: {e}")
            return None

    def _call_llm_direct(
        self,
        prompt: str,
        system_prompt: Optional[str] = None
    ) -> Optional[str]:
        """
        使用 requests 直接调用 LLM API（当 OpenAI SDK 不可用时）

        Args:
            prompt: 用户提示
            system_prompt: 系统提示

        Returns:
            LLM响应内容
        """
        import requests

        api_key = self.config.api_key
        base_url = self.config.base_url or "https://api.openai.com/v1/chat/completions"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        data = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens
        }

        try:
            response = requests.post(base_url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            result: dict[str, Any] = response.json()
            content = result["choices"][0]["message"]["content"]
            return str(content)
        except Exception as e:
            logger.error(f"直接API调用失败: {e}")
            return None

    def _fallback_explain_paradox(self, paradox: dict[str, Any]) -> str:
        """
        当LLM不可用时的降级解释

        Args:
            paradox: 悖论信息

        Returns:
            基于规则的简单解释
        """
        ind1, ind2 = paradox.get("indicator_pair", ("未知指标1", "未知指标2"))
        description = paradox.get("description", "")
        severity = paradox.get("severity", 0)
        relation_type = paradox.get("relation_type", "unknown")

        severity_label = "严重" if severity >= 70 else "中等" if severity >= 50 else "轻微"

        explanation = f"""【{severity_label}悖论】{ind1} 与 {ind2}

关系类型: {relation_type}
严重程度: {severity}/100

{description}

提示: 当前处于离线模式，无法获取LLM详细解释。建议配置OPENAI_API_KEY以获得更详细的分析。"""

        return explanation

    def _fallback_generate_recommendations(self, paradox: dict[str, Any]) -> list[str]:
        """
        当LLM不可用时的降级建议

        Args:
            paradox: 悖论信息

        Returns:
            基于规则的建议列表
        """
        ind1, ind2 = paradox.get("indicator_pair", ("未知指标1", "未知指标2"))
        relation_type = paradox.get("relation_type", "unknown")
        severity = paradox.get("severity", 0)

        base_recommendations = [
            "建议检查数据采集口径是否一致",
            "建议核对指标的统计定义是否正确",
            "建议现场核查数据真实性",
        ]

        if severity >= 70:
            base_recommendations.extend([
                "建议提交质控会议专题讨论",
                "建议保留原始数据以备核查"
            ])

        if relation_type == "impossible":
            base_recommendations.append("建议重点核查是否存在数据造假行为")
        elif relation_type == "suspicious":
            base_recommendations.append("建议追踪异常数据的来源科室")

        base_recommendations.append("建议配置OPENAI_API_KEY以获得AI智能分析和个性化建议")

        return base_recommendations


def graceful_llm_fallback(
    paradoxes: list[dict[str, Any]],
    llm_analyzer: Optional[LLMAnalyzer] = None
) -> list[dict[str, Any]]:
    """
    当 LLM API 失败时，使用规则引擎的确定性解释替代

    Args:
        paradoxes: 悖论列表
        llm_analyzer: LLM分析器实例

    Returns:
        补充了解释和建议的悖论列表
    """
    for paradox in paradoxes:
        # 添加LLM生成的解释（如果可用）
        if llm_analyzer and llm_analyzer.is_available:
            paradox["llm_explanation"] = llm_analyzer.explain_paradox(paradox)
            paradox["recommendations"] = llm_analyzer.generate_recommendations(paradox)
        else:
            # 使用降级解释
            paradox["llm_explanation"] = None
            paradox["recommendations"] = []

        # 添加基于规则的建议
        rule_based_recommendations = []
        severity = paradox.get("severity", 0)
        relation_type = paradox.get("relation_type", "")

        if severity >= 70:
            rule_based_recommendations.append("【高优先级】该悖论严重程度较高，建议立即核查")
        if relation_type == "impossible":
            rule_based_recommendations.append("该组合在医学逻辑上几乎不可能，建议重点检查数据质量")

        paradox["rule_based_recommendations"] = rule_based_recommendations

    return paradoxes
