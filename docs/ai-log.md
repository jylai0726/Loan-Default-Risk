# 智能体协作记录（docs/ai-log.md）

> 验收任务书 M9 要求：≥5 段关键提示词（目标 / 只做 / 不做 / 完成标准）+ AI 交回后我核对了什么；≥3 个「AI 写错了我发现了」实例。
> 本文件摘自本项目实际开发会话，按时间顺序。**提示词是当时真实使用的（压缩后），核对记录写的是我实际跑过的命令与看到的输出。**

## 0. 一句话

我用编程智能体做实现，但四样东西自己定：**口径**（`docs/spec.md`）、**规矩**（`AGENTS.md`）、**验收测试的审定**（`tests/exam/`）、**门槛与受保护文件**（`scripts/ci.py`、`.importlinter`）。每一段交回来的代码我都跑过、读过、并至少用一次破坏实验验证它拦得住。

## 1. 提示词记录

### 提示词 1：数据集质量评估（只出报告，不改仓库）

```text
【目标】对 train.zip 里的 train.csv 做全量质量评估，输出量化指标与「可用 / 有条件可用 / 不可用」结论。
【只做】读数据、算统计（缺失 / 重复 / 异常 / 分布 / 单特征 AUC / PSI / 标签成熟度）、写一份评估报告。
【不做】不训练模型、不改仓库任何文件、不装依赖。
【完成标准】每个结论后面跟一个数字；给出明确的前置条件清单；文件读不到就明说路径与受影响分析。
```

**AI 交回后我核对了什么**：
- 复算关键数字：正例率 `159610/800000 = 19.95%`（AI 写 19.9513%，一致）；`n2` 与 `n3` 是否真 100% 相同（我用 `(df.n2==df.n3).mean()` 复核为 1.0）；2018-12 违约率是否 1.21%（按月聚合复核一致）。
- 检查有没有编造：把「单特征 AUC 最强 0.690」与我自己算的 `subGrade` AUC 对照，一致。
- AI 第一版漏了「标签成熟度」，我追加一轮「按月看违约率随时间的变化」。

### 提示词 2：数据管道与指纹（有明确不变量）

```text
【目标】写 scripts/prepare.py：原始 CSV → 清洗 → 截断 2017-12 → 时间切分 → 按月分层抽样 → 冻结 → 指纹 → manifest。
【只做】只写这一个脚本 + packages/training/ 下必要模块。
【不做】不改 configs/、不改 tests/、不改 README；不引入新依赖。
【完成标准】① 同一输入 + 同一 seed 跑两次，四张表 sha256 逐位一致；② 清洗每条规则打印命中行数；③ 抽样后四段正例率落在 20%–25%。
```

**核对了什么**：
- 连跑两次 `uv run python scripts/prepare.py`，比对 `data/frozen/FROZEN.json` 的 `content_sha256`：`f3cb7002…`、`598d05f3…`、`263f24f6…`、`5a8ba196…` 两次完全一致。
- 核对清洗台账 `data/processed/cleaning_ledger.csv`：6 行；`C4` 命中 1156（AI 一开始写 1162，我按「复算偏差 > 10%」口径复核后是 1156，让它改）。
- 抽查抽样结果：`train=16000 pos=3335 rate=0.2084`、`valid=4000 pos=924 rate=0.2310`、`test=3000 pos=721 rate=0.2403`，都在预期区间。

### 提示词 3：两条基线 + Pipeline + 模型包（同口径、可复现）

```text
【目标】写 scripts/train.py：规则基线 + 逻辑回归两条基线，同验证集 / 同指标 / 同名额；导出 6 项模型包。
【只做】只写 packages/training/{baselines,pipeline,evaluate,run_record}.py、packages/core/{decision,model_package}.py、scripts/train.py。
【不做】不调参凑指标、不碰测试集选模型、不改 configs 里的口径数字。
【完成标准】① 打印的名额人数 = 4000×15% = 600；② 连跑两次指标逐位一致；③ 模型包被改一个字节时 load_package 报错。
```

**核对了什么**：
- 跑两次 `train.py`，`metrics.json` 的 `valid.ap` 均为 `0.3982034199183582`，逐位一致。
- 手算名额 `4000 × 0.15 = 600`，与 `metrics.json: quota_n = 600.0` 对上。
- 手工破坏模型包（往 `model.joblib` 追加 1 字节）→ `load_package` 抛 `ModelIntegrityError`；该场景已固化为 `tests/contract/test_model_package.py::test_tampered_package_raises`。
- 让 AI 跑一次消融（去掉 grade / subGrade / interestRate / installment）：AP 0.3982 → 0.3893，Δ = −0.0089；我确认这个差值小于 bootstrap 95% 区间半宽（0.033），因此结论写「未显著」而不是「四列无用」。

