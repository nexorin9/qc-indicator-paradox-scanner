"""
API Server - 质控指标悖论扫描器 REST API
使用 FastAPI 实现 HTTP API 接口
"""
import logging
import tempfile
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .data_reader import load_data, validate_data
from .knowledge_base import KnowledgeBase, load_knowledge_base, get_default_knowledge_base_path
from .rule_engine import (
    get_all_paradoxes,
    rank_paradoxes,
    get_severity_level,
)
from .llm_module import LLMAnalyzer, graceful_llm_fallback, LLMConfig
from .report_generator import generate_summary_stats
from .config import load_default_config, get_default_config_path

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# 版本信息
__version__ = "0.1.0"

# 全局知识库实例（运行时可更新）
_kb_instance: Optional[KnowledgeBase] = None
_kb_path: Optional[Path] = None


def get_kb() -> KnowledgeBase:
    """获取或加载知识库实例"""
    global _kb_instance, _kb_path
    if _kb_instance is None:
        if _kb_path is None:
            _kb_path = get_default_knowledge_base_path()
        _kb_instance = load_knowledge_base(_kb_path)
    return _kb_instance


def reload_knowledge_base(path: Optional[str] = None) -> KnowledgeBase:
    """重新加载知识库"""
    global _kb_instance, _kb_path
    if path:
        _kb_path = Path(path)
    _kb_instance = load_knowledge_base(_kb_path)
    logger.info(f"知识库已重新加载: {_kb_path}")
    return _kb_instance


# ========== Pydantic 模型 ==========

class AnalyzeRequest(BaseModel):
    """分析请求参数"""
    hospital_name: Optional[str] = "未知医院"
    analysis_period: Optional[str] = "未知"
    skip_validation: bool = False
    use_llm: bool = False
    api_key: Optional[str] = None


class ParadoxDetail(BaseModel):
    """悖论详情"""
    indicator_pair: list[str]
    actual_values: dict[str, float]
    severity: str
    severity_score: int
    description: str
    periods: list[str]
    paradox_score: Optional[float] = None
    explanation: Optional[str] = None
    recommendations: Optional[list[str]] = None


class AnalyzeResponse(BaseModel):
    """分析响应"""
    success: bool
    total_count: int
    by_severity: dict[str, int]
    involved_indicators: list[str]
    paradoxes: list[ParadoxDetail]
    message: Optional[str] = None


class KnowledgeBaseUpdateRequest(BaseModel):
    """知识库更新请求"""
    source_indicator: str
    target_indicator: str
    relation_type: str  # positive, negative, impossible, suspicious
    description: str
    confidence: float = 0.8


class KnowledgeBaseUpdateResponse(BaseModel):
    """知识库更新响应"""
    success: bool
    message: str
    total_relations: int


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    knowledge_base_loaded: bool
    knowledge_base_path: str


# ========== FastAPI 应用 ==========

app = FastAPI(
    title="QC Indicator Paradox Scanner API",
    description="质控指标悖论扫描器 REST API - 检测医院质控指标间的逻辑悖论",
    version=__version__,
)

# CORS 配置
app_config = load_default_config()
cors_config = app_config.get("api", {}).get("cors", {})
if cors_config.get("enabled", True):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_config.get("allowed_origins", ["*"]),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


