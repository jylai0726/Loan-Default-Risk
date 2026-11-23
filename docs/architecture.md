# 架构设计文档

## 1. 需求

**业务需求**：放款前按 15% 名额输出高风险名单，供人工复审；分数要能解释、能追溯、能复现。

**工程需求**：一条命令生成冻结数据、一条命令训练导出模型包、一条命令起服务；数据只在一个地方动；训练与服务不互相依赖；口径、字段、契约各有唯一出处；质量门一条命令。

## 2. 需求 → 机制对照

| 需求 | 机制 | 落在哪个模块 |
|---|---|---|
| 数字可复现 | 按月分层抽样 + 固定 seed + 内容指纹（按主键排序、统一精度） | M2 |
| 标签不被"未来信息"污染 | 时间切分 + 6 个月缓冲 + 禁用列清单 | M1/M2 |
| 口径不散落 | `configs/base.yaml` 强校验，拼错键报错 | M8 |
| 字段不散落 | `configs/features.yaml` 单一出处，派生六样东西 | M8 |
| 训练/服务同一条代码路径 | Pipeline 随模型包保存，服务只加载包 | M3/M4 |
| 错得明白 | 入口校验 + 字段级 422 + 缺列拒绝 | M5 |
| 每次调用留痕 | `predictions.jsonl` 追加写，失败不影响预测 | M5/M7 |
| 上线后知道数据变了 | PSI 固定分箱 + 2018 回放 | M7 |
| 加模型/加字段只改一处 | 注册表 + 特征目录 | M8 |
| 架构不腐化 | import-linter 三条契约 + 架构守卫测试 | M8 |

## 3. 模块图与分层

```
apps/web (React) ──HTTP──▶ packages/api ──读──▶ models/serving/v*/
                                │ 只依赖 core
                                ▼
                          packages/core  ◀── packages/training
                    （特征目录/决策/模型包/注册表）   （数据/训练/评估）
        configs/*.yaml ──▶ core        data/frozen ──▶ training
```

依赖方向铁律：`training → core`、`api → core`；`training ↛ api`、`api ↛ training`、`core ↛ 两者`。

## 4. 五份契约

| 契约 | 文件 | 字段 |
|---|---|---|
| ① manifest | `data/processed/manifest.json` | source_sha256、rows/positives/date_range/content_sha256、columns、builder、config_sha256、built_at |
| ② 运行记录 | `models/serving/v*/run_record.json` | run_id、params、data_fingerprint、metrics、artifacts、env、started_at |
| ③ 模型包 | `models/serving/v*/` | model.joblib、schema.json、decision.json、training.json、metrics.json、MANIFEST.sha256 |
| ④ OpenAPI | `/v1/model` + schema | 每字段 name/label_zh/dtype/required/min/max/enum；批量上限 1000 |
| ⑤ 预测记录 | `data/processed/predictions.jsonl` | ts、request_id、model_version、score、level、in_quota、is_control |

## 5. 目录树

```
packages/{core,training,api}   apps/web   configs   data/{raw,frozen,processed}
models/serving   scripts   tests/{unit,contract,architecture,service,exam}
docs/{problem,spec,data_card,pitfalls,architecture,model_card}.md  docs/adr  docs/modules
```

## 6. 一次预测 / 一次发布

**预测**：前端 → POST /v1/predict → 入口校验（类型/范围/枚举）→ Pipeline 派生特征 → 打分 → 决策规则出等级 → 系数贡献出 Top-3 → 追加预测记录 → 返回。校验失败在入口返回 422，不进模型。

**发布**：训练导出新目录（不覆盖旧版本）→ 校验和回读 → 发布门禁（不低于基线、输入列与特征目录一致、测试全绿）→ 服务指向新目录 → 出问题把指针指回上一版（旧包不删）。

## 7. 做了什么 / 没做什么 / 为什么

**做了**：9 模块必须实现项、4 个设计项（重建对账、多模型对比、发布门禁、状态机已写入文档）、3 个加分项（封存集、审计日志字段、bootstrap 区间＋PSI 回放）。

**没做**：Docker/K8s、多表关联、实时流、深度学习、自动授信决策、前端美观化。

**为什么**：4 周内"讲清楚判断"比"堆技术"得分高；任务书明确不考部署与模型分数；口径与契约是本项目的核心交付物。
