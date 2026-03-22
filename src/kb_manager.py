"""
知识库管理模块
支持知识库的导入导出、验证和交互式编辑
"""
import csv
import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .knowledge_base import KnowledgeBase, load_knowledge_base


# 关系类型枚举
RELATION_TYPES = ["positive", "negative", "impossible", "suspicious"]

# 必需字段
REQUIRED_FIELDS = ["source_indicator", "target_indicator", "relation_type", "description", "confidence"]


def validate_knowledge_base(kb: KnowledgeBase) -> dict[str, Any]:
    """
    检查知识库完整性

    Args:
        kb: KnowledgeBase 实例

    Returns:
        验证结果字典，包含:
        - valid: bool, 是否有效
        - errors: list[str], 错误列表
        - warnings: list[str], 警告列表
        - stats: dict, 统计信息
    """
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, int] = {
        "total_relations": len(kb.relations),
        "by_type": {},
    }

    # 统计各类型关系数量
    for rel_type in RELATION_TYPES:
        count = len(kb.get_relations_by_type(rel_type))
        stats["by_type"][rel_type] = count

    # 检查是否有任何关系
    if len(kb.relations) == 0:
        errors.append("知识库为空，没有任何关系定义")

    # 检查必需字段
    seen_pairs: set[tuple[str, str]] = set()
    for idx, rel in enumerate(kb.relations, 1):
        # 检查必需字段
        for field in REQUIRED_FIELDS:
            if field not in rel:
                errors.append(f"关系 #{idx} 缺少必需字段: {field}")

        # 检查关系类型是否有效
        if "relation_type" in rel:
            if rel["relation_type"] not in RELATION_TYPES:
                errors.append(f"关系 #{idx} 的 relation_type 无效: {rel['relation_type']}，必须是 {RELATION_TYPES} 之一")

        # 检查置信度是否有效
        if "confidence" in rel:
            conf = rel["confidence"]
            if not isinstance(conf, (int, float)) or conf < 0 or conf > 1:
                errors.append(f"关系 #{idx} 的 confidence 无效: {conf}，必须在 0-1 之间")

        # 检查 source 和 target 是否相同（自环）
        if "source_indicator" in rel and "target_indicator" in rel:
            if rel["source_indicator"] == rel["target_indicator"]:
                errors.append(f"关系 #{idx} 的 source_indicator 和 target_indicator 不能相同")

            # 检查重复关系
            pair = tuple(sorted([rel["source_indicator"], rel["target_indicator"]]))
            if pair in seen_pairs:
                warnings.append(f"关系 #{idx} 是重复的指标对: {pair}")
            seen_pairs.add(pair)

    # 检查循环引用（仅针对 impossible 类型）
    impossible_relations = kb.get_relations_by_type("impossible")
    for rel in impossible_relations:
        source = rel.get("source_indicator", "")
        target = rel.get("target_indicator", "")
        # 如果 A impossible B，则 B 不可能也是 impossible A（循环检测）
        reverse_rel = kb.get_relation_between(target, source)
        if reverse_rel:
            if reverse_rel.get("relation_type") == "impossible":
                warnings.append(f"检测到循环不可能关系: {source} <-> {target}")

    # 检查孤立的指标（出现在关系中但没有配对）
    all_indicators = kb.get_all_indicators()
    for indicator in all_indicators:
        relations = kb.get_relations(indicator)
        if len(relations) == 0:
            warnings.append(f"孤立指标: {indicator}（没有任何关联关系）")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
    }


def export_knowledge_base(
    kb: KnowledgeBase,
    output_path: str | Path,
    format: str = "json"
) -> None:
    """
    导出知识库到指定格式

    Args:
        kb: KnowledgeBase 实例
        output_path: 输出文件路径
        format: 输出格式，支持 json/csv/excel

    Raises:
        ValueError: 不支持的格式
        FileNotFoundError: 输出目录不存在
    """
    path = Path(output_path)
    format_lower = format.lower()

    # 确保输出目录存在
    path.parent.mkdir(parents=True, exist_ok=True)

    if format_lower == "json":
        _export_to_json(kb, path)
    elif format_lower == "csv":
        _export_to_csv(kb, path)
    elif format_lower == "excel":
        _export_to_excel(kb, path)
    else:
        raise ValueError(f"不支持的导出格式: {format}，支持: json, csv, excel")


