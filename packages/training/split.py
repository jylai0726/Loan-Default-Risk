"""按时间切分 + 按月分层抽样。抽样的规则全部来自配置，不写死。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SegmentWindow:
    name: str
    start: str
    end: str


def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["issueDate"] = pd.to_datetime(out["issueDate"], errors="raise")
    return out


def segment(df: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    d = pd.to_datetime(df["issueDate"])
    lo = pd.to_datetime(start + "-01")
    hi = pd.to_datetime(end + "-01") + pd.offsets.MonthEnd(0)
    return df.loc[(d >= lo) & (d <= hi)].copy()


def _allocate(counts: pd.Series, target: int) -> dict[str, int]:
    """按月份分层，按比例分配名额，余数给小数部分最大的月份。"""
    total = int(counts.sum())
    if target >= total:
        return {str(k): int(v) for k, v in counts.items()}
    ratio = target / total
    base = np.floor(counts * ratio).astype(int)
    remain = target - int(base.sum())
    frac = (counts * ratio) - base
    order = list(frac.sort_values(ascending=False).index)
    for key in order[:remain]:
        base.loc[key] += 1
    allocate = {str(k): int(min(v, int(counts.loc[k]))) for k, v in base.items()}
    diff = target - sum(allocate.values())
    i = 0
    while diff > 0 and i < len(order):
        key = order[i]
        if allocate[str(key)] < int(counts.loc[key]):
            allocate[str(key)] += 1
            diff -= 1
        i += 1
    return allocate


def month_sample(df: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """按月分层抽 n 行；同一份输入 + 同一个 seed 必须得到同一份输出。"""
    if n <= 0 or df.empty:
        return df.iloc[0:0].copy()
    months = pd.to_datetime(df["issueDate"]).dt.to_period("M").astype(str)
    counts = months.value_counts().sort_index()
    allocate = _allocate(counts, n)
    picked: list[pd.DataFrame] = []
    for month, k in allocate.items():
        sub = df.loc[months == month]
        if k <= 0:
            continue
        year, mon = month.split("-")
        rng = np.random.default_rng(seed * 1_000_000 + int(year) * 100 + int(mon))
        idx = rng.choice(sub.index.to_numpy(), size=min(k, len(sub)), replace=False)
        picked.append(sub.loc[np.sort(idx)])
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked).sort_values("id", kind="mergesort")
