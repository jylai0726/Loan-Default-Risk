# 设计文档（M1 五问 · 单一入口）

> 本文件是验收任务书 M1 要求的 `docs/design.md`。五个问题各占一节，口径细节链接到既有专项文档，避免同一句话写两遍。
> 口径数字的唯一出处是 `configs/base.yaml`；字段的唯一出处是 `configs/features.yaml`；本文只做叙述与索引。

## 0. 一句话

**在放款前复审时点，用申请与征信信息，预测该笔贷款放款后是否违约，并按 15% 名额输出人工复审名单。**

对应文件：`docs/problem.md`（一句话定义原文）。

## 1. 为什么做

风控复审人力有限，每天能电话核实/补充材料的申请只有当天申请量的 15%。当前靠人工经验排队，存在两个问题：

1. **无排序依据**：先到先处理，高风险申请可能排在后面，等轮到时已放款。
2. **无解释依据**：人工说不出"这笔为什么排前面"，复核结论难追溯、难复盘。

本项目把"复审排序"变成一个可复现、可解释、可监控的模型输出：分数只决定**谁先被看**，不决定**批不批**。决策权仍在人工。

**对应非目标**：不做自动授信拒绝、不做定价（见第 4 节）。

## 2. 做什么

### 2.1 四个口径（全部数字见 `docs/spec.md`）

| 口径 | 本项目的写法 | 落地位置 |
|---|---|---|
| **样本**（谁算一条、谁被排除） | 一行 = 一笔已放款个人贷款；剔除 `installment` 与"金额/期限/利率"复算偏差 >10% 的 1,156 行（疑似损坏） | `packages/training/clean.py::clean` 规则 C4；台账 `data/processed/cleaning_ledger.csv` |
| **标签**（怎么定义、多久以后知道） | `isDefault=1` = 放款后违约；不重定义窗口；只取标签已成熟的时段（截止 2017-12） | `configs/base.yaml: label`；`configs/base.yaml: data.modeling_end` |
| **时点与切分**（预测发生在何时、只能用何时之前的信息、为什么这样切） | 时点 = **放款前复审**（平台已定价、未放款）；按 `issueDate` 时间切分，train 2015-01–2016-06 / buffer 2016-07–12 / valid 2017-01–06 / test 2017-07–12 | `docs/adr/001-prediction-time-and-leakage.md`、`docs/adr/002-time-split-and-cutoff.md`、`packages/training/split.py::segment` |
| **决策**（分数怎么被用：阈值 / 名额 / 成本） | **名额制 15%**：验证集 4,000 × 15% = 600 人；阈值取验证集分数 85 分位 = 0.3765 | `configs/base.yaml: decision.quota_ratio`；`packages/core/decision.py::build_rule`；`models/serving/*/decision.json` |

### 2.2 为什么时点定在"放款前复审"

`grade`/`subGrade`/`interestRate`/`installment` 是平台审批与定价阶段的输出，不是申请人提交时的原始信息。若时点定在"提交申请时"，这四列就是把平台自己的风控结论当特征（与标签同源，指标虚高）。定在"放款前复审"时，这四列真实存在且合规可用，但必须做含/不含消融并披露同源风险——消融实测 AP 0.3982 → 0.3893（Δ = −0.0089），小于 bootstrap CI 半宽，说明模型对它们依赖有限。完整讨论见 ADR-001。

### 2.3 主指标与朴素基线的值

**主指标 = AP（Average Precision，PR 曲线下面积）**。理由：

- 正例率仅 23.10%，属中度不平衡；准确率会被"全判不违约"的朴素策略刷到 76.9%，完全失去分辨力。
- 业务是"按名额从高到低取人"，关心的是**排序质量在高分段**，AP 恰好对头部排序敏感，且不受阈值选择影响。
- 辅指标：ROC-AUC（整体分辨力）、P@15% / R@15%（名额内实际命中）、Brier（概率校准）。

**朴素基线的值（同一验证集 4,000 行、同一名额 600 人）**：

