"""Pipeline：预处理与模型串成一个对象，训练和服务走同一条代码路径。"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from packages.core.config import BaseConfig
from packages.core.features import Catalog
from packages.core.registry import register_model

LOG_COLUMNS = ("annualIncome", "revolBal")


class DerivedFeatures:
    """只依赖服务端能拿到的字段，保证训练与服务一致。

    刻意不继承 sklearn 的 BaseEstimator/TransformerMixin（那两个类没有类型标注，
    会让 mypy --strict 报 "Class cannot subclass"）；sklearn Pipeline 只要求
    step 提供 fit/transform，普通类即可，且 new 一批实例也不需要 get_params。
    """

    def fit(self, X: pd.DataFrame, y: object = None) -> DerivedFeatures:
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        out = X.copy()
        income = out["annualIncome"].clip(lower=1.0)
        loan = out["loanAmnt"].clip(lower=1.0)
        term = out["term"].astype(float).clip(lower=1.0)
        out["income_to_loan"] = (income / loan).clip(0.0, 1_000_000.0)
        out["installment_to_income"] = (out["installment"] * 12.0 / income).clip(0.0, 10_000.0)
        out["loanAmnt_per_term"] = (loan / term).clip(0.0, 1_000_000.0)
        return out


def build_column_transformer(catalog: Catalog, min_frequency: float) -> ColumnTransformer:
    inputs = catalog.model_inputs
    numeric = [f.name for f in inputs if f.dtype == "numeric" and f.role == "feature"]
    derived = [f.name for f in inputs if f.role == "derived"]
    categorical = [f.name for f in inputs if f.dtype in ("category", "ordinal", "bool")]
    log_numeric = [c for c in numeric if c in LOG_COLUMNS]
    plain_numeric = [c for c in numeric if c not in log_numeric]

    def num_pipe(log: bool) -> Pipeline:
        steps: list[tuple[str, object]] = []
        if log:
            steps.append(("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")))
        steps.append(("imp", SimpleImputer(strategy="median", add_indicator=True)))
        steps.append(("sc", StandardScaler()))
        return Pipeline(steps)

    pre = ColumnTransformer(
        [
            ("num", num_pipe(False), plain_numeric),
            ("log", num_pipe(True), log_numeric),
            ("der", num_pipe(False), derived),
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        (
                            "oh",
                            OneHotEncoder(
                                handle_unknown="ignore",
                                min_frequency=min_frequency,
                                sparse_output=False,
                            ),
                        ),
                    ]
                ),
                categorical,
            ),
        ],
        remainder="drop",
    )
    pre.set_output(transform="pandas")
    return pre


@register_model("logistic_regression")
def build_logistic(catalog: Catalog, cfg: BaseConfig) -> Pipeline:
    return Pipeline(
        [
            ("derive", DerivedFeatures()),
            ("prep", build_column_transformer(catalog, cfg.model.categorical_min_frequency)),
            (
                "clf",
                LogisticRegression(
                    max_iter=cfg.model.max_iter,
                    class_weight=cfg.model.class_weight,
                    random_state=cfg.project.random_seed,
                ),
            ),
        ]
    )
