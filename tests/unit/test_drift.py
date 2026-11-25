"""X12：漂移检测的 PSI 计算——同分布应接近 0，明显漂移应超过阈值。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SPEC = importlib.util.spec_from_file_location("monitor", Path("scripts/monitor.py"))
monitor = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(monitor)


def test_psi_near_zero_for_same_distribution() -> None:
    rng = np.random.default_rng(42)
    base = pd.Series(rng.normal(0, 1, 5000))
    same = pd.Series(rng.normal(0, 1, 5000))
    assert monitor.psi(base, same, bins=10) < 0.02


def test_psi_large_for_shifted_distribution() -> None:
    rng = np.random.default_rng(42)
    base = pd.Series(rng.normal(0, 1, 5000))
    shifted = pd.Series(rng.normal(2.0, 1, 5000))
    assert monitor.psi(base, shifted, bins=10) > 0.5


def test_psi_with_missing_values() -> None:
    rng = np.random.default_rng(7)
    base = pd.Series(rng.normal(0, 1, 1000))
    with_nan = base.copy()
    with_nan.iloc[:100] = np.nan
    value = monitor.psi(base, with_nan, bins=10)
    assert 0.0 <= value < 0.5


def test_verdict_buckets() -> None:
    assert monitor.verdict(0.05, 0.1, 0.25) == "OK"
    assert monitor.verdict(0.15, 0.1, 0.25) == "WARN"
    assert monitor.verdict(0.30, 0.1, 0.25) == "ALERT"


@pytest.mark.parametrize("bins", [5, 10, 20])
def test_psi_with_varied_bins(bins: int) -> None:
    rng = np.random.default_rng(1)
    base = pd.Series(rng.normal(0, 1, 2000))
    assert monitor.psi(base, base, bins=bins) == pytest.approx(0.0, abs=1e-6)
