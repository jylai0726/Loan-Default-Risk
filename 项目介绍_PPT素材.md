# 贷款违约预警系统 · 项目介绍（PPT 素材稿）

> 本文档所有事实、数据、指标、命令与目录结构均来自项目仓库文件，逐条标注来源。凡项目内无依据者，明确标注"项目内未找到明确说明"。

---

## 一、项目定位与背景

### 1.1 一句话定位

**在放款前复审时点，用申请与征信信息，预测该笔贷款在放款后是否违约，并按 15% 名额输出人工复审名单。**

来源：`docs/problem.md` §一句话定义；`docs/design.md` §0

### 1.2 要解决的问题

风控复审人力有限，每天能电话核实/补充材料的申请只有当天申请量的 15%，当前靠人工经验排队，存在两个问题：

| 问题 | 现状痛点 |
|---|---|
| 无排序依据 | 先到先处理，高风险申请可能排在后面，等轮到时已放款 |
| 无解释依据 | 人工说不出"这笔为什么排前面"，复核结论难追溯、难复盘 |

来源：`docs/design.md` §1 为什么做

### 1.3 核心价值主张

本项目把"复审排序"变成一个**可复现、可解释、可监控**的模型输出：**分数只决定谁先被看，不决定批不批**，决策权仍在人工。

来源：`docs/design.md` §1

### 1.4 三大非目标

1. 不做自动授信拒绝/定价——模型只输出复审排序，不构成授信决策
2. 不做多表关联与实时流——仅单表、批处理
3. 不做深度学习/GPU——逻辑回归为主模型，GBDT 只做对比

来源：`docs/problem.md` §三大非目标

---

## 二、目标用户与使用场景

| 维度 | 内容 | 来源 |
|---|---|---|
| 目标用户 | 风控复审专员 | `docs/problem.md` §谁会用它 |
| 使用场景 | 每天按分数从高到低处理 15% 的申请，决定是否电话核实或补充材料 | `docs/problem.md` §谁会用它 |
| 使用边界 | 仅用于贷前风险排序，不构成授信决策（页面固定展示该提示） | `packages/api/app.py` 常量 `USAGE_NOTICE` |
| 预测时点 | 放款前复审（平台已完成定价、尚未放款） | `docs/spec.md` §预测时点；`docs/adr/001` |

**说明**：项目未包含真实用户规模、日活、复审人力配置等运营数据，`项目内未找到明确说明`；如需补充，应有 `docs/operations.md` 或业务方的需求说明。

---

## 三、核心功能清单

