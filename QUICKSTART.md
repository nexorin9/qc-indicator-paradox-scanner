# 5分钟快速入门指南

本指南将帮助你在5分钟内快速上手 QC Indicator Paradox Scanner。

## 第1分钟：安装

```bash
# 克隆项目
git clone <repo-url>
cd qc-indicator-paradox-scanner

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 第2分钟：准备数据

项目提供了示例数据，可以直接使用：

```bash
# 查看示例数据格式
head -5 data/sample_indicators.csv
```

示例数据格式：
```
indicator_name,period,value,unit,department
抗菌药物使用率,2024-01,52.3,%,全院
院内感染率,2024-01,1.2,%,全院
...
```

如需使用自己的数据，确保CSV包含以下列：
- `indicator_name`：指标名称
- `period`：时间周期（如2024-01）
- `value`：指标值
- `unit`：单位（可选）
- `department`：科室（可选）

## 第3分钟：运行第一次分析

使用示例数据运行分析：

```bash
# 基本分析（生成Markdown报告）
python -m src.main -i data/sample_indicators.csv -o output/

# 同时生成HTML报告
python -m src.main -i data/sample_indicators.csv -o output/ -f both
```

分析完成后，查看 `output/paradox_report.md` 或 `output/paradox_report.html`。

## 第4分钟：解读报告

悖论报告包含以下部分：

### 摘要统计
- 检测到的悖论总数
- 严重程度分布（高/中/低）
- 涉及的指标数

### 悖论列表（按严重程度排序）

| 类型 | 说明 |
|------|------|
| **不可能组合** | 逻辑上不可能同时出现的指标组合（如抗菌药使用率极低但感染率极高） |
| **可疑组合** | 同时出现需要关注的极端值 |
| **趋势矛盾** | 趋势走向与预期相反的指标对 |

每个悖论包含：
- 指标对信息
- 具体数值
- 严重程度评分
- 可能原因分析
- 整改建议

## 第5分钟：进阶功能

### 使用 LLM 深度分析（需要API Key）

```bash
# 配置API Key
cp .env.example .env
# 编辑.env填入 OPENAI_API_KEY

# 启用LLM分析
python -m src.main -i data/sample_indicators.csv --use-llm -o output/
```

### 增量分析

```bash
# 首次分析
python -m src.main -i data/sample_indicators.csv -o output/

# 新数据只分析新增月份
python -m src.main -i data/new_data.csv --incremental -o output/
```

### 批量处理

```bash
# 批量分析多个文件
python -m src.main --batch --input-dir data/ -o output/
```

### 启动API服务

```bash
# 安装API依赖
pip install -r api_requirements.txt

# 启动服务
python -m src.main serve

# 访问 http://localhost:8000/docs 查看API文档
```

## 下一步

- 阅读完整 [README.md](README.md) 了解所有功能
- 阅读 [EXAMPLES.md](EXAMPLES.md) 查看5个典型使用场景
- 阅读 [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md) 学习如何自定义指标关系规则
- 阅读 [ARCHITECTURE.md](ARCHITECTURE.md) 了解项目架构

## 常见问题

### Q: 报告生成在哪里？
A: 默认在 `-o` 指定的输出目录，或在当前目录的 `output/` 下。

### Q: 如何处理数据格式不标准的情况？
A: 使用 `--skip-validation` 跳过数据验证，或在 `config/default_config.yaml` 中调整配置。

### Q: LLM分析失败怎么办？
A: 系统会自动降级到规则引擎的确定性解释，不会中断分析。

### Q: 支持哪些数据格式？
A: 支持 CSV 和 Excel（.xlsx）格式。

### Q: 如何自定义指标关系规则？
A: 编辑 `config/knowledge_base.json`，参考 [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md)。

## 需要帮助？

- 查看完整文档：[README.md](README.md)
- 提交 Issue：项目仓库的 Issues 页面
