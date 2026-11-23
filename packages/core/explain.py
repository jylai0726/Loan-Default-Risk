"""单条解释：逻辑回归系数 × 标准化后取值，按原字段汇总。core 不依赖训练包。"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _source_field(transformed_name: str) -> str:
    body = transformed_name.split("__", 1)[-1]
    if body.startswith("missingindicator_"):
        return body[len("missingindicator_") :]
    if transformed_name.startswith("cat__"):
        return body.rsplit("_", 1)[0]
    return body


def top_factors(
    model: Any, labels: dict[str, str], row: pd.DataFrame, k: int = 3
) -> list[dict[str, object]]:
    derive = model.named_steps["derive"]
    prep = model.named_steps["prep"]
    clf = model.named_steps["clf"]
    matrix = prep.transform(derive.transform(row))
    names = [str(n) for n in prep.get_feature_names_out()]
    values = np.asarray(matrix)[0]
    coef = np.asarray(clf.coef_)[0]
    agg: dict[str, float] = {}
    for name, value, weight in zip(names, values, coef, strict=True):
        source = _source_field(name)
        agg[source] = agg.get(source, 0.0) + float(weight * value)
    ranked = sorted(agg.items(), key=lambda kv: abs(kv[1]), reverse=True)[:k]
    return [
        {
            "name": name,
            "label_zh": labels.get(name, name),
            "contribution": round(contribution, 5),
            "direction": "升高风险" if contribution > 0 else "降低风险",
        }
        for name, contribution in ranked
    ]