| # | 功能 | 说明 | 证据/入口 |
|---|---|---|---|
| 1 | 数据管道 | 一条命令从原始 CSV 生成四段冻结集（训练/验证/测试/封存）+ 指纹 + manifest | `scripts/prepare.py` |
| 2 | 清洗与记账 | 6 条清洗规则（C1–C6），每条记录命中行数与动作 | `packages/training/clean.py::clean`；`data/processed/cleaning_ledger.csv` |
| 3 | 时间切分与缓冲 | 按 `issueDate` 时间切分，留 6 个月缓冲等标签成熟 | `packages/training/split.py::segment`；`configs/base.yaml: split` |
| 4 | 按月分层抽样 | 80 万行 → 24,000 行，`seed=42` | `packages/training/split.py::month_sample` |
| 5 | 两条基线 + 主模型 | 规则打分基线 + 逻辑回归 Pipeline，同口径同名额对比 | `packages/training/baselines.py`；`packages/training/pipeline.py` |
| 6 | 多模型对比 | 规则基线 / 逻辑回归 / GBDT 三模型同口径对比表 | `scripts/compare_models.py`；`reports/model_comparison.md` |
| 7 | 名额制决策 | 15% 名额，验证集 600 人，阈值 0.3765 | `packages/core/decision.py::build_rule`；`configs/base.yaml: decision` |
| 8 | 指标与区间 | AP/AUC/P@15%/R@15%/Brier + bootstrap 95% 区间 | `packages/training/evaluate.py`；`reports/eval_report.md` |
| 9 | 切片评估 | 按 regionCode/homeOwnership/grade 分组，组间差距超限报警 | `packages/training/evaluate.py::slice_metrics` |
| 10 | 可加性解释 | base + Σ贡献 = log-odds 原始输出，有 5 个测试守住 | `packages/core/explain.py::explain_row`；`tests/unit/test_explain_additivity.py` |
| 11 | 全局重要性 | 置换重要性 Top 15 + 系数方向对照 | `packages/training/report.py::write_global_importance`；`reports/global_importance.md` |
| 12 | 模型包 | 六项内容 + 逐文件校验和，不覆盖旧版本 | `packages/core/model_package.py::PACKAGE_FILES` |
| 13 | 推理 CLI | 加载模型包 → 校验 → 输出预测/决策/解释 | `scripts/predict.py` |
| 14 | HTTP 服务 | health/ready/predict/model/batch/metrics | `packages/api/app.py` |
| 15 | 前端页面 | 动态表单、结果卡、字段级 422、服务状态提示 | `apps/web/src/App.tsx`；`apps/web/static/` |
| 16 | 漂移监控 | PSI 固定分位数分箱，缺失单独一箱 | `scripts/monitor.py` |
| 17 | 预测留痕 | 每次预测追加 JSONL，写失败不影响预测 | `packages/api/logging.py` |
| 18 | 质量门 | 六道检查一条命令 | `scripts/ci.py` |
| 19 | 端到端演示线 | 8 步一次走通 | `scripts/demo_line.py` |

---

## 四、系统架构与模块划分

### 4.1 分层架构

```
apps/web (React) ──HTTP──▶ packages/api ──读──▶ models/serving/v*/
                                │ 只依赖 core
                                ▼
                          packages/core  ◀── packages/training
                    （特征目录/决策/模型包/注册表）   （数据/训练/评估）
        configs/*.yaml ──▶ core        data/frozen ──▶ training
```

**依赖方向铁律**：`training → core`、`api → core`；`training ↛ api`、`api ↛ training`、`core ↛ 两者`。

来源：`docs/architecture.md` §3 模块图与分层；`.importlinter` 三条契约

### 4.2 三个包与职责

| 包 | 职责 | 关键文件 |
|---|---|---|
| `packages/core` | 特征目录读取、决策规则、模型包契约、注册表、解释 | `features.py`、`decision.py`、`model_package.py`、`registry.py`、`explain.py`、`config.py` |
| `packages/training` | 数据加载、清洗、切分、抽样、指纹、训练、评估、报告 | `loaders.py`、`clean.py`、`split.py`、`fingerprint.py`、`pipeline.py`、`baselines.py`、`evaluate.py`、`report.py`、`gbdt.py` |
| `packages/api` | FastAPI 应用、输入校验、预测器、预测记录 | `app.py`、`schema.py`、`predictor.py`、`logging.py` |

来源：`packages/` 目录实际文件列表；`docs/architecture.md` §3；`AGENTS.md` §一

### 4.3 依赖方向如何被守住

`.importlinter` 定义三条 forbidden 契约：

| 契约 | 约束 |
|---|---|
| contract:1 | `packages.training` 不得 import `packages.api` |
| contract:2 | `packages.api` 不得 import `packages.training` |
| contract:3 | `packages.core` 不得 import 上层两包 |

另有 `tests/architecture/test_dependency_direction.py` 做文本级二次守卫。

来源：`.importlinter`；`tests/architecture/test_dependency_direction.py`

---

## 五、技术栈与运行环境

### 5.1 运行依赖

