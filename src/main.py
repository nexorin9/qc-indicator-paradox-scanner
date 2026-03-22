"""
CLI主程序 - 质控指标悖论扫描器
命令行接口，用于执行完整的悖论检测分析流程
"""
import argparse
import logging
import sys
import os
from pathlib import Path
from typing import Optional, List, Tuple

import pandas as pd

from .data_reader import load_data, validate_data
from .knowledge_base import load_knowledge_base, get_default_knowledge_base_path
from .kb_manager import (
    export_knowledge_base,
    import_knowledge_base,
    validate_knowledge_base,
    edit_knowledge_base,
)
from .rule_engine import (
    get_all_paradoxes,
    rank_paradoxes,
    detect_impossible_pairs,
    detect_suspicious_pairs,
    detect_trend_contradictions,
    calculate_paradox_score,
)
from .llm_module import LLMAnalyzer, graceful_llm_fallback, LLMConfig
from .report_generator import (
    generate_markdown_report,
    generate_html_report,
    save_markdown_report,
    save_html_report,
    generate_summary_stats,
)
from .config import load_default_config, get_default_config_path, Config
from .analysis_cache import Cache
from .api_server import run_server
from .auto_learner import (
    learn_from_history,
    suggest_new_relations,
    save_suggestions,
    AutoLearner,
)
from .performance import (
    vectorized_detect_impossible_pairs,
    vectorized_detect_suspicious_pairs,
    vectorized_detect_trend_contradictions,
    parallel_detection,
    Profiler,
)
from .shell_completion import generate_completion

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# 版本信息
__version__ = "0.1.0"


def print_progress(step: str, message: str, verbose: bool = True) -> None:
    """打印进度信息"""
    if verbose:
        print(f"[{step}] {message}")


def interactive_input() -> str:
    """交互式获取输入文件路径"""
    print("\n" + "=" * 50)
    print("质控指标悖论扫描器 - 交互模式")
    print("=" * 50)
    while True:
        filepath = input("\n请输入数据文件路径（CSV 或 Excel）: ").strip()
        if not filepath:
            print("错误: 文件路径不能为空")
            continue
        if Path(filepath).exists():
            return filepath
        else:
            print(f"错误: 文件不存在 - {filepath}")
            retry = input("是否重试? (y/n): ").strip().lower()
            if retry != 'y':
                raise KeyboardInterrupt("用户取消")


def batch_process_files(
    files: List[str],
    output_dir: str,
    report_format: str,
    kb_path: str,
    use_llm: bool,
    api_key: Optional[str],
    verbose: bool,
    hospital_name: str,
    analysis_period: str,
    skip_validation: bool,
) -> Tuple[int, int]:
    """
    批量处理多个文件

    Returns:
        (成功数, 失败数)
    """
    success_count = 0
    fail_count = 0

    total = len(files)
    print(f"\n开始批量处理 {total} 个文件...")
    print("-" * 50)

    for idx, filepath in enumerate(files, 1):
        print(f"\n[{idx}/{total}] 处理: {filepath}")

        # 为每个文件创建单独的输出子目录
        file_name = Path(filepath).stem
        file_output_dir = Path(output_dir) / f"batch_{file_name}"
        file_output_dir.mkdir(parents=True, exist_ok=True)

        # 创建临时args对象
        class TempArgs:
            pass

        temp_args = TempArgs()
        temp_args.input = filepath
        temp_args.output = str(file_output_dir)
        temp_args.format = report_format
        temp_args.kb = kb_path
        temp_args.use_llm = use_llm
        temp_args.api_key = api_key
        temp_args.verbose = verbose
        temp_args.hospital_name = hospital_name
        temp_args.analysis_period = analysis_period
        temp_args.skip_validation = skip_validation
        temp_args.skip_value_range_check = False
        temp_args.quiet = not verbose
        temp_args.incremental = False

        try:
            result = main_workflow(temp_args)
            if result == 0:
                success_count += 1
                print(f"[{idx}/{total}] ✓ 成功: {filepath}")
            else:
                fail_count += 1
                print(f"[{idx}/{total}] ✗ 失败: {filepath}")
        except Exception as e:
            fail_count += 1
            print(f"[{idx}/{total}] ✗ 异常: {filepath} - {e}")

    print("\n" + "=" * 50)
    print(f"批量处理完成: {success_count} 成功, {fail_count} 失败")
    print("=" * 50)

    return success_count, fail_count


