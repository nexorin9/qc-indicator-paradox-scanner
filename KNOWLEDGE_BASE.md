# 知识库编写指南

本文档介绍如何编写和维护指标关系知识库。

## 概述

知识库定义了质控指标之间的逻辑关系，用于悖论检测。系统会根据这些预定义规则识别不合逻辑的指标组合。

## 文件位置

默认知识库文件：`config/knowledge_base.json`

## 数据结构

```json
{
  "version": "1.0",
  "indicator_relations": [
    {
      "source_indicator": "抗菌药物使用率",
      "target_indicator": "院内感染率",
      "relation_type": "impossible",
      "description": "抗菌药物使用率极低（<1%）且院内感染率偏高（>2%），在逻辑上几乎不可能",
      "confidence": 0.95
    }
  ]
}
```

## 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| source_indicator | string | 是 | 源指标名称 |
| target_indicator | string | 是 | 目标指标名称 |
| relation_type | string | 是 | 关系类型 |
| description | string | 是 | 关系描述，用于解释悖论原因 |
| confidence | float | 是 | 置信度（0-1） |

## 关系类型

### 1. impossible（不可能组合）

两个指标在特定条件下**不可能**同时出现。

**触发条件**：
- source_indicator 和 target_indicator 同时满足各自定义的阈值范围

**示例**：
```json
{
  "source_indicator": "抗菌药物使用率",
  "target_indicator": "院内感染率",
  "relation_type": "impossible",
  "description": "抗菌药物使用率<1%且院内感染率>2%在逻辑上几乎不可能，除非有特殊情况说明",
  "confidence": 0.95
}
```

### 2. suspicious（可疑组合）

两个指标同时出现需要关注的极端值。

**触发条件**：
- 两个指标同时处于"异常"区间但未达到"不可能"程度

**示例**：
```json
{
  "source_indicator": "床位使用率",
  "target_indicator": "出院率",
  "relation_type": "suspicious",
  "description": "床位使用率和出院率同时>95%可能是数据异常或统计口径问题",
  "confidence": 0.75
}
```

### 3. positive（正相关）

两个指标倾向于同向变化。

**触发条件**：
- A指标上升时，B指标也应该上升
- 如果A上升但B下降，触发趋势矛盾

**示例**：
```json
{
  "source_indicator": "手术量",
  "target_indicator": "手术并发症率",
  "relation_type": "positive",
  "description": "手术量大幅增加时，手术并发症率可能随之上升（正相关）",
  "confidence": 0.80
}
```

### 4. negative（负相关）

两个指标倾向于反向变化。

**触发条件**：
- A指标上升时，B指标应该下降
- 如果A和B同时上升或同时下降，触发趋势矛盾

**示例**：
```json
{
  "source_indicator": "平均住院日",
  "target_indicator": "患者满意度",
  "relation_type": "negative",
  "description": "平均住院日缩短，患者满意度通常会提高（负相关）",
  "confidence": 0.70
}
```

## 编写规范

### 1. 指标名称规范

使用标准化的指标名称，与数据文件中的 `indicator_name` 列一致。

**推荐命名**：
- 抗菌药物使用率
- 院内感染率
- 平均住院日
- 床位使用率
- 手术并发症率
- 病历返修率
- 再入院率(30天)
- 处方合格率

### 2. 描述撰写规范

描述应该：
- 清晰说明为什么这个组合是悖论
- 包含可能的业务解释
- 为整改提供方向

**格式模板**：
```
{指标A}{具体数值/范围}且{指标B}{具体数值/范围}，{在什么条件下}在逻辑上几乎不可能/需要关注。原因：{可能的原因}。建议：{整改方向}
```

### 3. 置信度设置

| 置信度范围 | 适用场景 |
|-----------|----------|
| 0.9-1.0 | 医学常识、行业共识 |
| 0.7-0.9 | 基于历史数据统计或专家经验 |
| 0.5-0.7 | 初步推断，需要更多验证 |