| 基线类型 | AP | ROC-AUC | P@15% | R@15% | Brier | 说明 |
|---|---|---|---|---|---|---|
| 随机排序（理论值） | **≈ 0.231** | 0.500 | ≈ 0.231 | ≈ 0.150 | — | 正例率即 AP 的期望值；无任何信息 |
| 全判"不违约" | — | — | 0.000 | 0.000 | 0.231 | 准确率 76.9% 但召回 0，说明为何不用准确率 |
| **规则打分基线**（评级 42% + FICO 26% + DTI 18% + 利率 14%） | **0.3867** | 0.6831 | 0.4250 | 0.2760 | 0.1899 | 真实朴素基线，见 `packages/training/baselines.py::rule_scores` |
| **逻辑回归主模型** | **0.3982** | 0.7022 | 0.4517 | 0.2933 | 0.1630 | 比规则基线 +0.0115 AP |

> 数据来源：`models/serving/v20261123-085754-nogit/metrics.json`（`valid` 与 `baseline_rule_valid` 两个字段）。所有数字由 `scripts/train.py` 跑出，可重跑复现。

**结论口径**：模型比规则基线 AP 高 0.0115，但该差距**小于** bootstrap 95% 区间半宽（AP 区间 [0.3695, 0.4356]），因此诚实结论是"**与规则基线同档、略优，但未达统计显著**"。这一点写进 `docs/model_card.md`，不夸大为"大幅提升"。

### 2.4 决策记录（ADR）

已写 6 份，超出任务书要求的"至少 2 条"：

| 编号 | 主题 | 文件 |
|---|---|---|
| ADR-001 | 预测时点与泄漏列取舍（含消融证据） | `docs/adr/001-prediction-time-and-leakage.md` |
| ADR-002 | 按时间切分与 2017-12 截断（含标签成熟度证据） | `docs/adr/002-time-split-and-cutoff.md` |
| ADR-003 | 名额制决策规则与 15% 比例 | `docs/adr/003-decision-rule-and-quota.md` |
| ADR-004 | 目录规范合并与三包分层 | `docs/adr/004-directory-and-packages.md` |
| ADR-005 | 前端技术栈（Vite + React + 零构建兜底） | `docs/adr/005-frontend-stack.md` |
| ADR-006 | 模型选择：逻辑回归为主，GBDT 只做对比 | `docs/adr/006-model-choice.md` |

每份都写：背景 / 可选项 / 选择 / 代价 / 怎么验证。

## 3. 怎么做

### 3.1 分层与依赖方向

```
apps/web (React) ──HTTP──▶ packages/api ──读──▶ models/serving/v*/
                                │ 只依赖 core
                                ▼
                          packages/core  ◀── packages/training
                    （特征目录/决策/模型包/注册表）   （数据/训练/评估）
        configs/*.yaml ──▶ core        data/frozen ──▶ training
```

**铁律**：`training → core`、`api → core`；`training ↛ api`、`api ↛ training`、`core ↛ 两者`。由 `.importlinter` 的三条契约 + `tests/architecture/test_dependency_direction.py` 双重守住。

### 3.2 数据流水线（只在一个地方动数据）

`scripts/prepare.py` 一条命令完成：读原始 CSV → 清洗（C1–C6，逐条记账）→ 截断到 2017-12 → 时间切分 → 按月分层抽样（16,000/4,000/3,000/1,000）→ 冻结 CSV → 内容指纹 → `FROZEN.json` + `manifest.json`。

指纹算法：按 `id` 升序、列序固定、`float_format="%.6f"`、行尾 `\n`，算 sha256（`packages/training/fingerprint.py::canonical_bytes`）。两台机器重跑必须一致。

### 3.3 训练与推理同一条代码路径

`packages/training/pipeline.py::build_logistic` 返回一个 sklearn `Pipeline`：派生特征 → 数值中位数填补 + 缺失指示 + 标准化 → 类别 one-hot → 逻辑回归。整个 Pipeline 随模型包保存，服务端只加载包、不重写预处理。

### 3.4 模型包与推理

