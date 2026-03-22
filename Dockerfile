# 质控指标悖论扫描器 - Docker 构建文件
FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（用于 matplotlib 等库）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt api_requirements.txt ./

# 安装 Python 依赖（分别安装以利用缓存）
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r api_requirements.txt

# 复制源代码
COPY src/ ./src/
COPY config/ ./config/
COPY templates/ ./templates/
COPY data/ ./data/

# 设置 PYTHONPATH
ENV PYTHONPATH=/app

# 复制入口脚本
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

# 默认命令
ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["--help"]
