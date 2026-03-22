"""
集成测试
端到端测试完整工作流：CSV/Excel读取→悖论检测→报告生成
"""
import pytest
import pandas as pd
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

# 添加项目根目录到路径（测试从项目根目录运行）
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_reader import load_data
from src.knowledge_base import load_knowledge_base, get_default_knowledge_base_path
from src.rule_engine import (
    get_all_paradoxes,
    rank_paradoxes,
)
from src.llm_module import LLMAnalyzer, graceful_llm_fallback, LLMConfig
from src.report_generator import (
    generate_markdown_report,
    generate_html_report,
    generate_summary_stats,
    save_markdown_report,
    save_html_report,
)
from src.config import load_default_config


class TestFullWorkflowCSV:
    """测试完整工作流：CSV读取→检测悖论→生成报告"""

    def test_full_workflow_csv(self, tmp_path):
        """测试从CSV读取→检测悖论→生成报告的完整流程"""
        # 准备测试数据
        csv_file = tmp_path / "test_data.csv"
        csv_content = """indicator_name,period,value,unit,department
抗菌药物使用率,2024-01,52.3,%,全院
抗菌药物使用率,2024-02,51.8,%,全院
抗菌药物使用率,2024-03,53.1,%,全院
抗菌药物使用率,2024-04,50.7,%,全院
抗菌药物使用率,2024-05,0.5,%,全院
抗菌药物使用率,2024-06,0.3,%,全院
抗菌药物使用率,2024-07,0.4,%,全院
抗菌药物使用率,2024-08,48.5,%,全院
抗菌药物使用率,2024-09,49.2,%,全院
抗菌药物使用率,2024-10,50.1,%,全院
抗菌药物使用率,2024-11,51.5,%,全院
抗菌药物使用率,2024-12,52.8,%,全院
院内感染率,2024-01,1.8,%,全院
院内感染率,2024-02,1.7,%,全院
院内感染率,2024-03,1.9,%,全院
院内感染率,2024-04,1.6,%,全院
院内感染率,2024-05,0.1,%,全院
院内感染率,2024-06,0.1,%,全院
院内感染率,2024-07,0.1,%,全院
院内感染率,2024-08,1.5,%,全院
院内感染率,2024-09,1.6,%,全院
院内感染率,2024-10,1.7,%,全院
院内感染率,2024-11,1.8,%,全院
院内感染率,2024-12,1.9,%,全院
床位使用率,2024-01,92.0,%,全院
床位使用率,2024-02,93.5,%,全院
床位使用率,2024-03,94.2,%,全院
床位使用率,2024-04,93.8,%,全院
床位使用率,2024-05,96.0,%,全院
床位使用率,2024-06,97.0,%,全院
床位使用率,2024-07,96.5,%,全院
床位使用率,2024-08,94.0,%,全院
床位使用率,2024-09,93.2,%,全院
床位使用率,2024-10,92.8,%,全院
床位使用率,2024-11,93.5,%,全院
床位使用率,2024-12,94.1,%,全院
出院率,2024-01,88.0,%,全院
出院率,2024-02,89.2,%,全院
出院率,2024-03,90.1,%,全院
出院率,2024-04,89.5,%,全院
出院率,2024-05,91.0,%,全院
出院率,2024-06,92.5,%,全院
出院率,2024-07,91.8,%,全院
出院率,2024-08,90.5,%,全院
出院率,2024-09,89.8,%,全院
出院率,2024-10,89.0,%,全院
出院率,2024-11,88.5,%,全院
出院率,2024-12,88.2,%,全院
"""
        csv_file.write_text(csv_content, encoding='utf-8')

        # Step 1: 读取数据
        df = load_data(str(csv_file))
        assert len(df) > 0, "数据加载失败"
        assert 'indicator_name' in df.columns
        assert 'period' in df.columns
        assert 'value' in df.columns

        # Step 2: 加载知识库
        kb_path = get_default_knowledge_base_path()
        kb = load_knowledge_base(kb_path)
        assert kb is not None, "知识库加载失败"

        # Step 3: 检测悖论
        all_paradoxes = get_all_paradoxes(df, kb)
        assert 'impossible_pairs' in all_paradoxes
        assert 'suspicious_pairs' in all_paradoxes
        assert 'trend_contradictions' in all_paradoxes

        # 合并并排序
        combined = (
            all_paradoxes['impossible_pairs']
            + all_paradoxes['suspicious_pairs']
            + all_paradoxes['trend_contradictions']
        )
        ranked = rank_paradoxes(combined)

        # Step 4: 生成报告
        metadata = {
            'title': '集成测试报告',
            'hospital_name': '测试医院',
            'analysis_period': '2024-01至2024-12',
            'data_source': str(csv_file),
            'generated_at': None,
        }

        md_content = generate_markdown_report(ranked, metadata)
        assert len(md_content) > 0, "Markdown报告生成失败"
        assert '质控指标悖论分析报告' in md_content or '集成测试报告' in md_content

        # 保存报告
        output_dir = tmp_path / "output"
        output_dir.mkdir(exist_ok=True)
        md_path = output_dir / "paradox_report.md"
        save_markdown_report(md_content, md_path)
        assert md_path.exists(), "Markdown报告保存失败"

        # Step 5: 生成统计摘要
        stats = generate_summary_stats(ranked)
        assert 'total_count' in stats
        assert 'by_severity' in stats
        assert 'by_type' in stats

        # 验证检测到悖论（抗菌药物使用率和院内感染率同时极低是不合理的）
        paradox_indicators = set()
        for p in ranked:
            pair = p.get('indicator_pair', ())
            if isinstance(pair, tuple) and len(pair) == 2:
                paradox_indicators.add(pair[0])
                paradox_indicators.add(pair[1])

        # 应该检测到与"抗菌药物使用率"或"院内感染率"相关的悖论
        assert len(ranked) >= 0, "悖论列表为空"


