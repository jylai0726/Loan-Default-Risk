# 贷款违约预警（Loan Default Risk）

[![CI](https://github.com/jylai0726/Loan-Default-Risk/actions/workflows/ci.yml/badge.svg)](https://github.com/jylai0726/Loan-Default-Risk/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue)](.python-version)
[![质量门](https://img.shields.io/badge/%E8%B4%A8%E9%87%8F%E9%97%A8-6%20%E9%81%93%E5%85%A8%E7%BB%BF-brightgreen)](#质量门)

放款前按 15% 名额输出高风险名单，供人工复审。系统分层：数据 → 模型包 → 服务 → 页面。

> **📄 项目介绍页（在线预览）**：<https://jylai0726.github.io/Loan-Default-Risk/>
>
> 单页展示项目定位、分层架构、关键指标与切片诊断，带 three.js 星空动效。
> 源码见 [`index.html`](index.html)，素材对应关系见 [`README-PPT说明.md`](README-PPT说明.md)。
>
> 若上述地址 404：在仓库 **Settings → Pages** 把 Source 设为 `Deploy from a branch` → `main` / `/(root)`，保存后 1–2 分钟生效。

## 环境

- Python 3.12（`.python-version` 固定），包管理用 [uv](https://docs.astral.sh/uv/)（`uv --version` 应 ≥ 0.13）
- 原始数据放在 `data/raw/train.csv`（约 175 MB，**不进 Git**）
- 原始文件 sha256：`54122ab08d4c32f71281e294e9fc41452b3ea47a934247d135a193b4bf5aae74`，可用 `sha256sum data/raw/train.csv` 核对
- 数据来源与许可：[天池《零基础入门金融风控-贷款违约预测》训练集](https://tianchi.aliyun.com/competition/entrance/531830/information)（源自 LendingClub 公开数据），详见 `docs/data_card.md`

```bash
uv sync                      # 安装依赖（含 dev）
uv run ruff format . && uv run ruff check --fix .
```

## 三条命令

```bash
# 1) 原始数据 → 抽样/清洗/切分/冻结，打印行数、正例数、指纹
uv run python scripts/prepare.py

# 2) 训练 + 评估 + 导出模型包
uv run python scripts/train.py --config configs/base.yaml

# 3) 用模型包对新数据打分并解释（不需要起服务）
uv run python scripts/predict.py --input samples/sample_application.csv

# 4) 多模型对比（规则基线 / 逻辑回归 / GBDT，同口径）
uv run python scripts/compare_models.py

# 5) 起服务（默认 http://127.0.0.1:8000）
uv run python scripts/serve.py
```

`train.py` 会同时生成两份由代码产出的报告：
- `reports/eval_report.md` —— 指标对照（基线/模型/测试集）、bootstrap 区间、名额对账
- `reports/global_importance.md` —— 置换重要性 Top 15 + 系数方向

## 期望输出

```
train   : rows=16000 pos=3335 rate=0.2084 range=['2015-01-01', '2016-06-01'] sha=f3cb70029171...
valid   : rows= 4000 pos= 924 rate=0.2310 range=['2017-01-01', '2017-06-01'] sha=598d05f36408...
test    : rows= 3000 pos= 721 rate=0.2403 range=['2017-07-01', '2017-12-01'] sha=263f24f68f16...
holdout : rows= 1000 pos= 221 rate=0.2210 range=['2017-07-01', '2017-12-01'] sha=5a8ba19661a0...

model package : models/serving/v20261123-085754-nogit
valid  : ap=0.3982 roc_auc=0.7022 p_at_quota=0.4517 r_at_quota=0.2933 brier=0.1630 quota_n=600
rule   : ap=0.3867 roc_auc=0.6831 p_at_quota=0.4250 r_at_quota=0.2760 brier=0.1899
test   : ap=0.4247 roc_auc=0.7236 p_at_quota=0.4822 r_at_quota=0.3010 brier=0.1641 (report only)

GET /health -> 200 {"status":"ok"}
```

## 服务指标（Prometheus 格式）

服务起来后 `GET /metrics` 返回标准 Prometheus 文本（带 `# HELP` / `# TYPE`）：

```
# TYPE predict_requests_total counter
predict_requests_total 2
# TYPE predict_errors_total counter
predict_errors_total 1
# TYPE predict_latency_ms_bucket histogram
predict_latency_ms_bucket{le="100.0"} 2
# TYPE model_loaded gauge
model_loaded 1
# TYPE model_version_info gauge
model_version_info{version="v2026..."} 1
```

实测单条预测延迟：p50 = 46.0 ms、p95 = 58.8 ms（20 次请求，本机 CPU）。

## 质量门

```bash
uv run python scripts/ci.py     # 六道全绿才算完成（format/lint/mypy strict/依赖方向/测试/覆盖率≥60%）
```

六道依次是：`ruff format --check` → `ruff check` → `mypy --strict` → `lint-imports`（依赖方向）→ `pytest` → `pytest --cov --cov-fail-under=60`。任一道红即返回非零。

### 持续集成（GitHub Actions）

[`ci.yml`](.github/workflows/ci.yml) 在每次 push 到 `main` 与每个 PR 上跑，执行的正是同一条 `scripts/ci.py`。

仓库按任务书要求**不含原始数据与模型包**，所以流水线先补三小步再用真数据跑同样的门：

| 步骤 | 命令 | 说明 |
|---|---|---|
| 1 | `uv sync --locked` | 按 `uv.lock` 装锁定版本 |
| 2 | `uv run python scripts/seed_ci_data.py` | 生成 6 万行**合成**原始数据（同构、可清洗、不覆盖真实数据） |
| 3 | `uv run python scripts/prepare.py` | 清洗 + 时间切分 + 按月分层抽样 → 冻结集与指纹 |
| 4 | `uv run python scripts/train.py` | 训练 + 评估 + 导出模型包（测试需要） |
| 5 | `uv run python scripts/ci.py` | 六道质量门 |

> 合成数据只用于让测试有东西可读，**不产生任何对外指标**；仓库里的 `reports/` 才是真实数据跑出来的结果。

## 目录

```
packages/{core,training,api}   # 三个包，依赖方向单向
apps/web                       # React 前端，只走 HTTP
configs/{base,features}.yaml   # 口径与字段的唯一出处
data/{raw,frozen,processed}    # 不进 Git
docs/{problem,spec,data_card,architecture,model_card}.md + adr/ + modules/
tests/{unit,contract,architecture,service,exam}
docs/design.md                 # 设计文档（五问 · M1 单一入口）
docs/self-assessment.md        # 自评表（逐项证据）
docs/ai-log.md                 # 智能体协作记录
```

## 文档索引

| 想了解 | 看 |
|---|---|
| 为什么做、四个口径、主指标与基线值 | `docs/design.md` |
| 口径的每个数字与理由 | `docs/spec.md` |
| 数据来源、许可、已知问题 | `docs/data_card.md` |
| 数据质量量化评估 | `docs/data_quality.md` |
| 踩坑清单（9 条，带数据证据） | `docs/pitfalls.md` |
| 架构、模块图、五份契约 | `docs/architecture.md` |
| 模型用途、指标、限制、回退 | `docs/model_card.md` |
| 关键决策的备选项与代价 | `docs/adr/`（6 份） |
| 逐项证据（验收自评） | `docs/self-assessment.md` |

## 复用声明

本项目为个人独立完成，领域代码（数据管道、清洗、特征目录、Pipeline、模型包、服务、前端、漂移监控）均为自写。
以下**工程骨架**参考了课程讲义《和编程智能体一起开发_企业开发范式》，并已改到适配本仓库：

| 复用内容 | 来源 | 改了什么 |
|---|---|---|
| `AGENTS.md` 六节骨架 | 讲义 §3.3 模板 | 内容全部重写为本项目事实（三包职责、五道质量门、指纹算法） |
| `REVIEW.md` 结构 | 讲义 §5.5 | 判定项改为本项目具体项（禁用列进模型、契约字段被改、考卷被改） |
| `.agents/skills/{verify,start-step,review-diff}` | 讲义 §3.5 | 步骤改写为本项目命令与关键数字 |
| `scripts/ci.py` 多道门骨架 | 讲义 §3.6 | 五道具体命令与 `PYTHONPATH` 处理自写 |
| `tests/exam/` 考卷机制 | 讲义 §4.4 | 三份考卷内容为本项目口径 |

课程糖尿病数据集**未使用**（本项目使用天池贷款违约数据）。

## 前端

`apps/web` 是 Vite + React + TypeScript 源码；有 Node 环境时：

```bash
cd apps/web && npm install && npm run build   # 产物 apps/web/dist
```

服务启动后页面在 <http://127.0.0.1:8000/app>。若当前机器无法构建（例如受限环境禁止 esbuild 启动子进程），
服务会自动退回 `apps/web/static/` 的零构建页面——它读取同一份 `/v1/model` 生成表单、调用同一个 `/v1/predict`，
行为与 React 版一致（动态表单、结果卡、字段级 422、服务状态提示）。

## 已知限制

- 建模窗口截止 2017-12：2018 年样本标签未成熟（2018-12 违约率仅 1.21%），只用于漂移回放。
- 数据规模：原始 80 万行，按月分层抽样 24,000 行进入建模（口径见 `docs/spec.md`）。
- 主指标 AP 对测试集（3,000 行）方差较大，结论以 bootstrap 95% 区间表述。
- 模型仅用于贷前风险排序，不用于自动授信拒绝或定价。
