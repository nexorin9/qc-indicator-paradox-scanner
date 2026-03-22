"""
知识库模块单元测试
"""
import json
import tempfile
from pathlib import Path

import pytest

from src.knowledge_base import (
    KnowledgeBase,
    load_knowledge_base,
)


@pytest.fixture
def sample_knowledge_base():
    """创建测试用知识库"""
    return KnowledgeBase(
        [
            {
                "source_indicator": "抗菌药物使用率",
                "target_indicator": "院内感染率",
                "relation_type": "impossible",
                "description": "测试描述",
                "confidence": 0.95,
            },
            {
                "source_indicator": "床位使用率",
                "target_indicator": "出院率",
                "relation_type": "suspicious",
                "description": "测试描述2",
                "confidence": 0.85,
            },
            {
                "source_indicator": "平均住院日",
                "target_indicator": "再入院率（30天）",
                "relation_type": "positive",
                "description": "测试描述3",
                "confidence": 0.90,
            },
        ]
    )


@pytest.fixture
def temp_kb_file():
    """创建临时知识库文件"""
    kb_data = {
        "version": "1.0",
        "indicator_relations": [
            {
                "source_indicator": "抗菌药物使用率",
                "target_indicator": "院内感染率",
                "relation_type": "impossible",
                "description": "测试",
                "confidence": 0.95,
            }
        ],
    }
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as f:
        json.dump(kb_data, f, ensure_ascii=False)
        temp_path = f.name
    yield temp_path
    Path(temp_path).unlink()


class TestKnowledgeBase:
    """KnowledgeBase 类测试"""

    def test_init(self, sample_knowledge_base):
        """测试初始化"""
        assert len(sample_knowledge_base.relations) == 3

    def test_get_relations(self, sample_knowledge_base):
        """测试查询某指标的关系"""
        relations = sample_knowledge_base.get_relations("抗菌药物使用率")
        assert len(relations) == 1
        assert relations[0]["target_indicator"] == "院内感染率"

    def test_get_relations_not_found(self, sample_knowledge_base):
        """测试查询不存在的指标"""
        relations = sample_knowledge_base.get_relations("不存在的指标")
        assert len(relations) == 0

    def test_get_relation_between(self, sample_knowledge_base):
        """测试查询两个指标间的关系"""
        rel = sample_knowledge_base.get_relation_between(
            "抗菌药物使用率", "院内感染率"
        )
        assert rel is not None
        assert rel["relation_type"] == "impossible"

    def test_get_relation_between_reverse(self, sample_knowledge_base):
        """测试反向查询两个指标间的关系"""
        rel = sample_knowledge_base.get_relation_between(
            "院内感染率", "抗菌药物使用率"
        )
        assert rel is not None
        assert rel["relation_type"] == "impossible"

    def test_get_relation_between_not_found(self, sample_knowledge_base):
        """测试查询不存在的关系"""
        rel = sample_knowledge_base.get_relation_between(
            "抗菌药物使用率", "平均住院日"
        )
        assert rel is None

    def test_get_impossible_pairs(self, sample_knowledge_base):
        """测试获取不可能组合"""
        pairs = sample_knowledge_base.get_impossible_pairs()
        assert len(pairs) == 1
        assert "抗菌药物使用率" in pairs[0]
        assert "院内感染率" in pairs[0]

    def test_get_suspicious_pairs(self, sample_knowledge_base):
        """测试获取可疑组合"""
        pairs = sample_knowledge_base.get_suspicious_pairs()
        assert len(pairs) == 1
        assert "床位使用率" in pairs[0]
        assert "出院率" in pairs[0]

    def test_get_all_indicators(self, sample_knowledge_base):
        """测试获取所有指标"""
        indicators = sample_knowledge_base.get_all_indicators()
        assert len(indicators) == 6
        assert "抗菌药物使用率" in indicators
        assert "院内感染率" in indicators
        assert "床位使用率" in indicators
        assert "出院率" in indicators
        assert "平均住院日" in indicators
        assert "再入院率（30天）" in indicators

    def test_get_relations_by_type(self, sample_knowledge_base):
        """测试按类型筛选关系"""
        impossible = sample_knowledge_base.get_relations_by_type("impossible")
        assert len(impossible) == 1

        positive = sample_knowledge_base.get_relations_by_type("positive")
        assert len(positive) == 1

        suspicious = sample_knowledge_base.get_relations_by_type("suspicious")
        assert len(suspicious) == 1

    def test_add_relation(self, sample_knowledge_base):
        """测试添加新关系"""
        initial_count = len(sample_knowledge_base.relations)
        sample_knowledge_base.add_relation(
            {
                "source_indicator": "新指标1",
                "target_indicator": "新指标2",
                "relation_type": "positive",
                "description": "新关系",
                "confidence": 0.8,
            }
        )
        assert len(sample_knowledge_base.relations) == initial_count + 1

    def test_to_dict(self, sample_knowledge_base):
        """测试导出为字典"""
        d = sample_knowledge_base.to_dict()
        assert "version" in d
        assert "relations" in d
        assert len(d["relations"]) == 3


class TestLoadKnowledgeBase:
    """load_knowledge_base 函数测试"""

    def test_load_from_file(self, temp_kb_file):
        """测试从文件加载"""
        kb = load_knowledge_base(temp_kb_file)
        assert len(kb.relations) == 1
        assert kb.relations[0]["source_indicator"] == "抗菌药物使用率"

    def test_load_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            load_knowledge_base("/nonexistent/path/kb.json")

    def test_load_invalid_format(self):
        """测试无效格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump({"invalid": "data"}, f)
            temp_path = f.name
        try:
            with pytest.raises(ValueError, match="格式错误"):
                load_knowledge_base(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_with_relations_key(self):
        """测试使用 relations 键加载"""
        kb_data = {
            "version": "1.0",
            "relations": [
                {
                    "source_indicator": "指标A",
                    "target_indicator": "指标B",
                    "relation_type": "positive",
                    "description": "测试",
                    "confidence": 0.8,
                }
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(kb_data, f)
            temp_path = f.name
        try:
            kb = load_knowledge_base(temp_path)
            assert len(kb.relations) == 1
        finally:
            Path(temp_path).unlink()
