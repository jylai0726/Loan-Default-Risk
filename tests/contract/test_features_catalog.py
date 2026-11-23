"""契约：特征目录必须能加载，禁用列必须有理由且不进模型输入。"""

from __future__ import annotations

from packages.core.features import load_catalog


def test_catalog_loads_without_duplicates() -> None:
    catalog = load_catalog("configs/features.yaml")
    names = [f.name for f in catalog.fields]
    assert len(names) == len(set(names))
    assert catalog.version == 1


def test_forbidden_columns_have_reasons() -> None:
    catalog = load_catalog("configs/features.yaml")
    forbidden = catalog.forbidden
    assert forbidden, "至少要有 4 个禁用列"
    for field in forbidden:
        assert field.reason, f"{field.name} 缺少禁用理由"


def test_forbidden_not_in_model_inputs() -> None:
    catalog = load_catalog("configs/features.yaml")
    inputs = {f.name for f in catalog.model_inputs}
    forbidden = {f.name for f in catalog.forbidden}
    assert not (inputs & forbidden)
    assert "issueDate" not in inputs


def test_at_least_ten_model_inputs() -> None:
    catalog = load_catalog("configs/features.yaml")
    assert len(catalog.model_inputs) >= 10