| 类别 | 技术 | 版本约束 | 来源 |
|---|---|---|---|
| 语言 | Python | `>=3.12`（`.python-version` 固定 3.12） | `pyproject.toml: requires-python` |
| 包管理 | uv | `>=0.13`（README 说明） | `README.md` §环境 |
| 数据处理 | pandas | `>=2.2`（实测 3.1.1） | `pyproject.toml`；`models/serving/*/training.json: deps` |
| 数值 | numpy | `>=1.26`（实测 2.5.5） | 同上 |
| 配置 | pydantic | `>=2.7` | `pyproject.toml` |
| 机器学习 | scikit-learn | `>=1.4`（实测 1.9.1） | 同上 |
| 模型序列化 | joblib | `>=1.4` | 同上 |
| 配置解析 | PyYAML | `>=6.0` | 同上 |
| Web 服务 | FastAPI | `>=0.111` | 同上 |
| ASGI 服务器 | uvicorn | `>=0.30` | 同上 |
| 前端 | Vite + React + TypeScript | `apps/web/package.json` | `apps/web/vite.config.ts` |

### 5.2 开发与质量工具

| 工具 | 用途 | 版本约束 |
|---|---|---|
| ruff | 格式化 + lint | `>=0.6` |
| mypy | 类型检查（strict 模式） | `>=1.10` |
| pytest | 测试 | `>=8.2` |
| import-linter | 依赖方向契约 | `>=2.0` |
| pytest-cov | 覆盖率 | `>=5.0` |
| httpx | 服务测试客户端 | `>=0.27` |
| pandas-stubs / types-pyyaml | 类型存根 | — |

来源：`pyproject.toml: [dependency-groups].dev`

### 5.3 关键配置（`configs/base.yaml`）

| 配置键 | 值 | 含义 |
|---|---|---|
| `project.random_seed` | 42 | 全局随机种子 |
| `data.modeling_start` / `modeling_end` | 2015-01 / 2017-12 | 建模窗口（2018 不参与训练） |
| `data.drift_replay_start` / `end` | 2018-01 / 2018-12 | 漂移回放窗口 |
| `sample.total` | 24000 | 抽样总量 |
| `sample.train_rows` / `valid_rows` / `test_rows` / `holdout_rows` | 16000 / 4000 / 3000 / 1000 | 四段行数 |
| `split.train` / `buffer` / `valid` / `test` | 见配置 | 时间切分四段 |
| `decision.type` / `quota_ratio` | quota / 0.15 | 名额制 15% |
| `metrics.primary` / `secondary` | ap / [roc_auc, p_at_quota, r_at_quota, brier] | 指标口径 |
| `model.type` | logistic_regression | 主模型 |
| `service.host` / `port` | 127.0.0.1 / 8000 | 服务地址 |
| `slices.by` / `min_rows` / `gap_warn` | [regionCode, homeOwnership, grade] / 200 / 0.10 | 切片配置 |
| `drift.bins` / `features` / `psi_warn` / `psi_alert` | 10 / 6 个特征 / 0.1 / 0.25 | 漂移阈值 |

来源：`configs/base.yaml` 全文

---

## 六、关键业务流程

### 6.1 数据处理流（`prepare`）

```
data/raw/train.csv (80万行)
  → 清洗 C1–C6（剔除 1,156 行，记账）
  → 截断建模窗口 2017-12（497,994 行）
  → 时间切分 train/buffer/valid/test
  → 按月分层抽样（24,000 行）
  → 冻结为 4 张 CSV
  → 内容指纹 sha256
  → FROZEN.json + manifest.json
  → cleaning_ledger.csv
```

来源：`scripts/prepare.py`；实测输出见 `README.md` §期望输出

### 6.2 训练与评估流（`train`）

```
读 FROZEN 指纹 → 读冻结集 → 训练规则基线 + LR Pipeline
  → 验证集评估（5 指标 + bootstrap 500 次）
  → 测试集只报告一次
  → 切片评估（3 维）
  → 名额 600 人阈值 0.3765
  → 导出模型包 6 项 + MANIFEST
  → 生成 reports/eval_report.md
  → 生成 reports/global_importance.md
```

