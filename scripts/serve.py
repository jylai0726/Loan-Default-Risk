"""一条命令起服务：加载最新模型包（或指定目录）。

用法：uv run python scripts/serve.py [--package models/serving/v...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn  # noqa: E402
from packages.api.app import create_app  # noqa: E402
from packages.core.config import load_config  # noqa: E402


def latest_package(serving_dir: str) -> Path:
    root = Path(serving_dir)
    candidates = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not candidates:
        raise SystemExit(f"没有模型包，请先运行 scripts/train.py（目录: {root}）")
    return candidates[-1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="启动预测服务")
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--package", default="")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    pkg = Path(args.package) if args.package else latest_package(cfg.package.serving_dir)
    app = create_app(pkg, cfg.service.prediction_log, cfg.service.batch_limit)
    print(f"serving {pkg} on http://{cfg.service.host}:{cfg.service.port}")
    uvicorn.run(app, host=cfg.service.host, port=cfg.service.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
