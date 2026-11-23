"""指标：完美分离时 AP/AUC 必须为 1，名额人数必须对得上。"""

from __future__ import annotations

import pandas as pd
from packages.training.evaluate import binary_metrics, quota_counts


def test_perfect_separation() -> None:
    y = pd.Series([0, 0, 1, 1])
    scores = pd.Series([0.1, 0.2, 0.8, 0.9])
    m = binary_metrics(y, scores, 0.25)
    assert m["ap"] == 1.0
    assert m["roc_auc"] == 1.0
    assert m["p_at_quota"] == 1.0
    assert m["r_at_quota"] == 0.5


def test_quota_counts_rounding() -> None:
    assert quota_counts(4000, 0.15) == 600
    assert quota_counts(3000, 0.15) == 450
    assert quota_counts(10, 0.01) >= 1


def test_metrics_with_imbalanced_labels() -> None:
    y = pd.Series([0, 0, 1, 0])
    scores = pd.Series([0.1, 0.2, 0.3, 0.4])
    m = binary_metrics(y, scores, 0.25)
    assert 0.0 <= m["ap"] <= 1.0
    assert m["base_rate"] == 0.25
