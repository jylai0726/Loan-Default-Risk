"""CI 专用：生成与真实表同构的合成原始数据，让无数据的仓库也能跑通 prepare → train → 质量门。

**不用于训练真实模型，也不会覆盖真实数据**：目标文件已存在时直接退出。
约束：
- 字段集合与 `configs/features.yaml` 一致，清洗规则 C1–C6 全部可通过；
- `installment` 按等额本息精确复算，避免触发 C4 整行剔除；
- 时间落在建模窗口 2015-01 – 2017-12，标签与利率弱相关，保证模型能学到东西。

用法（仅 CI 或本地验证）：uv run python scripts/seed_ci_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROWS = 60_000
SEED = 7
RAW_PATH = Path("data/raw/train.csv")
WINDOW_START = "2015-01-01"
WINDOW_END = "2017-12-01"

NUMERIC: dict[str, tuple[float, float]] = {
    "loanAmnt": (500.0, 40000.0),
    "term": (3.0, 5.0),
    "interestRate": (5.31, 30.99),
    "annualIncome": (12000.0, 400000.0),
    "dti": (0.0, 40.0),
    "ficoRangeLow": (630.0, 845.0),
    "openAcc": (0.0, 40.0),
    "pubRec": (0.0, 5.0),
    "pubRecBankruptcies": (0.0, 3.0),
    "revolBal": (0.0, 200000.0),
    "revolUtil": (0.0, 100.0),
    "totalAcc": (2.0, 60.0),
    "delinquency_2years": (0.0, 10.0),
}

CATEGORY: dict[str, list[object]] = {
    "grade": ["A", "B", "C", "D", "E", "F", "G"],
    "subGrade": ["A1", "B2", "C3", "D4", "E5", "F1", "G2"],
    "employmentLength": ["< 1 year", "2 years", "5 years", "10+ years"],
    "homeOwnership": [0, 1, 2],
    "verificationStatus": [0, 1, 2],
    "purpose": [0, 1, 4],
    "initialListStatus": [0, 1],
    "applicationType": [0, 1],
    "regionCode": [8, 13, 14, 21, 25],
}


def build_frame(rows: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data: dict[str, np.ndarray] = {"id": np.arange(rows)}
    for name, (low, high) in NUMERIC.items():
        data[name] = rng.uniform(low, high, rows)
    # n0–n14：匿名整数特征（n3 与 n2 完全相同，用于验证 C6 删除禁用列）
    for index in range(15):
        data[f"n{index}"] = rng.integers(0, 20, rows).astype(float)
    data["n3"] = data["n2"]
    for name, values in CATEGORY.items():
        data[name] = np.asarray(
            [values[i] for i in rng.integers(0, len(values), rows)], dtype=object
        )

    frame = pd.DataFrame(data)
    # 月供按等额本息精确复算：clean.py 的 C4 复算偏差必须落在 10% 以内
    monthly_rate = frame["interestRate"] / 100.0 / 12.0
    periods = frame["term"].astype(float) * 12.0
    frame["installment"] = (
        frame["loanAmnt"] * monthly_rate / (1 - (1 + monthly_rate) ** (-periods))
    ).round(2)
    frame["ficoRangeHigh"] = frame["ficoRangeLow"] + 4.0
    frame["policyCode"] = 1.0

    risk = (frame["interestRate"] - 5.31) / 25.68 + rng.normal(0.0, 0.5, rows)
    frame["isDefault"] = (risk > np.quantile(risk, 0.78)).astype(int)

    start = pd.Timestamp(WINDOW_START)
    span = (pd.Timestamp(WINDOW_END) - start).days
    offsets = rng.integers(0, span, rows)
    frame["issueDate"] = (start + pd.to_timedelta(offsets, unit="D")).strftime("%Y-%m-%d")
    return frame


def main() -> int:
    if RAW_PATH.is_file():
        print(f"已存在 {RAW_PATH}，跳过（本脚本不覆盖真实数据）")
        return 0
    frame = build_frame(ROWS, SEED)
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RAW_PATH, index=False)
    print(
        f"synthetic raw : {RAW_PATH} rows={len(frame)} cols={len(frame.columns)} "
        f"positives={int(frame['isDefault'].sum())}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
