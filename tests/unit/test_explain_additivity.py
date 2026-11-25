"""M6 验收：解释"加得回去"——基准值 + 全部贡献 == 模型原始输出（log-odds）。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from packages.core.explain import CONTRIBUTION_UNIT, explain_all, explain_row, top_factors
from packages.core.features import load_catalog
from packages.core.model_package import load_package


def latest_package() -> Path:
    root = Path("models/serving")
    candidates = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not candidates:
        pytest.skip("还没有模型包，先跑 scripts/train.py")
    return candidates[-1]


@pytest.fixture()
def sample() -> pd.DataFrame:
    """从冻结验证集取一行，字段与训练时完全一致。"""
    path = Path("data/frozen/valid.csv")
    if not path.is_file():
        pytest.skip("缺少冻结验证集，先跑 scripts/prepare.py")
    frame = pd.read_csv(path, low_memory=False, nrows=3)
    frame["issueDate"] = pd.to_datetime(frame["issueDate"])
    return frame.iloc[[0]]


def test_additivity_holds(sample: pd.DataFrame) -> None:
    package = load_package(latest_package())
    explanation = explain_row(package.model, labels={}, row=sample, top_k=5)
    # 全量贡献可加性：base + Σ(全部字段贡献) == raw_output
    assert explanation.base_value + sum(
        explain_all(package.model, sample).values()
    ) == pytest.approx(explanation.raw_output, abs=1e-8)


def test_all_contributions_match_raw_output(sample: pd.DataFrame) -> None:
    package = load_package(latest_package())
    names, values = _matrix(package, sample)
    coef = np.asarray(package.model.named_steps["clf"].coef_)[0]
    base = float(np.asarray(package.model.named_steps["clf"].intercept_)[0])
    raw = float(base + np.dot(coef, values))
    agg = explain_all(package.model, sample)
    assert base + sum(agg.values()) == pytest.approx(raw, abs=1e-8)
    assert len(names) > 0


def test_contribution_unit_is_log_odds(sample: pd.DataFrame) -> None:
    package = load_package(latest_package())
    explanation = explain_row(package.model, labels={}, row=sample)
    assert explanation.to_dict()["contribution_unit"] == CONTRIBUTION_UNIT == "log_odds"
    # log-odds 可以为负，不应被裁剪到 [0,1]
    assert -50 < explanation.raw_output < 50


def test_top_factors_have_readable_labels(sample: pd.DataFrame) -> None:
    catalog = load_catalog("configs/features.yaml")
    labels = {f.name: f.label_zh for f in catalog.model_inputs}
    package = load_package(latest_package())
    factors = top_factors(package.model, labels, sample, k=3)
    assert len(factors) == 3
    for item in factors:
        assert item["label_zh"] and item["label_zh"] != item["name"]
        assert item["direction"] in ("升高风险", "降低风险")


def test_top_k_does_not_affect_additivity(sample: pd.DataFrame) -> None:
    package = load_package(latest_package())
    a = explain_row(package.model, {}, sample, top_k=1)
    b = explain_row(package.model, {}, sample, top_k=50)
    assert a.base_value == b.base_value
    assert a.raw_output == b.raw_output


def _matrix(package: object, row: pd.DataFrame) -> tuple[list[str], np.ndarray]:
    model = package.model  # type: ignore[attr-defined]
    prep = model.named_steps["prep"]
    derive = model.named_steps["derive"]
    matrix = prep.transform(derive.transform(row))
    return [str(n) for n in prep.get_feature_names_out()], np.asarray(matrix)[0]
