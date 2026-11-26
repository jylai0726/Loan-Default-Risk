"""X2：切片评估——分组指标、样本不足抑制、组间差距。"""

from __future__ import annotations

import numpy as np
import pandas as pd
from packages.training.evaluate import slice_gap, slice_metrics


def make_data(n: int = 900, seed: int = 3) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame({"region": rng.choice(["华东", "华北", "华南"], n)})
    y = pd.Series((rng.random(n) < 0.25).astype(int))
    scores = pd.Series(np.clip(y * 0.5 + rng.random(n) * 0.5, 0, 1))
    return frame, y, scores


def test_slice_returns_metrics_per_group() -> None:
    frame, y, s = make_data()
    blocks = slice_metrics(frame, y, s, 0.15, by="region")
    assert len(blocks) == 3
    assert all("ap" in b for b in blocks)
    assert all(b["n"] >= 200 for b in blocks)


def test_small_slices_are_merged() -> None:
    """小样本组默认并入「其他」，避免报告被几十行「已抑制」淹没。"""
    frame, y, s = make_data()
    frame.loc[frame.index[-2:], "region"] = "稀有组"
    blocks = slice_metrics(frame, y, s, 0.15, by="region", min_rows=200)
    assert not any(b["slice"] == "稀有组" for b in blocks)
    merged = [b for b in blocks if b["slice"] == "其他（小样本合并）"]
    assert merged and merged[0]["n"] == 2


def test_merged_group_still_too_small_is_suppressed() -> None:
    frame, y, s = make_data()
    frame.loc[frame.index[-2:], "region"] = "稀有组"
    blocks = slice_metrics(frame, y, s, 0.15, by="region", min_rows=200, merge_small=False)
    rare = [b for b in blocks if b["slice"] == "稀有组"]
    assert rare and rare[0]["suppressed"] is True
    assert "样本数" in str(rare[0]["reason"])


def test_slice_without_positives_is_suppressed() -> None:
    frame, y, s = make_data()
    mask = frame["region"] == "华南"
    y = y.where(~mask, 0)
    blocks = slice_metrics(frame, y, s, 0.15, by="region")
    south = [b for b in blocks if b["slice"] == "华南"]
    assert south and south[0]["suppressed"] is True
    assert "无正例" in str(south[0]["reason"])


def test_slice_gap_is_computable() -> None:
    frame, y, s = make_data()
    blocks = slice_metrics(frame, y, s, 0.15, by="region")
    gap = slice_gap(blocks, "ap")
    assert gap["gap"] >= 0
    assert gap["max"] >= gap["min"]


def test_missing_slice_column_raises() -> None:
    frame, y, s = make_data()
    try:
        slice_metrics(frame, y, s, 0.15, by="不存在的列")
    except KeyError as exc:
        assert "不存在的列" in str(exc)
    else:
        raise AssertionError("应当抛 KeyError")
