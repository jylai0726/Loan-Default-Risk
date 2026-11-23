"""基线 1：规则打分。不用复杂模型也能达到的水平，模型的参照物。"""

from __future__ import annotations

import numpy as np
import pandas as pd

GRADE_RISK = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7}
FICO_MIN, FICO_MAX = 630.0, 845.0


def rule_scores(df: pd.DataFrame) -> pd.Series:
    grade = df["grade"].map(GRADE_RISK).astype(float)
    grade_risk = (grade - 1.0) / 6.0
    fico_risk = ((FICO_MAX - df["ficoRangeLow"]) / (FICO_MAX - FICO_MIN)).clip(0.0, 1.0)
    dti_risk = df["dti"].clip(lower=0.0, upper=100.0) / 100.0
    score = 0.5 * grade_risk.fillna(0.5) + 0.3 * fico_risk.fillna(0.5) + 0.2 * dti_risk.fillna(0.5)
    return pd.Series(np.asarray(score), index=df.index, name="score")
