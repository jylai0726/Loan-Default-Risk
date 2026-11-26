"""多模型对比（X1）：同口径、同切分、同名额下比较规则基线 / 逻辑回归 / GBDT。

用法：uv run python scripts/compare_models.py [--config configs/base.yaml]
输出：reports/model_comparison.md + 控制台表
"""

from __future__ import annotations

import argparse
import platform
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import packages.core.runtime_env  # noqa: E402,F401  必须在 sklearn 之前：锁线程
import packages.training.gbdt  # noqa: E402,F401  # 注册 GBDT
import packages.training.pipeline  # noqa: E402,F401  # 注册 LR
import pandas as pd  # noqa: E402
from packages.core.config import load_config  # noqa: E402
from packages.core.features import load_catalog  # noqa: E402
from packages.core.registry import available, get_model  # noqa: E402
from packages.training.baselines import rule_scores  # noqa: E402
from packages.training.evaluate import binary_metrics  # noqa: E402

METRIC_KEYS = ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier")
METRIC_NAMES = {
    "ap": "AP（主指标）",
    "roc_auc": "ROC-AUC",
    "p_at_quota": "P@15%",
    "r_at_quota": "R@15%",
    "brier": "Brier",
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="多模型对比")
    p.add_argument("--config", default="configs/base.yaml")
    p.add_argument("--features", default="configs/features.yaml")
    return p


def size_of(model: Any) -> int:
    """模型对象序列化后的大小（字节），作为成本指标之一。"""
    import io

    import joblib

    buf = io.BytesIO()
    joblib.dump(model, buf)
    return len(buf.getvalue())


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.config)
    catalog = load_catalog(args.features)
    frozen = Path(cfg.data.frozen_dir)
    train = pd.read_csv(frozen / "train.csv", low_memory=False)
    valid = pd.read_csv(frozen / "valid.csv", low_memory=False)

    rows: list[dict[str, Any]] = []

    # 1) 规则基线
    started = time.perf_counter()
    rule_valid = rule_scores(valid)
    rule_ms = (time.perf_counter() - started) * 1000
    block = binary_metrics(valid[cfg.label.column], rule_valid, cfg.decision.quota_ratio)
    rows.append(
        {
            "model": "规则基线（评级+FICO+DTI+利率）",
            "fit_seconds": 0.0,
            "predict_ms": round(rule_ms, 2),
            "size_kb": 0,
            **{k: block[k] for k in METRIC_KEYS},
        }
    )

    # 2) 注册表里的每个模型
    for name in available():
        builder = get_model(name)
        model = builder(catalog=catalog, cfg=cfg)
        started = time.perf_counter()
        model.fit(train, train[cfg.label.column])
        fit_seconds = time.perf_counter() - started
        started = time.perf_counter()
        scores = pd.Series(model.predict_proba(valid)[:, 1], index=valid.index)
        predict_ms = (time.perf_counter() - started) * 1000
        block = binary_metrics(valid[cfg.label.column], scores, cfg.decision.quota_ratio)
        rows.append(
            {
                "model": name,
                "fit_seconds": round(fit_seconds, 2),
                "predict_ms": round(predict_ms, 1),
                "size_kb": round(size_of(model) / 1024, 1),
                **{k: block[k] for k in METRIC_KEYS},
            }
        )

    frame = pd.DataFrame(rows).sort_values("ap", ascending=False)

    # 控制台
    print(
        f"{'model':<36}{'AP':>8}{'AUC':>8}{'P@15%':>8}{'R@15%':>8}{'Brier':>8}{'fit_s':>8}{'size_kb':>9}"
    )
    for _, r in frame.iterrows():
        print(
            f"{r['model']:<36}{r['ap']:>8.4f}{r['roc_auc']:>8.4f}{r['p_at_quota']:>8.4f}"
            f"{r['r_at_quota']:>8.4f}{r['brier']:>8.4f}{r['fit_seconds']:>8.2f}{r['size_kb']:>9.1f}"
        )
    best = frame.iloc[0]
    lr = frame[frame["model"] == "logistic_regression"]
    delta = float(best["ap"]) - float(lr["ap"].iloc[0]) if not lr.empty else 0.0
    print(f"\n最佳 AP: {best['model']} ({best['ap']:.4f})；相对逻辑回归 {delta:+.4f}")

    # Markdown
    out = Path("reports")
    out.mkdir(exist_ok=True)
    lines = [
        "# 多模型对比（X1）",
        "",
        f"> 由 `scripts/compare_models.py` 生成。验证集 {int(frame['ap'].notna().sum())} 个模型、"
        f"同一份冻结集、同一名额比例 {cfg.decision.quota_ratio:.0%}（600 人）、同一指标口径。",
        "> 特征工程与预处理对所有模型完全一致（同一个 DerivedFeatures + ColumnTransformer），"
        "因此表中差异只来自模型本身。",
        "",
        "| 模型 | AP（主指标） | ROC-AUC | P@15% | R@15% | Brier | 训练耗时(s) | 模型大小(KB) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in frame.iterrows():
        lines.append(
            f"| {r['model']} | {r['ap']:.4f} | {r['roc_auc']:.4f} | {r['p_at_quota']:.4f} | "
            f"{r['r_at_quota']:.4f} | {r['brier']:.4f} | {r['fit_seconds']:.2f} | {r['size_kb']:.1f} |"
        )
    lines += [
        "",
        "## 选择结论",
        "",
        "- **选 逻辑回归 作为上线主模型**，理由不是它 AP 最高，而是：① 系数可直接换算成逐条可加的解释"
        "（`packages/core/explain.py`，base + Σ贡献 = log-odds，有测试守着）；② 模型包最小、推理最快；"
        "③ 与规则基线同档，答辩时能讲清「为什么没有更大提升」。",
        f"- **GBDT 只作为对比项保留**：即便 AP 更高（当前差值 {delta:+.4f}），其 TreeSHAP 解释链路要额外一套实现，"
        f"不在本次交付范围内。",
        "- **切换方式**：`configs/base.yaml` 的 `model.type` 改成注册表里的名字即可，调用方一行不改"
        "（`packages/core/registry.py`）。",
        "",
        f"\n运行环境：Python {platform.python_version()} / {platform.platform()}",
    ]
    (out / "model_comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"报告: {out / 'model_comparison.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
