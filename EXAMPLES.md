# 典型使用场景示例

本文档提供5个典型使用场景的详细示例。

---

## 示例1：飞行检查前的自检

**场景**：医院即将接受飞行检查，需要在检查前全面排查质控指标隐患。

**目标**：全面扫描所有质控指标，发现逻辑悖论，提前整改。

**步骤**：

```bash
# 1. 准备年度数据
# 假设你的数据文件为 annual_indicators_2024.csv

# 2. 执行完整分析
python -m src.main \
    -i data/annual_indicators_2024.csv \
    -o reports/flying_inspection_2024/ \
    -f both \
    --verbose

# 3. 使用LLM生成详细解释
python -m src.main \
    -i data/annual_indicators_2024.csv \
    -o reports/flying_inspection_2024/ \
    --use-llm \
    --api-key YOUR_OPENAI_API_KEY
```

**输出**：
- `paradox_report.md` - 可发送给检查组的Markdown报告
- `paradox_report.html` - 带可视化图表的HTML报告
- 悖论详情包含整改建议，可直接用于改进

**预期结果**：
- 识别所有"不可能组合"（如抗菌药物使用率和院内感染率同时达标）
- 发现趋势矛盾（如平均住院日持续上升但床位使用率下降）
- 生成优先级排序的问题清单

---

## 示例2：季度环比分析

**场景**：每季度结束后，对比本季度与上季度的质控表现变化。

**目标**：发现环比恶化的指标组合，及时干预。

**步骤**：

```bash
# 1. 对比两个时期的数据
python -m src.main \
    --compare \
    --baseline data/Q1_2024.csv \
    --current data/Q2_2024.csv \
    -o reports/Q2_vs_Q1/

# 2. 生成变化报告
python -m src.main \
    -i data/Q2_2024.csv \
    -o reports/Q2_2024/ \
    -f both
```

**对比报告内容**：
- 各指标的变化幅度
- 新出现的悖论
- 已消除的悖论
- 恶化的悖论严重程度

---

## 示例3：科室绩效对比

**场景**：对比不同科室的质控表现，发现异常科室。

**目标**：识别表现异常的科室，进行针对性管理。

**步骤**：

```bash
# 1. 准备按科室分类的数据
# 确保CSV包含 department 列

# 2. 运行分析（支持多科室）
python -m src.main \
    -i data/department_indicators.csv \
    -o reports/department_analysis/ \
    -f both

# 3. 查看特定科室的悖论
# 报告按科室分组显示
```

**分析方法**：
- 按科室分别检测悖论
- 统计各科室悖论数量和严重程度
- 生成科室排名（问题最多的科室）

---

## 示例4：知识库自动扩展

**场景**：希望基于历史数据自动发现新的指标关系，丰富知识库。

**目标**：不使用LLM，通过统计方法发现潜在规律。

**步骤**：

```bash
# 1. 使用自动学习器分析历史数据
python -m src.main kb suggest \
    -i data/historical_indicators.csv \
    -o suggestions/new_relations.json

# 2. 查看建议的关系
cat suggestions/new_relations.json

# 3. 审查并合并到知识库
python -m src.main kb import \
    --input suggestions/new_relations.json \
    --kb config/knowledge_base.json \
    -o config/knowledge_base_extended.json

# 4. 使用扩展后的知识库进行分析
python -m src.main \
    -i data/new_quarter_data.csv \
    --kb config/knowledge_base_extended.json \
    -o reports/
```

**自动学习输出示例**：
```json
{
  "suggestions": [
    {
      "source_indicator": "手术并发症率",
      "target_indicator": "再入院率(30天)",
      "relation_type": "positive",
      "description": "数据分析发现两者呈强正相关",
      "confidence": 0.82,
      "correlation": 0.85,
      "p_value": 0.0001
    }
  ]
}
```

---

## 示例5：集成到现有系统（API模式）

**场景**：将悖论扫描功能集成到医院现有的数据平台或管理系统中。

**目标**：提供HTTP API，实时查询悖论分析结果。

**步骤**：

```bash
# 1. 启动API服务
pip install -r api_requirements.txt
python -m src.main serve --host 0.0.0.0 --port 8000

# 2. 健康检查
curl http://localhost:8000/health

# 3. 上传数据并分析
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/sample_indicators.csv" \
  -F "hospital_name=XX医院" \
  -F "use_llm=false"

# 4. 查询特定悖论
curl http://localhost:8000/paradoxes/1

# 5. 动态更新知识库
curl -X POST http://localhost:8000/knowledge-base/update \
  -H "Content-Type: application/json" \
  -d '{
    "source_indicator": "平均住院日",
    "target_indicator": "患者满意度",
    "relation_type": "negative",
    "description": "平均住院日越长，患者满意度可能越低",
    "confidence": 0.75
  }'
```

**API集成示例（Python）**：

```python
import requests

# 分析数据文件
with open('data/sample_indicators.csv', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/analyze',
        files={'file': f},
        data={
            'hospital_name': 'XX医院',
            'use_llm': 'false'
        }
    )

result = response.json()
print(f"发现 {len(result['paradoxes'])} 个悖论")

# 获取悖论详情
for paradox in result['paradoxes']:
    print(f"- {paradox['indicator_pair']}: {paradox['severity']}")
```

---

## 使用场景速查表

| 场景 | 推荐命令 | 关键参数 |
|------|----------|----------|
| 飞行检查前全面检查 | `python -m src.main -i data.csv -o out/ -f both --use-llm` | `--use-llm` |
| 季度环比分析 | `python -m src.main --compare --baseline Q1.csv --current Q2.csv` | `--compare` |
| 科室对比 | 使用包含 department 列的数据运行基本分析 | - |
| 自动扩展知识库 | `python -m src.main kb suggest -i data.csv -o suggestions.json` | `kb suggest` |
| 集成到现有系统 | `python -m src.main serve` | API模式 |
| 增量更新 | `python -m src.main -i new_data.csv --incremental -o out/` | `--incremental` |
| 批量处理 | `python -m src.main --batch --input-dir data/ -o out/` | `--batch` |

---

## 报告解读指南

### 悖论严重程度

| 等级 | 颜色 | 说明 | 建议行动 |
|------|------|------|----------|
| 高 | 红色 | 逻辑上几乎不可能，需立即调查 | 优先整改，必要时上报 |
| 中 | 黄色 | 可疑但可能有合理解释 | 关注并分析原因 |
| 低 | 绿色 | 轻微异常 | 记录并观察 |

### 常见悖论类型

1. **不可能组合**：两个指标在逻辑上不可能同时出现特定值
   - 示例：抗菌药物使用率<1% 且 院内感染率>3%

2. **可疑同时达标**：两个互斥指标同时处于"最优"区间
   - 示例：病历返修率和处方合格率同时极高

3. **趋势矛盾**：相关指标的趋势走向与业务逻辑不符
   - 示例：平均住院日持续上升，但床位使用率持续下降

---

## 下一步

- 查看 [ARCHITECTURE.md](ARCHITECTURE.md) 了解系统架构
- 查看 [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md) 学习自定义知识库
- 查看 [README.md](README.md) 了解完整功能