def _export_to_json(kb: KnowledgeBase, path: Path) -> None:
    """导出为 JSON 格式"""
    data = kb.to_dict()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _export_to_csv(kb: KnowledgeBase, path: Path) -> None:
    """导出为 CSV 格式"""
    rows = []
    for rel in kb.relations:
        rows.append({
            "source_indicator": rel.get("source_indicator", ""),
            "target_indicator": rel.get("target_indicator", ""),
            "relation_type": rel.get("relation_type", ""),
            "description": rel.get("description", ""),
            "confidence": rel.get("confidence", 0.0),
        })

    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def _export_to_excel(kb: KnowledgeBase, path: Path) -> None:
    """导出为 Excel 格式"""
    rows = []
    for rel in kb.relations:
        rows.append({
            "source_indicator": rel.get("source_indicator", ""),
            "target_indicator": rel.get("target_indicator", ""),
            "relation_type": rel.get("relation_type", ""),
            "description": rel.get("description", ""),
            "confidence": rel.get("confidence", 0.0),
        })

    df = pd.DataFrame(rows)
    df.to_excel(path, index=False, engine="openpyxl")


def import_knowledge_base(
    input_path: str | Path,
    merge_with: Optional[KnowledgeBase] = None,
    overwrite_existing: bool = False
) -> KnowledgeBase:
    """
    从外部文件导入知识库

    Args:
        input_path: 输入文件路径（支持 json/csv/excel）
        merge_with: 可选，要合并到的已有知识库
        overwrite_existing: 是否覆盖已有关系（True）或跳过（False）

    Returns:
        导入后的 KnowledgeBase 实例

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 文件格式错误或数据无效
    """
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"知识库文件不存在: {input_path}")

    suffix = path.suffix.lower()

    if suffix == ".json":
        relations = _import_from_json(path)
    elif suffix in [".csv"]:
        relations = _import_from_csv(path)
    elif suffix in [".xlsx", ".xls"]:
        relations = _import_from_excel(path)
    else:
        raise ValueError(f"不支持的导入格式: {suffix}，支持: json, csv, excel")

    # 合并知识库
    if merge_with is not None:
        existing_pairs: set[tuple[str, str]] = set()
        for rel in merge_with.relations:
            pair = tuple(sorted([rel["source_indicator"], rel["target_indicator"]]))
            existing_pairs.add(pair)

        for rel in relations:
            pair = tuple(sorted([rel["source_indicator"], rel["target_indicator"]]))
            if pair in existing_pairs:
                if overwrite_existing:
                    # 移除旧关系
                    merge_with.relations = [
                        r for r in merge_with.relations
                        if tuple(sorted([r["source_indicator"], r["target_indicator"]])) != pair
                    ]
                else:
                    # 跳过已有关系
                    continue
            merge_with.add_relation(rel)

        return merge_with
    else:
        return KnowledgeBase(relations)


def _import_from_json(path: Path) -> list[dict[str, Any]]:
    """从 JSON 导入"""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if "indicator_relations" in data:
        relations = data["indicator_relations"]
    elif "relations" in data:
        relations = data["relations"]
    elif isinstance(data, list):
        relations = data
    else:
        raise ValueError("JSON 格式错误：缺少 indicator_relations 或 relations 字段")

    return _validate_and_normalize_relations(relations)


def _import_from_csv(path: Path) -> list[dict[str, Any]]:
    """从 CSV 导入"""
    df = pd.read_csv(path, encoding="utf-8-sig")
    relations = df.to_dict("records")
    return _validate_and_normalize_relations(relations)


def _import_from_excel(path: Path) -> list[dict[str, Any]]:
    """从 Excel 导入"""
    df = pd.read_excel(path, engine="openpyxl")
    relations = df.to_dict("records")
    return _validate_and_normalize_relations(relations)


