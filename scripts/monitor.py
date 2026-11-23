"""漂移检查：以训练集分位数固定分箱，算 PSI；缺失单独一箱。

用法：uv run python scripts/monitor.py [--config configs/base.yaml]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core.config import load_config  # noqa: E402


def psi(expected: pd.Series, actual: pd.Series, bins: int = 10) -> float:
    base = expected.dropna()
    if base.empty or actual.dropna().empty:
        return 0.0
    edges = np.unique(np.quantile(base, np.linspace(0, 1, bins + 1)))
    if edges.size < 3:
        return 0.0
    edges = edges.copy()
    edges[0], edges[-1] = -np.inf, np.inf

    def shares(values: pd.Series) -> np.ndarray:
        counts, _ = np.histogram(values.dropna(), bins=edges)
        share = counts / max(1, values.notna().sum())
        return np.where(share == 0, 1e-6, share)

    expected_share = shares(expected)
    actual_share = shares(actual)
    return float(np.sum((actual_share - expected_share) * np.log(actual_share / expected_share)))


def verdict(value: float, warn: float, alert: float) -> str:
    if value >= alert:
        return "ALERT"
    if value >= warn:
        return "WARN"
    return "OK"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PSI 漂移检查")
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)

    frozen = Path(cfg.data.frozen_dir)
    reference = pd.read_csv(frozen / "train.csv", low_memory=False)
    raw = pd.read_csv(
        cfg.data.raw_path,
        low_memory=False,
        usecols=["issueDate", *cfg.drift.features],
    )
    dates = pd.to_datetime(raw["issueDate"])
    online = raw.loc[
        (dates >= pd.to_datetime(cfg.data.drift_replay_start + "-01"))
        & (dates <= pd.to_datetime(cfg.data.drift_replay_end + "-01") + pd.offsets.MonthEnd(0))
    ]
    print(
        f"reference=train({len(reference)})  online={cfg.data.drift_replay_start}.."
        f"{cfg.data.drift_replay_end}({len(online)})"
    )

    report: dict[str, Any] = {
        "reference": "train",
        "online": [cfg.data.drift_replay_start, cfg.data.drift_replay_end],
        "online_rows": int(len(online)),
        "features": {},
    }
    rows: list[dict[str, object]] = []
    for name in cfg.drift.features:
        value = psi(reference[name], online[name], cfg.drift.bins)
        state = verdict(value, cfg.drift.psi_warn, cfg.drift.psi_alert)
        rows.append({"feature": name, "psi": round(value, 4), "verdict": state})
        report["features"][name] = {"psi": round(value, 4), "verdict": state}
    frame = pd.DataFrame(rows).sort_values("psi", ascending=False)
    print(frame.to_string(index=False))

    out = Path(cfg.data.processed_dir) / "drift_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    alerts = [r for r in rows if r["verdict"] != "OK"]
    print(f"drift_report: {out}  alerts={len(alerts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
