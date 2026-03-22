# 项目架构说明

本文档介绍 QC Indicator Paradox Scanner 的整体架构和模块设计。

## 系统架构图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           用户交互层                                      │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │
│  │   CLI      │  │  API Server │  │   Shell    │  │   Docker   │      │
│  │  (main.py) │  │(api_server) │  │ Completion │  │    Run     │      │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘  └─────────────┘      │
└─────────┼────────────────┼───────────────────────────────────────────────┘
          │                │
┌─────────▼────────────────▼───────────────────────────────────────────────┐
│                           工作流编排层                                     │
├─────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────┐     │
│  │                      main_workflow()                             │     │
│  │  1. 读取数据 → 2. 加载知识库 → 3. 检测悖论 → 4. LLM解释 → 5. 生成报告 │     │
│  └─────────────────────────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────────────┘
          │                      │                      │
┌─────────▼──────────┐ ┌─────────▼──────────┐ ┌─────────▼──────────┐
│      数据层         │ │      规则层         │ │      报告层        │
├────────────────────┤ ├────────────────────┤ ├────────────────────┤
│ data_reader.py    │ │ rule_engine.py     │ │ report_generator.py│
│ knowledge_base.py │ │ llm_module.py      │ │ visualization.py   │
│ config.py         │ │ llm_providers.py   │ │                    │
│ analysis_cache.py │ │ auto_learner.py   │ │                    │
└────────────────────┘ └────────────────────┘ └────────────────────┘
          │                      │
┌─────────▼──────────────────────────────────────────────────────────┐
│                          通知层                                        │
├────────────────────────────────────────────────────────────────────┤
│  notifiers.py (Slack / 钉钉 / Email)                                │
└────────────────────────────────────────────────────────────────────┘
```

## 核心模块

### 1. 数据层

#### `src/data_reader.py`
数据读取和标准化模块。

**功能**：
- 读取 CSV 文件
- 读取 Excel 文件（支持多 sheet）
- 标准化数据格式
- 数据验证

**关键函数**：
```python
read_csv(filepath: str) -> pd.DataFrame
read_excel(filepath: str) -> pd.DataFrame
standardize_dataframe(df: pd.DataFrame) -> pd.DataFrame
validate_data(df: pd.DataFrame) -> Tuple[bool, List[str]]
```

#### `src/knowledge_base.py`
指标关系知识库管理模块。

**功能**：
- 加载知识库 JSON 文件
- 查询指标关系
- 获取不可能组合列表

**关键函数**：
```python
load_knowledge_base(filepath: str) -> dict
get_relations(indicator_name: str) -> List[dict]
get_impossible_pairs() -> List[Tuple[str, str]]
```

#### `src/config.py`
配置管理模块。

**功能**：
- 加载 YAML 配置文件
- 获取/设置配置项
- 配置验证

**关键类**：
```python
class Config:
    def load_config(path: str) -> Config
    def get(key: str, default: Any = None) -> Any
    def set(key: str, value: Any) -> None
```

#### `src/analysis_cache.py`
增量分析缓存模块。

**功能**：
- 保存/加载分析结果缓存
- 计算数据哈希
- 识别新增数据周期

**关键类**：
```python
class Cache:
    def save_results(results: dict, data_hash: str) -> None
    def load_cached_results(data_hash: str) -> Optional[dict]
    def get_new_periods(old_data: pd.DataFrame, new_data: pd.DataFrame) -> List[str]
```

---

### 2. 规则层（悖论检测引擎）

#### `src/rule_engine.py`
核心悖论检测引擎。

**功能**：
- 检测不可能组合
- 检测可疑组合
- 检测趋势矛盾
- 计算悖论评分
- 悖论排序

**关键函数**：
```python
detect_impossible_pairs(df: pd.DataFrame, kb: dict) -> List[dict]
detect_suspicious_pairs(df: pd.DataFrame, kb: dict) -> List[dict]
detect_trend_contradictions(df: pd.DataFrame, kb: dict) -> List[dict]
calculate_paradox_score(df: pd.DataFrame, kb: dict) -> float
rank_paradoxes(paradoxes: List[dict]) -> List[dict]
```

#### `src/llm_module.py`
LLM 分析模块。

**功能**：
- 推断隐藏的指标关系
- 解释悖论原因
- 生成整改建议

**关键类**：
```python
class LLMAnalyzer:
    def infer_hidden_relations(indicators: List[str], kb: dict) -> List[dict]
    def explain_paradox(paradox: dict, context: dict) -> str
    def generate_recommendations(paradox: dict) -> str
```

#### `src/llm_providers.py`
多 API 提供商支持。

**功能**：
- OpenAI API 调用
- Anthropic API 调用
- 本地模型（Ollama）支持

**关键类**：
```python
class ProviderFactory:
    @staticmethod
    def create_provider(config: dict) -> LLMProvider

