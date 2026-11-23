"""测试用的临时目录：放在工作区内，避免系统临时目录的沙箱限制。"""

from __future__ import annotations

import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

BASE = Path(".test_tmp")


@pytest.fixture()
def work_tmp() -> Iterator[Path]:
    BASE.mkdir(exist_ok=True)
    path = BASE / uuid.uuid4().hex[:8]
    path.mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