# ========== API 端点 ==========

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查端点"""
    try:
        kb = get_kb()
        kb_loaded = kb is not None
    except Exception:
        kb_loaded = False

    return HealthResponse(
        status="healthy",
        version=__version__,
        knowledge_base_loaded=kb_loaded,
        knowledge_base_path=str(_kb_path) if _kb_path else "",
    )


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(
    file: UploadFile = File(...),
    hospital_name: str = Form("未知医院"),
    analysis_period: str = Form("未知"),
    skip_validation: bool = Form(False),
    use_llm: bool = Form(False),
):
    """
    分析数据文件中的质控指标悖论

    - **file**: CSV 或 Excel 文件（必填）
    - **hospital_name**: 医院名称
    - **analysis_period**: 分析期间
    - **skip_validation**: 是否跳过数据验证
    - **use_llm**: 是否使用 LLM 分析
    """
    # 检查文件类型
    filename = file.filename or ""
    if not filename.endswith(('.csv', '.xlsx', '.xls')):
        raise HTTPException(
            status_code=400,
            detail="不支持的文件格式，请上传 CSV 或 Excel 文件"
        )

    # 保存上传文件到临时目录
    with tempfile.NamedTemporaryFile(
        suffix=Path(filename).suffix, delete=False
    ) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 读取数据
        df = load_data(tmp_path)
        logger.info(f"数据加载完成，共 {len(df)} 行")

        # 验证数据
        if not skip_validation:
            validation_result = validate_data(df)
            if not validation_result['valid']:
                logger.warning(f"数据验证发现问题: {validation_result['errors']}")

        # 加载知识库
        kb = get_kb()

        # 检测悖论
        all_paradoxes = get_all_paradoxes(df, kb)

        impossible = all_paradoxes['impossible_pairs']
        suspicious = all_paradoxes['suspicious_pairs']
        trends = all_paradoxes['trend_contradictions']
        scores = all_paradoxes['paradox_scores']

        combined_paradoxes = impossible + suspicious + trends
        ranked_paradoxes = rank_paradoxes(combined_paradoxes)

        # 添加评分
        for p in ranked_paradoxes:
            for s in scores:
                if p.get('indicator_pair') == s.get('indicator_pair'):
                    p['paradox_score'] = s.get('score', 0)
                    break

        # LLM 解释
        if use_llm:
            llm_config = LLMConfig(api_key=None)  # API key 从环境变量读取
            llm_analyzer = LLMAnalyzer(llm_config)
            if llm_analyzer.is_available:
                ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, llm_analyzer)
            else:
                ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)
        else:
            ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)

        # 生成统计
        stats = generate_summary_stats(ranked_paradoxes)

        # 构建响应
        paradox_details = []
        for p in ranked_paradoxes:
            paradox_details.append(ParadoxDetail(
                indicator_pair=p.get('indicator_pair', []),
                actual_values=p.get('actual_values', {}),
                severity=p.get('severity', 'unknown'),
                severity_score=p.get('severity_score', 0),
                description=p.get('description', ''),
                periods=p.get('periods', []),
                paradox_score=p.get('paradox_score'),
                explanation=p.get('explanation'),
                recommendations=p.get('recommendations'),
            ))

        return AnalyzeResponse(
            success=True,
            total_count=stats['total_count'],
            by_severity=stats['by_severity'],
            involved_indicators=stats['involved_indicators'],
            paradoxes=paradox_details,
            message=f"分析完成，发现 {stats['total_count']} 个悖论"
        )

    except pd.errors.EmptyDataError:
        raise HTTPException(status_code=400, detail="数据文件为空或格式错误")
    except Exception as e:
        logger.error(f"分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")
    finally:
        # 清理临时文件
        Path(tmp_path).unlink(missing_ok=True)


@app.post("/knowledge-base/update", response_model=KnowledgeBaseUpdateResponse)
async def update_knowledge_base(request: KnowledgeBaseUpdateRequest):
    """
    动态更新知识库（追加新关系）

    - **source_indicator**: 源指标名称
    - **target_indicator**: 目标指标名称
    - **relation_type**: 关系类型 (positive/negative/impossible/suspicious)
    - **description**: 关系描述
    - **confidence**: 置信度 (0-1)
    """
    valid_relation_types = ["positive", "negative", "impossible", "suspicious"]
    if request.relation_type not in valid_relation_types:
        raise HTTPException(
            status_code=400,
            detail=f"无效的关系类型: {request.relation_type}，有效值: {valid_relation_types}"
        )

    try:
        kb = get_kb()

        # 检查是否已存在相同的关系
        existing = kb.get_relation_between(request.source_indicator, request.target_indicator)
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"关系已存在: {request.source_indicator} <-> {request.target_indicator}"
            )

        # 添加新关系
        new_relation = {
            "source_indicator": request.source_indicator,
            "target_indicator": request.target_indicator,
            "relation_type": request.relation_type,
            "description": request.description,
            "confidence": request.confidence,
        }
        kb.add_relation(new_relation)

        # 如果有持久化路径，更新文件
        if _kb_path:
            import json
            with open(_kb_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            data['indicator_relations'].append(new_relation)
            with open(_kb_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"知识库已更新: {request.source_indicator} <-> {request.target_indicator}")

        return KnowledgeBaseUpdateResponse(
            success=True,
            message=f"成功添加关系: {request.source_indicator} <-> {request.target_indicator}",
            total_relations=len(kb.relations),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"知识库更新失败: {e}")
        raise HTTPException(status_code=500, detail=f"知识库更新失败: {str(e)}")


@app.get("/paradoxes/{paradox_id}", response_model=ParadoxDetail)
async def get_paradox_detail(
    paradox_id: int,
    data_file: UploadFile = File(...),
):
    """
    获取特定悖论的详细信息

    - **paradox_id**: 悖论索引 (从 /analyze 返回的 paradoxes 列表中的索引)
    - **data_file**: 数据文件（用于重新分析获取指定悖论）
    """
    # 保存上传文件到临时目录
    filename = data_file.filename or ""
    with tempfile.NamedTemporaryFile(
        suffix=Path(filename).suffix, delete=False
    ) as tmp:
        content = await data_file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 读取数据
        df = load_data(tmp_path)
        kb = get_kb()

        # 检测悖论
        all_paradoxes = get_all_paradoxes(df, kb)
        combined_paradoxes = (
            all_paradoxes['impossible_pairs'] +
            all_paradoxes['suspicious_pairs'] +
            all_paradoxes['trend_contradictions']
        )
        ranked_paradoxes = rank_paradoxes(combined_paradoxes)

        # 添加评分
        scores = all_paradoxes['paradox_scores']
        for p in ranked_paradoxes:
            for s in scores:
                if p.get('indicator_pair') == s.get('indicator_pair'):
                    p['paradox_score'] = s.get('score', 0)
                    break

        if paradox_id < 0 or paradox_id >= len(ranked_paradoxes):
            raise HTTPException(
                status_code=404,
                detail=f"悖论 ID {paradox_id} 不存在，有效范围: 0-{len(ranked_paradoxes) - 1}"
            )

        p = ranked_paradoxes[paradox_id]
        ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)
        p = ranked_paradoxes[paradox_id]

        return ParadoxDetail(
            indicator_pair=p.get('indicator_pair', []),
            actual_values=p.get('actual_values', {}),
            severity=p.get('severity', 'unknown'),
            severity_score=p.get('severity_score', 0),
            description=p.get('description', ''),
            periods=p.get('periods', []),
            paradox_score=p.get('paradox_score'),
            explanation=p.get('explanation'),
            recommendations=p.get('recommendations'),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取悖论详情失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取悖论详情失败: {str(e)}")
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.post("/reload-knowledge-base")
async def reload_kb(path: Optional[str] = Query(None)):
    """
    重新加载知识库

    - **path**: 可选的知识库文件路径
    """
    try:
        kb = reload_knowledge_base(path)
        return {
            "success": True,
            "message": "知识库重新加载成功",
            "total_relations": len(kb.relations),
            "path": str(_kb_path),
        }
    except Exception as e:
        logger.error(f"知识库加载失败: {e}")
        raise HTTPException(status_code=500, detail=f"知识库加载失败: {str(e)}")


def run_server(host: str = "0.0.0.0", port: int = 8000, reload: bool = False):
    """启动 API 服务器"""
    import uvicorn
    uvicorn.run(
        "src.api_server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


if __name__ == "__main__":
    run_server()