来源：`scripts/train.py`；`reports/eval_report.md` 头部说明

### 6.3 一次预测请求流

```
前端 → POST /v1/predict
  → 入口校验（缺字段/类型错/越界 → 422 字段级，不进模型）
  → Pipeline 派生特征（训练/服务同一路径）
  → 打分
  → 决策规则出等级（高/中/低）+ 是否名额内
  → 系数贡献出 Top-3 因素
  → 追加 predictions.jsonl（写失败只记日志）
  → 返回 score/level/top_factors/model_version/usage_notice
```

来源：`docs/architecture.md` §6 一次预测；`packages/api/predictor.py`

### 6.4 模型包发布与回退

```
训练导出新目录（不覆盖旧版本，save_package 遇已存在即抛错）
  → 校验和回读（load_package 逐文件 sha256）
  → 服务指向新目录
  → 出问题把指针指回上一版（旧包不删除）
```

来源：`packages/core/model_package.py::save_package/load_package`；`docs/architecture.md` §6

---

## 七、目录结构与职责

```
机器学习项目/
├── packages/{core,training,api}   # 三个包，依赖方向单向
├── apps/web/                      # React 前端 + static 零构建兜底
├── configs/base.yaml              # 口径唯一出处
├── configs/features.yaml          # 字段唯一出处
├── data/{raw,frozen,processed}/   # 不进 Git
├── models/serving/v*/             # 模型包，每版一个目录
├── docs/                          # 25 份文档（含 ADR 6 份、模块卡 9 份）
├── reports/                       # 代码生成的 3 份报告
├── scripts/                       # 9 个命令脚本
├── tests/{unit,contract,architecture,service,e2e,exam}
├── samples/sample_application.csv # 推理示例数据
├── pyproject.toml / uv.lock / .python-version
├── .importlinter                  # 依赖方向契约
├── AGENTS.md / CLAUDE.md / REVIEW.md
└── README.md
```

| 目录 | 职责 | 来源 |
|---|---|---|
| `packages/core` | 领域与契约，不依赖任何其他包 | `AGENTS.md` §一 |
| `packages/training` | 数据、清洗、切分、训练、评估，只依赖 core | 同上 |
| `packages/api` | 服务，只依赖 core，绝不 import training | 同上 |
| `apps/web` | 前端，只通过 HTTP 调 api | 同上 |
| `docs/` | 设计与判断记录 | `README.md` §文档索引 |
| `reports/` | 代码生成的评估报告 | `packages/training/report.py` |

---

## 八、接口、数据模型与脚本

### 8.1 HTTP 接口

| 方法 | 路径 | 说明 | 返回 |
|---|---|---|---|
| GET | `/health` | 进程存活 | `{"status":"ok"}` |
| GET | `/ready` | 模型包是否加载成功 | 200 或 503 |
| GET | `/v1/model` | 模型版本、指标、字段说明 | JSON |
| POST | `/v1/predict` | 单条预测 | score/level/in_quota/top_factors/usage_notice |
| POST | `/v1/predict/batch` | 批量预测，上限 1000 | count + results |
| GET | `/metrics` | Prometheus 格式指标 | 文本 |
| GET | `/` | 307 重定向到 `/app/` | — |

来源：`packages/api/app.py` 路由定义

### 8.2 五份契约

| 契约 | 文件 | 关键字段 |
|---|---|---|
| ① manifest | `data/processed/manifest.json` | source_sha256、rows/positives/date_range/content_sha256、columns、builder、config_sha256、built_at |
| ② 运行记录 | `models/serving/v*/run_record.json` | run_id、params、data_fingerprint、metrics、artifacts、env、started_at |
| ③ 模型包 | `models/serving/v*/` | model.joblib、schema.json、decision.json、training.json、metrics.json、MANIFEST.sha256 |
| ④ OpenAPI | `/v1/model` + schema | name/label_zh/dtype/required/min/max/enum；批量上限 1000 |
| ⑤ 预测记录 | `data/processed/predictions.jsonl` | ts、request_id、model_version、score、level、in_quota、is_control |

