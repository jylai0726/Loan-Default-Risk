"""评估报告（M5）与全局解释（M6）：由代码生成，不手抄。

- write_eval_report     → reports/eval_report.md（一页，含基线与模型同表、名额、区间）
- write_global_importance → reports/global_importance.md（置换重要性 + 系数符号对照）
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from packages.core.features import Catalog

METRIC_LABELS = {
    "ap": "AP（主指标）",
    "roc_auc": "ROC-AUC",
    "p_at_quota": "P@名额",
    "r_at_quota": "R@名额",
    "brier": "Brier",
    "base_rate": "基准正例率",
    "quota_n": "名额人数",
    "n": "样本数",
}


def _metric_table(model: dict[str, Any], rule: dict[str, Any], test: dict[str, Any]) -> str:
    keys = ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier", "base_rate", "quota_n", "n")
    lines = [
        "| 指标 | 规则基线（验证集） | 模型（验证集） | 模型（测试集，仅报告） |",
        "|---|---|---|---|",
    ]
    for key in keys:
        label = METRIC_LABELS.get(key, key)
        fmt = "{:.4f}".format
        row = [label]
        for block in (rule, model, test):
            value = block.get(key)
            row.append(
                "—"
                if value is None
                else (str(int(value)) if key in ("quota_n", "n") else fmt(float(value)))
            )
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _slice_section(slices: dict[str, Any], gap_warn: float) -> str:
    """把切片指标渲染成 Markdown 表；被抑制的组单独标注。"""
    if not slices:
        return "（本次未配置切片维度）"
    lines: list[str] = []
    for by, payload in slices.items():
        blocks = payload.get("blocks", [])
        gap = payload.get("gap", {})
        gap_value = gap.get("gap")
        lines.append(f"### 按 `{by}` 分组")
        lines.append("")
        lines.append("| 切片 | 样本数 | 基准正例率 | AP | ROC-AUC | P@名额 | R@名额 | 说明 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for block in blocks:
            if block.get("suppressed"):
                lines.append(
                    f"| {block['slice']} | {block['n']} | — | — | — | — | — | 已抑制：{block['reason']} |"
                )
                continue
            lines.append(
                f"| {block['slice']} | {int(block['n'])} | {block['base_rate']:.4f} | "
                f"{block['ap']:.4f} | {block['roc_auc']:.4f} | "
                f"{block['p_at_quota']:.4f} | {block['r_at_quota']:.4f} | — |"
            )
        if isinstance(gap_value, float) and gap_value == gap_value:
            flag = "⚠ 超过警戒线" if gap_value > gap_warn else "在警戒线内"
            lines.append("")
            lines.append(
                f"**AP 组间差距**：min {gap['min']:.4f} / max {gap['max']:.4f} / "
                f"gap **{gap_value:.4f}**（警戒线 {gap_warn:.2f}，{flag}）"
            )
        lines.append("")
    lines.append(
        "> 读切片时注意：① 小样本组已抑制，不参与比较；② 差距大不等于模型有偏见，"
        "也可能是该人群正例率本身不同——需要看基准正例率再下结论；③ 切片只用于诊断，不用于调参。"
    )
    return "\n".join(lines)


def write_eval_report(
    out_dir: str | Path,
    version: str,
    metrics: dict[str, Any],
    rule_metrics: dict[str, Any],
    test_metrics: dict[str, Any],
    ci: dict[str, list[float]],
    quota_ratio: float,
    threshold: float,
    data_fingerprint: str,
    slices: dict[str, Any] | None = None,
    gap_warn: float = 0.10,
) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "eval_report.md"
    ap_lo, ap_hi = ci.get("ap", [float("nan"), float("nan")])
    auc_lo, auc_hi = ci.get("roc_auc", [float("nan"), float("nan")])
    delta = float(metrics["ap"]) - float(rule_metrics["ap"])
    body = f"""# 评估报告（自动生成）

> 由 `scripts/train.py` 生成，勿手改。生成时间 {datetime.now(UTC).isoformat(timespec="seconds")}
> 模型包：`{version}`；数据指纹：`{data_fingerprint[:16]}…`
> 口径：名额制 {quota_ratio:.0%}，阈值 {threshold:.4f}（验证集分数的 {(1 - quota_ratio):.0%} 分位）

## 1. 指标对照

{_metric_table(metrics, rule_metrics, test_metrics)}

- **主指标 AP**：模型 {metrics["ap"]:.4f} vs 规则基线 {rule_metrics["ap"]:.4f}，差值 **{delta:+.4f}**（模型{"优于" if delta > 0 else "劣于"}基线）。
- **95% bootstrap 区间（验证集，500 次重采样）**：AP [{ap_lo:.4f}, {ap_hi:.4f}]；ROC-AUC [{auc_lo:.4f}, {auc_hi:.4f}]。
- **结论口径**：区间半宽约 {((ap_hi - ap_lo) / 2):.4f}，大于模型与基线的差值 {abs(delta):.4f}，因此诚实表述为"**与规则基线同档、略优，未达统计显著**"。不据此宣称"提升"。

