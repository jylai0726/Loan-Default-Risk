# AGENTS.md：给编程智能体（和新同事）的项目规矩

> 只写每次开工都要知道的事。多步骤流程写成技能（`.agents/skills/`），模块细节写进模块卡（`docs/modules/`）。

## 一、这是什么项目

贷款违约预警（天池·贷款违约预测，80 万行 → 抽样 2.4 万行）。技术负责人视角：**口径可复述、数字可复现、判断有记录**。

三个包，依赖方向单向：

- `packages/core`：特征目录读取、决策规则、模型包契约、注册表。**不依赖任何其他包。**
- `packages/training`：数据、清洗、标签、切分、训练、评估。**只能依赖 core。**
- `packages/api`：FastAPI 应用、预测器、预测记录。**只能依赖 core，绝不 import training。**
- `apps/web`：React 前端，**只通过 HTTP 调 api**。

## 二、怎么算完成

- 唯一标准：`uv run python scripts/ci.py` **全绿**（ruff format --check → ruff check → mypy → lint-imports → pytest）。
- 跑质量门前先 `uv run ruff format .` 和 `uv run ruff check --fix .`。
- 交付时贴出命令和输出原文；验证不了就不写。

## 三、绝对不要做

1. 不改 `tests/exam/`（考卷人维护、实现者只读）、`docs/modules/` 的验收行、依赖方向契约；觉得有问题，停下来说明。
2. 不删除、不放宽已有断言；不写 `type: ignore`、`noqa`、`pragma: no cover`。
3. 不加设计卡上没有的公开名字（别名、兼容层、预留函数、TODO）。
4. 不把数据（`data/raw`、`data/processed`）、模型包（`models/serving`）、日志、`.env` 提交进 Git。
5. 不在训练/评估里使用 `issueDate` 作为特征（它只用于切分与派生）；不用 test/holdout 调参。

## 四、怎么干活

1. 开工先读：本文件、这一步的模块卡（`docs/modules/`）、这一步的考卷（`tests/exam/`）、`docs/spec.md`。
2. 先跑一次考卷，说清哪些红、为什么红，列出不超过 20 行的计划，等人确认再动手。
3. 每改一轮：考卷 → 格式化 → 质量门。
4. 同一项检查修了三轮还红，停下来报告：贴失败输出和试过的办法。要改范围以外的文件，也先停下。
5. 交付顺序：改了哪些文件；`git status --short` 与 `git diff --stat` 原文；考卷与质量门最后几行原文。

## 五、仓库约定

- 口径数字只在 `configs/base.yaml`；字段定义只在 `configs/features.yaml`；两者都有强校验，拼错键必须报错。
- 配置与字段的读取统一走 `packages/core`，其他包不直接 `yaml.safe_load`。
- 测试分五处：`tests/unit`、`tests/contract`、`tests/architecture`、`tests/service`、`tests/exam`。
- 数据指纹算法固定：按主键升序、列序固定、`float_format="%.6f"`、行尾 `\n`。
- 依赖用 `uv add`；锁文件 `uv.lock` 进 Git。
- 文档与代码同一个提交；改口径必须同时更新 `docs/spec.md` 与 ADR。

## 六、各阶段追加的规则

（每一步做完在这里追加这一步留下的规矩，不提前写后面步骤的规则。）
