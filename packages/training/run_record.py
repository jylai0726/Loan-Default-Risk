"""契约②：每次训练留下参数、数据指纹、指标、产物。"""

from __future__ import annotations

import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import sklearn


def build_run_record(
    params: dict[str, Any],
    data_fingerprint: str,
    metrics: dict[str, Any],
    artifacts: dict[str, str],
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "run_id": datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"),
        "params": params,
        "data_fingerprint": data_fingerprint,
        "metrics": metrics,
        "artifacts": artifacts,
        "env": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
            "sklearn": sklearn.__version__,
        },
        "started_at": datetime.now(UTC).isoformat(),
    }
    if extra:
        record.update(extra)
    return record


def write_run_record(path: str | Path, record: dict[str, Any]) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return target