def _validate_and_normalize_relations(relations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """验证并标准化关系数据"""
    validated = []
    for rel in relations:
        # 确保必需字段存在
        if "source_indicator" not in rel or "target_indicator" not in rel:
            continue  # 跳过无效记录

        normalized = {
            "source_indicator": str(rel.get("source_indicator", "")).strip(),
            "target_indicator": str(rel.get("target_indicator", "")).strip(),
            "relation_type": str(rel.get("relation_type", "")).strip().lower(),
            "description": str(rel.get("description", "")),
            "confidence": float(rel.get("confidence", 0.5)),
        }

        # 验证关系类型
        if normalized["relation_type"] not in RELATION_TYPES:
            normalized["relation_type"] = "suspicious"  # 默认可疑

        # 确保置信度在有效范围
        normalized["confidence"] = max(0.0, min(1.0, normalized["confidence"]))

        validated.append(normalized)

    return validated


class KnowledgeBaseEditor:
    """知识库交互式编辑器"""

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb

    def list_relations(self) -> None:
        """列出所有关系"""
        if not self.kb.relations:
            print("知识库为空")
            return

        print(f"\n{'='*70}")
        print(f"知识库共有 {len(self.kb.relations)} 条关系")
        print(f"{'='*70}")

        for idx, rel in enumerate(self.kb.relations, 1):
            print(f"\n[{idx}] {rel['source_indicator']} ↔ {rel['target_indicator']}")
            print(f"    类型: {rel['relation_type']}")
            print(f"    置信度: {rel['confidence']:.2f}")
            print(f"    说明: {rel['description'][:50]}..." if len(rel['description']) > 50 else f"    说明: {rel['description']}")

    def add_relation(self) -> None:
        """交互式添加关系"""
        print("\n--- 添加新关系 ---")

        source = input("源指标名称: ").strip()
        if not source:
            print("错误: 源指标名称不能为空")
            return

        target = input("目标指标名称: ").strip()
        if not target:
            print("错误: 目标指标名称不能为空")
            return

        if source == target:
            print("错误: 源指标和目标指标不能相同")
            return

        # 检查是否已存在
        existing = self.kb.get_relation_between(source, target)
        if existing:
            print(f"错误: 关系已存在 ({source} ↔ {target})")
            return

        # 选择关系类型
        print(f"\n可选关系类型:")
        for i, rel_type in enumerate(RELATION_TYPES, 1):
            print(f"  {i}. {rel_type}")

        while True:
            type_input = input(f"选择关系类型 (1-{len(RELATION_TYPES)}): ").strip()
            try:
                type_idx = int(type_input) - 1
                if 0 <= type_idx < len(RELATION_TYPES):
                    relation_type = RELATION_TYPES[type_idx]
                    break
            except ValueError:
                pass
            print("无效输入，请重新选择")

        description = input("关系描述: ").strip()
        if not description:
            description = "无描述"

        # 输入置信度
        while True:
            conf_input = input("置信度 (0.0-1.0, 默认 0.8): ").strip()
            if not conf_input:
                confidence = 0.8
                break
            try:
                confidence = float(conf_input)
                if 0 <= confidence <= 1:
                    break
            except ValueError:
                pass
            print("无效输入，请输入 0.0-1.0 之间的数字")

        new_relation = {
            "source_indicator": source,
            "target_indicator": target,
            "relation_type": relation_type,
            "description": description,
            "confidence": confidence,
        }

        self.kb.add_relation(new_relation)
        print(f"\n✓ 已添加关系: {source} ↔ {target} ({relation_type})")

    def edit_relation(self) -> None:
        """交互式编辑关系"""
        if not self.kb.relations:
            print("知识库为空，无法编辑")
            return

        self.list_relations()

        try:
            idx_input = input("\n请输入要编辑的关系编号 (0 取消): ").strip()
            if idx_input == "0":
                return
            idx = int(idx_input) - 1
            if idx < 0 or idx >= len(self.kb.relations):
                print("错误: 无效的编号")
                return
        except ValueError:
            print("错误: 请输入有效的数字")
            return

        rel = self.kb.relations[idx]
        print(f"\n编辑关系: {rel['source_indicator']} ↔ {rel['target_indicator']}")

        # 编辑关系类型
        print(f"\n可选关系类型 (当前: {rel['relation_type']}):")
        for i, rel_type in enumerate(RELATION_TYPES, 1):
            marker = " [当前]" if rel_type == rel["relation_type"] else ""
            print(f"  {i}. {rel_type}{marker}")

        type_input = input("选择关系类型 (直接回车保持不变): ").strip()
        if type_input:
            try:
                type_idx = int(type_input) - 1
                if 0 <= type_idx < len(RELATION_TYPES):
                    self.kb.relations[idx]["relation_type"] = RELATION_TYPES[type_idx]
            except ValueError:
                print("无效输入，保持不变")

        # 编辑置信度
        conf_input = input(f"置信度 (当前: {rel['confidence']:.2f}, 直接回车保持不变): ").strip()
        if conf_input:
            try:
                confidence = float(conf_input)
                if 0 <= confidence <= 1:
                    self.kb.relations[idx]["confidence"] = confidence
            except ValueError:
                print("无效输入，保持不变")

        # 编辑描述
        desc_input = input(f"关系描述 (当前: {rel['description'][:30]}..., 直接回车保持不变): ").strip()
        if desc_input:
            self.kb.relations[idx]["description"] = desc_input

        # 重建索引
        self.kb._build_index()
        print("\n✓ 已更新关系")

    def delete_relation(self) -> None:
        """交互式删除关系"""
        if not self.kb.relations:
            print("知识库为空，无法删除")
            return

        self.list_relations()

        try:
            idx_input = input("\n请输入要删除的关系编号 (0 取消): ").strip()
            if idx_input == "0":
                return
            idx = int(idx_input) - 1
            if idx < 0 or idx >= len(self.kb.relations):
                print("错误: 无效的编号")
                return
        except ValueError:
            print("错误: 请输入有效的数字")
            return

        rel = self.kb.relations[idx]
        confirm = input(f"确认删除关系: {rel['source_indicator']} ↔ {rel['target_indicator']}? (y/N): ").strip().lower()
        if confirm == "y":
            del self.kb.relations[idx]
            self.kb._build_index()
            print("✓ 已删除关系")
        else:
            print("取消删除")

    def save(self, output_path: str | Path) -> None:
        """保存知识库"""
        export_knowledge_base(self.kb, output_path, "json")
        print(f"\n✓ 知识库已保存到: {output_path}")

    def run_interactive(self) -> None:
        """运行交互式编辑会话"""
        print("\n" + "=" * 50)
        print("知识库编辑器")
        print("=" * 50)

        while True:
            print("\n请选择操作:")
            print("  1. 列出所有关系")
            print("  2. 添加新关系")
            print("  3. 编辑已有关系")
            print("  4. 删除关系")
            print("  5. 验证知识库")
            print("  0. 退出编辑")

            choice = input("\n请输入选择 (0-5): ").strip()

            if choice == "1":
                self.list_relations()
            elif choice == "2":
                self.add_relation()
            elif choice == "3":
                self.edit_relation()
            elif choice == "4":
                self.delete_relation()
            elif choice == "5":
                result = validate_knowledge_base(self.kb)
                print(f"\n验证结果: {'✓ 通过' if result['valid'] else '✗ 失败'}")
                if result['errors']:
                    print("错误:")
                    for err in result['errors']:
                        print(f"  - {err}")
                if result['warnings']:
                    print("警告:")
                    for warn in result['warnings']:
                        print(f"  - {warn}")
                print(f"统计: {result['stats']}")
            elif choice == "0":
                print("\n退出编辑")
                break
            else:
                print("无效选择，请重新输入")


def edit_knowledge_base(kb_path: str | Path, output_path: Optional[str | Path] = None) -> None:
    """
    启动知识库交互式编辑器

    Args:
        kb_path: 知识库文件路径
        output_path: 可选，编辑后保存路径（默认覆盖原文件）
    """
    kb = load_knowledge_base(kb_path)
    editor = KnowledgeBaseEditor(kb)
    editor.run_interactive()

    # 询问是否保存
    save_path = output_path or kb_path
    confirm = input(f"\n是否保存更改到 {save_path}? (Y/n): ").strip().lower()
    if confirm != "n":
        editor.save(save_path)
    else:
        print("更改未保存")
