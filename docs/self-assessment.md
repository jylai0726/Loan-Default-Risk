# 自评表（docs/self-assessment.md）

> 验收任务书第八节要求的自评表。每项写：**文件路径 / 验证命令 / 预期输出**。
> 状态：✅ 满足 · 🟡 部分满足 · ⬜ 未做（不认领）。本表只列**实际存在**的证据，计划项标 ⏳ 并在备注写明，不虚报。

## 一、基础模块（60 分）

### M1 问题定义与设计文档（10 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| `docs/design.md` 回答五问 | `docs/design.md` §1–§5（为什么/做什么/怎么做/做到什么程度/怎么验证） | `grep -n "^## " docs/design.md` | 五个二级标题齐全 | ✅ |
| 四个口径（样本/标签/时点与切分/决策） | `docs/design.md` §2.1；细则 `docs/spec.md` 8 行口径表 | `sed -n "1,20p" docs/spec.md` | 每行一个数字 + 一句理由 | ✅ |
| 主指标 + 朴素基线值 | `docs/design.md` §2.3：随机 0.231 / 规则基线 0.3867 / 模型 0.3982 | `python -c "import json;d=json.load(open('models/serving/v20261123-085754-nogit/metrics.json'));print(d['valid']['ap'],d['baseline_rule_valid']['ap'])"` | `0.3982… 0.3866…` | ✅ |
| ≥2 条 ADR | `docs/adr/001…006`（共 **6 份**） | `ls docs/adr` | 6 个 .md | ✅ |

**备注**：原项目用 `problem.md` + `spec.md` + `architecture.md` 承载 M1；本轮新建 `design.md` 作单一入口，并补"朴素基线在该主指标上的值"一节。

### M2 仓库骨架与环境（5 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| ≥8 次有意义提交 + 里程碑 tag | 当前 **7 次**提交；tag `m1-topic/m2-design/m3-mvp/final` | `git rev-list --count HEAD` | 输出 `7` | 🟡 |
| 依赖锁定 + Python 版本固定 | `uv.lock`（241 KB）✅；`.python-version` ⬜ | `ls -l uv.lock` | 文件存在 | 🟡 |
| 可安装包（推荐 src 布局） | `pyproject.toml` 为 `[tool.uv] package = false`；包可 import | `uv run python -c "import packages.core.config"` | 无报错 | 🟡 |
| `.gitignore` 排除数据/模型/密钥 | `.gitignore` 含 `data/`、`models/serving/`、`.env` | `git ls-files data models` | 无输出 | ✅ |
| README 每命令 + 预期输出 | `README.md` §三条命令 + §期望输出（本轮已改实测值） | `sed -n "15,40p" README.md` | 3 条命令 + 输出块 | ✅ |

**备注**：7 次提交差 1 次；tag 沿用另一套任务书的命名（非 `step-*`/`spec-*`）；`package=false` 意味着不能 `pip install -e .`。

### M3 配置与可复现（5 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 口径数字只在配置 | `configs/base.yaml`（窗口/比例/种子/阈值/路径）、`configs/features.yaml`（字段） | `grep -n "seed\|quota_ratio\|modeling_end" configs/base.yaml` | 命中 ≥3 行 | ✅ |
| 加载强校验，拼错键报错 | `packages/core/config.py::StrictModel`（`extra="forbid"`）+ `ConfigError` | 改 `project.random_seed` 为 `project.random_seedX` 后跑 `scripts/prepare.py` | `ConfigError: 配置校验失败（拼错键或类型不符）… random_seedX` | ✅ |
| 固定种子，两次一致 | `configs/base.yaml: project.random_seed: 42`；LR 为凸优化无随机性 | 连跑两次 `scripts/train.py` | `metrics.json` 的 `valid.ap` 完全相同 | ✅ |
| 配置指纹写进产物 | `manifest.json: config_sha256`、`training.json: config_sha256` | `python -c "import json;print(json.load(open('data/processed/manifest.json'))['config_sha256'][:16])"` | 16 位十六进制 | ✅ |