来源：`docs/architecture.md` §4 五份契约

### 8.3 模型包六项（实测）

```
models/serving/v20261201-093914-24c2250/
├── MANIFEST.sha256
├── decision.json
├── metrics.json
├── model.joblib
├── run_record.json
├── schema.json
└── training.json
```

`training.json` 含：`contribution_unit: "log_odds"`、`deps: {python 3.12.15, scikit-learn 1.9.1, pandas 3.1.1, numpy 2.5.5}`、`data_fingerprint`、`config_sha256`、`rows {train 16000, valid 4000, test 3000}`、`columns 40`。

来源：实测 `models/serving/` 目录与 `training.json` 内容

### 8.4 九个脚本

| 脚本 | 用途 |
|---|---|
| `scripts/prepare.py` | 原始数据 → 冻结集 + 指纹 + manifest |
| `scripts/train.py` | 训练 + 评估 + 导出模型包 + 生成报告 |
| `scripts/predict.py` | 推理 CLI（含解释） |
| `scripts/serve.py` | 起 FastAPI 服务 |
| `scripts/compare_models.py` | 三模型同口径对比 |
| `scripts/monitor.py` | PSI 漂移检查 |
| `scripts/ci.py` | 六道质量门 |
| `scripts/demo_line.py` | 8 步端到端演示 |
| `scripts/smoke_api.py` | API 冒烟测试 |

来源：`scripts/` 目录文件列表

---

## 九、关键数据与指标

### 9.1 数据集

| 项 | 值 | 来源 |
|---|---|---|
| 来源 | 天池《零基础入门金融风控-贷款违约预测》训练集（源自 LendingClub） | `docs/data_card.md` §来源 |
| 规模 | 800,000 行 × 47 列；174,866,396 B | `docs/data_card.md` §规模 |
| 目标变量 | `isDefault` 0/1，正例 159,610（19.9513%） | `docs/data_card.md` §目标变量 |
| 时间列 | `issueDate` 2007-06 – 2018-12，139 个月；日粒度恒为 01（月精度） | `docs/data_card.md` §时间列 |
| 原始文件 sha256 | `54122ab08d4c32f71281e294e9fc41452b3ea47a934247d135a193b4bf5aae74` | `README.md` §环境 |

### 9.2 抽样后四段（实测）

| 集合 | 行数 | 正例 | 正例率 | 日期段 |
|---|---|---|---|---|
| train | 16,000 | 3,335 | 20.84% | 2015-01-01 – 2016-06-01 |
| buffer | 70,272（不抽样） | — | — | 2016-07 – 2016-12 |
| valid | 4,000 | 924 | 23.10% | 2017-01-01 – 2017-06-01 |
| test | 3,000 | 721 | 24.03% | 2017-07-01 – 2017-12-01 |
| holdout | 1,000 | 221 | 22.10% | 2017-07-01 – 2017-12-01（与 test 不重叠） |

来源：`docs/spec.md` §抽样后预期；`data/processed/manifest.json`

### 9.3 模型指标（验证集，quota=600）

| 指标 | 规则基线 | 模型 | 测试集（仅报告） |
|---|---|---|---|
| AP（主指标） | 0.3867 | **0.3982** | 0.4247 |
| ROC-AUC | 0.6831 | 0.7022 | 0.7236 |
| P@15% | 0.4250 | 0.4517 | 0.4822 |
| R@15% | 0.2760 | 0.2933 | 0.3010 |
| Brier | 0.1899 | 0.1630 | 0.1641 |

