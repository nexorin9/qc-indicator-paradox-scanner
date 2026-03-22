import csv
import random

indicators = [
    '抗菌药物使用率', '院内感染率', '床位使用率', '出院率',
    '平均住院日', '手术并发症率', '病历返修率', '再入院率（30天）', '处方合格率'
]
departments = [f'科室{i}' for i in range(1, 51)]
periods = [f'2023-{str(m).zfill(2)}' for m in range(1, 13)] + [f'2024-{str(m).zfill(2)}' for m in range(1, 13)]

random.seed(42)
dept_baselines = {}
for dept in departments:
    dept_baselines[dept] = {
        '抗菌药物使用率': random.uniform(45, 60),
        '院内感染率': random.uniform(1.0, 2.5),
        '床位使用率': random.uniform(85, 98),
        '出院率': random.uniform(90, 98),
        '平均住院日': random.uniform(6.0, 9.0),
        '手术并发症率': random.uniform(0.5, 2.0),
        '病历返修率': random.uniform(8, 18),
        '再入院率（30天）': random.uniform(5, 12),
        '处方合格率': random.uniform(80, 92),
    }

rows = []
for dept in departments:
    bl = dept_baselines[dept]
    for i, period in enumerate(periods):
        trend = (i - 12) * 0.02 if i >= 12 else 0
        is_paradox_dept = dept in ['科室5', '科室12', '科室23', '科室38']

        rows.append({'indicator_name': '抗菌药物使用率', 'period': period, 'value': round(min(100, bl['抗菌药物使用率'] * (1 + trend) + random.uniform(-2, 2)), 1), 'unit': '%', 'department': dept})
        if is_paradox_dept and i >= 10:
            rows.append({'indicator_name': '院内感染率', 'period': period, 'value': round(random.uniform(1.5, 2.5), 2), 'unit': '%', 'department': dept})
        else:
            rows.append({'indicator_name': '院内感染率', 'period': period, 'value': round(bl['院内感染率'] * (1 - trend * 0.5) + random.uniform(-0.2, 0.2), 2), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '床位使用率', 'period': period, 'value': round(min(100, bl['床位使用率'] * (1 + trend * 0.3) + random.uniform(-1, 1)), 1), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '出院率', 'period': period, 'value': round(bl['出院率'] + random.uniform(-1, 1), 1), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '平均住院日', 'period': period, 'value': round(bl['平均住院日'] + random.uniform(-0.3, 0.3), 1), 'unit': '天', 'department': dept})
        rows.append({'indicator_name': '手术并发症率', 'period': period, 'value': round(bl['手术并发症率'] + random.uniform(-0.1, 0.2), 1), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '病历返修率', 'period': period, 'value': round(bl['病历返修率'] + random.uniform(-1, 1), 1), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '再入院率（30天）', 'period': period, 'value': round(bl['再入院率（30天）'] + random.uniform(-0.5, 0.5), 1), 'unit': '%', 'department': dept})
        rows.append({'indicator_name': '处方合格率', 'period': period, 'value': round(bl['处方合格率'] + random.uniform(-2, 2), 1), 'unit': '%', 'department': dept})

with open('sample_indicators_large.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=['indicator_name', 'period', 'value', 'unit', 'department'])
    writer.writeheader()
    writer.writerows(rows)

print(f'Created {len(rows)} rows')