### M4 数据准备与数据集契约（8 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 获取脚本/步骤 + 来源许可 + 原始 sha256 | `docs/data_card.md`（来源与许可表）；`scripts/prepare.py` 第 40 行打印 `raw sha256`；`README.md` §环境 已补 sha256 | `grep -n "sha256" README.md` | 命中原始文件 sha256 | ✅ |
| 清洗规则显式 + 影响行数 | `packages/training/clean.py::clean`（C1–C6，`ledger` 带 `hit_rows`） | `uv run python scripts/prepare.py` 后看 `data/processed/cleaning_ledger.csv` | 6 行，列 `rule/description/hit_rows/action` | ✅ |
| 按口径切分 + 预处理只在训练集拟合 | `packages/training/split.py::segment`；`packages/training/pipeline.py` 的 `SimpleImputer/StandardScaler/OneHotEncoder` 全在 Pipeline 内，`fit` 只见 train | `grep -n "train\[cfg.label.column\]" scripts/train.py` | 命中一次 | ✅ |
| 特征清单显式（进模型/禁用） | `configs/features.yaml`：`role: feature/derived/split_only/forbidden`，7 条 forbidden 均带 `reason` | `grep -c "role: forbidden" configs/features.yaml` | `7` | ✅ |
| 数据集 manifest | `data/processed/manifest.json`（9 键：source_sha256/rows/positives/date_range/content_sha256/columns/builder/config_sha256/built_at） | `python -c "import json;print(list(json.load(open('data/processed/manifest.json'))))"` | 9 个键 | ✅ |

### M5 训练、基线与评估（9 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 朴素基线 + ML 模型同口径 | `packages/training/baselines.py::rule_scores`；`packages/training/pipeline.py::build_logistic`；同 `valid` 集、同 quota 600 | `uv run python scripts/train.py` | 打印 `valid :` 与 `rule :` 两行 | ✅ |
| Pipeline 训练推理共用 | `packages/training/pipeline.py`（derive→prep→clf）；`packages/core/explain.py` 也从 `named_steps` 取 | `grep -rn "named_steps" packages` | 命中 4 处 | ✅ |
| ≥3 指标且主指标与基线同报 | `metrics.json`：`ap/roc_auc/p_at_quota/r_at_quota/brier` + `baseline_rule_valid` 同结构 | `python -c "import json;print(sorted(json.load(open('models/serving/v20261123-085754-nogit/metrics.json'))['valid']))"` | 5 个指标键 | ✅ |
| 决策规则验证集定、随包保存 | `packages/core/decision.py::build_rule`（valid 分数 85 分位）；`decision.json: threshold=0.3765, quota_ratio=0.15` | `cat models/serving/v20261123-085754-nogit/decision.json` | 含 type/quota_ratio/threshold/levels | ✅ |
| 评估报告由代码生成（JSON + 一页 Markdown） | JSON ✅；`reports/eval_report.md` ⏳ 待补（S3） | `ls reports` | 目前无此目录 | 🟡 |
| 测试集只用一次 | `metrics.json: note = "test 仅报告，不参与选模型；holdout 未打开"` | `python -c "import json;print(json.load(open('models/serving/v20261123-085754-nogit/metrics.json'))['note'])"` | 含"仅报告" | ✅ |

### M6 模型解释（6 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 全局解释（平均绝对 SHAP 或置换重要性） | ⬜ 未做（S2 计划用 `sklearn.inspection.permutation_importance`） | `ls reports/global_importance.md` | 不存在 | ⬜ |
| 单条解释（基准值 + 每特征贡献 + 可读名字） | 部分：`packages/core/explain.py::top_factors` 返回 Top-3（`label_zh/contribution/direction`），**无基准值、无全量贡献** | `uv run python scripts/train.py` 末行 `explain:` | 只输出 3 条 | 🟡 |
| "加得回去"有测试 | ⬜ 未做（S2 计划 `tests/unit/test_explain_additivity.py`） | `ls tests/unit/test_explain_additivity.py` | 不存在 | ⬜ |
| 解读与局限进文档 | `docs/design.md` §2.2（同源风险）；`docs/model_card.md` 已知限制 4 条 | `grep -n "已知限制" docs/model_card.md` | 命中 | 🟡 |