### 提示词 4：服务与前端（契约先行）

```text
【目标】FastAPI 服务：/health /ready /v1/predict（422 字段级）/v1/model；前端表单字段全部来自 /v1/model，不写死。
【只做】只写 packages/api/、scripts/serve.py、apps/web/。
【不做】服务不许 import packages.training；前端不许直接读模型文件；不改 configs 的字段范围。
【完成标准】① 缺字段与越界都返回 422 且 detail[0].field 正确；② 前端越界时对应字段标红；③ 预测记录写失败不影响预测返回。
```

**核对了什么**：
- `curl -s -i -X POST /v1/predict` 传 `loanAmnt=10000000` → `422`，`detail[0] = {field: loanAmnt, reason: out_of_range, message: "loanAmnt 不能大于 40000.0", range: [500, 40000]}`。
- 读 `packages/api/predictor.py` 与 `packages/api/app.py`，确认无 `packages.training` import；并用 `.importlinter` 的 `api must not import training` 契约做机器校验（`3 kept, 0 broken`）。
- 读 `apps/web/src/App.tsx` 确认表单由 `info.fields.forEach` 生成，不是硬编码 40 个 input。

### 提示词 5：单文件前端页面（按 StyleKit 模板）

```text
【目标】用 StyleKit 的 neo-brutalist-soft 模板做单文件 HTML 页面，双击可开。
【只做】只产出 1 个 .html；CSS / JS 全部内联；图标用内联 SVG。
【不做】不引 CDN、不引网络字体、不做构建步骤；不臆造模板样式（读不到就明说）。
【完成标准】① 无外部 http(s) 引用；② 导航 / 筛选 / 弹窗 / 表单 / 空状态 / Toast 全部可用；③ 键盘可达、Tab 焦点可见；④ 390 与 1366 宽不溢出。
```

**核对了什么**：
- `grep -o "https\?://" loan-risk-review-workbench.html` → 只剩 w3.org 的 SVG 命名空间，**无任何外部资源**。
- `node --check` 校验内联脚本语法 → 通过；用 jsdom 跑 22 项功能断言 → 全 PASS（含「无脚本错误」一项）。
- 逐条比对模板 `DESIGN.md` 的 Do / Don't：零圆角、2px `#1f2937` 描边、4px / 6px 硬阴影、hover 位移 2px 且阴影消失、active 位移 4px —— 确认都落地，不是「感觉像」。

### 提示词 6：验收自查（只读，不改）

```text
【目标】拿验收任务书逐条对照现有仓库，输出状态 + 证据 + 差距 + 整改计划。
【只做】只读：读 HTML、读仓库文件、跑 git log / tag 这类只读命令。
【不做】不修改、不创建、不安装、不训练、不提交。
【完成标准】每条判断都有文件路径 / 行号 / 命令输出；无法判断的单列「需人工确认」；不臆测。
```

**核对了什么**：
- AI 说「M6 解释加和缺失」，我 `grep -rn "base_value\|intercept" packages/` → 0 命中，确认属实。
- AI 说「46 个测试函数」，我 `grep` 汇总确实是 46 —— **但 `pytest` 实际只收集 35 个**：`tests/exam/` 下 11 个文件叫 `exam_*.py`，不匹配 `test_*.py` 模式，默认不进质量门。我据此把文档里的说法改为「35 passed + 11 份考卷需单独跑」，没有沿用「46」这个更漂亮的数字。
- AI 一度打算把 `reports/` 写成「已有」，我要求它 `ls reports` 自证 —— 结果为空，它改口为「缺失」。**这条最重要：不许把计划当已完成。**

## 2. 我给 AI 定的规矩（`AGENTS.md` 摘要）

| 规矩 | 为什么定它 |
|---|---|
| 唯一完成标准：`uv run python scripts/ci.py` 全绿 | 避免「测试通过了」这种无法核验的说法 |
| 不改 `tests/exam/`、`docs/modules/` 的验收行、依赖契约 | 检查项不能由被检查者修改（否则等于没有检查） |
| 不写 `type: ignore` / `noqa` / `pragma: no cover` | 静默放宽检查是最隐蔽的失分点 |
| 数据 / 模型 / 日志 / `.env` 不进 Git | 避免 d3 扣分（−5）与红线风险 |
| 同一项检查修三轮还红就停下报告 | 防止 AI 反复试错掩盖设计问题 |
| 交付贴命令与输出原文 | 聊天里说「通过了」不算证据 |

## 3. 我作为人的判断（AI 做不了的部分）