class OpenAIProvider(LLMProvider)
class AnthropicProvider(LLMProvider)
class LocalModelProvider(LLMProvider)
```

#### `src/auto_learner.py`
自动学习模块。

**功能**：
- 计算指标间统计相关性
- 发现潜在关系
- 生成知识库建议

**关键函数**：
```python
learn_from_history(df: pd.DataFrame, existing_kb: dict) -> List[dict]
suggest_new_relations(correlations: dict, threshold: float) -> List[dict]
```

---

### 3. 报告层

#### `src/report_generator.py`
报告生成模块。

**功能**：
- 生成 Markdown 报告
- 生成 HTML 报告
- 生成统计摘要

**关键函数**：
```python
generate_markdown_report(paradoxes: List[dict], metadata: dict) -> str
generate_html_report(paradoxes: List[dict], metadata: dict, df: pd.DataFrame, output_dir: str) -> str
generate_summary_stats(paradoxes: List[dict]) -> dict
```

#### `src/visualization.py`
可视化图表模块。

**功能**：
- 悖论热力图
- 指标趋势对比图
- 风险分布饼图

**关键函数**：
```python
plot_paradox_heatmap(paradoxes: List[dict], output_path: str) -> str
plot_indicator_trends(df: pd.DataFrame, indicators: List[str], output_path: str) -> str
plot_risk_distribution(paradoxes: List[dict], output_path: str) -> str
```

---

### 4. 通知层

#### `src/notifiers.py`
通知集成模块。

**功能**：
- Slack 通知
- 钉钉通知
- 邮件通知

**关键类**：
```python
class NotifierFactory:
    @staticmethod
    def create_notifier(config: dict) -> Notifier

class SlackNotifier(Notifier)
class DingTalkNotifier(Notifier)
class EmailNotifier(Notifier)
```

---

### 5. CLI 主程序

#### `src/main.py`
CLI 主入口。

**子命令**：
- `analyze` - 分析数据文件
- `serve` - 启动 API 服务
- `kb` - 知识库管理（validate/export/import/edit/suggest）
- `--batch` - 批量处理
- `--compare` - 对比分析
- `--install-completion` - 安装 Shell 补全

---

### 6. API 服务

#### `src/api_server.py`
FastAPI REST API 服务。

**端点**：
| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/analyze` | POST | 分析数据文件 |
| `/knowledge-base/update` | POST | 更新知识库 |
| `/paradoxes/{id}` | GET | 获取悖论详情 |
| `/reload-knowledge-base` | POST | 重新加载知识库 |

---

## 数据流

### 基本分析流程

```
用户输入 (CSV/Excel)
    │
    ▼
data_reader.py: 读取并标准化数据
    │
    ▼
knowledge_base.py: 加载指标关系规则
    │
    ▼
rule_engine.py: 检测悖论
    │
    ├── detect_impossible_pairs()    → 不可能组合
    ├── detect_suspicious_pairs()   → 可疑组合
    └── detect_trend_contradictions() → 趋势矛盾
    │
    ▼
llm_module.py: LLM 深度分析 (可选)
    │
    ▼
report_generator.py: 生成报告
    │
    ├── Markdown 报告
    └── HTML 报告 + 可视化图表
    │
    ▼
用户输出 (paradox_report.md/html)
```

### 增量分析流程

```
新数据输入
    │
    ▼
analysis_cache.py: 计算数据哈希
    │
    ├─── 缓存命中 ──→ 只分析新增月份
    │
    └─── 缓存未命中 ──→ 完整分析 → 更新缓存
```

---

## 目录结构

```
qc-indicator-paradox-scanner/
├── src/
│   ├── __init__.py
│   ├── main.py              # CLI 主入口
│   ├── data_reader.py       # 数据读取
│   ├── knowledge_base.py    # 知识库管理
│   ├── rule_engine.py       # 悖论检测引擎
│   ├── llm_module.py        # LLM 分析
│   ├── llm_providers.py     # 多 API 提供商
│   ├── report_generator.py  # 报告生成
│   ├── visualization.py     # 可视化
│   ├── config.py            # 配置管理
│   ├── analysis_cache.py    # 增量缓存
│   ├── auto_learner.py      # 自动学习
│   ├── notifiers.py         # 通知集成
│   ├── api_server.py        # API 服务
│   ├── kb_manager.py        # 知识库管理
│   └── shell_completion.py  # Shell 补全
├── config/
│   ├── default_config.yaml   # 默认配置
│   └── knowledge_base.json  # 指标关系知识库
├── data/
│   ├── sample_indicators.csv
│   ├── sample_indicators_large.csv
│   └── .cache/              # 增量分析缓存
├── templates/
│   └── report_template.html # HTML 报告模板
├── tests/                   # 单元测试
├── scripts/                 # Shell 脚本
├── requirements.txt
├── api_requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 配置体系

### 配置文件优先级

1. 命令行 `--config` 参数指定的文件
2. 环境变量 `QC_SCANNER_CONFIG`
3. `config/default_config.yaml`

### 主要配置项

| 配置类别 | 说明 |
|---------|------|
| knowledge_base | 知识库路径、验证策略 |
| llm | API 提供商、模型参数 |
| detection | 悖论检测规则开关、阈值 |
| report | 报告格式、样式 |
| api | 服务端口、主机 |
| notifications | 通知渠道配置 |
| logging | 日志级别、输出 |
| performance | 并行度、性能分析 |

---

## 扩展点

### 1. 添加新的 LLM 提供商

1. 在 `llm_providers.py` 中创建新类继承 `LLMProvider`
2. 实现 `call()` 方法
3. 在 `ProviderFactory.create_provider()` 中添加分支

### 2. 添加新的通知渠道

1. 在 `notifiers.py` 中创建新类继承 `Notifier`
2. 实现 `send()` 方法
3. 在 `NotifierFactory.create_notifier()` 中添加分支

### 3. 添加新的悖论检测规则

1. 在 `rule_engine.py` 中添加新的检测函数
2. 在 `main_workflow()` 中调用新函数
3. 在 `knowledge_base.json` 中添加对应的关系类型

---

## 下一步

- 查看 [README.md](README.md) 了解完整功能
- 查看 [EXAMPLES.md](EXAMPLES.md) 查看使用示例
- 查看 [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md) 学习知识库编写