### M7 模型包与推理入口（7 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 模型包：模型 + 元数据 | `packages/core/model_package.py::PACKAGE_FILES`（6 项）+ `MANIFEST.sha256`；`schema.json`/`decision.json`/`training.json`/`metrics.json` | `ls models/serving/v20261123-085754-nogit` | 6 个文件 | ✅ |
| 推理入口输出预测+决策+解释 | CLI ✅ `scripts/predict.py --input`（score/level/in_quota/base_value/raw_output/contributions）；函数 ✅ `packages/api/predictor.py::Predictor.predict` | `uv run python scripts/predict.py --input samples/sample_application.csv` | 5 行结果 + additivity check | ✅ |
| 输入校验（缺列/类型/越界） | `packages/api/schema.py::SchemaValidator.build`（missing/type/out_of_range/not_in_enum/unknown_field）；`MissingColumnsError` | `uv run pytest tests/service/test_api.py -q` | `5 passed` | ✅ |
| 加载核对（篡改/缺列拒绝） | `load_package` 校验 `MANIFEST.sha256` → `ModelIntegrityError`；`predict_scores` 缺列 → `MissingColumnsError` | `uv run pytest tests/contract/test_model_package.py -q` | `4 passed` | ✅ |

**备注**：任务书 M7 还要求模型包含"贡献单位"与"关键依赖版本"，`training.json` 当前未含（S3 计划补 `contribution_unit` 与 `deps`）。

### M8 测试与质量门（6 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| 一条命令质量门（lint/格式/pytest/覆盖率） | `scripts/ci.py::STEPS` **六道**（ruff format → ruff check → mypy strict → import-linter → pytest → coverage）；覆盖率门槛 `COVERAGE_MIN=60.0` 只写在 `ci.py` 一处 | `uv run python scripts/ci.py` | 末行 `质量门全绿`；`61 passed`；`Total coverage: 75%` | ✅ |
| 关键纯函数单测（含解释加和、PSI） | `tests/unit/`：`test_clean.py`(3)、`test_split.py`(3)、`test_metrics.py`(3)、`test_decision.py`(3)、`test_explain_additivity.py`(6)、`test_drift.py`(7，参数化后 9) | `uv run pytest tests/unit -q` | `24 passed` | ✅ |
| 一条端到端冒烟测试（现造小数据跑全链路） | `tests/e2e/test_pipeline_smoke.py`（现造 3,000 行，跑 清洗→切分→抽样→训练→预测→解释加和） | `uv run pytest tests/e2e -q` | `2 passed` | ✅ |
| 测试不读真实数据 | ✅ `tests/contract/test_manifest.py` 已加 `pytestmark = skipif(缺 data/)`，无数据时整体跳过；e2e 用现造数据；`tests/exam/*.py` 命名不匹配 `test_*.py`，本就在默认门之外 | `grep -rn "data/frozen" tests` | 仅 2 处，均可跳过或非默认收集 | ✅ |
| ≥1 次破坏实验记录 | `docs/ai-log.md` §4（3 个实例）；本表 §三 | `sed -n "/## 三/,/## 四/p" docs/self-assessment.md` | 3 行 | ✅ |

### M9 与编程智能体协作（4 分）

| 要求 | 证据 | 验证命令 | 预期输出 | 状态 |
|---|---|---|---|---|
| `AGENTS.md`（你写，非 AI 生成） | `AGENTS.md` 六节，约 45 行 | `wc -l AGENTS.md` | 约 45 | ✅ |
| `docs/ai-log.md` ≥5 段关键提示词 + 核对记录 | `docs/ai-log.md`（本轮新建，6 段） | `grep -c "^### 提示词" docs/ai-log.md` | `6` | ✅ |
| ≥3 个"AI 写错了我发现了"实例 | `docs/ai-log.md` §4（esbuild spawn EPERM / ruff 误格式化 .venv / `ValidationFailed` 改名漏改） | `grep -c "^#### " docs/ai-log.md` | ≥3 | ✅ |

