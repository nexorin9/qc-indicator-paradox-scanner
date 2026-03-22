#!/bin/bash
# Docker 入口脚本 - 支持命令行参数传递

set -e

# 如果存在 .env 文件，复制到容器内
if [ -f "/app/.env" ]; then
    echo "Using existing .env file"
fi

# 处理特殊命令
case "$1" in
    serve|api)
        # 启动 API 服务模式
        shift
        exec python -m uvicorn src.api_server:app --host "0.0.0.0" --port 8000 "$@"
        ;;
    kb)
        # 知识库管理命令
        shift
        exec python -m src.main kb "$@"
        ;;
    --help|-h|"")
        # 显示帮助信息
        exec python -m src.main --help
        ;;
    *)
        # 其他命令直接传递
        exec python -m src.main "$@"
        ;;
esac
