"""指标：每个数都要能说清在哪个集合、多少名额上算的。"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def quota_counts(n: int, quota_ratio: float) -> int:
    return max(1, int(round(n * quota_ratio)))


def binary_metrics(y_true: pd.Series, scores: pd.Series, quota_ratio: float) -> dict[str, float]:
    y = np.asarray(y_true).astype(int)
    s = np.asarray(scores, dtype=float)
    k = quota_counts(len(y), quota_ratio)
    order = np.argsort(-s, kind="mergesort")[:k]
    selected = np.zeros(len(y), dtype=bool)
    selected[order] = True
    tp = int((selected & (y == 1)).sum())
    positives = int((y == 1).sum())
    return {
        "ap": float(average_precision_score(y, s)),
        "roc_auc": float(roc_auc_score(y, s)),
        "p_at_quota": float(tp / k),
        "r_at_quota": float(tp / positives) if positives else 0.0,
        "brier": float(brier_score_loss(y, np.clip(s, 0.0, 1.0))),
        "base_rate": float(y.mean()),
        "quota_n": float(k),
        "n": float(len(y)),
    }


def bootstrap_ci(
    y_true: pd.Series, scores: pd.Series, quota_ratio: float, n_boot: int = 500, seed: int = 42
) -> dict[str, list[float]]:
    rng = np.random.default_rng(seed)
    y = np.asarray(y_true).astype(int)
    s = np.asarray(scores, dtype=float)
    ap: list[float] = []
    auc: list[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].sum() == 0:
            continue
        ap.append(float(average_precision_score(y[idx], s[idx])))
        auc.append(float(roc_auc_score(y[idx], s[idx])))

    def interval(values: list[float]) -> list[float]:
        return [float(np.quantile(values, 0.025)), float(np.quantile(values, 0.975))]

    return {"ap": interval(ap), "roc_auc": interval(auc)}
