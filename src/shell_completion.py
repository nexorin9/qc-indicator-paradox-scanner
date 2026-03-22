"""
Shell Completion Generator
生成 bash 和 zsh 的 shell completion 脚本
"""


def generate_completion(shell: str, prog: str = 'qc-paradox-scanner') -> str:
    """
    生成 shell completion 脚本

    Args:
        shell: 'bash' 或 'zsh'
        prog: 程序名称

    Returns:
        completion script content
    """
    if shell == 'bash':
        return _generate_bash_completion(prog)
    elif shell == 'zsh':
        return _generate_zsh_completion(prog)
    else:
        raise ValueError(f"Unsupported shell: {shell}")


def _generate_bash_completion(prog: str) -> str:
    """生成 bash completion 脚本"""
    prog_underscore = prog.replace('-', '_')
    completion = f'''#!/bin/bash
# bash completion for {prog}

_{prog_underscore}_completer() {{
    local cur prev words cword
    _init_completion || return

    # 子命令
    local subcommands="analyze batch compare serve kb"
    local analyze_opts="-i --input --interactive -o --output -f --format --kb --config --use-llm --api-key --skip-validation --skip-value-range-check -q --quiet -v --verbose --incremental --clear-cache --auto-learn --suggest-kb --hospital-name --analysis-period --workers --profile --notify --notify-webhook --notify-recipients --notify-type --compare-file2"
    local batch_opts="-i --input -o --output -f --format --kb --config --use-llm --api-key --skip-validation --skip-value-range-check -q --quiet -v --verbose --incremental --clear-cache --auto-learn --suggest-kb --hospital-name --analysis-period --workers --profile --notify --notify-webhook --notify-recipients --notify-type"
    local compare_opts="-i --input -o --output -f --format --kb --config --use-llm --api-key --skip-validation --skip-value-range-check -q --quiet -v --verbose --incremental --clear-cache --auto-learn --suggest-kb --hospital-name --analysis-period --compare-file2"
    local serve_opts="--host --port --workers --reload --notify --notify-webhook --notify-recipients --notify-type"
    local kb_opts="validate export import edit suggest"

    # 获取子命令
    local cmd=""
    for word in "${{words[@]}}" ; do
        case "$word" in
            analyze|batch|compare|serve|kb)
                cmd="$word"
                break
                ;;
        esac
    done

    # 如果当前词是子命令
    case "$cur" in
        analyze|batch|compare|serve|kb)
            COMPREPLY=("$cur")
            return
            ;;
    esac

    # 根据子命令提供选项补全
    if [ -z "$cmd" ]; then
        COMPREPLY=($(compgen -W "$subcommands $analyze_opts" -- "$cur"))
    else
        case "$cmd" in
            analyze)
                COMPREPLY=($(compgen -W "$analyze_opts" -- "$cur"))
                ;;
            batch)
                COMPREPLY=($(compgen -W "$batch_opts" -- "$cur"))
                COMPREPLY+=($(compgen -f -- "$cur"))
                ;;
            compare)
                COMPREPLY=($(compgen -W "$compare_opts" -- "$cur"))
                COMPREPLY+=($(compgen -f -- "$cur"))
                ;;
            serve)
                COMPREPLY=($(compgen -W "$serve_opts" -- "$cur"))
                ;;
            kb)
                COMPREPLY=($(compgen -W "$kb_opts" -- "$cur"))
                ;;
        esac
    fi
}}

complete -F _{prog_underscore}_completer {prog}
complete -F _{prog_underscore}_completer qc-paradox-scanner
'''
    return completion