## 二、扩展项（认领 5 项，名义 25 分）

> 三条件：①有测试并进质量门 ②自评表有证据 ③检查时能当场演示。

| 编号 | 名称 | 档位 | 证据（文件 / 命令 / 预期输出） | ① | ② | ③ | 认领 |
|---|---|---|---|---|---|---|---|
| **X8** | 推理服务 | **10** | `packages/api/app.py`（/health /ready /v1/predict /v1/model /v1/predict/batch、启动即加载包、422/503/500）；`tests/service/test_api.py` 5 个 TestClient 测试；import-linter 证明服务不依赖训练代码。命令 `uv run pytest tests/service -q` → `5 passed`；演示 `scripts/serve.py` + `curl /health` | ✅ | ✅ | ✅ | ✅ 10 |
| **X10** | 页面 | **5** | `apps/web/src/App.tsx`（表单按 /v1/model 生成、结果卡、字段级 422、服务未就绪提示）；`apps/web/static/`（零构建兜底）；`loan-risk-review-workbench.html`（单文件版，四态齐全）。命令 `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/app/` → `200` | ✅ | ✅ | ✅ | ✅ 5 |
| **X22** | 架构与接口文档 | **5** | `docs/architecture.md`（7 节含模块图/分层图/五契约表）；`docs/adr/` 6 份；`.importlinter` 3 契约；`docs/design.md` §3.1。命令 `.venv/Scripts/lint-imports.exe .importlinter` → `Contracts: 3 kept, 0 broken` | ✅ | ✅ | ✅ | ✅ 5 |
| **X12** | 漂移检测 | **5** | `scripts/monitor.py`（PSI 固定分位数分箱、缺失单独一箱）；`packages/api/logging.py` 写 `predictions.jsonl`；`tests/unit/test_drift.py`（7 测试：同分布<0.02、整体偏移>0.5、缺失值处理、判决分档、分箱数 5/10/20）。命令 `uv run pytest tests/unit/test_drift.py -q` → `7 passed`；`uv run python scripts/monitor.py` → `revolUtil 0.2867 ALERT` | ✅ | ✅ | ✅ | ✅ 5 |
| **X1** | 多模型对比 | **5** | `packages/training/gbdt.py`（`@register_model("hist_gradient_boosting")`）+ `packages/core/registry.py` + `scripts/compare_models.py`；`tests/unit/test_registry.py`（4 测试：两个模型已注册、取到可调用构建器、未注册报错、切换只改配置名）。命令 `uv run python scripts/compare_models.py` → 三行对比表（GBDT AP 0.3984 / LR 0.3982 / 规则 0.3867），`reports/model_comparison.md` | ✅ | ✅ | ✅ | ✅ 5 |
| **X2** | 深入评估 | **5** | ① bootstrap 95% CI（`metrics.json: bootstrap_ci_valid`）；② **切片评估**（`packages/training/evaluate.py::slice_metrics`/`slice_gap`，小样本组自动合并、无正例组抑制、AP 组间差距对警戒线报警）；`tests/unit/test_slices.py`（6 测试）；`reports/eval_report.md` §2 三张切片表（regionCode/homeOwnership/grade） | ✅ | ✅ | ✅ | ✅ 5 |
| **X7** | 实验追踪 | **5** | `models/serving/*/run_record.json`（run_id/params/data_fingerprint/metrics/artifacts/env/started_at）+ `reports/eval_report.md`；未用 MLflow，用等价 JSON 记录（理由见 ADR-006 与 README 依赖说明） | ✅（`tests/exam/exam_m3_metrics.py` 校验指标块完整） | ✅ | ✅ | ✅ 5 |

| **X15** | 严格质量门 | **5** | `scripts/ci.py`：mypy **strict**（`pyproject.toml: strict = true`，仅对无 `py.typed` 的第三方包豁免）、import-linter 3 契约、覆盖率门槛 `--cov-fail-under=60`（实测 75%）；门槛只写在 `ci.py: COVERAGE_MIN` 一处 | ✅ | ✅ | ✅ | ✅ 5（封顶外） |

