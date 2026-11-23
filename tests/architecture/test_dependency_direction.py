"""守卫：依赖方向不能反。api 不许 import training，core 不许 import 上层包。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def scan(package: str, forbidden: tuple[str, ...]) -> list[str]:
    hits: list[str] = []
    for path in (ROOT / "packages" / package).rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for name in forbidden:
            if f"import {name}" in text or f"from {name}" in text:
                hits.append(f"{path.relative_to(ROOT)}: {name}")
    return hits


def test_api_does_not_import_training() -> None:
    assert scan("api", ("packages.training",)) == []


def test_core_does_not_import_upper_layers() -> None:
    assert scan("core", ("packages.training", "packages.api")) == []


def test_training_does_not_import_api() -> None:
    assert scan("training", ("packages.api",)) == []