### 4. 阈值定义

目前版本通过代码中的硬编码阈值判断触发条件。如需自定义阈值，可修改 `src/rule_engine.py` 中的相关常量。

**默认阈值**：
- 不可能组合：source < 1% 且 target > 2%
- 可疑组合：两个指标同时在"异常"区间

## 扩展知识库

### 方法一：手动编辑

直接编辑 `config/knowledge_base.json`：

```bash
# 1. 备份原文件
cp config/knowledge_base.json config/knowledge_base.json.bak

# 2. 编辑（添加新关系）
# 使用文本编辑器打开并添加新条目

# 3. 验证知识库
python -m src.main kb validate
```

### 方法二：使用命令行工具

```bash
# 导出当前知识库为CSV格式便于编辑
python -m src.main kb export \
    --kb config/knowledge_base.json \
    -o kb_editable.csv \
    --format csv

# 编辑CSV文件（可用Excel打开）
# 添加新行或修改现有行

# 导入并验证
python -m src.main kb import \
    --input kb_editable.csv \
    -o config/knowledge_base_updated.json

# 验证
python -m src.main kb validate --kb config/knowledge_base_updated.json
```

### 方法三：使用交互式编辑器

```bash
# 启动交互式编辑器
python -m src.main kb edit

# 选择操作：
# 1. 列出所有关系
# 2. 添加新关系
# 3. 编辑已有关系
# 4. 删除关系
# 5. 验证知识库
# 0. 退出
```

### 方法四：自动学习 + 人工审核

```bash
# 1. 基于历史数据自动发现潜在关系
python -m src.main kb suggest \
    -i data/historical_data.csv \
    -o suggestions.json

# 2. 查看建议
cat suggestions.json

# 3. 筛选有价值的关系（人工审核）

# 4. 合并到知识库
python -m src.main kb import \
    --input suggestions_filtered.json \
    --kb config/knowledge_base.json \
    -o config/knowledge_base_extended.json
```

## 知识库验证

运行验证确保知识库完整性：

```bash
# 验证默认知识库
python -m src.main kb validate

# 验证指定文件
python -m src.main kb validate --kb config/knowledge_base.json
```

**验证内容**：
- 必需字段是否完整
- relation_type 是否有效（impossible/suspicious/positive/negative）
- confidence 是否在 0-1 范围内
- 是否存在循环引用
- 指标名称是否一致

## 最佳实践

### 1. 从小开始

初始知识库包含15-20个核心指标关系，覆盖最常见的悖论场景。

### 2. 持续迭代

根据实际分析结果和专家反馈，定期更新知识库。

### 3. 记录来源

在 description 中注明规则来源（医学文献、行业标准、专家经验等）。

### 4. 分层管理

可创建多个知识库文件：
- `knowledge_base_core.json` - 核心规则（较少变动）
- `knowledge_base_extended.json` - 扩展规则
- `knowledge_base_custom.json` - 医院特定规则

使用时合并：
```bash
python -m src.main -i data.csv --kb "config/knowledge_base_core.json,config/knowledge_base_extended.json"
```

## 示例：完整知识库条目

```json
{
  "source_indicator": "抗菌药物使用率",
  "target_indicator": "院内感染率",
  "relation_type": "impossible",
  "description": "抗菌药物使用率<1%且院内感染率>2%在逻辑上几乎不可能。可能的解释：(1)抗菌药物统计口径与感染统计口径不一致；(2)感染病例上报不及时；(3)存在数据质量问题。建议：核查药品使用统计和感染病例上报的完整性和准确性。",
  "confidence": 0.95
}
```

## 下一步

- 查看 [EXAMPLES.md](EXAMPLES.md) 了解如何使用知识库功能
- 查看 [README.md](README.md) 了解完整功能
- 查看 [ARCHITECTURE.md](ARCHITECTURE.md) 了解系统架构
