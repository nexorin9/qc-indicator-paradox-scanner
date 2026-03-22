"""
QC Indicator Paradox Scanner (质控指标悖论扫描器)
将医院质控指标的单指标合规检查升级为多指标逻辑一致性检查
"""

from .data_reader import load_data, validate_data, read_csv, read_excel
from .knowledge_base import KnowledgeBase, load_knowledge_base, get_default_knowledge_base_path
from .rule_engine import (
    detect_impossible_pairs,
    detect_suspicious_pairs,
    detect_trend_contradictions,
    calculate_paradox_score,
    get_all_paradoxes,
    rank_paradoxes,
    get_severity_level,
)
from .llm_module import LLMAnalyzer, LLMConfig, graceful_llm_fallback
from .report_generator import (
    generate_markdown_report,
    generate_html_report,
    save_markdown_report,
    save_html_report,
    generate_summary_stats,
)
from .main import main, main_workflow
from .config import Config, load_config, load_default_config, get_default_config_path
from .api_server import app, run_server
from .kb_manager import (
    export_knowledge_base,
    import_knowledge_base,
    validate_knowledge_base,
    edit_knowledge_base,
    KnowledgeBaseEditor,
)

__version__ = "0.1.0"

__all__ = [
    # data_reader
    "load_data",
    "validate_data",
    "read_csv",
    "read_excel",
    # knowledge_base
    "KnowledgeBase",
    "load_knowledge_base",
    "get_default_knowledge_base_path",
    # rule_engine
    "detect_impossible_pairs",
    "detect_suspicious_pairs",
    "detect_trend_contradictions",
    "calculate_paradox_score",
    "get_all_paradoxes",
    "rank_paradoxes",
    "get_severity_level",
    # llm_module
    "LLMAnalyzer",
    "LLMConfig",
    "graceful_llm_fallback",
    # report_generator
    "generate_markdown_report",
    "generate_html_report",
    "save_markdown_report",
    "save_html_report",
    "generate_summary_stats",
    # main
    "main",
    "main_workflow",
    # config
    "Config",
    "load_config",
    "load_default_config",
    "get_default_config_path",
    # api_server
    "app",
    "run_server",
    # kb_manager
    "export_knowledge_base",
    "import_knowledge_base",
    "validate_knowledge_base",
    "edit_knowledge_base",
    "KnowledgeBaseEditor",
]
