# QC Indicator Paradox Scanner（质控指标悖论扫描器）

将医院质控指标的单指标合规检查升级为多指标逻辑一致性检查。

## 项目简介

自动检测质控指标间的逻辑悖论（如"抗菌药物使用率"和"院内感染率"同时"达标"在逻辑上几乎不可能），生成悖论报告，帮助医院在飞行检查前主动发现并整改问题。

**核心创新**：从"单指标合规检查"升级为"多指标逻辑一致性检查"

## 功能特性

- **悖论检测引擎**：基于预定义规则 + LLM 推断，检测指标间的逻辑矛盾
- **指标关系知识库**：可扩展的指标关系定义（正相关、负相关、不可能同时等）
- **LLM 辅助分析**：自动推断指标间隐藏关系，生成人类可读的悖论解释
- **多格式报告**：支持 Markdown 和 HTML 格式输出，带可视化图表
- **CLI + API 双模式**：命令行工具和 REST API 服务
- **自动学习**：基于历史数据自动发现新的指标关系

## 安装

```bash
# 克隆项目
git clone <repo-url>
cd qc-indicator-paradox-scanner

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env 填入你的 OpenAI API Key
```

## 快速开始

### 命令行模式

```bash
# 基本用法
python -m src.main --input data/sample_indicators.csv --output reports/

# 使用 LLM 分析
python -m src.main --input data/sample_indicators.csv --use-llm --api-key YOUR_KEY

# 生成 HTML 报告
python -m src.main --input data/sample_indicators.csv --format html --output reports/

# 批量处理
python -m src.main --batch --input-dir data/ --output reports/

# 增量分析
python -m src.main --input data/new_data.csv --incremental --output reports/
```

### Shell 自动补全

项目支持 bash 和 zsh 的命令补全，方便快速输入子命令和选项。

#### 安装 Bash 补全

```bash
# 生成补全脚本
python -m src.main --install-completion bash

# 安装到系统（需要 sudo）
sudo cp scripts/bash_completion.sh /bash_completion.d/

# 或手动添加到 ~/.bashrc
echo 'source /path/to/scripts/bash_completion.sh' >> ~/.bashrc
source ~/.bashrc
```

#### 安装 Zsh 补全

```bash
# 生成补全脚本
python -m src.main --install-completion zsh

# 安装到 ~/.zsh/completions/
mkdir -p ~/.zsh/completions
cp scripts/_qc_paradox_scanner ~/.zsh/completions/

# 添加到 ~/.zshrc（如果还没有）
echo 'fpath=(~/.zsh/completions $fpath)' >> ~/.zshrc
echo 'autoload -Uz compinit' >> ~/.zshrc
source ~/.zshrc
```

#### 使用补全

安装后，在命令行输入 `qc-paradox-scanner` 或 `python -m src.main` 时按 **Tab** 键即可获得补全提示：

```bash
# 输入子命令
qc-paradox-scanner <TAB><TAB>
analyze  batch    compare  kb       serve

# 输入选项
qc-paradox-scanner analyze --<TAB><TAB>
--api-key  --config  --format  --help    --input   --kb ...
```

### API 服务模式

```bash
# 启动 API 服务（使用 serve 子命令）
python -m src.main serve

# 指定主机和端口
python -m src.main serve --host 127.0.0.1 --port 8000

# 启用热重载（开发模式）
python -m src.main serve --reload

# 安装 API 依赖（如尚未安装）
pip install -r api_requirements.txt
```

**API 文档**：服务启动后访问 `http://localhost:8000/docs` 查看交互式 API 文档（Swagger UI）。

#### API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/analyze` | POST | 分析数据文件中的悖论 |
| `/knowledge-base/update` | POST | 动态更新知识库 |
| `/paradoxes/{id}` | GET | 获取特定悖论详情 |
| `/reload-knowledge-base` | POST | 重新加载知识库 |

#### API 使用示例

