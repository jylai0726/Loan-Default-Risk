"""GBDT 模型（X1 多模型对比的第 3 个）：注册进注册表，配置里改一个名字即可切换。

刻意保持特征工程与逻辑回归完全一致（同一个 DerivedFeatures + 同一个 ColumnTransformer），
这样对比表里「模型差异」是唯一的变量，而不是预处理也换了。
"""

from __future__ import annotations

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline

import packages.core.runtime_env  # noqa: F401  必须在 sklearn 之前导入：锁线程
from packages.core.config import BaseConfig
from packages.core.features import Catalog
from packages.core.registry import register_model
from packages.training.pipeline import DerivedFeatures, build_column_transformer


@register_model("hist_gradient_boosting")
def build_gbdt(catalog: Catalog, cfg: BaseConfig) -> Pipeline:
    """HistGradientBoosting：天然处理缺失值，但仍走同一套 ColumnTransformer 以保证可对比。"""
    return Pipeline(
        [
            ("derive", DerivedFeatures()),
            ("prep", build_column_transformer(catalog, cfg.model.categorical_min_frequency)),
            (
                "clf",
                HistGradientBoostingClassifier(
                    max_iter=200,
                    learning_rate=0.08,
                    max_depth=4,
                    random_state=cfg.project.random_seed,
                ),
            ),
        ]
    )