def compare_workflow(
    args: argparse.Namespace,
    file1: str,
    file2: str,
) -> int:
    """
    对比两个时期的数据，生成变化报告

    Args:
        args: 解析后的命令行参数
        file1: 早期数据文件路径
        file2: 晚期数据文件路径

    Returns:
        0 表示成功，非0表示失败
    """
    verbose = getattr(args, 'verbose', False)

    try:
        # Step 1: 读取两个时期的数据
        print_progress("1/5", f"正在读取早期数据: {file1}", verbose)
        df1 = load_data(file1)
        logger.info(f"早期数据加载完成，共 {len(df1)} 行")

        print_progress("1/5", f"正在读取晚期数据: {file2}", verbose)
        df2 = load_data(file2)
        logger.info(f"晚期数据加载完成，共 {len(df2)} 行")

        # Step 2: 加载知识库
        print_progress("2/5", f"正在加载知识库: {args.kb}", verbose)
        kb = load_knowledge_base(args.kb)

        # Step 3: 分别检测悖论
        print_progress("3/5", "正在检测悖论...", verbose)

        all_paradoxes1 = get_all_paradoxes(df1, kb)
        all_paradoxes2 = get_all_paradoxes(df2, kb)

        combined_paradoxes1 = all_paradoxes1['impossible_pairs'] + \
            all_paradoxes1['suspicious_pairs'] + all_paradoxes1['trend_contradictions']
        combined_paradoxes2 = all_paradoxes2['impossible_pairs'] + \
            all_paradoxes2['suspicious_pairs'] + all_paradoxes2['trend_contradictions']

        ranked_paradoxes1 = rank_paradoxes(combined_paradoxes1)
        ranked_paradoxes2 = rank_paradoxes(combined_paradoxes2)

        # Step 4: 生成对比报告
        print_progress("4/5", "正在生成对比报告...", verbose)

        # 计算变化
        paradoxes1_set = set(
            tuple(sorted(p.get('indicator_pair', []))) for p in ranked_paradoxes1
        )
        paradoxes2_set = set(
            tuple(sorted(p.get('indicator_pair', []))) for p in ranked_paradoxes2
        )

        new_paradoxes = paradoxes2_set - paradoxes1_set
        resolved_paradoxes = paradoxes1_set - paradoxes2_set
        unchanged_paradoxes = paradoxes1_set & paradoxes2_set

        stats1 = generate_summary_stats(ranked_paradoxes1)
        stats2 = generate_summary_stats(ranked_paradoxes2)

        # 生成对比 Markdown 报告
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)

        comparison_md = f"""# 质控指标悖论对比报告

## 基本信息

- 早期文件: {file1}
- 晚期文件: {file2}
- 医院名称: {getattr(args, 'hospital_name', '未知医院')}
- 分析期间: {getattr(args, 'analysis_period', '未知')}

## 统计对比

### 悖论总数变化

| 指标 | 早期 | 晚期 | 变化 |
|------|------|------|------|
| 悖论总数 | {stats1['total_count']} | {stats2['total_count']} | {stats2['total_count'] - stats1['total_count']:+d} |
| 严重悖论 | {stats1['by_severity'].get('critical', 0)} | {stats2['by_severity'].get('critical', 0)} | {stats2['by_severity'].get('critical', 0) - stats1['by_severity'].get('critical', 0):+d} |
| 高危悖论 | {stats1['by_severity'].get('high', 0)} | {stats2['by_severity'].get('high', 0)} | {stats2['by_severity'].get('high', 0) - stats1['by_severity'].get('high', 0):+d} |

### 悖论状态变化

- **新增悖论**: {len(new_paradoxes)} 个
- **已解决悖论**: {len(resolved_paradoxes)} 个
- **持续存在悖论**: {len(unchanged_paradoxes)} 个

## 新增悖论 (晚期出现的新问题)

"""

        if new_paradoxes:
            for pair in sorted(new_paradoxes):
                comparison_md += f"- {' ↔ '.join(pair)}\n"
        else:
            comparison_md += "_无新增悖论_\n"

        comparison_md += f"""
## 已解决悖论 (早期存在问题，现已改善)

"""

        if resolved_paradoxes:
            for pair in sorted(resolved_paradoxes):
                comparison_md += f"- {' ↔ '.join(pair)}\n"
        else:
            comparison_md += "_无已解决悖论_\n"

        comparison_md += f"""
## 持续存在悖论 (需要重点关注)

"""

        if unchanged_paradoxes:
            for pair in sorted(unchanged_paradoxes):
                comparison_md += f"- {' ↔ '.join(pair)}\n"
        else:
            comparison_md += "_无持续存在悖论_\n"

        comparison_md += """
## 建议

"""

        if len(new_paradoxes) > 0:
            comparison_md += "1. 重点关注新增悖论，分析其产生原因\n"
        if len(unchanged_paradoxes) > 0:
            comparison_md += "2. 持续存在的悖论需要深入调查，可能存在系统性问题\n"
        if stats2['total_count'] > stats1['total_count']:
            comparison_md += "3. 整体悖论数量呈上升趋势，建议加强质控管理\n"
        elif stats2['total_count'] < stats1['total_count']:
            comparison_md += "3. 整体悖论数量呈下降趋势，质控工作有成效\n"
        else:
            comparison_md += "3. 整体悖论数量保持稳定\n"

        md_path = output_dir / 'comparison_report.md'
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(comparison_md)

        print_progress("5/5", f"对比报告已保存: {md_path}", verbose)

        # 打印摘要
        print("\n" + "=" * 50)
        print("对比分析完成！")
        print("=" * 50)
        print(f"早期悖论数: {stats1['total_count']}")
        print(f"晚期悖论数: {stats2['total_count']}")
        print(f"新增悖论: {len(new_paradoxes)}")
        print(f"已解决悖论: {len(resolved_paradoxes)}")
        print(f"持续存在悖论: {len(unchanged_paradoxes)}")
        print("=" * 50)

        return 0

    except FileNotFoundError as e:
        logger.error(f"文件未找到: {e}")
        print(f"\n错误: 文件未找到 - {e}")
        return 1
    except Exception as e:
        logger.error(f"对比分析失败: {e}")
        print(f"\n错误: 对比分析失败 - {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return 1


def main_workflow(args: argparse.Namespace) -> int:
    """
    编排完整工作流：读取数据→加载知识库→检测悖论→LLM解释→生成报告

    Args:
        args: 解析后的命令行参数

    Returns:
        0 表示成功，非0表示失败
    """
    verbose = getattr(args, 'verbose', False)
    incremental = getattr(args, 'incremental', False)
    n_workers = getattr(args, 'workers', 1)
    enable_profiling = getattr(args, 'profile', False)

    # 性能分析器
    profiler = Profiler(enabled=enable_profiling)

    try:
        # Step 1: 读取数据
        logger.info(f"开始读取数据文件: {args.input}")
        print_progress("1/6", f"正在读取数据: {args.input}", verbose)
        df = load_data(args.input)
        logger.info(f"数据加载完成，共 {len(df)} 行，{df['indicator_name'].nunique()} 个指标")

        print_progress("1/6", f"数据加载完成，共 {len(df)} 行", verbose)

        # 增量分析：检查缓存
        cache = Cache()
        cached_results = None
        analysis_data = df
        is_incremental = False

        if incremental:
            # 尝试从缓存加载
            cached_results = cache.get_cached_result_for_data(df)
            if cached_results is not None:
                logger.info("找到匹配的缓存结果，将进行增量分析")
                print_progress("1/6", "找到历史缓存，进行增量分析...", verbose)
                # 注意：实际的新增数据识别需要在后续步骤中处理
                # 这里标记为增量模式，但不改变分析流程
                is_incremental = True
            else:
                logger.info("未找到缓存，将进行完整分析后缓存结果")
                print_progress("1/6", "未找到缓存，进行完整分析...", verbose)

        # Step 2: 加载知识库
        logger.info(f"开始加载知识库: {args.kb}")
        print_progress("2/6", f"正在加载知识库: {args.kb}", verbose)
        kb = load_knowledge_base(args.kb)
        logger.info(f"知识库加载完成，共 {len(kb.relations)} 条规则")
        print_progress("2/6", f"知识库加载完成，共 {len(kb.relations)} 条规则", verbose)

        # Step 3: 验证数据（可选）
        # 第一阶段：基本验证（缺失值、数据类型等）
        if not args.skip_validation:
            print_progress("3/6", "正在验证数据完整性...", verbose)
            logger.info("开始基本数据验证")
            validation_result = validate_data(
                df,
                skip_value_range_check=getattr(args, 'skip_value_range_check', False)
            )
            if not validation_result['valid']:
                logger.warning(f"数据验证发现问题: {', '.join(validation_result['errors'])}")
                for err in validation_result['errors']:
                    logger.warning(f"  错误: {err}")
                for warn in validation_result['warnings']:
                    logger.warning(f"  警告: {warn}")
            else:
                logger.info("基本数据验证通过")
                print_progress("3/6", "基本数据验证通过", verbose)

            # 第二阶段：知识库验证（检查指标是否为已知指标）
            logger.info("开始知识库指标验证")
            known_indicators = kb.get_all_indicators()
            kb_validation_result = validate_data(df, known_indicators=known_indicators)
            if kb_validation_result['warnings']:
                logger.info(f"知识库验证发现 {len(kb_validation_result['warnings'])} 个未知指标")
                for warn in kb_validation_result['warnings']:
                    logger.info(f"  警告: {warn}")
        else:
            print_progress("3/6", "跳过数据验证", verbose)
            logger.info("用户跳过数据验证")

        # Step 4: 检测悖论
        # 增量模式且缓存命中时，跳过检测直接使用缓存结果
        if incremental and is_incremental and cached_results is not None:
            logger.info("使用缓存的悖论检测结果")
            print_progress("4/6", "使用缓存结果...", verbose)
            ranked_paradoxes = cached_results.get('paradoxes', [])
            paradox_count = len(ranked_paradoxes)
            logger.info(f"悖论检测完成（缓存），发现 {paradox_count} 个悖论")
            print_progress("4/6", f"悖论检测完成（缓存），发现 {paradox_count} 个悖论", verbose)
        else:
            # 完整分析模式
            logger.info("开始悖论检测")
            print_progress("4/6", "正在检测悖论...", verbose)

            # 使用性能分析器
            with profiler:
                # 根据worker数量选择检测方法
                if n_workers > 1:
                    # 并行/向量化模式
                    logger.info(f"使用向量化并行检测模式 (workers={n_workers})")
                    all_paradoxes = parallel_detection(df, kb, n_workers=n_workers)

                    impossible = all_paradoxes['impossible_pairs']
                    suspicious = all_paradoxes['suspicious_pairs']
                    trends = all_paradoxes['trend_contradictions']

                    # 计算paradox_scores（使用向量化方法）
                    scores = calculate_paradox_score(df, kb)
                else:
                    # 使用向量化操作的单线程模式
                    logger.info("使用向量化检测模式")
                    all_paradoxes = get_all_paradoxes(df, kb)

                    impossible = all_paradoxes['impossible_pairs']
                    suspicious = all_paradoxes['suspicious_pairs']
                    trends = all_paradoxes['trend_contradictions']
                    scores = all_paradoxes['paradox_scores']

            # 合并所有悖论
            combined_paradoxes = impossible + suspicious + trends

            # 按严重程度排序
            ranked_paradoxes = rank_paradoxes(combined_paradoxes)

            # 添加评分信息
            for p in ranked_paradoxes:
                for s in scores:
                    if p.get('indicator_pair') == s.get('indicator_pair'):
                        p['paradox_score'] = s.get('score', 0)
                        break

            paradox_count = len(ranked_paradoxes)
            logger.info(f"悖论检测完成，发现 {paradox_count} 个悖论")
            print_progress("4/6", f"悖论检测完成，发现 {paradox_count} 个悖论", verbose)

            # 增量分析：保存分析结果到缓存
            if incremental and not is_incremental:
                # 只有在首次分析时才保存缓存
                results_to_cache = {
                    'paradoxes': ranked_paradoxes,
                    'stats': generate_summary_stats(ranked_paradoxes),
                    'data_hash': cache._compute_hash(df),
                }
                cache_path = cache.save_results(results_to_cache, results_to_cache['data_hash'])
                logger.info(f"分析结果已缓存: {cache_path}")

        # Step 5: LLM解释（可选）
        llm_analyzer: Optional[LLMAnalyzer] = None
        use_llm = getattr(args, 'use_llm', False)

        if use_llm:
            logger.info("开始LLM分析")
            print_progress("5/6", "正在进行LLM分析...", verbose)
            api_key = getattr(args, 'api_key', None) or os.getenv("OPENAI_API_KEY")
            if api_key:
                llm_config = LLMConfig(api_key=api_key)
                llm_analyzer = LLMAnalyzer(llm_config)
                if llm_analyzer.is_available:
                    logger.info("LLM API可用，开始生成悖论解释和建议")
                    ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, llm_analyzer)
                    logger.info("LLM分析完成")
                    print_progress("5/6", "LLM分析完成", verbose)
                else:
                    logger.warning("LLM API密钥无效，使用规则引擎解释")
                    print_progress("5/6", "LLM不可用，使用规则引擎解释", verbose)
                    ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)
            else:
                logger.info("未配置LLM API密钥，使用规则引擎解释")
                print_progress("5/6", "未配置API key，使用规则引擎解释", verbose)
                ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)
        else:
            logger.info("用户跳过LLM分析，使用规则引擎解释")
            print_progress("5/6", "跳过LLM分析", verbose)
            ranked_paradoxes = graceful_llm_fallback(ranked_paradoxes, None)

        # Step 6: 生成报告
        logger.info("开始生成报告")
        print_progress("6/6", "正在生成报告...", verbose)

        # 构建元数据
        metadata = {
            'title': '质控指标悖论分析报告',
            'hospital_name': getattr(args, 'hospital_name', '未知医院'),
            'analysis_period': getattr(args, 'analysis_period', '未知'),
            'data_source': str(args.input),
            'generated_at': None,  # 报告生成模块会自动添加时间
        }

        # 生成统计信息
        stats = generate_summary_stats(ranked_paradoxes)

        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"输出目录: {output_dir.absolute()}")

        report_format = getattr(args, 'format', 'markdown').lower()

        if report_format in ('markdown', 'both'):
            md_content = generate_markdown_report(ranked_paradoxes, metadata)
            md_path = output_dir / 'paradox_report.md'
            save_markdown_report(md_content, md_path)
            logger.info(f"Markdown报告已保存: {md_path}")
            print_progress("6/6", f"Markdown报告已保存: {md_path}", verbose)

        if report_format in ('html', 'both'):
            html_content = generate_html_report(ranked_paradoxes, metadata)
            html_path = output_dir / 'paradox_report.html'
            save_html_report(html_content, html_path)
            logger.info(f"HTML报告已保存: {html_path}")
            print_progress("6/6", f"HTML报告已保存: {html_path}", verbose)

        # 打印摘要
        print("\n" + "=" * 50)
        print("分析完成！")
        print("=" * 50)
        print(f"悖论总数: {stats['total_count']}")
        print(f"  - 严重: {stats['by_severity'].get('critical', 0)}")
        print(f"  - 高:   {stats['by_severity'].get('high', 0)}")
        print(f"  - 中:   {stats['by_severity'].get('medium', 0)}")
        print(f"  - 低:   {stats['by_severity'].get('low', 0)}")
        print(f"涉及指标数: {len(stats['involved_indicators'])}")
        print("=" * 50)
        logger.info("工作流完成")

        # Step 7: 发送通知（如果启用）
        send_notify = getattr(args, 'notify', False)
        if send_notify:
            logger.info("开始发送通知...")
            print_progress("7/7", "正在发送通知...", verbose)
            try:
                from .notifiers import send_notifications
                notify_results = send_notifications(ranked_paradoxes, stats, metadata, config)
                for notify_name, success in notify_results.items():
                    if success:
                        logger.info(f"{notify_name} 通知发送成功")
                        print_progress("7/7", f"{notify_name} 通知发送成功", verbose)
                    else:
                        logger.warning(f"{notify_name} 通知发送失败")
                print_progress("7/7", "通知发送完成", verbose)
            except Exception as e:
                logger.error(f"发送通知时出错: {e}")
                if verbose:
                    import traceback
                    traceback.print_exc()
        else:
            print_progress("7/7", "跳过通知发送", verbose)

        # 输出性能分析结果
        if enable_profiling:
            profile_stats = profiler.get_stats(sort_by='cumulative', top_n=30)
            if profile_stats:
                print(profile_stats)

        return 0

    except FileNotFoundError as e:
        logger.error(f"输入文件未找到: {args.input}")
        logger.error(f"请检查文件路径是否正确，文件是否存在")
        print(f"\n错误: 文件未找到 - {args.input}")
        print("提示: 请检查文件路径是否正确")
        return 1
    except PermissionError as e:
        logger.error(f"文件权限错误: {e}")
        print(f"\n错误: 没有文件读写权限 - {e}")
        print("提示: 请检查文件是否被其他程序占用，或以管理员权限运行")
        return 1
    except pd.errors.EmptyDataError as e:
        logger.error(f"数据文件为空或格式错误: {e}")
        print(f"\n错误: 数据文件为空或格式错误")
        print("提示: 请检查CSV/Excel文件内容是否完整")
        return 1
    except Exception as e:
        logger.error(f"分析过程中发生错误: {e}")
        print(f"\n错误: 分析失败 - {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return 1


def main() -> int:
    """
    CLI主入口

    Returns:
        退出码
    """
    # 创建主parser
    parser = argparse.ArgumentParser(
        prog='qc-paradox-scanner',
        description='质控指标悖论扫描器 - 检测医院质控指标间的逻辑悖论',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 添加版本参数
    parser.add_argument(
        '--version',
        action='version',
        version=f'%(prog)s {__version__}'
    )

    parser.add_argument(
        '--install-completion',
        choices=['bash', 'zsh'],
        help='Install shell completion for bash or zsh'
    )

    # 创建子命令解析器
    subparsers = parser.add_subparsers(
        title='子命令',
        description='可用子命令',
        dest='command',
        parser_class=argparse.ArgumentParser,
    )

    # ========== analyze 子命令 ==========
    analyze_parser = subparsers.add_parser(
        'analyze',
        help='分析单个数据文件（默认命令）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main analyze -i data/sample_indicators.csv -o output/
  python -m src.main -i data/sample_indicators.csv -o output/ -f html
  python -m src.main analyze -i data/sample_indicators.csv --use-llm --api-key KEY
        """
    )

    analyze_parser.add_argument(
        '-i', '--input',
        help='输入数据文件路径（CSV 或 Excel）'
    )

    analyze_parser.add_argument(
        '--interactive',
        action='store_true',
        help='交互式输入文件路径（如果未提供-i）'
    )

    analyze_parser.add_argument(
        '-o', '--output',
        default='output',
        help='输出目录路径（默认: output）'
    )

    analyze_parser.add_argument(
        '-f', '--format',
        choices=['markdown', 'html', 'both'],
        default='markdown',
        help='输出格式（默认: markdown）'
    )

    analyze_parser.add_argument(
        '--kb',
        default=None,
        help='知识库文件路径（默认: config/knowledge_base.json）'
    )

    analyze_parser.add_argument(
        '--config',
        default=None,
        help='配置文件路径（默认: config/default_config.yaml）'
    )

    analyze_parser.add_argument(
        '--use-llm',
        action='store_true',
        help='启用LLM分析'
    )

    analyze_parser.add_argument(
        '--api-key',
        default=None,
        help='LLM API密钥（也可以通过环境变量 OPENAI_API_KEY 设置）'
    )

    analyze_parser.add_argument(
        '--skip-validation',
        action='store_true',
        help='跳过数据验证步骤'
    )

    analyze_parser.add_argument(
        '--skip-value-range-check',
        action='store_true',
        help='跳过指标值范围检查'
    )

    analyze_parser.add_argument(
        '--hospital-name',
        default='未知医院',
        help='医院名称（将显示在报告中）'
    )

    analyze_parser.add_argument(
        '--analysis-period',
        default='未知',
        help='分析期间（将显示在报告中）'
    )

    analyze_parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='静默模式，减少输出'
    )

    analyze_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='详细输出模式'
    )

    analyze_parser.add_argument(
        '--incremental',
        action='store_true',
        help='启用增量分析模式'
    )

    analyze_parser.add_argument(
        '--clear-cache',
        action='store_true',
        help='清除所有缓存的分析结果'
    )

    analyze_parser.add_argument(
        '--auto-learn',
        action='store_true',
        help='分析结束后自动运行学习器，发现新关系并输出建议'
    )

    analyze_parser.add_argument(
        '--suggest-kb',
        action='store_true',
        help='只运行知识库学习器，基于输入数据生成关系建议（不执行实际分析）'
    )

    analyze_parser.add_argument(
        '--learn-threshold',
        type=float,
        default=0.5,
        help='自动学习的相关系数阈值（默认: 0.5）'
    )

    analyze_parser.add_argument(
        '--learn-min-confidence',
        type=float,
        default=0.6,
        help='自动学习的最小置信度（默认: 0.6）'
    )

    analyze_parser.add_argument(
        '--learn-method',
        choices=['pearson', 'spearman'],
        default='pearson',
        help='相关性计算方法（默认: pearson）'
    )

    analyze_parser.add_argument(
        '--notify',
        action='store_true',
        help='分析完成后发送通知（Slack/钉钉/邮件）'
    )

    analyze_parser.add_argument(
        '--workers',
        type=int,
        default=1,
        help='并行处理worker数量（默认: 1，表示单线程）'
    )

    analyze_parser.add_argument(
        '--profile',
        action='store_true',
        help='启用性能分析（cProfile）'
    )

    # ========== batch 子命令 ==========
    batch_parser = subparsers.add_parser(
        'batch',
        help='批量处理多个数据文件',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main batch -i file1.csv file2.csv file3.csv -o output/
  python -m src.main batch -i "data/*.csv" -o output/ -f html
        """
    )

    batch_parser.add_argument(
        '-i', '--input',
        nargs='+',
        required=True,
        help='输入数据文件路径列表（CSV 或 Excel）'
    )

    batch_parser.add_argument(
        '-o', '--output',
        default='output',
        help='输出目录路径（默认: output）'
    )

    batch_parser.add_argument(
        '-f', '--format',
        choices=['markdown', 'html', 'both'],
        default='markdown',
        help='输出格式（默认: markdown）'
    )

    batch_parser.add_argument(
        '--kb',
        default=None,
        help='知识库文件路径（默认: config/knowledge_base.json）'
    )

    batch_parser.add_argument(
        '--use-llm',
        action='store_true',
        help='启用LLM分析'
    )

    batch_parser.add_argument(
        '--api-key',
        default=None,
        help='LLM API密钥（也可以通过环境变量 OPENAI_API_KEY 设置）'
    )

    batch_parser.add_argument(
        '--hospital-name',
        default='未知医院',
        help='医院名称（将显示在报告中）'
    )

    batch_parser.add_argument(
        '--analysis-period',
        default='未知',
        help='分析期间（将显示在报告中）'
    )

    batch_parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='静默模式，减少输出'
    )

    batch_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='详细输出模式'
    )

    # ========== compare 子命令 ==========
    compare_parser = subparsers.add_parser(
        'compare',
        help='对比两个时期的数据，生成变化报告',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main compare -i data/2024_q1.csv data/2024_q2.csv -o output/
  python -m src.main compare --file1 data/2023.csv --file2 data/2024.csv -o output/
        """
    )

    compare_parser.add_argument(
        '-i', '--input',
        nargs=2,
        metavar=('FILE1', 'FILE2'),
        help='要对比的两个数据文件（早期 晚期）'
    )

    compare_parser.add_argument(
        '--file1',
        help='早期数据文件路径（-i的替代写法）'
    )

    compare_parser.add_argument(
        '--file2',
        help='晚期数据文件路径（-i的替代写法）'
    )

    compare_parser.add_argument(
        '-o', '--output',
        default='output',
        help='输出目录路径（默认: output）'
    )

    compare_parser.add_argument(
        '--kb',
        default=None,
        help='知识库文件路径（默认: config/knowledge_base.json）'
    )

    compare_parser.add_argument(
        '--hospital-name',
        default='未知医院',
        help='医院名称（将显示在报告中）'
    )

    compare_parser.add_argument(
        '--analysis-period',
        default='未知',
        help='分析期间（将显示在报告中）'
    )

    compare_parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        help='静默模式，减少输出'
    )

    compare_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='详细输出模式'
    )

    # ========== serve 子命令 ==========
    serve_parser = subparsers.add_parser(
        'serve',
        help='启动 FastAPI REST API 服务',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main serve
  python -m src.main serve --host 127.0.0.1 --port 8000
  python -m src.main serve --reload
        """
    )

    serve_parser.add_argument(
        '--host',
        default='0.0.0.0',
        help='服务监听地址（默认: 0.0.0.0）'
    )

    serve_parser.add_argument(
        '--port',
        type=int,
        default=8000,
        help='服务监听端口（默认: 8000）'
    )

    serve_parser.add_argument(
        '--reload',
        action='store_true',
        help='启用热重载（开发模式）'
    )

    serve_parser.add_argument(
        '--config',
        default=None,
        help='配置文件路径（默认: config/default_config.yaml）'
    )

    # ========== kb 子命令 ==========
    kb_parser = subparsers.add_parser(
        'kb',
        help='知识库管理命令',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main kb edit
  python -m src.main kb edit --kb config/knowledge_base.json
  python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.json
  python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.csv --format csv
  python -m src.main kb import --input external_kb.csv --kb config/knowledge_base.json
  python -m src.main kb validate --kb config/knowledge_base.json
        """
    )

    kb_subparsers = kb_parser.add_subparsers(
        title='知识库子命令',
        description='可用的知识库管理命令',
        dest='kb_command',
        parser_class=argparse.ArgumentParser,
    )

    # kb edit 子命令
    kb_edit_parser = kb_subparsers.add_parser(
        'edit',
        help='交互式编辑知识库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    kb_edit_parser.add_argument(
        '--kb',
        default=None,
        help='知识库文件路径（默认: config/knowledge_base.json）'
    )

    kb_edit_parser.add_argument(
        '-o', '--output',
        default=None,
        help='输出文件路径（默认覆盖原文件）'
    )

    # kb export 子命令
    kb_export_parser = kb_subparsers.add_parser(
        'export',
        help='导出知识库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    kb_export_parser.add_argument(
        '--kb',
        default=None,
        help='要导出的知识库文件路径（默认: config/knowledge_base.json）'
    )

    kb_export_parser.add_argument(
        '-o', '--output',
        required=True,
        help='输出文件路径'
    )

    kb_export_parser.add_argument(
        '-f', '--format',
        choices=['json', 'csv', 'excel'],
        default='json',
        help='导出格式（默认: json）'
    )

    # kb import 子命令
    kb_import_parser = kb_subparsers.add_parser(
        'import',
        help='导入知识库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    kb_import_parser.add_argument(
        '--input',
        required=True,
        help='要导入的知识库文件路径'
    )

    kb_import_parser.add_argument(
        '--kb',
        default=None,
        help='目标知识库文件路径，用于合并（默认: config/knowledge_base.json）'
    )

    kb_import_parser.add_argument(
        '-o', '--output',
        default=None,
        help='输出文件路径（默认覆盖目标知识库）'
    )

    kb_import_parser.add_argument(
        '--overwrite',
        action='store_true',
        help='覆盖已有关系（而非跳过）'
    )

    # kb validate 子命令
    kb_validate_parser = kb_subparsers.add_parser(
        'validate',
        help='验证知识库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    kb_validate_parser.add_argument(
        '--kb',
        default=None,
        help='要验证的知识库文件路径（默认: config/knowledge_base.json）'
    )

    # kb suggest 子命令
    kb_suggest_parser = kb_subparsers.add_parser(
        'suggest',
        help='基于历史数据自动发现新的指标关系',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python -m src.main kb suggest -i data/sample_indicators.csv
  python -m src.main kb suggest -i data/sample_indicators.csv -o suggestions.json
  python -m src.main kb suggest -i data/sample_indicators.csv --kb config/knowledge_base.json --threshold 0.6
        """
    )

    kb_suggest_parser.add_argument(
        '-i', '--input',
        required=True,
        help='历史数据文件路径（CSV 或 Excel）'
    )

    kb_suggest_parser.add_argument(
        '-o', '--output',
        default='kb_suggestions.json',
        help='输出文件路径（默认: kb_suggestions.json）'
    )

    kb_suggest_parser.add_argument(
        '-f', '--format',
        choices=['json', 'csv'],
        default='json',
        help='输出格式（默认: json）'
    )

    kb_suggest_parser.add_argument(
        '--kb',
        default=None,
        help='现有知识库文件路径，用于排除已有关联（默认: config/knowledge_base.json）'
    )

    kb_suggest_parser.add_argument(
        '--threshold',
        type=float,
        default=0.5,
        help='相关系数阈值（默认: 0.5）'
    )

    kb_suggest_parser.add_argument(
        '--min-confidence',
        type=float,
        default=0.6,
        help='最小置信度阈值（默认: 0.6）'
    )

    kb_suggest_parser.add_argument(
        '--method',
        choices=['pearson', 'spearman'],
        default='pearson',
        help='相关性计算方法（默认: pearson）'
    )

    kb_suggest_parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='详细输出模式'
    )

    # ========== 向后兼容处理 ==========
    # 检测是否使用了旧语法（直接用 -i 而不是作为子命令的参数）
    # 如果检测到 -i/--input 但没有子命令，自动插入 'analyze'
    # 注意：必须在 parse_args 之前做这个检查
    if len(sys.argv) > 1:
        first_arg = sys.argv[1] if len(sys.argv) > 1 else ''
        known_subcommands = ['analyze', 'batch', 'compare', 'serve', 'kb', '--help', '-h', '--version']
        # 检查是否需要自动插入 'analyze'
        needs_auto_analyze = (
            first_arg not in known_subcommands and
            not first_arg.startswith('-')
        ) or (
            '-i' in sys.argv or '--input' in sys.argv
        )

        if needs_auto_analyze and '--version' not in sys.argv:
            # 检查是否真的有子命令
            has_subcommand = any(arg in known_subcommands for arg in sys.argv[1:])
            if not has_subcommand:
                # 在 -i 或 --input 之前插入 'analyze'
                new_argv = [sys.argv[0], 'analyze'] + sys.argv[1:]
                sys.argv = new_argv

    # 解析参数
    args = parser.parse_args()

    # 处理 shell completion 安装
    if hasattr(args, 'install_completion') and args.install_completion:
        shell = args.install_completion
        script_dir = Path(__file__).parent.parent / 'scripts'
        script_dir.mkdir(parents=True, exist_ok=True)

        if shell == 'bash':
            output_path = script_dir / 'bash_completion.sh'
            content = generate_completion('bash')
            output_path.write_text(content, encoding='utf-8')
            print(f"Bash completion script generated at: {output_path}")
            print(f"To install, run: source {output_path}")
            print(f"Or run: ./scripts/install_bash_completion.sh")
            return 0
        elif shell == 'zsh':
            output_path = script_dir / '_qc_paradox_scanner'
            content = generate_completion('zsh')
            output_path.write_text(content, encoding='utf-8')
            print(f"Zsh completion script generated at: {output_path}")
            print(f"To install, run: ./scripts/install_zsh_completion.sh")
            return 0

    # 设置verbose模式
    if args.quiet if hasattr(args, 'quiet') else False:
        if hasattr(args, 'verbose'):
            args.verbose = False
        logging.getLogger().setLevel(logging.WARNING)
    elif args.verbose if hasattr(args, 'verbose') else False:
        logging.getLogger().setLevel(logging.INFO)
    else:
        # 默认verbose
        if hasattr(args, 'verbose'):
            args.verbose = True

    # 如果没有子命令，默认执行 analyze
    if args.command is None:
        # 旧版兼容：如果没有指定任何参数，显示帮助
        if len(sys.argv) == 1:
            parser.print_help()
            return 0
        # 否则当作 analyze 处理
        args.command = 'analyze'

    # ========== 处理 clear-cache（所有子命令共享）==========
    if hasattr(args, 'clear_cache') and args.clear_cache:
        cache = Cache()
        count = cache.clear_cache()
        print(f"已清除 {count} 个缓存文件")
        return 0

    # ========== analyze 子命令处理 ==========
    if args.command == 'analyze':
        # 交互式输入
        if getattr(args, 'interactive', False) and not getattr(args, 'input', None):
            try:
                args.input = interactive_input()
            except KeyboardInterrupt:
                print("\n\n操作已取消")
                return 0

        # 如果没有指定输入文件，显示帮助并退出
        if not getattr(args, 'input', None):
            analyze_parser.print_help()
            print("\n错误: 必须指定输入文件 (-i/--input) 或使用 --interactive")
            return 1

        # 检查输入文件是否存在
        if not Path(args.input).exists():
            logger.error(f"输入文件不存在: {args.input}")
            return 1

        # 设置默认知识库路径
        if args.kb is None:
            args.kb = get_default_knowledge_base_path()

        # 加载配置文件
        config_path = args.config if args.config else get_default_config_path()
        try:
            app_config = load_default_config() if args.config is None else Config()
            if args.config:
                app_config.load_config(config_path)
            elif Path(config_path).exists():
                app_config.load_config(config_path)

            config_errors = app_config.validate()
            if config_errors:
                for err in config_errors:
                    logger.warning(f"配置验证警告: {err}")
        except FileNotFoundError:
            logger.warning(f"配置文件未找到: {config_path}，使用默认配置")
            app_config = load_default_config()
        except Exception as e:
            logger.warning(f"配置文件加载失败: {e}，使用默认配置")
            app_config = load_default_config()

        # 检查知识库文件是否存在
        if not Path(args.kb).exists():
            logger.error(f"知识库文件不存在: {args.kb}")
            return 1

        # 处理增量参数
        if getattr(args, 'incremental', False):
            logger.info("增量分析模式已启用")
            if args.verbose:
                print("[INFO] 增量分析模式: 只分析新增月份的数据")

        # 处理 --suggest-kb 模式（只运行学习器）
        if getattr(args, 'suggest_kb', False):
            logger.info("运行知识库学习器...")
            if args.verbose:
                print("[INFO] 知识库学习器模式")

            try:
                # 读取数据
                df = load_data(args.input)
                logger.info(f"数据加载完成，共 {len(df)} 行")

                # 加载知识库
                kb = load_knowledge_base(args.kb)

                # 执行学习
                learner = AutoLearner(kb)
                threshold = getattr(args, 'learn_threshold', 0.5)
                min_conf = getattr(args, 'learn_min_confidence', 0.6)
                method = getattr(args, 'learn_method', 'pearson')
                suggestions = learner.learn(df, threshold, min_conf, method)

                # 输出建议
                print("\n" + "=" * 50)
                print("知识库自动学习结果")
                print("=" * 50)
                print(f"发现候选关系: {len(suggestions)} 个")

                if suggestions:
                    print("\n建议添加的关系:")
                    for i, sug in enumerate(suggestions[:10], 1):
                        print(f"  {i}. {sug['source_indicator']} ↔ {sug['target_indicator']}")
                        print(f"     类型: {sug['relation_type']}, 置信度: {sug['confidence']:.2f}")
                    if len(suggestions) > 10:
                        print(f"  ... 还有 {len(suggestions) - 10} 个")

                    # 保存到文件
                    output_file = Path(args.output) / 'kb_suggestions.json'
                    output_file.parent.mkdir(parents=True, exist_ok=True)
                    save_suggestions(suggestions, str(output_file))
                    print(f"\n建议已保存到: {output_file}")

                print("=" * 50)
                return 0

            except Exception as e:
                logger.error(f"知识库学习失败: {e}")
                print(f"\n错误: 知识库学习失败 - {e}")
                if args.verbose:
                    import traceback
                    traceback.print_exc()
                return 1

        # 处理 --auto-learn 模式（分析后运行学习器）
        auto_learn = getattr(args, 'auto_learn', False)
        if auto_learn:
            logger.info("分析后将运行自动学习器")
            if args.verbose:
                print("[INFO] 分析后将运行自动学习器")

        result = main_workflow(args)

        # 分析完成后，如果启用了 --auto-learn，运行学习器
        if auto_learn and result == 0:
            logger.info("分析完成，运行自动学习器...")
            if args.verbose:
                print("\n[INFO] 分析完成，正在运行自动学习器...")

            try:
                df = load_data(args.input)
                kb = load_knowledge_base(args.kb)

                learner = AutoLearner(kb)
                threshold = getattr(args, 'learn_threshold', 0.5)
                min_conf = getattr(args, 'learn_min_confidence', 0.6)
                method = getattr(args, 'learn_method', 'pearson')
                suggestions = learner.learn(df, threshold, min_conf, method)

                print("\n" + "=" * 50)
                print("知识库自动学习结果")
                print("=" * 50)
                print(f"发现候选关系: {len(suggestions)} 个")

                if suggestions:
                    print("\n建议添加的关系:")
                    for i, sug in enumerate(suggestions[:10], 1):
                        print(f"  {i}. {sug['source_indicator']} ↔ {sug['target_indicator']}")
                        print(f"     类型: {sug['relation_type']}, 置信度: {sug['confidence']:.2f}")
                    if len(suggestions) > 10:
                        print(f"  ... 还有 {len(suggestions) - 10} 个")

                    output_file = Path(args.output) / 'kb_suggestions.json'
                    save_suggestions(suggestions, str(output_file))
                    print(f"\n建议已保存到: {output_file}")

                print("=" * 50)

            except Exception as e:
                logger.error(f"自动学习失败: {e}")
                print(f"\n警告: 自动学习失败 - {e}")

        return result

    # ========== batch 子命令处理 ==========
    elif args.command == 'batch':
        files = args.input
        verbose = args.verbose

        if verbose:
            print(f"将处理 {len(files)} 个文件")

        # 设置默认知识库路径
        if args.kb is None:
            args.kb = get_default_knowledge_base_path()

        # 检查知识库文件
        if not Path(args.kb).exists():
            logger.error(f"知识库文件不存在: {args.kb}")
            return 1

        success, fail = batch_process_files(
            files=files,
            output_dir=args.output,
            report_format=args.format,
            kb_path=args.kb,
            use_llm=getattr(args, 'use_llm', False),
            api_key=getattr(args, 'api_key', None),
            verbose=verbose,
            hospital_name=args.hospital_name,
            analysis_period=args.analysis_period,
            skip_validation=getattr(args, 'skip_validation', False),
        )

        return 0 if fail == 0 else 1

    # ========== compare 子命令处理 ==========
    elif args.command == 'compare':
        # 解析文件路径
        if args.input:
            file1, file2 = args.input
        elif args.file1 and args.file2:
            file1, file2 = args.file1, args.file2
        else:
            compare_parser.print_help()
            print("\n错误: 必须指定两个文件进行对比 (-i FILE1 FILE2 或 --file1 FILE1 --file2 FILE2)")
            return 1

        # 检查文件是否存在
        if not Path(file1).exists():
            logger.error(f"早期文件不存在: {file1}")
            return 1
        if not Path(file2).exists():
            logger.error(f"晚期文件不存在: {file2}")
            return 1

        # 设置默认知识库路径
        if args.kb is None:
            args.kb = get_default_knowledge_base_path()

        # 检查知识库文件
        if not Path(args.kb).exists():
            logger.error(f"知识库文件不存在: {args.kb}")
            return 1

        return compare_workflow(args, file1, file2)

    # ========== serve 子命令处理 ==========
    elif args.command == 'serve':
        # 加载配置文件
        config_path = args.config if args.config else get_default_config_path()
        try:
            app_config = load_default_config() if args.config is None else Config()
            if args.config:
                app_config.load_config(config_path)
            elif Path(config_path).exists():
                app_config.load_config(config_path)
        except FileNotFoundError:
            logger.warning(f"配置文件未找到: {config_path}，使用默认配置")
            app_config = load_default_config()
        except Exception as e:
            logger.warning(f"配置文件加载失败: {e}，使用默认配置")
            app_config = load_default_config()

        # 从配置中读取 API 设置
        api_config = app_config.get("api", {})
        host = getattr(args, 'host', None) or api_config.get("host", "0.0.0.0")
        port = getattr(args, 'port', None) or api_config.get("port", 8000)
        reload = getattr(args, 'reload', False)

        print("=" * 50)
        print("质控指标悖论扫描器 API 服务")
        print("=" * 50)
        print(f"API 文档: http://{host if host != '0.0.0.0' else 'localhost'}:{port}/docs")
        print(f"健康检查: http://{host if host != '0.0.0.0' else 'localhost'}:{port}/health")
        print("=" * 50)

        run_server(host=host, port=port, reload=reload)
        return 0

    # ========== kb 子命令处理 ==========
    elif args.command == 'kb':
        kb_command = getattr(args, 'kb_command', None)

        if kb_command is None:
            kb_parser.print_help()
            print("\n错误: 请指定 kb 子命令 (edit/export/import/validate)")
            return 1

        # 设置默认知识库路径
        default_kb_path = get_default_knowledge_base_path()

        if kb_command == 'edit':
            kb_path = args.kb if args.kb else default_kb_path
            if not Path(kb_path).exists():
                logger.error(f"知识库文件不存在: {kb_path}")
                return 1
            output_path = args.output if args.output else kb_path
            edit_knowledge_base(kb_path, output_path)
            return 0

        elif kb_command == 'export':
            kb_path = args.kb if args.kb else default_kb_path
            if not Path(kb_path).exists():
                logger.error(f"知识库文件不存在: {kb_path}")
                return 1

            print(f"正在导出知识库: {kb_path}")
            print(f"输出文件: {args.output}")
            print(f"格式: {args.format}")

            try:
                kb = load_knowledge_base(kb_path)
                export_knowledge_base(kb, args.output, args.format)
                print(f"\n✓ 知识库已导出到: {args.output}")
                return 0
            except Exception as e:
                logger.error(f"导出失败: {e}")
                print(f"\n错误: 导出失败 - {e}")
                return 1

        elif kb_command == 'import':
            input_path = args.input
            if not Path(input_path).exists():
                logger.error(f"要导入的文件不存在: {input_path}")
                return 1

            kb_path = args.kb if args.kb else default_kb_path
            output_path = args.output if args.output else kb_path

            print(f"正在导入知识库: {input_path}")
            if Path(kb_path).exists():
                print(f"合并到现有知识库: {kb_path}")
                print(f"覆盖已有关系: {'是' if args.overwrite else '否'}")
            else:
                print(f"创建新知识库: {kb_path}")

            try:
                merge_kb = None
                if Path(kb_path).exists():
                    merge_kb = load_knowledge_base(kb_path)

                imported_kb = import_knowledge_base(
                    input_path,
                    merge_with=merge_kb,
                    overwrite_existing=args.overwrite
                )

                # 保存结果
                export_knowledge_base(imported_kb, output_path, "json")
                print(f"\n✓ 知识库已导入并保存到: {output_path}")
                print(f"  共 {len(imported_kb.relations)} 条关系")

                # 验证导入后的知识库
                result = validate_knowledge_base(imported_kb)
                if not result['valid']:
                    print("\n⚠ 知识库验证发现问题:")
                    for err in result['errors']:
                        print(f"  - {err}")
                if result['warnings']:
                    print("\n⚠ 知识库验证警告:")
                    for warn in result['warnings']:
                        print(f"  - {warn}")

                return 0
            except Exception as e:
                logger.error(f"导入失败: {e}")
                print(f"\n错误: 导入失败 - {e}")
                return 1

        elif kb_command == 'validate':
            kb_path = args.kb if args.kb else default_kb_path
            if not Path(kb_path).exists():
                logger.error(f"知识库文件不存在: {kb_path}")
                return 1

            print(f"正在验证知识库: {kb_path}")

            try:
                kb = load_knowledge_base(kb_path)
                result = validate_knowledge_base(kb)

                print("\n" + "=" * 50)
                print("验证结果")
                print("=" * 50)
                print(f"状态: {'✓ 通过' if result['valid'] else '✗ 失败'}")
                print(f"\n统计信息:")
                print(f"  - 总关系数: {result['stats']['total_relations']}")
                for rel_type, count in result['stats']['by_type'].items():
                    print(f"  - {rel_type}: {count}")

                if result['errors']:
                    print(f"\n错误 ({len(result['errors'])}):")
                    for err in result['errors']:
                        print(f"  ✗ {err}")

                if result['warnings']:
                    print(f"\n警告 ({len(result['warnings'])}):")
                    for warn in result['warnings']:
                        print(f"  ⚠ {warn}")

                return 0 if result['valid'] else 1
            except Exception as e:
                logger.error(f"验证失败: {e}")
                print(f"\n错误: 验证失败 - {e}")
                return 1

        elif kb_command == 'suggest':
            # 检查输入文件
            if not Path(args.input).exists():
                logger.error(f"输入文件不存在: {args.input}")
                return 1

            verbose = getattr(args, 'verbose', False)

            print(f"\n{'='*50}")
            print("知识库自动学习器")
            print(f"{'='*50}")
            print(f"输入数据: {args.input}")
            print(f"相关系数阈值: {args.threshold}")
            print(f"最小置信度: {args.min_confidence}")
            print(f"计算方法: {args.method}")

            try:
                # 读取数据
                print_progress("1/4", "正在读取数据...", verbose)
                df = load_data(args.input)
                logger.info(f"数据加载完成，共 {len(df)} 行，{df['indicator_name'].nunique()} 个指标")

                # 加载已有知识库（用于排除已有关联）
                existing_kb = None
                kb_path = args.kb if args.kb else default_kb_path
                if Path(kb_path).exists():
                    print_progress("2/4", f"正在加载知识库: {kb_path}", verbose)
                    existing_kb = load_knowledge_base(kb_path)
                    logger.info(f"知识库加载完成，共 {len(existing_kb.relations)} 条规则")
                else:
                    print_progress("2/4", "未找到知识库，使用空知识库", verbose)
                    logger.info("未找到已有知识库，将发现所有相关性")

                # 执行自动学习
                print_progress("3/4", "正在分析指标相关性...", verbose)
                correlations = learn_from_history(df, existing_kb, args.method)
                suggestions = suggest_new_relations(
                    correlations,
                    threshold=args.threshold,
                    min_confidence=args.min_confidence
                )

                # 保存结果
                print_progress("4/4", f"正在保存建议到: {args.output}", verbose)
                save_suggestions(suggestions, args.output, args.format)

                # 打印摘要
                print(f"\n{'='*50}")
                print("学习完成！")
                print(f"{'='*50}")
                print(f"发现相关性: {len(correlations)} 个")
                print(f"候选关系: {len(suggestions)} 个")
                print(f"结果已保存: {args.output}")
                print(f"{'='*50}")

                if suggestions:
                    print("\n建议添加到知识库的关系:")
                    for i, sug in enumerate(suggestions[:10], 1):
                        print(f"  {i}. {sug['source_indicator']} ↔ {sug['target_indicator']}")
                        print(f"     类型: {sug['relation_type']}, 置信度: {sug['confidence']:.2f}")
                    if len(suggestions) > 10:
                        print(f"  ... 还有 {len(suggestions) - 10} 个")

                return 0

            except FileNotFoundError as e:
                logger.error(f"文件未找到: {e}")
                print(f"\n错误: 文件未找到 - {e}")
                return 1
            except Exception as e:
                logger.error(f"学习失败: {e}")
                print(f"\n错误: 学习失败 - {e}")
                if verbose:
                    import traceback
                    traceback.print_exc()
                return 1

        else:
            kb_parser.print_help()
            print(f"\n错误: 未知的 kb 子命令: {kb_command}")
            return 1

    return 0


if __name__ == '__main__':
    sys.exit(main())