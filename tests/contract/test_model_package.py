"""契约③：模型包六项、校验和、缺列拒绝。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from packages.core.errors import MissingColumnsError, ModelIntegrityError
from packages.core.model_package import PACKAGE_FILES, load_package


def latest_package() -> Path:
    root = Path("models/serving")
    candidates = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not candidates:
        pytest.skip("还没有模型包，先跑 scripts/train.py")
    return candidates[-1]


def test_package_has_six_items() -> None:
    path = latest_package()
    for name in PACKAGE_FILES:
        assert (path / name).is_file()
    assert (path / "MANIFEST.sha256").is_file()


def test_load_package_and_schema() -> None:
    package = load_package(latest_package())
    schema = json.loads((package.path / "schema.json").read_text(encoding="utf-8"))
    # 输入列 = schema 里的非派生列；派生列由 Pipeline 内部计算
    expected = [c["name"] for c in schema["columns"] if c.get("role") != "derived"]
    assert package.input_columns == expected
    assert len(package.input_columns) + len(package.derived_columns) == len(schema["columns"])
    assert package.decision.quota_ratio == 0.15


def test_tampered_package_raises(work_tmp: Path) -> None:
    src = latest_package()
    dst = work_tmp / src.name
    shutil.copytree(src, dst)
    model_file = dst / "model.joblib"
    model_file.write_bytes(model_file.read_bytes() + b"tampered")
    with pytest.raises(ModelIntegrityError):
        load_package(dst)


def test_missing_column_is_rejected() -> None:
    package = load_package(latest_package())
    frame = pd.DataFrame([{c: 0 for c in package.input_columns}]).drop(
        columns=[package.input_columns[0]]
    )
    with pytest.raises(MissingColumnsError):
        package.predict_scores(frame)