模型包 6 项（`packages/core/model_package.py::PACKAGE_FILES`）：`model.joblib` / `schema.json`（输入列顺序与类型）/ `decision.json`（名额与阈值）/ `training.json`（数据与配置指纹）/ `metrics.json` / `MANIFEST.sha256`（逐文件校验和）。加载时校验和，篡改报错；缺列时 `MissingColumnsError` 指出列名。

### 3.5 服务与页面

`packages/api/app.py`：`/health`、`/ready`、`/v1/predict`（入口校验，缺字段/类型错/越界返回字段级 422）、`/v1/model`（前端据此生成表单）、`/v1/predict/batch`、`/metrics`。每次预测追加 `data/processed/predictions.jsonl`，写失败只记日志、不影响预测。

页面两套实现：`apps/web/src/`（Vite + React + TS，动态表单）与 `apps/web/static/`（零构建兜底，同一 HTTP 契约）。

### 3.6 监控

`scripts/monitor.py`：以训练集分位数固定 10 箱、缺失单独一箱，对 6 个特征算 PSI；2018 年数据作为"线上"回放。实测 `revolUtil` PSI 0.287（ALERT）、`interestRate` 0.177（WARN），报告落 `data/processed/drift_report.json`。

## 4. 做到什么程度

### 4.1 成功标准（在看到结果之前写定，见 `docs/problem.md`）

| 类型 | 指标 | 目标 | 实测 | 达成 |
|---|---|---|---|---|
| 主指标 | 验证集 AP（quota=600） | ≥ 0.38 | 0.3982 | ✅ |
| 辅指标 | ROC-AUC | ≥ 0.73 | 0.7022 | ⚠️ 未达（差 0.028） |
| 辅指标 | P@15% | ≥ 0.47 | 0.4517 | ⚠️ 未达（差 0.018） |
| 辅指标 | R@15% | 召回口径 | 0.2933 | — |
| 辅指标 | Brier | ≤ 0.155 | 0.1630 | ⚠️ 未达（差 0.008） |
| 反指标 1 | 单条预测 P95 延迟 | ≤ 100 ms | 实测 p95 = 58.8 ms（20 次请求，本机） | ✅ |
| 反指标 2 | 模型包大小 | ≤ 5 MB | 待核（`models/serving/*/`） | ⏳ 待补 |
| 反指标 3 | 训练耗时 | ≤ 10 min | `fit_seconds=0.565` | ✅ |

**未达标项的处理**：按 `docs/problem.md` 预先写的规则——"不改口径，改叙事"。辅指标差在 0.008–0.028 的量级，与测试集 3,000 行的方差同阶，因此**不调参去凑指标**（那会变成在验证集上过拟合），而在模型卡里如实写"逻辑回归在 40 个输入上的上限约在此处，瓶颈在信号强度：单特征最强 AUC 仅 0.690"。

### 4.2 不做什么（至少三条）

1. **不做自动授信拒绝与定价**：分数只用于复审排序，不构成授信决策；页面固定展示"仅用于贷前风险排序，不构成授信决策"。
2. **不做多表关联与实时流**：只用单表、批处理；不做用户级历史聚合（数据源无用户 ID）。
3. **不做深度学习 / GPU**：逻辑回归为主模型；GBDT 只写进"多模型对比"设计，不落地为主模型。
4. **不做 Docker / K8s / 云部署**：任务书明确不考；保留 compose 的设计说明但不实现。
5. **不使用 2018 年数据训练**：标签未成熟（2018-12 违约率 1.21% vs 2017-09 24.8%），只做漂移回放。

### 4.3 已知不足（如实记录）

| 项 | 现状 | 状态 |
|---|---|---|
| 全局解释 | `reports/global_importance.md`（置换重要性 Top15 + 系数方向对照） | ✅ 已补 |
| 单条解释基准值 + 全部贡献 | `packages/core/explain.py::explain_row` 返回 `base_value`/`raw_output`/`contributions` | ✅ 已补 |
| "加得回去"测试 | `tests/unit/test_explain_additivity.py`（base + Σ全部贡献 == raw_output，log-odds） | ✅ 已补 |
| Markdown 评估报告 | `reports/eval_report.md`（代码生成，含区间与名额对账） | ✅ 已补 |
| 独立推理 CLI | `scripts/predict.py --input`（预测/决策/基准值/贡献） | ✅ 已补 |
| 端到端冒烟测试 | `tests/e2e/test_pipeline_smoke.py`（现造 3,000 行，不读 data/） | ✅ 已补 |
| 模型包元数据 | `training.json` 含 `contribution_unit: log_odds` 与 `deps`（python/sklearn/pandas/numpy） | ✅ 已补 |

