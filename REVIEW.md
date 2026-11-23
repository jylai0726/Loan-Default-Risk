# REVIEW.md：审查这个仓库时看什么

## 什么样算"坏了"

- 数据：口径与 `configs/base.yaml` 对不上；没核对指纹就读数据；禁用列（`id/policyCode/n3/ficoRangeHigh`）进了模型；`issueDate` 进了特征。
- 接口：`docs/` 里已写定的契约字段被改或被删；`/v1/model` 字段与 `features.yaml` 不一致。
- 测试：考卷（`tests/exam`）被改；断言被放宽；用 mock 掩盖不会发生的异常。
- 依赖：`training` 或 `api` 互相 import；`api` 读模型包以外的训练代码。

## 怎么报

- 每条发现写文件与行号作为证据，不要凭函数名猜。
- 标 `Important`（必须修）、`Nit`（小问题，最多 3 条）、`Pre-existing`（原本就有）。
- 总结第一句写数量；没有要修的，直接说"没有要修的"。

## 跳过

- `uv.lock`、`data/` 下任何文件、`models/serving/`、前端 `node_modules/`。