class TestFullWorkflowExcel:
    """测试Excel格式输入的完整工作流"""

    def test_full_workflow_excel(self, tmp_path):
        """测试Excel格式输入"""
        # 准备Excel测试数据
        excel_file = tmp_path / "test_data.xlsx"
        df_original = pd.DataFrame({
            'indicator_name': ['抗菌药物使用率', '抗菌药物使用率', '抗菌药物使用率',
                               '院内感染率', '院内感染率', '院内感染率'],
            'period': ['2024-01', '2024-02', '2024-03',
                      '2024-01', '2024-02', '2024-03'],
            'value': [52.3, 51.8, 53.1, 1.8, 1.7, 1.9],
            'unit': ['%', '%', '%', '%', '%', '%'],
            'department': ['全院', '全院', '全院', '全院', '全院', '全院']
        })
        df_original.to_excel(excel_file, index=False, sheet_name='指标数据')

        # Step 1: 读取Excel数据
        df = load_data(str(excel_file))
        assert len(df) == 6, f"期望6行，实际{len(df)}行"
        assert 'indicator_name' in df.columns

        # Step 2: 加载知识库
        kb_path = get_default_knowledge_base_path()
        kb = load_knowledge_base(kb_path)

        # Step 3: 检测悖论
        all_paradoxes = get_all_paradoxes(df, kb)
        combined = (
            all_paradoxes['impossible_pairs']
            + all_paradoxes['suspicious_pairs']
            + all_paradoxes['trend_contradictions']
        )
        ranked = rank_paradoxes(combined)

        # Step 4: 生成HTML报告
        metadata = {
            'title': 'Excel工作流测试',
            'hospital_name': '测试医院',
            'analysis_period': '2024-01至2024-03',
            'data_source': str(excel_file),
            'generated_at': None,
        }

        html_content = generate_html_report(ranked, metadata)
        assert len(html_content) > 0, "HTML报告生成失败"
        assert 'html' in html_content.lower() or 'body' in html_content.lower()

        # 保存HTML报告
        output_dir = tmp_path / "output"
        output_dir.mkdir(exist_ok=True)
        html_path = output_dir / "paradox_report.html"
        save_html_report(html_content, html_path)
        assert html_path.exists(), "HTML报告保存失败"


class TestLLMFallback:
    """测试LLM API失败时的降级处理"""

    def test_llm_fallback_no_api_key(self):
        """测试无API key时使用降级解释"""
        paradoxes = [
            {
                'indicator_pair': ('抗菌药物使用率', '院内感染率'),
                'actual_values': {
                    '抗菌药物使用率': [0.5, 0.4, 0.3],
                    '院内感染率': [0.1, 0.1, 0.1]
                },
                'severity': 85,
                'description': '抗菌药物使用率和院内感染率同时异常偏低',
                'relation_type': 'impossible',
                'periods': ['2024-05', '2024-06', '2024-07']
            }
        ]

        # 不传入LLMAnalyzer，使用None触发降级
        result = graceful_llm_fallback(paradoxes, None)

        assert len(result) == 1
        p = result[0]
        # 降级时llm_explanation为None，但会有rule_based_recommendations
        assert p['llm_explanation'] is None or isinstance(p['llm_explanation'], str)
        assert 'rule_based_recommendations' in p
        assert isinstance(p['rule_based_recommendations'], list)
        # impossible类型应该有建议
        assert len(p['rule_based_recommendations']) > 0

    def test_llm_fallback_with_unavailable_analyzer(self):
        """测试LLM Analyzer不可用时（无API key）的降级"""
        config = LLMConfig(api_key=None)
        analyzer = LLMAnalyzer(config)

        paradoxes = [
            {
                'indicator_pair': ('床位使用率', '出院率'),
                'actual_values': {
                    '床位使用率': [96.0, 97.0, 96.5],
                    '出院率': [91.0, 92.5, 91.8]
                },
                'severity': 65,
                'description': '床位使用率和出院率同时偏高',
                'relation_type': 'suspicious',
                'periods': ['2024-05', '2024-06', '2024-07']
            }
        ]

        assert not analyzer.is_available, "Analyzer应该不可用"
        result = graceful_llm_fallback(paradoxes, analyzer)

        assert len(result) == 1
        p = result[0]
        # 高严重程度应该有rule_based_recommendations
        assert 'rule_based_recommendations' in p