def _generate_zsh_completion(prog: str) -> str:
    """生成 zsh completion 脚本"""
    prog_underscore = prog.replace('-', '_')
    completion = f'''#compdef {prog}
# zsh completion for {prog}

_{prog_underscore}_completer() {{
    local -a commands opts analyze_opts batch_opts compare_opts serve_opts kb_opts

    commands=(
        'analyze:分析单个数据文件'
        'batch:批量处理多个文件'
        'compare:对比两个时期的数据'
        'serve:启动API服务'
        'kb:知识库管理'
    )

    analyze_opts=(
        '-i[输入文件路径]: :_files'
        '--input[输入文件路径]: :_files'
        '--interactive[交互式输入]'
        '-o[输出目录]: :(output)'
        '--output[输出目录]: :(output)'
        '-f[输出格式]: :(markdown html both)'
        '--format[输出格式]: :(markdown html both)'
        '--kb[知识库路径]: :_files'
        '--config[配置文件路径]: :_files'
        '--use-llm[启用LLM分析]'
        '--api-key[API密钥]'
        '--skip-validation[跳过验证]'
        '--skip-value-range-check[跳过值范围检查]'
        '-q[静默模式]'
        '--quiet[静默模式]'
        '-v[详细输出]'
        '--verbose[详细输出]'
        '--incremental[增量分析]'
        '--clear-cache[清除缓存]'
        '--auto-learn[自动学习]'
        '--suggest-kb[知识库建议]'
        '--hospital-name[医院名称]'
        '--analysis-period[分析期间]'
        '--workers[并行工作数]'
        '--profile[性能分析]'
        '--notify[发送通知]'
        '--notify-webhook[Webhook URL]'
        '--notify-recipients[收件人]'
        '--notify-type[通知类型]'
    )

    batch_opts=(
        '-i[输入文件]: :_files'
        '--input[输入文件]: :_files'
        '-o[输出目录]: :(output)'
        '--output[输出目录]: :(output)'
        '-f[输出格式]: :(markdown html both)'
        '--format[输出格式]: :(markdown html both)'
        '--kb[知识库路径]: :_files'
        '--config[配置文件路径]: :_files'
        '--use-llm[启用LLM分析]'
        '--api-key[API密钥]'
        '--skip-validation[跳过验证]'
        '--skip-value-range-check[跳过值范围检查]'
        '-q[静默模式]'
        '--quiet[静默模式]'
        '-v[详细输出]'
        '--verbose[详细输出]'
    )

    compare_opts=(
        '-i[输入文件]: :_files'
        '--input[输入文件]: :_files'
        '-o[输出目录]: :(output)'
        '--output[输出目录]: :(output)'
        '-f[输出格式]: :(markdown html both)'
        '--format[输出格式]: :(markdown html both)'
        '--kb[知识库路径]: :_files'
        '--config[配置文件路径]: :_files'
        '--compare-file2[对比文件2]: :_files'
        '-q[静默模式]'
        '--quiet[静默模式]'
        '-v[详细输出]'
        '--verbose[详细输出]'
    )

    serve_opts=(
        '--host[主机地址]'
        '--port[端口号]'
        '--workers[工作进程数]'
        '--reload[开发模式]'
        '--notify[发送通知]'
        '--notify-webhook[Webhook URL]'
        '--notify-recipients[收件人]'
        '--notify-type[通知类型]'
    )

    kb_opts=(
        'validate:验证知识库'
        'export:导出知识库'
        'import:导入知识库'
        'edit:编辑知识库'
        'suggest:知识库建议'
    )

    _arguments -C \\
        '1: :_describe "command" commands' \\
        '*:: :-> args'

    case $state in
        args)
            case $words[1] in
                analyze)
                    _arguments -s $analyze_opts
                    ;;
                batch)
                    _arguments -s $batch_opts
                    ;;
                compare)
                    _arguments -s $compare_opts
                    ;;
                serve)
                    _arguments -s $serve_opts
                    ;;
                kb)
                    _arguments -s '1: :(validate export import edit suggest)' '*::args:->kb_args'
                    if [[ "$words[2]" == @(export|import) ]]; then
                        _arguments -s '(-o --output)'{{-o,--output}}'[输出路径]: :_files'
                    fi
                    ;;
            esac
            ;;
    esac
}}

_{prog_underscore}_completer "$@"
'''
    return completion
