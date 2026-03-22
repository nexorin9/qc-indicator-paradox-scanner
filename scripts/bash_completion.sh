#!/bin/bash
# bash completion for qc-paradox-scanner

_qc_paradox_scanner_completer() {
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
    for word in "${words[@]}" ; do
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
}

complete -F _qc_paradox_scanner_completer qc-paradox-scanner
complete -F _qc_paradox_scanner_completer qc-paradox-scanner