```bash
# 健康检查
curl http://localhost:8000/health

# 分析数据文件
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/sample_indicators.csv" \
  -F "hospital_name=测试医院" \
  -F "analysis_period=2024年第一季度" \
  -F "use_llm=false"

# 动态添加知识库规则
curl -X POST http://localhost:8000/knowledge-base/update \
  -H "Content-Type: application/json" \
  -d '{
    "source_indicator": "平均住院日",
    "target_indicator": "床位使用率",
    "relation_type": "suspicious",
    "description": "平均住院日过长且床位使用率过高，可能存在住院管理问题",
    "confidence": 0.85
  }'

# 重新加载知识库
curl -X POST http://localhost:8000/reload-knowledge-base
```

## 数据格式

输入 CSV 文件格式：

| indicator_name | period | value | unit | department |
|----------------|--------|-------|------|------------|
| 抗菌药物使用率 | 2024-01 | 52.3 | % | 全院 |
| 院内感染率 | 2024-01 | 1.2 | % | 全院 |
| ... | ... | ... | ... | ... |

## 示例数据

项目提供两套示例数据集，方便快速体验和性能测试：

### 小规模数据集（data/sample_indicators.csv）

- **规模**：8 个指标 × 12 个月度（2024-01 至 2024-12）
- **科室**：全院（1个维度）
- **记录数**：96 条
- **包含悖论**：
  - **抗菌药物使用率 + 院内感染率**：2024-05 至 2024-07 期间，抗菌药物使用率骤降至 0.3-0.5%（疑似数据异常），而院内感染率同步异常降低，触发"不可能同时"悖论
  - **平均住院日 + 再入院率**：2024-10 至 2024-12 期间，平均住院日持续上升（7.3→8.9天），但再入院率同步下降（8.3%→2.8%），触发"趋势矛盾"悖论
  - **病历返修率 + 处方合格率**：2024-05 至 2024-07 期间，两者同时"超常达标"（病历返修率 2.8-3.2%，处方合格率 98.5-99.5%），触发"可疑同时达标"悖论

```bash
# 使用小数据集运行演示
python -m src.main -i data/sample_indicators.csv -o output_demo/ -f both
```

### 大规模数据集（data/sample_indicators_large.csv）

- **规模**：9 个指标 × 24 个月度（2023-01 至 2024-12）
- **科室**：50 个科室（科室1 至 科室50）
- **记录数**：10,800 条
- **包含悖论**：科室5、科室12、科室23、科室38 在 2024 年下半年出现抗菌药物使用率异常低值与院内感染率异常高值的组合悖论
- **用途**：性能测试、批量科室对比分析

```bash
# 使用大数据集进行性能测试
python -m src.main -i data/sample_indicators_large.csv -o output_large/ -f both --verbose
```

## 配置

### 配置文件

项目使用 YAML 格式的配置文件，默认为 `config/default_config.yaml`。

```bash
# 使用自定义配置文件
python -m src.main -i data/sample_indicators.csv --config /path/to/config.yaml
```

### 配置项说明

#### 知识库配置 (knowledge_base)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| path | 知识库文件路径 | config/knowledge_base.json |
| auto_validate | 自动验证知识库完整性 | true |
| unknown_indicator_strategy | 未知指标处理策略 | warn |

#### LLM 配置 (llm)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| provider | LLM 提供商 | openai |
| openai.model | OpenAI 模型 | gpt-4o |
| anthropic.model | Anthropic 模型 | claude-3-5-sonnet |

```yaml
llm:
  provider: "openai"  # openai / anthropic / local
  openai:
    model: "gpt-4o"
    temperature: 0.7
```

#### 悖论检测配置 (detection)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| impossible.enabled | 启用不可能组合检测 | true |
| suspicious.enabled | 启用可疑组合检测 | true |
| trend.enabled | 启用趋势矛盾检测 | true |
| trend.window_size | 滑动窗口大小 | 3 |

#### 报告配置 (report)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| theme | 报告主题 | default |
| default_format | 默认输出格式 | markdown |

#### API 服务配置 (api)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| host | 服务监听地址 | 0.0.0.0 |
| port | 服务监听端口 | 8000 |

