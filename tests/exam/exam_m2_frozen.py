"""考卷 M2：冻结集可复现、口径对得上。实现者只读，不准改本文件。"""

from __future__ import annotations

import json
from pathlib import Path

FROZEN = Path("data/frozen")


def test_four_tables_exist() -> None:
    for name in ("train", "valid", "test", "holdout"):
        assert (FROZEN / f"{name}.csv").is_file()


def test_sample_sizes_match_spec() -> None:
    meta = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    expected = {"train": 16000, "valid": 4000, "test": 3000, "holdout": 1000}
    for name, rows in expected.items():
        assert meta["tables"][name]["rows"] == rows


def test_time_split_has_buffer() -> None:
    meta = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    train_end = meta["tables"]["train"]["date_range"][1]
    valid_start = meta["tables"]["valid"]["date_range"][0]
    assert train_end < valid_start
    assert meta["tables"]["valid"]["date_range"][1] < meta["tables"]["test"]["date_range"][0]


def test_window_ends_2017_12() -> None:
    meta = json.loads((FROZEN / "FROZEN.json").read_text(encoding="utf-8"))
    for name in ("train", "valid", "test"):
        assert meta["tables"][name]["date_range"][1] <= "2017-12-31"
