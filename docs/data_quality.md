# 数据集质量评估（摘要）

评估对象：`train.zip → train.csv`（800,000 行 × 47 列，174.9 MB）。方法：全量扫描 + 秩统计单特征 AUC + 分位数分箱 PSI + 按年月队列分析。

## 关键事实

| 维度 | 结果 |
|---|---|
| 格式完整性 | UTF-8 无 BOM、LF、47 字段逐行一致、0 坏行、0 完全重复行 |
| 样本量 | 800,000 行；正例 159,610（19.9513%），满足 ≥1,000 且 ≥5% |
| 时间 | `issueDate` 2007-06 – 2018-12，139 个连续月，**日粒度恒为 01（仅月精度）** |
| 缺失 | `employmentLength` 5.85%（缺失组违约率 26.9% vs 19.5%）、`n11` 8.72%、`n0–n14` 4.15%–5.03% |
| 重复/冗余 | `n2` 与 `n3` 逐行相同（100%）；`ficoRangeHigh`=`ficoRangeLow`+4；`policyCode` 恒为 1 |
| 异常 | `dti`=999（24 行）、`annualIncome`≤0（229）、`installment` 复算偏差>10%（1,156）、`revolUtil`>100（2,719） |
| 信号 | 单特征 AUC：`subGrade` 0.690、`interestRate` 0.684、`grade` 0.681；`delinquency_2years` 仅 0.510 |
| 漂移 | 训练 2015H1 vs 2016H2：`interestRate` PSI 0.268；标签率 20.86% → 24.85% |
| 标签成熟度 | 月度违约率 2017-09 为 24.8%，2018-12 仅 1.21% → **2018 不可用于建模** |
| 隐私 | 无直接 PII；`postCode/regionCode/employmentTitle` 为 quasi-identifier；`title` 正则扫描 0 命中 |

## 结论：有条件可用（7.50/10）

| 条件 | 内容 |
|---|---|
| C1 | 建模窗口截断 2017-12，2018 仅做漂移回放 |
| C2 | 24,000 行按月分层抽样（16k/4k/3k/1k），命令化 + 指纹 |
| C3 | `grade/subGrade/interestRate/installment` 的取舍写入口径与 ADR-001，并做消融（实测 ΔAP = -0.0089） |
| C4 | 禁用 `id/policyCode/n3/ficoRangeHigh`；`issueDate` 只用于切分 |
| C5 | 清洗规则逐条记账（6 条，见 `data/processed/cleaning_ledger.csv`） |
| C6 | 数据许可与"原始 CSV 不进 Git"写入数据卡 |

## 完整评估（量化细节）

见 `docs/data_card.md` 与 `docs/pitfalls.md`；扫描脚本为一次性分析，结论已固化为 `scripts/prepare.py` 的清洗规则与配置参数。
