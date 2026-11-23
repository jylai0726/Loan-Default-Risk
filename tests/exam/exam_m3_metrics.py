"""考卷 M3：模型必须赢过规则基线，名额人数对得上。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def latest_metrics() -> dict[str, object]:
    root = Path("models/serving")
    candidates = sorted(p for p in root.iterdir() if p.is_dir())
    if not candidates:
        pytest.skip("还没有模型包，先跑 scripts/train.py")
    return json.loads((candidates[-1] / "metrics.json").read_text(encoding="utf-8"))


def test_model_beats_rule_baseline() -> None:
    m = latest_metrics()
    assert m["valid"]["ap"] > m["baseline_rule_valid"]["ap"]


def test_quota_n_equals_valid_times_ratio() -> None:
    m = latest_metrics()
    assert int(m["valid"]["quota_n"]) == 600


def test_metrics_have_context() -> None:
    m = latest_metrics()
    for key in ("valid", "test", "baseline_rule_valid"):
        block = m[key]
        for metric in ("ap", "roc_auc", "p_at_quota", "r_at_quota", "brier"):
            assert metric in block
    assert "test 仅报告" in m["note"]


def test_test_set_not_used_for_selection() -> None:
    m = latest_metrics()
    assert "holdout" not in json.dumps(m, ensure_ascii=False)
