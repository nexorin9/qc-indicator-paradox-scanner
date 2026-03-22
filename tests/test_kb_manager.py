"""
知识库管理模块单元测试
"""
import csv
import json
import tempfile
from pathlib import Path

import openpyxl
import pytest

from src.knowledge_base import KnowledgeBase
from src.kb_manager import (
    validate_knowledge_base,
    export_knowledge_base,
    import_knowledge_base,
    KnowledgeBaseEditor,
    RELATION_TYPES,
    REQUIRED_FIELDS,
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
                "description": "测试描述1",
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
def temp_json_file():
    """创建临时 JSON 文件"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
        temp_path = f.name
    yield temp_path
    Path(temp_path).unlink(missing_ok=True)


@pytest.fixture
def temp_csv_file():
    """创建临时 CSV 文件"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8-sig") as f:
        temp_path = f.name
    yield temp_path
    Path(temp_path).unlink(missing_ok=True)


@pytest.fixture
def temp_excel_file():
    """创建临时 Excel 文件"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".xlsx", delete=False) as f:
        temp_path = f.name
    yield temp_path
    Path(temp_path).unlink(missing_ok=True)


class TestValidateKnowledgeBase:
    """验证知识库测试"""

    def test_validate_valid_kb(self, sample_knowledge_base):
        """验证有效知识库"""
        result = validate_knowledge_base(sample_knowledge_base)
        assert result["valid"] is True
        assert len(result["errors"]) == 0
        assert result["stats"]["total_relations"] == 3
        assert result["stats"]["by_type"]["impossible"] == 1
        assert result["stats"]["by_type"]["suspicious"] == 1
        assert result["stats"]["by_type"]["positive"] == 1

    def test_validate_empty_kb(self):
        """验证空知识库"""
        kb = KnowledgeBase([])
        result = validate_knowledge_base(kb)
        assert result["valid"] is False
        assert "知识库为空" in result["errors"][0]

    def test_validate_duplicate_pairs(self, sample_knowledge_base):
        """验证重复关系警告"""
        # 添加一个重复关系
        sample_knowledge_base.add_relation(
            {
                "source_indicator": "院内感染率",
                "target_indicator": "抗菌药物使用率",  # 与第一关系相同
                "relation_type": "suspicious",
                "description": "重复关系",
                "confidence": 0.8,
            }
        )
        result = validate_knowledge_base(sample_knowledge_base)
        assert any("重复" in w for w in result["warnings"])


class TestExportKnowledgeBase:
    """导出知识库测试"""

    def test_export_json(self, sample_knowledge_base, temp_json_file):
        """导出为 JSON 格式"""
        export_knowledge_base(sample_knowledge_base, temp_json_file, "json")

        # 验证文件内容
        with open(temp_json_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert "relations" in data
        assert len(data["relations"]) == 3

    def test_export_csv(self, sample_knowledge_base, temp_csv_file):
        """导出为 CSV 格式"""
        export_knowledge_base(sample_knowledge_base, temp_csv_file, "csv")

        # 验证文件内容
        with open(temp_csv_file, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 3
        assert rows[0]["source_indicator"] == "抗菌药物使用率"
        assert rows[0]["relation_type"] == "impossible"

    def test_export_excel(self, sample_knowledge_base, temp_excel_file):
        """导出为 Excel 格式"""
        export_knowledge_base(sample_knowledge_base, temp_excel_file, "excel")

        # 验证文件存在
        assert Path(temp_excel_file).exists()

        # 验证内容
        df = openpyxl.load_workbook(temp_excel_file)
        sheet = df.active
        assert sheet.cell(1, 1).value == "source_indicator"

    def test_export_unsupported_format(self, sample_knowledge_base):
        """导出为不支持的格式"""
        with pytest.raises(ValueError, match="不支持的导出格式"):
            export_knowledge_base(sample_knowledge_base, "test.txt", "txt")


class TestImportKnowledgeBase:
    """导入知识库测试"""

    def test_import_json(self, temp_json_file, sample_knowledge_base):
        """从 JSON 导入"""
        # 先导出
        export_knowledge_base(sample_knowledge_base, temp_json_file, "json")

        # 再导入
        imported_kb = import_knowledge_base(temp_json_file)

        assert len(imported_kb.relations) == 3
        assert imported_kb.get_relation_between("抗菌药物使用率", "院内感染率") is not None

    def test_import_csv(self, temp_csv_file, sample_knowledge_base):
        """从 CSV 导入"""
        # 先导出
        export_knowledge_base(sample_knowledge_base, temp_csv_file, "csv")

        # 再导入
        imported_kb = import_knowledge_base(temp_csv_file)

        assert len(imported_kb.relations) == 3

    def test_import_excel(self, temp_excel_file, sample_knowledge_base):
        """从 Excel 导入"""
        # 先导出
        export_knowledge_base(sample_knowledge_base, temp_excel_file, "excel")

        # 再导入
        imported_kb = import_knowledge_base(temp_excel_file)

        assert len(imported_kb.relations) == 3

    def test_import_merge(self, temp_json_file, sample_knowledge_base):
        """导入并合并"""
        # 先导出
        export_knowledge_base(sample_knowledge_base, temp_json_file, "json")

        # 创建一个新的 KB 来合并
        new_kb = KnowledgeBase(
            [
                {
                    "source_indicator": "新指标A",
                    "target_indicator": "新指标B",
                    "relation_type": "positive",
                    "description": "新关系",
                    "confidence": 0.75,
                }
            ]
        )

        # 合并导入
        merged_kb = import_knowledge_base(temp_json_file, merge_with=new_kb)

        assert len(merged_kb.relations) == 4  # 原有3个 + 新增1个

    def test_import_nonexistent_file(self):
        """导入不存在的文件"""
        with pytest.raises(FileNotFoundError):
            import_knowledge_base("nonexistent_file.json")

    def test_import_invalid_format(self, temp_csv_file):
        """导入无效格式的数据会被标准化处理"""
        # CSV 文件内容不是知识库格式（缺少必需字段）
        with open(temp_csv_file, "w", encoding="utf-8-sig") as f:
            f.write("source_indicator,target_indicator,relation_type\n1,2,invalid_type\n")

        # 无效的 relation_type 会被标准化为 suspicious
        # 缺失的字段会使用默认值
        kb = import_knowledge_base(temp_csv_file)
        assert len(kb.relations) == 1
        assert kb.relations[0]["relation_type"] == "suspicious"  # 标准化后的值


class TestKnowledgeBaseEditor:
    """知识库编辑器测试"""

    def test_editor_init(self, sample_knowledge_base):
        """编辑器初始化"""
        editor = KnowledgeBaseEditor(sample_knowledge_base)
        assert editor.kb is sample_knowledge_base
