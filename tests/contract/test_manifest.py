"""契约①：manifest 与 FROZEN 的字段、行数、指纹必须互相一致。"""

from __future__ import annotations

import json
from pathlib import Path

from packages.training.fingerprint import sha256_file

FROZEN = Path("data/frozen")
PROCESSED = Path("data/processed")


def test_manifest_has_required_fields() -> None:
    manifest = json.loads((PROCESSED / "manifest.json").read_text(encoding="utf-8"))
    for key in (
        "source_sha256",
        "rows",
        "positives",
        "date_range",
        "content_sha256",
        "columns",
        "builder",
        "config_sha256",
    ):
        assert key in manifest


def test_frozen_rows_match_manifest() -> None:
    manifest = json.loads((PROCESSED / "manifest.json").read_text(encoding="utf-8"))
    frozen = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    for name in ("train", "valid", "test", "holdout"):
        assert manifest["rows"][name] == frozen["tables"][name]["rows"]
        assert manifest["positives"][name] == frozen["tables"][name]["positives"]


def test_file_hash_equals_content_hash() -> None:
    frozen = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    for name in ("train", "valid", "test", "holdout"):
        assert sha256_file(FROZEN / f"{name}.csv") == frozen["tables"][name]["content_sha256"]


def test_train_positives_at_least_one_thousand() -> None:
    frozen = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    assert frozen["tables"]["train"]["positives"] >= 1000
