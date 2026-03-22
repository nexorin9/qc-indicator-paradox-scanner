# 变更日志

所有重要的项目变更都会记录在此文档中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)。

## [0.1.0] - 2024-03-22

### 初始版本发布

这是 QC Indicator Paradox Scanner 的首个正式版本。

---

### 新增功能

#### 核心功能

- **悖论检测引擎**
  - 不可能组合检测：识别逻辑上不可能同时出现的指标对
  - 可疑组合检测：发现同时出现需要关注的极端值
  - 趋势矛盾检测：检测相关指标趋势走向与预期不符的情况
  - 悖论评分系统：综合计算悖论严重程度（0-100）

- **数据读取**
  - CSV 文件支持
  - Excel (.xlsx) 多 sheet 支持
  - 数据标准化和验证

- **指标关系知识库**
  - 预定义15对指标关系规则
  - 支持扩展和自定义
  - 知识库验证功能

- **LLM 辅助分析**
  - OpenAI GPT-4o 支持
  - Anthropic Claude-3-5-Sonnet 支持
  - 本地模型（Ollama）支持
  - 悖论原因解释
  - 整改建议生成

- **报告生成**
  - Markdown 格式报告
  - HTML 格式报告（带样式和可视化）
  - 统计摘要

#### 高级功能

- **增量分析**：基于哈希缓存，只分析新增月份数据
- **批量处理**：支持多个文件批量分析
- **对比分析**：对比两个时期的数据变化
- **知识库自动学习**：基于历史数据统计发现潜在关系
- **知识库管理**：导入/导出/编辑/验证

#### 通知集成

- Slack  webhook 通知
- 钉钉群机器人通知
- 邮件 SMTP 通知

#### API 服务

- FastAPI REST API
- 文件上传分析
- 动态知识库更新
- 健康检查端点

#### CLI 增强

- Shell 自动补全（bash、zsh）
- 交互式输入模式
- 详细/静默输出模式

#### DevOps

- Docker 支持
- Docker Compose 配置
- GitHub Actions CI/CD

---

### 技术特性

- **类型注解**：完整类型注解，支持 MyPy 检查
- **测试覆盖**：单元测试 + 集成测试
- **性能优化**：多进程并行处理
- **配置管理**：YAML 配置文件
- **日志记录**：Python logging 模块

---

### 包含的模块

| 模块 | 说明 |
|------|------|
| `src/data_reader.py` | 数据读取和标准化 |
| `src/knowledge_base.py` | 知识库管理 |
| `src/rule_engine.py` | 悖论检测引擎 |
| `src/llm_module.py` | LLM 分析模块 |
| `src/llm_providers.py` | 多 API 提供商 |
| `src/report_generator.py` | 报告生成 |
| `src/visualization.py` | 可视化图表 |
| `src/config.py` | 配置管理 |
| `src/analysis_cache.py` | 增量缓存 |
| `src/auto_learner.py` | 自动学习 |
| `src/notifiers.py` | 通知集成 |
| `src/api_server.py` | API 服务 |
| `src/kb_manager.py` | 知识库管理 |
| `src/shell_completion.py` | Shell 补全 |
| `src/main.py` | CLI 主入口 |

---

### 示例数据

| 文件 | 规模 | 说明 |
|------|------|------|
| `data/sample_indicators.csv` | 8指标×12月（96条） | 演示用，包含明显悖论 |
| `data/sample_indicators_large.csv` | 9指标×24月×50科室（10,800条） | 性能测试用 |

---

### 预定义知识库规则

| 源指标 | 目标指标 | 关系类型 | 描述 |
|--------|----------|----------|------|
| 抗菌药物使用率 | 院内感染率 | impossible | 抗菌药使用率<1%且感染率>2%几乎不可能 |
| 床位使用率 | 出院率 | suspicious | 同时>95%可能存在统计问题 |
| 平均住院日 | 床位使用率 | suspicious | 平均住院日过长且床位使用率过高 |
| ... | ... | ... | （共15对预定义规则） |

---

### 依赖

**运行时依赖**：
- pandas
- openai / anthropic
- python-dotenv
- pyyaml
- jinja2
- matplotlib

**API 服务额外依赖**：
- fastapi
- uvicorn

**开发依赖**：
- pytest
- mypy
- ruff

---

### 未来计划

- [ ] 支持更多数据格式（JSON、数据库）
- [ ] Web UI 界面
- [ ] 实时数据监控
- [ ] 多语言支持
- [ ] 云原生部署方案
- [ ] 指标异常预测

---

### 贡献者

- 项目发起：Claude AI
- 领域专家：医院质控管理专家