来源：`reports/eval_report.md` §1 指标对照；`docs/model_card.md`

### 9.4 诚实结论

模型 AP 0.3982 vs 基线 0.3867，差 **+0.0115**；bootstrap 95% 区间 **[0.3695, 0.4356]**，半宽 **0.0330** > 差值，因此表述为"**与规则基线同档、略优，未达统计显著**"。

来源：`reports/eval_report.md` §1 结论口径

### 9.5 三模型对比

| 模型 | AP | ROC-AUC | Brier | 训练(s) | 大小(KB) |
|---|---|---|---|---|---|
| hist_gradient_boosting | 0.3984 | 0.6981 | 0.1620 | 0.95 | 149.7 |
| logistic_regression | 0.3982 | 0.7022 | 0.1630 | 0.47 | 20.2 |
| 规则基线 | 0.3867 | 0.6831 | 0.1899 | 0.00 | — |

选择逻辑回归的理由：AP 与 GBDT 仅差 0.0002（远小于区间半宽），但模型小 7 倍、训练快 2 倍，且解释链路可验证。

来源：`reports/model_comparison.md`

### 9.6 切片评估（验证集）

| 分组维度 | AP 组间差距 | 判定 |
|---|---|---|
| `regionCode` | 0.1727 | ⚠ 超警戒线 0.10（多为小样本合并后结论） |
| `homeOwnership` | 0.0763 | 在警戒线内 |
| `grade` | 0.3914 | ⚠ 超警戒线（A 级 0.1173 vs E 级 0.5087，基准正例率差 6 倍） |

来源：`reports/eval_report.md` §2 切片评估；`docs/model_card.md` 已知限制 4

### 9.7 性能与规模

| 项 | 实测值 | 来源 |
|---|---|---|
| 单条预测延迟 | p50 = 46.0 ms / p95 = 58.8 ms（20 次请求，本机 CPU） | `README.md` §服务指标 |
| 训练耗时 | 逻辑回归 0.47 s / GBDT 0.95 s | `reports/model_comparison.md` |
| 模型大小 | 逻辑回归 20.2 KB / GBDT 149.7 KB | 同上 |
| 测试覆盖率 | 75.03%（门槛 60%） | `docs/design.md` §5.1 |
| 测试数量 | 61 passed | 实测 `uv run python -m pytest` |

---

## 十、部署、安装与使用

### 10.1 环境准备

```bash
uv sync                    # 安装全部依赖（含 dev）
uv run ruff format . && uv run ruff check --fix .
```

来源：`README.md` §环境

### 10.2 五条核心命令

```bash
# 1) 原始数据 → 抽样/清洗/切分/冻结
uv run python scripts/prepare.py

# 2) 训练 + 评估 + 导出模型包
uv run python scripts/train.py --config configs/base.yaml

# 3) 用模型包对新数据打分并解释
uv run python scripts/predict.py --input samples/sample_application.csv

# 4) 多模型对比
uv run python scripts/compare_models.py

# 5) 起服务
uv run python scripts/serve.py
```

来源：`README.md` §三条命令

### 10.3 质量门

```bash
uv run python scripts/ci.py
# 六道：ruff format --check → ruff check → mypy(strict) → import-linter → pytest → coverage(≥60%)
```

来源：`scripts/ci.py` §STEPS

### 10.4 部署形态

- 单进程 + 前端目录即可跑完整条线（无 Docker/K8s 要求）
- 服务默认 `127.0.0.1:8000`，页面通过 `/app/` 访问
- 前端构建：`cd apps/web && npm install && npm run build`；无构建环境时自动退回 `apps/web/static/` 零构建页

来源：`README.md` §前端；`packages/api/app.py` 静态挂载逻辑

**说明**：项目未包含云部署、容器镜像、生产环境配置等材料，`项目内未找到明确说明`；需补充 `deploy/` 或 CI 配置。

---

## 十一、测试与质量保障

