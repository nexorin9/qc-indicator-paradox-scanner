"""
指标关系知识库模块
用于加载和管理质控指标之间的关系知识
"""
import json
from pathlib import Path
from typing import Any


class KnowledgeBase:
    """指标关系知识库类"""

    def __init__(self, relations: list[dict[str, Any]]):
        self.relations = relations
        self._build_index()

    def _build_index(self) -> None:
        """构建索引以加速查询"""
        self._indicator_to_relations: dict[str, list[dict[str, Any]]] = {}
        self._impossible_pairs: set[tuple[str, str]] = set()
        self._suspicious_pairs: set[tuple[str, str]] = set()

        for rel in self.relations:
            source = rel["source_indicator"]
            target = rel["target_indicator"]
            rel_type = rel["relation_type"]

            # 建立双向索引
            for indicator in [source, target]:
                if indicator not in self._indicator_to_relations:
                    self._indicator_to_relations[indicator] = []
                self._indicator_to_relations[indicator].append(rel)

            # 记录不可能组合和可疑组合
            pair = tuple(sorted([source, target]))
            if rel_type == "impossible":
                self._impossible_pairs.add(pair)
            elif rel_type == "suspicious":
                self._suspicious_pairs.add(pair)

    def get_relations(self, indicator_name: str) -> list[dict[str, Any]]:
        """查询某指标的所有关系"""
        return self._indicator_to_relations.get(indicator_name, [])

    def get_relation_between(
        self, indicator1: str, indicator2: str
    ) -> dict[str, Any] | None:
        """查询两个指标之间的关系"""
        pair = tuple(sorted([indicator1, indicator2]))
        for rel in self.relations:
            sorted_pair = tuple(
                sorted([rel["source_indicator"], rel["target_indicator"]])
            )
            if sorted_pair == pair:
                return rel
        return None

    def get_impossible_pairs(self) -> list[tuple[str, str]]:
        """返回已知的不可能组合列表"""
        return list(self._impossible_pairs)

    def get_suspicious_pairs(self) -> list[tuple[str, str]]:
        """返回已知的不可能组合列表"""
        return list(self._suspicious_pairs)

    def get_all_indicators(self) -> list[str]:
        """返回知识库中所有涉及的指标名称"""
        indicators = set()
        for rel in self.relations:
            indicators.add(rel["source_indicator"])
            indicators.add(rel["target_indicator"])
        return sorted(list(indicators))

    def get_relations_by_type(self, relation_type: str) -> list[dict[str, Any]]:
        """按关系类型筛选"""
        return [r for r in self.relations if r["relation_type"] == relation_type]

    def add_relation(self, relation: dict[str, Any]) -> None:
        """添加新关系到知识库"""
        self.relations.append(relation)
        self._build_index()

    def to_dict(self) -> dict[str, Any]:
        """导出为字典格式"""
        return {"version": "1.0", "relations": self.relations}


def load_knowledge_base(filepath: str | Path) -> KnowledgeBase:
    """
    从JSON文件加载知识库

    Args:
        filepath: 知识库JSON文件路径

    Returns:
        KnowledgeBase 实例
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"知识库文件不存在: {filepath}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 支持旧格式和新格式
    if "indicator_relations" in data:
        relations = data["indicator_relations"]
    elif "relations" in data:
        relations = data["relations"]
    else:
        raise ValueError("知识库JSON格式错误：缺少 indicator_relations 或 relations 字段")

    return KnowledgeBase(relations)


def get_default_knowledge_base_path() -> Path:
    """获取默认知识库路径"""
    return Path(__file__).parent.parent / "config" / "knowledge_base.json"
