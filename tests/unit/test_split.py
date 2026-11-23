"""切分与抽样：同一输入 + 同一个 seed 必须得到同一份输出。"""

from __future__ import annotations

import pandas as pd
from packages.training.split import month_sample, segment


def make_frame(months: int = 12, per_month: int = 100) -> pd.DataFrame:
    rows = []
    idx = 0
    for m in range(months):
        for _ in range(per_month):
            rows.append(
                {
                    "id": idx,
                    "issueDate": pd.Timestamp("2015-01-01") + pd.DateOffset(months=m),
                    "isDefault": idx % 2,
                }
            )
            idx += 1
    return pd.DataFrame(rows)


def test_month_sample_is_reproducible() -> None:
    df = make_frame()
    a = month_sample(df, 120, seed=42)
    b = month_sample(df, 120, seed=42)
    assert len(a) == 120
    assert list(a["id"]) == list(b["id"])


def test_month_sample_covers_every_month() -> None:
    df = make_frame()
    out = month_sample(df, 120, seed=42)
    months = pd.to_datetime(out["issueDate"]).dt.to_period("M").nunique()
    assert months == 12


def test_time_segment_boundaries() -> None:
    df = make_frame()
    seg = segment(df, "2015-03", "2015-05")
    months = pd.to_datetime(seg["issueDate"]).dt.to_period("M").astype(str).unique().tolist()
    assert months == ["2015-03", "2015-04", "2015-05"]