### 11.1 测试分层与数量

| 目录 | 测试数 | 覆盖内容 |
|---|---|---|
| `tests/unit/` | 32 | 清洗、切分、指标、决策、漂移、解释加和、切片、注册表 |
| `tests/contract/` | 12 | 特征目录、manifest、模型包契约 |
| `tests/architecture/` | 6 | 依赖方向、仓库卫生 |
| `tests/service/` | 7 | health/ready/predict 422/日志/Prometheus |
| `tests/e2e/` | 2 | 现造数据跑通全链路 |
| `tests/exam/` | 11 | 人维护考卷（不在默认门内） |
| **合计（入门内）** | **61 passed** | 实测 `uv run python -m pytest` |

来源：`tests/` 各目录 `grep -c '^def test_'`；实测 pytest 输出 `61 passed`

### 11.2 六道质量门

| 序 | 检查 | 工具 |
|---|---|---|
| 1 | 格式检查 | `ruff format --check` |
| 2 | 静态检查 | `ruff check` |
| 3 | 类型检查（strict） | `mypy` |
| 4 | 依赖方向 | `import-linter .importlinter` |
| 5 | 测试 | `pytest` |
| 6 | 覆盖率（≥60%） | `pytest --cov --cov-fail-under=60` |

来源：`scripts/ci.py: STEPS`；`pyproject.toml: [tool.mypy] strict = true`

### 11.3 可复现性保障

| 机制 | 实现 |
|---|---|
| 固定种子 | `project.random_seed: 42` |
| 按月派生随机流 | `seed×1000000 + 年份×100 + 月份` |
| 配置指纹 | `manifest.json`/`training.json` 的 `config_sha256` |
| 内容指纹 | 按主键排序、列序固定、`%.6f`、`\n` 后算 sha256 |
| 模型包校验 | `MANIFEST.sha256` 逐文件校验 |

来源：`packages/training/split.py::month_sample`；`packages/training/fingerprint.py`；`packages/core/model_package.py`

### 11.4 提交与版本

- 15 次有意义提交、15 个标签（`step-01…09`、`spec-01/02`、`m1-topic/m2-design/m3-mvp`、`final`）
- `git bundle create` 打包为 `机器学习项目_final.bundle`
- 数据/模型/产物/密钥均被 `.gitignore` 排除

来源：`git log --oneline`、`git tag`；`.gitignore` 全文

---

## 十二、已知限制与风险

| # | 限制/风险 | 证据 |
|---|---|---|
| 1 | 2018 年数据不可用于训练（标签未成熟，2018-12 违约率 1.21% vs 2017-09 24.8%） | `docs/pitfalls.md` #1；`docs/adr/002` |
| 2 | `n0–n14` 含义不明，仅作统计特征，不可做业务解释 | `docs/model_card.md` 已知限制 2 |
| 3 | 测试集仅 3,000 行，AP 方差较大，结论以区间表述 | `docs/model_card.md` 已知限制 3 |
| 4 | 切片差距超警戒线（grade gap 0.3914） | `reports/eval_report.md` §2 |
| 5 | 地区、职业等字段可能形成群体差别对待 | `docs/model_card.md` 已知限制 5 |
| 6 | 模型仅比基线高 0.0115，未达统计显著 | `reports/eval_report.md` |
| 7 | `mypy` 对 sklearn 等第三方包豁免（无 py.typed） | `pyproject.toml` 注释 |
| 8 | 项目未做 Docker/云部署 | `docs/architecture.md` §7 没做什么 |

---

## 十三、可扩展方向

