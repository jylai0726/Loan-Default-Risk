# 贷款违约预警（Loan Default Risk）

放款前按 15% 名额输出高风险名单，供人工复审。系统分层：数据 → 模型包 → 服务 → 页面。

## 环境

- Python 3.12，包管理用 [uv](https://docs.astral.sh/uv/)（`uv --version` 应 ≥ 0.13）
- 原始数据放在 `data/raw/train.csv`（约 175 MB，**不进 Git**）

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

# 3) 起服务（默认 http://127.0.0.1:8000）
uv run python scripts/serve.py
```

## 期望输出

```
train=16000 pos=3338 | valid=4000 pos=930 | test=3000 pos=689 | holdout=1000 pos=230
content_sha256 train=... valid=... test=... holdout=...
model package -> models/serving/v20261123-160000-abc1234
AP=0.xxx AUC=0.xxx P@15%=0.xxx R@15%=0.xxx Brier=0.xxx (valid, quota=600)
GET /health -> 200 {"status":"ok"}
```

## 质量门

```bash
uv run python scripts/ci.py     # 五道全绿才算完成
```

## 目录

```
packages/{core,training,api}   # 三个包，依赖方向单向
apps/web                       # React 前端，只走 HTTP
configs/{base,features}.yaml   # 口径与字段的唯一出处
data/{raw,frozen,processed}    # 不进 Git
docs/{problem,spec,data_card,architecture,model_card}.md + adr/ + modules/
tests/{unit,contract,architecture,service,exam}
```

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