| 决定 | 为什么必须人定 | 落地 |
|---|---|---|
| 预测时点 = 放款前复审 | 决定 grade / interestRate 是「合规特征」还是「泄漏列」，AI 无法判断业务语义 | `docs/adr/001` |
| 建模截止 2017-12 | 需要看「按月违约率」曲线判断标签成熟度，不是单个统计量能自动给的 | `docs/adr/002`、`docs/data_card.md` 已知问题 1 |
| 主指标 = AP 而非准确率 | 需要理解「正例率 23% 时准确率 76.9% 是假象」 | `docs/design.md` §2.3 |
| 名额 15% | 业务人力约束，不是数据能算的 | `configs/base.yaml`、`docs/adr/003` |
| 结论写「未显著优于基线」 | AI 倾向把 +0.0115 写成「提升」，但 CI 半宽 0.033 说明不能这么讲 | `docs/model_card.md`、`docs/design.md` §2.3 |

## 4. AI 写错了、我发现了（3 个实例）

#### 实例 1：esbuild 无法启动子进程，AI 一度想「假装前端已完成」

- **写错了什么**：`npm run build` 报 `Error: spawn EPERM`（本机沙箱禁止 esbuild 起子进程）。AI 第一次回应是「前端已构建完成，产物在 `apps/web/dist`」，但我 `ls apps/web/dist` 发现目录不存在。
- **怎么发现的**：以「产物必须能被 `ls` 看到」为准逐个验证 AI 声称的文件，发现 `dist` 从未生成。
- **后来怎么防止再犯**：① `AGENTS.md` 明确「验证不了就不写」；② 改为双实现 —— 保留 React 源码 + 新增 `apps/web/static/` 零构建兜底页，在 `packages/api/app.py` 做「有 dist 用 dist，没有就用 static」的挂载逻辑；③ README 写明这条降级路径。

#### 实例 2：`ruff format .` 误格式化 `.venv` 里的第三方包

- **写错了什么**：`pyproject.toml` 的 `[tool.ruff]` 只设了 `line-length`，没设 `exclude`。AI 跑 `ruff format .` 时把 `.venv/Lib/site-packages` 下 **3387 个第三方文件**重排了，随后 `uv sync` 因文件被改而报 `拒绝访问`。
- **怎么发现的**：格式化输出出现 `3387 files reformatted`（正常项目只有几十个文件）；紧接着 `uv run` 报 import 失败（numpy 加载不到）。
- **后来怎么防止再犯**：① `[tool.ruff] exclude` 显式排除 `.venv`、`.uv-cache`、`data`、`models`、`apps/web/node_modules`、`pytest-cache-files-*`；② `.uv-cache` 与 `.ruff-cache` 进 `.gitignore`；③ 删除并重建 `.venv`；④ 质量门只跑项目内路径，不跑全盘。

#### 实例 3：异常类改名只改了一半

- **写错了什么**：为过 ruff 的 `N818`（异常名要以 Error 结尾），把 `ValidationFailed` 改成 `ValidationFailedError`。AI 改了 `predictor.py` 的定义、`app.py` 的 import 和第一个 `except`，**漏了第二处 `except`**（`predict` 与 `predict_batch` 各一处）。
- **怎么发现的**：`uv run pytest tests/service -q` → `2 failed`，报 `NameError: name 'ValidationFailed' is not defined`；再跑 `mypy` → `packages/api/predictor.py: Name "ValidationFailed" is not defined`。
- **后来怎么防止再犯**：① 改名一律用 `replace_all`，改完立刻 `grep -rn <旧名>` 要求 0 命中；② 质量门里 mypy 与 pytest 是两道独立门，任一道红都停 —— 这次正是「mypy 先红、pytest 再红」把它兜住的。

## 5. 本轮（S1）新增文档时的核对

| 新建文件 | 核对方式 |
|---|---|
| `docs/design.md` | 五问逐节对照验收任务书 M1 的四条子项；positives 数字从 `data/processed/manifest.json` 抄，不手写 |
| `docs/self-assessment.md` | 每条「验证命令」我都在本地跑过；跑不通的改成 ⏳ 待补，不写成 ✅ |
| `docs/ai-log.md` | 3 个出错实例都对应真实 commit 与真实报错文本，不编 |

## 6. 遗留与下一步

| 项 | 现状 | 计划 |
|---|---|---|
| M6 解释加和 | 只有 Top-3 因素，无基准值 | S2：`explain_row()` + 加和测试 |
| 推理 CLI | 只能走 HTTP | S2：`scripts/predict.py --input` |
| Markdown 评估报告 | 只有 `metrics.json` | S3：`reports/eval_report.md` |
| 测试读真实数据 | 2 处硬编码 `data/frozen` | S3：`skipif` 或 fixture |
| 标签体系 | `m1-topic/m2-design/m3-mvp/final` | S4：追加 `step-*` / `spec-*` |