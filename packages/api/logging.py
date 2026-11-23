"""预测记录：每条追加一行；写失败只记日志，不让预测失败。"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger("predictions")


class PredictionLog:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, record: dict[str, Any]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"ts": datetime.now(UTC).isoformat(), **record}
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
        except OSError as exc:  # 记录失败不影响本次预测
            logger.warning("预测记录写入失败: %s", exc)
