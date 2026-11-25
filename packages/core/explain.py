"""单条解释：基准值 + 每个特征的贡献 + 原始输出（log-odds 空间，可加回去）。

逻辑回归是线性的，解释是精确的而非近似：
    raw_output(x)  = intercept + Σ_i coef_i · x_i(预处理后)
    base_value     = intercept（标准化空间的"平均样本"落在原点）
    contribution_i = coef_i · x_i(预处理后)

因此 base + Σ contribution **恒等于** raw_output，单位是 log-odds，不是概率。
本模块不依赖训练包（core 只能被 training/api 依赖）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

import numpy as np
import pandas as pd

CONTRIBUTION_UNIT = "log_odds"


class Contribution(TypedDict):
    name: str
    label_zh: str
    contribution: float
    direction: str


@dataclass(frozen=True)
class Explanation:
    """一条预测的完整解释。sum(contributions) + base_value == raw_output。"""

    base_value: float
    raw_output: float
    contributions: list[Contribution]

    @property
    def total_contribution(self) -> float:
        """仅对 contributions 里列出的项求和（可能被 top_k 截断）。

        全量可加性请用 explain_all()：base + Σ(全部贡献) == raw_output。
        """
        total = 0.0
        for item in self.contributions:
            total += item["contribution"]
        return total

    def to_dict(self) -> dict[str, object]:
        return {
            "base_value": round(self.base_value, 8),
            "raw_output": round(self.raw_output, 8),
            "contribution_unit": CONTRIBUTION_UNIT,
            "contributions": [dict(item) for item in self.contributions],
        }


def _source_field(transformed_name: str) -> str:
    """把 ColumnTransformer 输出列名还原成原始字段名。"""
    body = transformed_name.split("__", 1)[-1]
    if body.startswith("missingindicator_"):
        return body[len("missingindicator_") :]
    if transformed_name.startswith("cat__"):
        return body.rsplit("_", 1)[0]
    return body


def _matrix(model: Any, row: pd.DataFrame) -> tuple[list[str], np.ndarray]:
    derive = model.named_steps["derive"]
    prep = model.named_steps["prep"]
    matrix = prep.transform(derive.transform(row))
    names = [str(n) for n in prep.get_feature_names_out()]
    return names, np.asarray(matrix)[0]


def explain_all(model: Any, row: pd.DataFrame) -> dict[str, float]:
    """全部原字段的贡献（不截断，用于测试可加性）。"""
    names, values = _matrix(model, row)
    coef = np.asarray(model.named_steps["clf"].coef_)[0]
    agg: dict[str, float] = {}
    for name, value, weight in zip(names, values, coef, strict=True):
        source = _source_field(name)
        agg[source] = agg.get(source, 0.0) + float(weight * value)
    return agg


def explain_row(
    model: Any, labels: dict[str, str], row: pd.DataFrame, top_k: int = 5
) -> Explanation:
    """基准值 + 贡献（按原字段聚合，取绝对值最大的 top_k）。top_k 只影响展示，不影响可加性。"""
    names, values = _matrix(model, row)
    clf = model.named_steps["clf"]
    coef = np.asarray(clf.coef_)[0]
    base = float(np.asarray(clf.intercept_)[0])
    raw = float(base + np.dot(coef, values))

    agg: dict[str, float] = {}
    for name, value, weight in zip(names, values, coef, strict=True):
        source = _source_field(name)
        agg[source] = agg.get(source, 0.0) + float(weight * value)

    ranked = sorted(agg.items(), key=lambda kv: abs(kv[1]), reverse=True)[:top_k]
    contributions: list[Contribution] = [
        {
            "name": name,
            "label_zh": labels.get(name, name),
            "contribution": round(value, 8),
            "direction": "推高风险" if value > 0 else "拉低风险",
        }
        for name, value in ranked
    ]
    return Explanation(base_value=base, raw_output=raw, contributions=contributions)


def top_factors(
    model: Any, labels: dict[str, str], row: pd.DataFrame, k: int = 3
) -> list[dict[str, object]]:
    """前 k 个主要因素（沿用旧接口，供服务与训练自检使用）。"""
    exp = explain_row(model, labels, row, top_k=k)
    return [
        {
            "name": item["name"],
            "label_zh": item["label_zh"],
            "contribution": item["contribution"],
            "direction": "升高风险" if item["contribution"] > 0 else "降低风险",
        }
        for item in exp.contributions
    ]