#### 通知配置 (notifications)

支持 Slack、钉钉、邮件三种通知渠道。需要在 `config/default_config.yaml` 中启用并配置。

```yaml
notifications:
  enabled: true
  channels:
    slack:
      enabled: true
      webhook_url: "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
    dingtalk:
      enabled: true
      webhook_url: "https://oapi.dingtalk.com/robot/send?access_token=YOUR_TOKEN"
    email:
      enabled: true
      smtp_host: "smtp.example.com"
      smtp_port: 587
      smtp_user: "user@example.com"
      smtp_password: "password"
      from_addr: "scanner@example.com"
      to_addrs:
        - "admin@example.com"
        - "manager@example.com"
```

**使用通知功能：**

```bash
# 分析完成后发送通知
python -m src.main -i data/sample_indicators.csv --notify -o reports/
```

#### 日志配置 (logging)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| level | 日志级别 | INFO |
| output | 日志输出方式 | console |

#### 性能配置 (performance)

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| workers | 并行处理工作进程数（0=自动） | 0 |
| profiling | 启用性能分析 | false |

### 环境变量

| 变量名 | 说明 |
|--------|------|
| QC_SCANNER_CONFIG | 默认配置文件路径 |
| OPENAI_API_KEY | OpenAI API 密钥 |
| ANTHROPIC_API_KEY | Anthropic API 密钥 |
| SLACK_WEBHOOK_URL | Slack Incoming Webhook URL |
| DINGTALK_WEBHOOK_URL | 钉钉群机器人 Webhook URL |
| SMTP_HOST | 邮件 SMTP 服务器地址 |
| SMTP_PORT | 邮件 SMTP 端口 |
| SMTP_USER | 邮件 SMTP 用户名 |
| SMTP_PASSWORD | 邮件 SMTP 密码 |
| EMAIL_FROM | 邮件发件人地址 |
| EMAIL_TO | 邮件收件人地址（逗号分隔） |

## 增量分析

支持增量分析模式，只分析新增月份的数据，避免重复全量分析。

### 基本用法

```bash
# 首次运行：完整分析
python -m src.main -i data/sample_indicators.csv -o reports/

# 后续运行：启用增量模式
# 只分析新增月份的数据，重复数据使用缓存
python -m src.main -i data/new_data.csv --incremental -o reports/
```

### 增量分析原理

1. 首次分析时，系统计算数据的哈希值并缓存分析结果
2. 后续运行时，根据数据哈希值查找缓存
3. 如果找到缓存，只分析新增的月份
4. 如果未找到缓存，执行完整分析并更新缓存

### 清除缓存

```bash
# 清除所有缓存的分析结果
python -m src.main --clear-cache

# 清除后再运行，会执行完整分析
python -m src.main -i data/sample_indicators.csv --incremental -o reports/
```

### 缓存文件位置

缓存文件存储在 `data/.cache/` 目录下，文件名格式为 `analysis_<hash>.json`。

## 知识库管理

项目提供完整的知识库导入导出和管理功能，支持交互式编辑。

### 验证知识库

检查知识库的完整性和有效性：

```bash
# 验证默认知识库
python -m src.main kb validate

# 验证指定知识库
python -m src.main kb validate --kb config/knowledge_base.json
```

验证内容包括：
- 检查必需字段是否完整
- 检查关系类型是否有效
- 检查置信度是否在有效范围
- 检测循环引用和不合理关系
- 统计各类型关系数量

### 导出知识库

支持导出为 JSON、CSV、Excel 三种格式：

```bash
# 导出为 JSON（默认）
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.json

# 导出为 CSV
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.csv --format csv

# 导出为 Excel
python -m src.main kb export --kb config/knowledge_base.json -o exported_kb.xlsx --format excel
```

导出的 CSV/Excel 文件包含以下字段：
- source_indicator: 源指标名称
- target_indicator: 目标指标名称
- relation_type: 关系类型
- description: 关系描述
- confidence: 置信度

### 导入知识库

