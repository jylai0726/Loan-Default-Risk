"""原始数据加载。只读，不做任何修改。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from packages.core.errors import DataIntegrityError


def load_raw(path: str | Path) -> pd.DataFrame:
    p = Path(path)
    if not p.is_file():
        raise DataIntegrityError(f"原始数据不存在: {p}")
    df = pd.read_csv(p, low_memory=False)
    if "id" not in df.columns or "issueDate" not in df.columns:
        raise DataIntegrityError("原始数据缺少 id 或 issueDate 列")
    return df
