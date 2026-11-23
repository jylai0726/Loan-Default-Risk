"""考卷 M5：接口字段说明完整、服务只读模型包。该文件由人维护，实现者只读。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from packages.core.model_package import load_package


def latest_package() -> Path:
    root = Path("models/serving")
    candidates = sorted(p for p in root.iterdir() if p.is_dir())
    if not candidates:
        pytest.skip("还没有模型包，先跑 scripts/train.py")
    return candidates[-1]


def test_fields_have_labels_and_types() -> None:
    schema = json.loads((latest_package() / "schema.json").read_text(encoding="utf-8"))
    for col in schema["columns"]:
        assert col["label_zh"]
        assert col["dtype"] in ("numeric", "ordinal", "category", "bool")
        if col["dtype"] == "numeric":
            assert col["min"] is not None and col["max"] is not None


def test_decision_rule_saved_with_package() -> None:
    package = load_package(latest_package())
    assert package.decision.type == "quota"
    assert package.decision.threshold > 0
    assert any(lv.name == "高" for lv in package.decision.levels)


def test_api_does_not_import_training_package() -> None:
    text = Path("packages/api/predictor.py").read_text(encoding="utf-8")
    assert "packages.training" not in text
