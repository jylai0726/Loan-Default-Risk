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


# 切片评估（X2 第二项）：按关键人群拆开看，差距超限就报错
SLICE_MIN_ROWS = 200  # 少于这个行数的切片不报告（方差过大）
SLICE_GAP_WARN = 0.10  # AP 组间差距警戒线


def slice_metrics(
    frame: pd.DataFrame,
    y_true: pd.Series,
    scores: pd.Series,
    quota_ratio: float,
    by: str,
    min_rows: int = SLICE_MIN_ROWS,
    merge_small: bool = True,
) -> list[dict[str, object]]:
    """按某一列分组算指标，返回每个切片的 sample 与指标。

    frame 用来分组，y_true/scores 与它同索引；行数不足 min_rows 的组标记 suppressed。
    """
    if by not in frame.columns:
        raise KeyError(f"切片列不存在: {by}")
    groups = frame[by].astype(str)
    if merge_small:
        counts = groups.value_counts()
        small = set(counts[counts < min_rows].index)
        if small:
            groups = groups.where(~groups.isin(small), other="其他（小样本合并）")
    out: list[dict[str, object]] = []
    for value, idx in groups.groupby(groups).groups.items():
        idx_list = list(idx)
        if len(idx_list) < min_rows:
            out.append(
                {
                    "slice": str(value),
                    "n": len(idx_list),
                    "suppressed": True,
                    "reason": f"样本数 {len(idx_list)} < {min_rows}",
                }
            )
            continue
        y = y_true.loc[idx_list]
        s = scores.loc[idx_list]
        if int(y.sum()) == 0:
            out.append(
                {
                    "slice": str(value),
                    "n": len(idx_list),
                    "suppressed": True,
                    "reason": "该切片无正例，无法算 AP/AUC",
                }
            )
            continue
        metrics = binary_metrics(y, s, quota_ratio)
        entry: dict[str, object] = {
            "slice": str(value),
            "by": by,
            "suppressed": False,
            **{key: float(val) for key, val in metrics.items()},
        }
        out.append(entry)
    return out


def slice_gap(blocks: list[dict[str, object]], metric: str = "ap") -> dict[str, float]:
    """最大组与最小组的指标差；用于判断切片是否明显不均。"""
    usable = [b for b in blocks if not b.get("suppressed")]
    if len(usable) < 2:
        return {"min": float("nan"), "max": float("nan"), "gap": float("nan")}
    values = [float(str(b[metric])) for b in usable]
    return {"min": min(values), "max": max(values), "gap": max(values) - min(values)}