| 方向 | 现状 | 可补内容 | 依据 |
|---|---|---|---|
| 生产部署 | 仅本机单进程 | Dockerfile + compose、CI 流水线 | `README.md` §前端；项目内无 `Dockerfile` |
| 特征工程 | 40 个输入字段（含 3 派生） | 增加时序聚合特征 | `configs/features.yaml` |
| 模型迭代 | 逻辑回归主模型 | 上线 GBDT（需补 TreeSHAP 解释链路） | `reports/model_comparison.md` 选择结论 |
| 监控闭环 | PSI 漂移检查 | 标签回流、对照组、自动重训条件 | `docs/architecture.md` §7 |
| 前端完善 | 单条评估页 | 批量上传页、模型信息页 | `apps/web/src/App.tsx` |
| 数据版本 | 内容指纹 | DVC 管理数据版本 | `docs/architecture.md` §7 |

**说明**：项目未包含后续版本排期、需求优先级、资源投入等规划信息，`项目内未找到明确说明`；该章节基于现有代码中"未做"清单推导，需产品方补充 `docs/roadmap.md`。

---

## 十四、PPT 页面建议

| 页码 | 页面标题 | 核心要点 | 可用图表/截图/表格 | 数据来源 |
|---|---|---|---|---|
| 1 | 封面 | 项目名 + 一句话定位 + 负责人 | 系统名、团队信息 | `docs/problem.md` §一句话定义 |
| 2 | 背景与痛点 | 复审人力有限、无排序/无解释两大问题 | 痛点对比表 | `docs/design.md` §1 |
| 3 | 项目定位与价值 | 分数只决定谁先看、不决定批不批；三大非目标 | 定位图 / 非目标清单 | `docs/design.md` §1、`docs/problem.md` §非目标 |
| 4 | 目标用户与场景 | 风控复审专员、15% 名额、放款前复审时点 | 场景流程图 | `docs/problem.md` §谁会用它 |
| 5 | 核心功能总览 | 19 项功能一页矩阵（数据/模型/服务/监控/工程） | 功能清单表 | 本文档 §三 |
| 6 | 系统架构 | 四层分层、三包单向依赖 | 架构图（`docs/architecture.md` §3 ASCII 图可重绘） | `docs/architecture.md` §3 |
| 7 | 模块职责 | core/training/api 各自职责与关键文件 | 模块表 | 本文档 §4.2 |
| 8 | 数据与口径 | 80 万→2.4 万抽样、时间切分、6 条清洗规则、9 条踩坑 | 数据流图 + 清洗台账表 | `docs/spec.md`、`docs/pitfalls.md`、`data/processed/cleaning_ledger.csv` |
| 9 | 模型与评估 | 两基线 + LR，AP 0.3982 vs 0.3867，bootstrap 区间 | 指标对照表 + 区间图 | `reports/eval_report.md` §1 |
| 10 | 三模型对比与选择 | LR/GBDT/规则基线，选 LR 的理由 | 对比表 + 大小/耗时对比 | `reports/model_comparison.md` |
| 11 | 可解释性 | base + Σ贡献 = log-odds，5 个加和测试；置换重要性 Top 15 | 加和公式 + Top 特征表 | `packages/core/explain.py`、`reports/global_importance.md` |
| 12 | 模型包与推理 | 六项内容 + 校验和 + CLI/HTTP 双入口 | 模型包目录树 + 推理输出截图 | `packages/core/model_package.py`、`scripts/predict.py` |
| 13 | 工程底座与质量门 | 六道检查、61 测试、75% 覆盖率、依赖方向契约 | 质量门流程图 + 测试分布表 | `scripts/ci.py`、`.importlinter` |
| 14 | 切片诊断与风险 | grade gap 0.3914、homeOwnership 0.0763，诚实标注 | 切片表 + 风险清单 | `reports/eval_report.md` §2、`docs/model_card.md` |
| 15 | 局限与后续规划 | 8 条已知限制 + 6 个扩展方向 | 风险表 + 路线图 | 本文档 §十二、§十三 |

---

*本文档由项目仓库文件整理生成，所有引用均可按标注路径复核；标注"项目内未找到明确说明"的章节需补充对应文件后方可完善。*
