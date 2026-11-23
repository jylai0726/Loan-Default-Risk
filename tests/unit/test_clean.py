"""清洗规则：每条都要有命中行数与动作，不允许悄悄删行。"""

from __future__ import annotations

import pandas as pd
from packages.training.clean import clean


def make_frame() -> pd.DataFrame:
    base = {
        "id": [1, 2, 3, 4],
        "loanAmnt": [10000.0, 12000.0, 9000.0, 15000.0],
        "term": [3, 3, 5, 3],
        "interestRate": [10.0, 12.0, 15.0, 9.0],
        "installment": [322.67, 398.57, 214.09, 477.05],
        "annualIncome": [60000.0, 0.0, 80000.0, 70000.0],
        "dti": [15.0, 20.0, 999.0, -1.0],
        "revolUtil": [30.0, 40.0, 500.0, 50.0],
        "ficoRangeLow": [690.0, 700.0, 680.0, 720.0],
        "ficoRangeHigh": [694.0, 705.0, 684.0, 724.0],
        "policyCode": [1, 1, 1, 1],
        "n2": [1.0, 2.0, 3.0, 4.0],
        "n3": [1.0, 2.0, 3.0, 4.0],
        "isDefault": [0, 1, 0, 1],
        "issueDate": pd.to_datetime(["2015-01-01"] * 4),
    }
    return pd.DataFrame(base)


def test_clean_records_all_rules() -> None:
    out, ledger = clean(make_frame())
    rules = {row["rule"]: row for row in ledger}
    assert set(rules) >= {"C1", "C2", "C3", "C4", "C5", "C6"}
    assert rules["C1"]["hit_rows"] == 2
    assert rules["C2"]["hit_rows"] == 1
    assert rules["C3"]["hit_rows"] == 1


def test_clean_drops_forbidden_columns() -> None:
    out, _ = clean(make_frame())
    assert "policyCode" not in out.columns
    assert "n3" not in out.columns
    assert "id" in out.columns


def test_clean_drops_broken_installment_rows() -> None:
    frame = make_frame()
    frame.loc[0, "installment"] = 9999.0
    out, ledger = clean(frame)
    rules = {row["rule"]: row for row in ledger}
    assert rules["C4"]["hit_rows"] >= 1
    assert 1 not in set(out["id"])
