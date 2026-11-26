"""一条命令：读冻结集 → 两条基线 + 模型 → 评估 → 决策规则 → 导出模型包。

用法：uv run python scripts/train.py [--config configs/base.yaml] [--ablation]
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import packages.training.pipeline  # noqa: E402,F401  # 注册模型：新增模型只加一个文件 + 这一行
from packages.core.config import load_config  # noqa: E402
from packages.core.decision import build_rule  # noqa: E402
from packages.core.explain import top_factors  # noqa: E402
from packages.core.features import Catalog, load_catalog  # noqa: E402
from packages.core.model_package import load_package, save_package  # noqa: E402
from packages.core.registry import get_model  # noqa: E402
from packages.training.baselines import rule_scores  # noqa: E402
from packages.training.evaluate import (  # noqa: E402
    binary_metrics,
    bootstrap_ci,
    slice_gap,
    slice_metrics,
)
from packages.training.run_record import build_run_record  # noqa: E402

DISPUTED = ("grade", "subGrade", "interestRate", "installment")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="训练并导出模型包")
    p.add_argument("--config", default="configs/base.yaml")
    p.add_argument("--features", default="configs/features.yaml")
    p.add_argument("--ablation", action="store_true", help="额外跑一次不含争议列的对照")
    p.add_argument("--version", default="")
    return p


def fit_and_evaluate(
    cfg: Any, catalog: Catalog, train: pd.DataFrame, valid: pd.DataFrame
) -> dict[str, Any]:
    builder = get_model(cfg.model.type)
    model = builder(catalog=catalog, cfg=cfg)
    started = time.time()
    model.fit(train, train[cfg.label.column])
    fit_seconds = time.time() - started
    valid_scores = pd.Series(model.predict_proba(valid)[:, 1], index=valid.index, name="score")
    metrics = binary_metrics(valid[cfg.label.column], valid_scores, cfg.decision.quota_ratio)
    metrics["fit_seconds"] = round(fit_seconds, 3)
    return {"model": model, "scores": valid_scores, "metrics": metrics}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.config)
    catalog = load_catalog(args.features)
    frozen_dir = Path(cfg.data.frozen_dir)
    meta = json.loads((frozen_dir / "FROZEN.json").read_text(encoding="utf-8"))

    train = pd.read_csv(frozen_dir / "train.csv", low_memory=False)
    valid = pd.read_csv(frozen_dir / "valid.csv", low_memory=False)
    test = pd.read_csv(frozen_dir / "test.csv", low_memory=False)
    train["issueDate"] = pd.to_datetime(train["issueDate"])
    valid["issueDate"] = pd.to_datetime(valid["issueDate"])
    test["issueDate"] = pd.to_datetime(test["issueDate"])

    result = fit_and_evaluate(cfg, catalog, train, valid)
    model, valid_scores, metrics = result["model"], result["scores"], result["metrics"]

    # 基线 1：规则打分
    rule_valid = rule_scores(valid)
    rule_metrics = binary_metrics(valid[cfg.label.column], rule_valid, cfg.decision.quota_ratio)

    # 测试集只做报告，不参与选模型/调参
    test_scores = pd.Series(model.predict_proba(test)[:, 1], index=test.index, name="score")
    test_metrics = binary_metrics(test[cfg.label.column], test_scores, cfg.decision.quota_ratio)

    rule = build_rule(np.asarray(valid_scores), cfg.decision.quota_ratio)
    ci = bootstrap_ci(valid[cfg.label.column], valid_scores, cfg.decision.quota_ratio)

    # 切片评估（X2 第二项）：按配置的维度分组，组间差距超限要能看见
    slices: dict[str, Any] = {}
    for by in cfg.slices.by:
        if by not in valid.columns:
            continue
        blocks = slice_metrics(
            valid,
            valid[cfg.label.column],
            valid_scores,
            cfg.decision.quota_ratio,
            by=by,
            min_rows=cfg.slices.min_rows,
        )
        slices[by] = {"blocks": blocks, "gap": slice_gap(blocks, "ap")}
    gaps = {k: v["gap"]["gap"] for k, v in slices.items() if v["gap"]["gap"] == v["gap"]["gap"]}
    worst = max(gaps.items(), key=lambda kv: kv[1]) if gaps else ("—", 0.0)
    print(f"slices        : {len(slices)} 维，最大 AP 组间差 {worst[0]}={worst[1]:.4f}")
    if worst[1] > cfg.slices.gap_warn:
        print(f"  ⚠ 切片差距 {worst[1]:.4f} > 警戒线 {cfg.slices.gap_warn}，需在模型卡说明")

    cols = [f.name for f in catalog.model_inputs]
    schema = {
        "version": 1,
        "columns": [
            {
                "name": f.name,
                "dtype": f.dtype,
                "label_zh": f.label_zh,
                "role": f.role,
                "required": f.required,
                "min": f.min,
                "max": f.max,
                "enum": list(f.enum) if f.enum else None,
            }
            for f in catalog.model_inputs
        ],
        "model_inputs": cols,
    }

    version = args.version or datetime.now(UTC).strftime("v%Y%m%d-%H%M%S") + "-" + _git_sha()
    training_meta = {
        "spec_version": 1,
        "contribution_unit": "log_odds",
        "deps": {
            "python": platform.python_version(),
            "scikit-learn": __import__("sklearn").__version__,
            "pandas": pd.__version__,
            "numpy": __import__("numpy").__version__,
        },
        "data_fingerprint": meta["tables"]["train"]["content_sha256"],
        "valid_fingerprint": meta["tables"]["valid"]["content_sha256"],
        "config_sha256": meta["config_sha256"],
        "features_sha256": meta["features_sha256"],
        "rows": {"train": int(len(train)), "valid": int(len(valid)), "test": int(len(test))},
        "columns": cols,
        "decision": rule.to_dict(),
    }
    metrics_bundle: dict[str, Any] = {
        "valid": metrics,
        "test": test_metrics,
        "baseline_rule_valid": rule_metrics,
        "bootstrap_ci_valid": ci,
        "quota_ratio": cfg.decision.quota_ratio,
        "note": "test 仅报告，不参与选模型；holdout 未打开",
    }
    artifacts = {"package": f"{cfg.package.serving_dir}/{version}", "model": "model.joblib"}
    record = build_run_record(
        params={
            "model_type": cfg.model.type,
            "max_iter": cfg.model.max_iter,
            "class_weight": cfg.model.class_weight,
            "categorical_min_frequency": cfg.model.categorical_min_frequency,
            "seed": cfg.project.random_seed,
        },
        data_fingerprint=training_meta["data_fingerprint"],
        metrics={"valid": metrics, "test": test_metrics},
        artifacts=artifacts,
    )
    pkg_dir = save_package(
        root=cfg.package.serving_dir,
        version=version,
        model=model,
        schema=schema,
        decision=rule,
        training=training_meta,
        metrics=metrics_bundle,
        extra={"run_record.json": record},
    )
    print(f"model package : {pkg_dir}")
    print(
        "valid  : "
        + " ".join(
            f"{k}={metrics[k]:.4f}" for k in ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier")
        )
        + f" quota_n={int(metrics['quota_n'])}"
    )
    print(
        "rule   : "
        + " ".join(
            f"{k}={rule_metrics[k]:.4f}"
            for k in ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier")
        )
    )
    print(
        "test   : "
        + " ".join(
            f"{k}={test_metrics[k]:.4f}"
            for k in ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier")
        )
        + " (report only)"
    )
    print(f"quota threshold = {rule.threshold:.4f}  levels={[lv.name for lv in rule.levels]}")

    # 单条解释自检
    sample = valid.loc[[valid.index[0]]]
    factors = top_factors(model, {f.name: f.label_zh for f in catalog.model_inputs}, sample)
    print("explain:", json.dumps(factors, ensure_ascii=False))

    if args.ablation:
        reduced = catalog.drop(DISPUTED)
        alt = fit_and_evaluate(cfg, reduced, train, valid)
        delta = alt["metrics"]["ap"] - metrics["ap"]
        print(
            f"ablation without {DISPUTED}: AP={alt['metrics']['ap']:.4f} "
            f"(delta={delta:+.4f}), AUC={alt['metrics']['roc_auc']:.4f}"
        )

    # 回读自检：校验和 + 缺列拒绝
    loaded = load_package(pkg_dir)
    print(f"reload ok     : {loaded.version}, columns={len(loaded.input_columns)}")

    # 评估报告（M5 要求：代码生成的 JSON + 一页 Markdown）
    from packages.training.report import (
        write_eval_report,
        write_global_importance,
    )

    report_path = write_eval_report(
        out_dir="reports",
        version=version,
        metrics=metrics,
        rule_metrics=rule_metrics,
        test_metrics=test_metrics,
        ci=ci,
        quota_ratio=cfg.decision.quota_ratio,
        threshold=rule.threshold,
        data_fingerprint=training_meta["data_fingerprint"],
        slices=slices,
        gap_warn=cfg.slices.gap_warn,
    )
    print(f"eval report   : {report_path}")
    importance_path = write_global_importance(
        out_dir="reports", model=model, catalog=catalog, valid=valid, label=cfg.label.column
    )
    print(f"importance    : {importance_path}")
    return 0


def _git_sha() -> str:
    import subprocess

    out = subprocess.run(
        ["git", "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=False
    )
    return out.stdout.strip() or "nogit"


if __name__ == "__main__":
    raise SystemExit(main())
