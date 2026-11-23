"""决策规则：名额制阈值应让约 ratio 比例的样本入选，等级单调。"""

from __future__ import annotations

import numpy as np
from packages.core.decision import build_rule, quota_threshold


def test_quota_threshold_ratio() -> None:
    scores = np.linspace(0.0, 1.0, 10_001)
    rule = build_rule(scores, 0.15)
    selected = int((scores >= rule.threshold).sum())
    assert abs(selected / scores.size - 0.15) < 0.005


def test_levels_are_monotonic() -> None:
    scores = np.linspace(0.0, 1.0, 1000)
    rule = build_rule(scores, 0.15)
    order = {"低": 0, "中": 1, "高": 2}
    prev = -1
    for s in np.linspace(0.0, 1.0, 20):
        level = order[rule.level_for(float(s))]
        assert level >= prev
        prev = level


def test_quantile_boundary() -> None:
    assert quota_threshold(np.array([0.1, 0.2, 0.3]), 1.0) <= 0.1