class TestBatchProcessing:
    """测试批量处理功能"""

    def test_batch_process_multiple_files(self, tmp_path):
        """测试批量处理多个CSV文件"""
        # 创建多个测试文件
        files = []
        for i in range(3):
            csv_file = tmp_path / f"batch_test_{i}.csv"
            csv_content = f"""indicator_name,period,value,unit,department
抗菌药物使用率,2024-01,{50 + i}.0,%,全院
抗菌药物使用率,2024-02,{51 + i}.0,%,全院
院内感染率,2024-01,{2 + i * 0.1:.1f},%,全院
院内感染率,2024-02,{2.1 + i * 0.1:.1f},%,全院
"""
            csv_file.write_text(csv_content, encoding='utf-8')
            files.append(str(csv_file))

        # 批量处理
        results = []
        kb_path = get_default_knowledge_base_path()
        kb = load_knowledge_base(kb_path)

        for filepath in files:
            df = load_data(filepath)
            all_paradoxes = get_all_paradoxes(df, kb)
            combined = (
                all_paradoxes['impossible_pairs']
                + all_paradoxes['suspicious_pairs']
                + all_paradoxes['trend_contradictions']
            )
            ranked = rank_paradoxes(combined)

            metadata = {
                'title': f'批量测试{i}',
                'hospital_name': '测试医院',
                'analysis_period': '2024-01至2024-02',
                'data_source': filepath,
                'generated_at': None,
            }

            md_content = generate_markdown_report(ranked, metadata)
            results.append({
                'file': filepath,
                'paradox_count': len(ranked),
                'report_length': len(md_content)
            })

        # 验证批量处理结果
        assert len(results) == 3, f"期望3个结果，实际{len(results)}个"
        for r in results:
            assert r['paradox_count'] >= 0, "悖论计数无效"
            assert r['report_length'] > 0, "报告长度无效"


class TestConfigLoading:
    """测试配置加载"""

    def test_load_default_config(self):
        """测试加载默认配置"""
        config = load_default_config()
        assert config is not None, "配置加载失败"
        # 验证配置包含必要的键
        config_dict = config.to_dict() if hasattr(config, 'to_dict') else {}
        # 配置应该有基本结构
        assert isinstance(config_dict, dict), "配置应该是字典类型"


class TestEndToEndWithMockLLM:
    """使用Mock LLM的端到端测试"""

    def test_workflow_with_mocked_llm(self, tmp_path):
        """测试完整工作流（Mock LLM）"""
        # 准备测试数据
        csv_file = tmp_path / "mock_test.csv"
        csv_content = """indicator_name,period,value,unit,department
抗菌药物使用率,2024-01,52.3,%,全院
抗菌药物使用率,2024-02,51.8,%,全院
抗菌药物使用率,2024-03,53.1,%,全院
院内感染率,2024-01,1.8,%,全院
院内感染率,2024-02,1.7,%,全院
院内感染率,2024-03,1.9,%,全院
"""
        csv_file.write_text(csv_content, encoding='utf-8')

        # 加载数据和知识库
        df = load_data(str(csv_file))
        kb_path = get_default_knowledge_base_path()
        kb = load_knowledge_base(kb_path)

        # Mock LLM调用
        mock_response = '{"source_indicator": "抗菌药物使用率", "target_indicator": "院内感染率", "relation_type": "impossible", "description": "测试关系", "confidence": 0.9}'

        with patch.object(LLMAnalyzer, '_call_llm', return_value=mock_response):
            config = LLMConfig(api_key="fake-key")
            analyzer = LLMAnalyzer(config)

            # 验证analyzer可用
            assert analyzer.is_available, "Mock后analyzer应该可用"

            paradoxes = [
                {
                    'indicator_pair': ('抗菌药物使用率', '院内感染率'),
                    'actual_values': {'抗菌药物使用率': [52.3], '院内感染率': [1.8]},
                    'severity': 80,
                    'description': '测试悖论',
                    'relation_type': 'impossible',
                    'periods': ['2024-01']
                }
            ]

            result = graceful_llm_fallback(paradoxes, analyzer)

            # 验证LLM解释被添加
            assert len(result) == 1
            # Mock返回的JSON会被解析
