"""X1：注册表——新增模型只加一个文件 + 一行 import，调用方一行不改。"""

from __future__ import annotations

import packages.core.runtime_env  # noqa: F401  必须在 sklearn 之前
import packages.training.gbdt  # noqa: F401
import packages.training.pipeline  # noqa: F401
from packages.core.config import load_config
from packages.core.features import load_catalog
from packages.core.registry import available, get_model


def test_both_models_are_registered() -> None:
    names = available()
    assert "logistic_regression" in names
    assert "hist_gradient_boosting" in names


def test_get_model_returns_callable() -> None:
    for name in available():
        builder = get_model(name)
        assert callable(builder)


def test_unknown_model_raises_with_list() -> None:
    try:
        get_model("not_a_model")
    except KeyError as exc:
        message = str(exc)
        assert "not_a_model" in message
        assert "logistic_regression" in message
    else:
        raise AssertionError("应当抛 KeyError")


def test_switching_model_only_changes_config_name() -> None:
    """同一份 catalog/cfg，只换 model.type，两条 Pipeline 都能构建出来。"""
    cfg = load_config("configs/base.yaml")
    catalog = load_catalog("configs/features.yaml")
    lr = get_model("logistic_regression")(catalog=catalog, cfg=cfg)
    gbdt = get_model("hist_gradient_boosting")(catalog=catalog, cfg=cfg)
    assert lr.named_steps["clf"].__class__.__name__ == "LogisticRegression"
    assert "HistGradientBoosting" in gbdt.named_steps["clf"].__class__.__name__
    # 预处理与派生特征完全一致 —— 对比表里只差模型本身
    assert lr.named_steps["derive"].__class__ is gbdt.named_steps["derive"].__class__
