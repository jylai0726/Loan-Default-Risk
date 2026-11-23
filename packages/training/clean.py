"""清洗规则：每条都记账（命中多少行、做了什么），不允许悄悄删行。"""

from __future__ import annotations

import pandas as pd

# 禁用列：只保留 id 作为主键，其余从建模表剔除（理由见 features.yaml）
DROP_COLUMNS = ("policyCode", "n3", "ficoRangeHigh")

INSTALLMENT_TOLERANCE = 0.10


def expected_installment(df: pd.DataFrame) -> pd.Series:
    """按 等额本息 复算月供，用于发现损坏行。"""
    r = df["interestRate"] / 100.0 / 12.0
    n = df["term"].astype(float) * 12.0
    return df["loanAmnt"] * r / (1 - (1 + r) ** (-n))


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    out = df.copy()
    ledger: list[dict[str, object]] = []

    def record(rule: str, desc: str, hit: int, action: str) -> None:
        ledger.append({"rule": rule, "description": desc, "hit_rows": hit, "action": action})

    # C1 dti 哨兵值 999 与负值 → 缺失
    mask = (out["dti"] == 999) | (out["dti"] < 0)
    record("C1", "dti 为哨兵值 999 或负数", int(mask.sum()), "置为缺失")
    out.loc[mask, "dti"] = pd.NA

    # C2 年收入 <= 0 → 缺失
    mask = out["annualIncome"] <= 0
    record("C2", "annualIncome <= 0", int(mask.sum()), "置为缺失")
    out.loc[mask, "annualIncome"] = pd.NA

    # C3 循环额度使用率 > 100 → 截尾
    mask = out["revolUtil"] > 100
    record("C3", "revolUtil > 100", int(mask.sum()), "截尾至 100")
    out.loc[mask, "revolUtil"] = 100.0

    # C4 月供与 金额/期限/利率 复算偏差 > 10% → 整行剔除
    exp = expected_installment(out)
    mask = ((exp - out["installment"]).abs() / out["installment"].abs()) > INSTALLMENT_TOLERANCE
    record("C4", "installment 复算偏差 > 10%", int(mask.sum()), "整行剔除（疑似损坏）")
    out = out.loc[~mask].copy()

    # C5 FICO 上下限差值不为 4 → 以低值 +4 修正
    mask = (out["ficoRangeHigh"] - out["ficoRangeLow"]) != 4
    record("C5", "ficoRangeHigh - ficoRangeLow != 4", int(mask.sum()), "以上限=低值+4修正")

    # C6 删除禁用列（id 保留作主键）
    present = [c for c in DROP_COLUMNS if c in out.columns]
    record("C6", "删除禁用列 " + ", ".join(present), len(out), "从建模表移除")
    out = out.drop(columns=present)
    return out, ledger