支持从外部文件导入知识库，可选择合并到现有知识库：

```bash
# 导入到新文件
python -m src.main kb import --input external_kb.csv -o new_kb.json

# 合并到现有知识库（默认跳过已有关系）
python -m src.main kb import --input external_kb.csv --kb config/knowledge_base.json -o merged_kb.json

# 合并时覆盖已有关系
python -m src.main kb import --input external_kb.csv --kb config/knowledge_base.json --overwrite -o merged_kb.json
```

导入功能会自动：
- 验证数据完整性
- 标准化关系类型（无效类型默认为 suspicious）
- 调整置信度到有效范围（0-1）
- 跳过缺少必需字段的无效记录

### 交互式编辑

启动交互式编辑器，可以添加、编辑、删除知识库规则：

```bash
# 编辑默认知识库
python -m src.main kb edit

# 编辑指定知识库并保存到新文件
python -m src.main kb edit --kb config/knowledge_base.json -o edited_kb.json
```

交互式编辑器支持：
- 1. 列出所有关系
- 2. 添加新关系
- 3. 编辑已有关系
- 4. 删除关系
- 5. 验证知识库
- 0. 退出编辑

编辑完成后会询问是否保存更改。

## 知识库自动学习

基于历史数据，使用统计方法（皮尔逊/斯皮尔曼相关系数）自动发现指标间的新关系。

### 使用方式

#### 方式一：使用 kb suggest 子命令

```bash
# 基础用法
python -m src.main kb suggest -i data/sample_indicators.csv

# 指定输出文件
python -m src.main kb suggest -i data/sample_indicators.csv -o my_suggestions.json

# 指定相关系数阈值和置信度
python -m src.main kb suggest -i data/sample_indicators.csv --threshold 0.6 --min-confidence 0.7

# 排除知识库中已有关联
python -m src.main kb suggest -i data/sample_indicators.csv --kb config/knowledge_base.json

# 使用斯皮尔曼相关系数（对非线性关系更鲁棒）
python -m src.main kb suggest -i data/sample_indicators.csv --method spearman
```

#### 方式二：在分析后自动运行

```bash
# 分析完成后自动运行学习器
python -m src.main -i data/sample_indicators.csv --auto-learn -o reports/

# 分析完成后只运行学习器（不生成悖论报告）
python -m src.main -i data/sample_indicators.csv --suggest-kb -o reports/
```

### 自动学习参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--threshold` | 相关系数阈值（绝对值），低于此值的关系被过滤 | 0.5 |
| `--min-confidence` | 最小置信度，低于此值的关系被过滤 | 0.6 |
| `--method` | 相关性计算方法：`pearson` 或 `spearman` | pearson |

### 置信度计算

置信度基于三个因素综合计算：

1. **相关强度**（0-0.4）：相关系数的绝对值越接近1，置信度越高
2. **统计显著性**（0-0.4）：p值越小，置信度越高（p<0.001 满分）
3. **样本量**（0-0.2）：数据点越多，置信度越高（≥30满分）

### 输出格式

自动学习结果保存为 JSON 格式，包含以下字段：

```json
{
  "version": "1.0",
  "suggestions": [
    {
      "source_indicator": "指标A",
      "target_indicator": "指标B",
      "relation_type": "positive",
      "description": "数据分析发现【指标A】与【指标B】呈强正相关关系，可能存在共同影响因素",
      "confidence": 0.86,
      "auto_learned": true,
      "correlation": 0.89,
      "p_value": 0.0001,
      "sample_size": 12
    }
  ],
  "metadata": {
    "count": 15,
    "generated_by": "auto_learner"
  }
}
```

### 使用建议

1. **审查后再添加**：自动发现的关系应作为建议，需领域专家审核后再添加到知识库
2. **调整阈值**：如果发现过多/过少关系，可调整 `--threshold` 和 `--min-confidence`
3. **样本量注意**：样本量过小（<10）时，统计结果可能不可靠
4. **结合领域知识**：某些统计相关可能只是巧合，需结合医疗业务知识判断

## 项目结构