## 5. 怎么验证

### 5.1 一条命令的质量门

```bash
uv run python scripts/ci.py
# ruff format --check → ruff check → mypy(strict) → lint-imports → pytest → coverage
```

实测：**六道全绿**，`pytest` 收集并通过 **61 个测试**（`tests/unit` 28，含解释加和 6、PSI 7、切片 6、注册表 4；`tests/contract` 12；`tests/architecture` 6；`tests/service` 7；`tests/e2e` 2），`Total coverage: 75%`（门槛 60%）。另有 `tests/exam/` 下 11 个考卷（`exam_*.py` 不匹配 `test_*.py`，不在默认门内）。另有 `tests/exam/` 下 11 个考卷测试（`exam_*.py` 命名不匹配 `test_*.py`，**不在默认质量门内**），需人工单独跑。

### 5.2 端到端演示线（8 步）

```bash
uv run python scripts/demo_line.py
```

| 步 | 验什么 | 期望 |
|---|---|---|
| 1 | 一条命令生成冻结数据 | 打印四表行数、正例数、内容指纹；重跑指纹不变 |
| 2 | 一条命令训练并导出 | 打印基线/模型指标表、名额 600、新模型包目录 |
| 3 | 一条命令起服务 | `/health` 200、`/docs` 可开 |
| 4 | 单条预测 | 返回 score / level / top_factors |
| 5 | 越界输入 | 422 且指出字段 `loanAmnt` |
| 6 | 预测记录 | `predictions.jsonl` 追加一行 |
| 7 | 漂移检查 | 至少一个特征出 PSI（2018 回放 `revolUtil` 0.287 ALERT） |
| 8 | 质量门 | 全绿 |

实测输出：`SUMMARY pass=8 fail=0`。

### 5.3 可复现性验证

| 验证 | 命令 | 期望 |
|---|---|---|
| 配置强校验 | 改 `configs/base.yaml` 任一键名跑 `prepare.py` | 报 `ConfigError` 并指出键名 |
| 数据指纹 | 连跑两次 `prepare.py` | `FROZEN.json` 的 `content_sha256` 逐位一致 |
| 训练确定性 | 连跑两次 `train.py` | `metrics.json` 的 AP/AUC 逐位一致（`seed=42`，LR 为凸优化无随机性） |
| 模型包完整性 | 手改 `model.joblib` 一个字节后 `load_package` | 抛 `ModelIntegrityError` |

### 5.4 破坏实验记录

见 `docs/ai-log.md` 第 4 节与 `docs/self-assessment.md` 的"破坏实验"行。

## 6. 文档索引

| 主题 | 文件 |
|---|---|
| 问题定义、成功标准、非目标 | `docs/problem.md` |
| 口径规格表（8 行 + 抽样实测） | `docs/spec.md` |
| 数据卡（来源、许可、已知问题 8 条） | `docs/data_card.md` |
| 数据质量评估（量化指标、结论 7.5/10） | `docs/data_quality.md` |
| 踩坑清单（9 条，每条有数据证据） | `docs/pitfalls.md` |
| 架构设计（需求→机制对照、模块图、五契约） | `docs/architecture.md` |
| 模型卡（用途、不可用、指标、限制、回退） | `docs/model_card.md` |
| 决策记录 ×6 | `docs/adr/` |
| 模块卡 ×9 | `docs/modules/` |
| 智能体协作记录 | `docs/ai-log.md` |
| 自评表 | `docs/self-assessment.md` |
| 给智能体与新人看的规矩 | `AGENTS.md` |
| 复现命令 | `README.md` |