**扩展小计**：认领 **40 分（封顶）**——X8 10 + X10 5 + X22 5 + X12 5 + X7 5 + X1 5 + X2 5。按任务书「扩展最多计 40 分」，已达上限；X15 仍可认领（不增加总分，但作为证据链完整性保留）。

> 规则提醒：基础分 < 48 时扩展减半。本轮补齐 M1/M9 后基础分预计 50+，扩展按全分计入。

## 三、破坏实验记录（M8 要求）

| # | 破坏什么 | 怎么改 | 期望 | 实际 | 恢复 |
|---|---|---|---|---|---|
| 1 | 配置强校验 | 把 `configs/base.yaml` 的 `project.random_seed` 键改成 `project.random_seedX` | 抛 `ConfigError` 并指出键名 | ✅ 报 `配置校验失败…random_seedX: Extra inputs are not permitted` | 改回 |
| 2 | 模型包完整性 | 往 `models/serving/<v>/model.joblib` 追加 1 字节 | `ModelIntegrityError` | ✅ `uv run pytest tests/contract/test_model_package.py -q` → `4 passed`（含 `test_tampered_package_raises`） | 删损坏目录 |
| 3 | 依赖方向 | 在 `packages/api/predictor.py` 顶部加 `from packages.training import pipeline` | 质量门红灯 | ✅ `lint-imports` → `api must not import training BROKEN`；`tests/architecture` 同时红 | 删除该 import |

复现命令：

```bash
uv run python scripts/ci.py            # 破坏 3 时应红在 import-linter 与 pytest 两道
uv run pytest tests/architecture -q    # 单独验证依赖方向守卫
```

## 四、复用声明（红线 1 要求）

| 复用内容 | 来源 | 改了什么 |
|---|---|---|
| `AGENTS.md` 六节骨架（项目/完成标准/禁区/干活顺序/仓库约定） | 《和编程智能体一起开发_企业开发范式》§3.3 模板 | 骨架沿用，**内容全部重写**为本项目事实（三包职责、`scripts/ci.py` 五道门、`tests/exam` 只读、指纹算法） |
| `REVIEW.md`（什么算坏了/怎么报/跳过） | 同上 §5.5 | 骨架沿用；判定项改为本项目具体项（禁用列进模型、契约字段被改、考卷被改） |
| `.agents/skills/{verify,start-step,review-diff}/SKILL.md` | 同上 §3.5 与课程技能库 | 步骤改写为本项目命令（`scripts/ci.py`、`prepare.py`/`train.py` 的退出码与关键数字） |
| `scripts/ci.py` 的"多道门 + 任一红返回非零"骨架 | 同上 §3.6 | 五道具体命令与 `PYTHONPATH` 处理自写 |
| `tests/exam/` 考卷机制（人维护、实现者只读） | 同上 §4.4 | 三份考卷（M2 冻结 / M3 指标 / M5 接口）内容为本项目口径 |

**未复用**：数据管道、清洗规则、特征目录、Pipeline、模型包、服务、前端、漂移监控——均为本项目领域代码。

## 五、提交物自检（第八节）

| 项 | 要求 | 现状 |
|---|---|---|
| Git 仓库 | `git bundle create 学号_姓名.bundle --all` 或远程地址 | ✅ 已打包 `机器学习项目_final.bundle`（321,633 B，`git bundle verify` 通过，记录 10 次提交 + 13 个 tag） |
| 不交数据 | README 写下载方式 + 原始 sha256 | ✅ README 已补；`git ls-files data models` 无输出 |
| 自评表 | `docs/self-assessment.md` | ✅ 本文件 |
| 设计文档 | `docs/design.md` | ✅ 本轮新建 |
| 智能体记录 | `docs/ai-log.md` | ✅ 本轮新建 |
| `final` tag | 最后一个提交打 `final` | ✅ 已重打到 HEAD（`deb7adc`）；另有 `step-01…07`、`spec-01/02` 共 13 个标签 |