```
qc-indicator-paradox-scanner/
├── src/
│   ├── __init__.py
│   ├── main.py           # CLI 主入口
│   ├── data_reader.py    # 数据读取
│   ├── knowledge_base.py # 指标关系知识库
│   ├── rule_engine.py    # 悖论检测规则引擎
│   ├── llm_module.py     # LLM 分析模块
│   ├── report_generator.py # 报告生成
│   ├── visualization.py  # 可视化图表
│   ├── config.py         # 配置管理
│   ├── analysis_cache.py # 增量分析缓存
│   ├── auto_learner.py   # 自动学习
│   ├── notifiers.py      # 通知集成
│   ├── api_server.py     # FastAPI REST API 服务
│   ├── llm_providers.py  # 多 API 提供商支持
│   ├── kb_manager.py     # 知识库导入导出管理
│   └── shell_completion.py # Shell 命令补全生成器
├── config/
│   ├── default_config.yaml
│   └── knowledge_base.json
├── data/
│   ├── sample_indicators.csv          # 12个月度示例数据（96条）
│   └── sample_indicators_large.csv    # 大规模测试数据（50科室×24月，10800条）
├── templates/
│   └── report_template.html
├── tests/
│   └── ...
├── scripts/
│   ├── install_bash_completion.sh
│   └── install_zsh_completion.sh
├── requirements.txt
├── api_requirements.txt  # API 服务额外依赖
└── README.md
```

## Docker 使用

项目提供 Docker 支持，可以无需安装 Python 环境直接运行。

### 快速开始

```bash
# 构建 Docker 镜像
docker build -t qc-paradox-scanner .

# 查看帮助
docker run --rm -v $(pwd)/data:/app/data qc-paradox-scanner --help

# 分析示例数据
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/output:/app/output \
    qc-paradox-scanner -i data/sample_indicators.csv -o /app/output
```

### 使用 Docker Compose（推荐）

```bash
# 启动 API 服务
docker-compose up qc-scanner

# 后台运行
docker-compose up -d qc-scanner

# 查看日志
docker-compose logs -f qc-scanner

# 停止服务
docker-compose down
```

### Docker 命令行模式

```bash
# CLI 基本用法
docker run --rm -v $(pwd)/data:/app/data qc-paradox-scanner \
    -i data/sample_indicators.csv -o /app/output

# 使用 LLM 分析
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/.env:/app/.env:ro \
    qc-paradox-scanner -i data/sample_indicators.csv --use-llm

# 批量处理
docker run --rm -v $(pwd)/data:/app/data -v $(pwd)/output:/app/output \
    qc-paradox-scanner --batch --input-dir /app/data -o /app/output

# 知识库管理
docker run --rm -v $(pwd)/config:/app/config qc-paradox-scanner kb validate
```

### Docker API 服务模式

```bash
# 启动 API 服务
docker run --rm -p 8000:8000 \
    -v $(pwd)/data:/app/data \
    -v $(pwd)/config:/app/config \
    -v $(pwd)/.env:/app/.env:ro \
    qc-paradox-scanner serve

# 或使用 docker-compose
docker-compose up qc-scanner-api
```

### 数据挂载说明

| 宿主机路径 | 容器内路径 | 说明 |
|-----------|-----------|------|
| `./data` | `/app/data` | 示例数据和输入文件（只读） |
| `./config` | `/app/config` | 配置文件（只读） |
| `./output` | `/app/output` | 分析报告输出（需写入） |
| `./logs` | `/app/logs` | 日志文件（需写入） |
| `./.env` | `/app/.env` | 环境变量（只读） |

### 环境变量配置

在宿主机创建 `.env` 文件：

```bash
OPENAI_API_KEY=your_api_key_here
ANTHROPIC_API_KEY=your_anthropic_key_here
```

## 测试

```bash
# 运行所有测试
pytest tests/

# 运行测试并生成覆盖率报告
pytest tests/ --cov=src --cov-report=html

# 运行特定测试
pytest tests/test_rule_engine.py -v
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
