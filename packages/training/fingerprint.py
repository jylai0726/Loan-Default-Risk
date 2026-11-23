"""内容指纹：按主键排序、列序固定、统一精度后算 sha256。只比内容，不比文件字节。"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_bytes(df: pd.DataFrame, columns: list[str]) -> bytes:
    frame = df.loc[:, columns].sort_values("id", kind="mergesort")
    text = frame.to_csv(index=False, float_format="%.6f", lineterminator="\n")
    return text.encode("utf-8")


def sha256_frame(df: pd.DataFrame, columns: list[str]) -> str:
    return hashlib.sha256(canonical_bytes(df, columns)).hexdigest()