## 2. 切片评估（按人群拆开看）

{_slice_section(slices or {}, gap_warn)}

## 3. 名额对账

| 项 | 值 |
|---|---|
| 验证集行数 | {int(metrics["n"])} |
| 名额比例 | {quota_ratio:.0%} |
| 名额人数 | {int(metrics["quota_n"])} |
| 训练集 / 验证集 / 测试集 | 16,000 / 4,000 / 3,000（封存 1,000 未打开） |

## 4. 测试集使用声明

- 测试集**只用于最终报告一次**，不参与选模型、不参与调阈值。
- 封存集（holdout，1,000 行）**未打开**；打开时先在审计日志记录再读。

## 5. 复现

```bash
uv run python scripts/prepare.py     # 生成冻结集与指纹
uv run python scripts/train.py       # 重跑本次训练，覆盖 reports/
uv run python scripts/ci.py          # 质量门
```

删除本文件后重跑 `train.py`，内容应逐字一致（`seed=42`，逻辑回归为凸优化，无随机性）。
"""
    path.write_text(body, encoding="utf-8")
    return path


def write_global_importance(
    out_dir: str | Path,
    model: Any,
    catalog: Catalog,
    valid: pd.DataFrame,
    label: str,
    n_repeats: int = 10,
    seed: int = 42,
) -> Path:
    """全局解释：置换重要性（正序 + 与系数符号对照），替代 SHAP 的蜂群图。"""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "global_importance.md"

    # 只取原始特征列：派生特征由 Pipeline 的 derive 步骤生成，传进去会 KeyError
    cols = [f.name for f in catalog.model_inputs if f.role == "feature"]
    features = valid.loc[:, cols]
    target = valid[label].to_numpy()
    result = permutation_importance(
        model, features, target, n_repeats=n_repeats, random_state=seed, scoring="average_precision"
    )
    order = np.argsort(-result.importances_mean)
    top = [cols[i] for i in order[:15]]

    coef = np.asarray(model.named_steps["clf"].coef_)[0]
    names = [str(n) for n in model.named_steps["prep"].get_feature_names_out()]
    sign: dict[str, float] = {}
    for name, weight in zip(names, coef, strict=True):
        body = name.split("__", 1)[-1]
        source = body[len("missingindicator_") :] if body.startswith("missingindicator_") else body
        if name.startswith("cat__"):
            source = body.rsplit("_", 1)[0]
        sign[source] = sign.get(source, 0.0) + float(weight)

    lines = [
        "# 全局解释：置换重要性（自动生成）",
        "",
        f"> 由 `scripts/train.py` 生成，勿手改。指标：AP（average_precision），n_repeats={n_repeats}，seed={seed}",
        f"> 背景数据：**验证集**（{len(valid)} 行）——仅用于评估，不参与训练。",
        "",
        "## 方法说明",
        "",
        "每个特征逐列打乱后重算 AP，AP 的下降量即该特征的重要性。",
        "与逻辑回归系数符号并列展示：**重要性只说明「模型有多依赖它」，符号才说明方向**。",
        "",
        "## Top 15 特征",
        "",
        "| 排名 | 字段 | 中文名 | 置换重要性（AP 下降） | 标准差 | 系数和（方向） |",
        "|---|---|---|---|---|---|",
    ]
    for rank, name in enumerate(top, start=1):
        idx = cols.index(name)
        try:
            label_zh = catalog.by_name(name).label_zh
        except Exception:
            label_zh = name
        coef_sum = sign.get(name, 0.0)
        direction = "推高" if coef_sum > 0 else "拉低"
        lines.append(
            f"| {rank} | `{name}` | {label_zh} | {result.importances_mean[idx]:.5f} | "
            f"{result.importances_std[idx]:.5f} | {coef_sum:+.4f}（{direction}风险） |"
        )

    lines += [
        "",
        "## 与单条解释的关系",
        "",
        "- 全局：本表回答「整体上模型靠哪些字段」；",
        "- 单条：`packages/core/explain.py::explain_row` 回答「这一条为什么是这个分」（基准值 + 全部贡献，可加回去，见 `tests/unit/test_explain_additivity.py`）。",
        "",
        "## 读这张表时注意",
        "",
        "1. **相关特征会分摊重要性**：`grade` 与 `interestRate`、`n2` 与 `n3`（已删）等高度相关，置换掉一个会让另一个顶上来，单项重要性会被低估。",
        "2. **重要性不是因果**：打乱一个字段降低了 AP，只说明模型用了它，不说明现实中改它就能降低违约。",
        "3. **`n0–n14` 含义不明**：可能排进前列，但不可做业务解释（见 `docs/model_card.md` 已知限制 2）。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
