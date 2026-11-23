"""一条命令：原始数据 → 抽样/清洗/切分/冻结/指纹/manifest。

用法：uv run python scripts/prepare.py [--config configs/base.yaml]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core.config import config_sha256, load_config  # noqa: E402
from packages.core.errors import DataIntegrityError  # noqa: E402
from packages.core.features import load_catalog  # noqa: E402
from packages.training.clean import clean  # noqa: E402
from packages.training.fingerprint import canonical_bytes, sha256_file, sha256_frame  # noqa: E402
from packages.training.loaders import load_raw  # noqa: E402
from packages.training.split import month_sample, parse_dates, segment  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="构建冻结数据集与 manifest")
    p.add_argument("--config", default="configs/base.yaml")
    p.add_argument("--features", default="configs/features.yaml")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.config)
    catalog = load_catalog(args.features)
    seed = cfg.project.random_seed

    raw_path = Path(cfg.data.raw_path)
    raw_sha = sha256_file(raw_path)
    print(f"raw           : {raw_path} sha256={raw_sha[:16]}...")
    print(f"config_sha256 : {config_sha256(args.config)[:16]}...")

    df = parse_dates(load_raw(raw_path))
    print(f"raw rows      : {len(df)}")
    cleaned, ledger = clean(df)
    print(f"after clean   : {len(cleaned)} rows ({len(df) - len(cleaned)} dropped)")

    # 数据契约检查：特征目录里声明的字段必须真的存在于清洗后的表
    expected = [f.name for f in catalog.fields if f.role == "feature"]
    missing = [name for name in expected if name not in cleaned.columns]
    if missing:
        raise DataIntegrityError("清洗后缺少特征目录声明的字段: " + ", ".join(missing))

    # 建模窗口：2018 年标签未成熟，只做漂移回放
    window = segment(cleaned, cfg.data.modeling_start, cfg.data.modeling_end)
    print(f"modeling pool : {len(window)} rows, pos={int(window[cfg.label.column].sum())}")

    pools = {
        "train": segment(window, *cfg.split.train),
        "valid": segment(window, *cfg.split.valid),
        "test": segment(window, *cfg.split.test),
    }
    print(
        "pools         : "
        + " | ".join(f"{k}={len(v)}" for k, v in pools.items())
        + f" | buffer={len(segment(window, *cfg.split.buffer))}"
    )

    # 抽样：train/valid/test 各自按月分层
    targets = {
        "train": cfg.sample.train_rows,
        "valid": cfg.sample.valid_rows,
        "test": cfg.sample.test_rows,
    }
    frozen: dict[str, pd.DataFrame] = {}
    for name, pool in pools.items():
        frozen[name] = month_sample(pool, targets[name], seed)
    # 封存集：从 holdout_from 段里抽，且排除 test 的 id，保证不重叠
    holdout_pool = segment(window, *cfg.split.holdout_from)
    holdout_pool = holdout_pool.loc[~holdout_pool["id"].isin(frozen["test"]["id"])]
    frozen["holdout"] = month_sample(holdout_pool, cfg.sample.holdout_rows, seed + 1)

    columns = ["id", "issueDate", "isDefault"] + [
        c for c in cleaned.columns if c not in ("id", "issueDate", "isDefault")
    ]
    frozen_dir = Path(cfg.data.frozen_dir)
    processed_dir = Path(cfg.data.processed_dir)
    frozen_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    content: dict[str, str] = {}
    stats: dict[str, dict[str, Any]] = {}
    for name, frame in frozen.items():
        out = frame.loc[:, columns].sort_values("id", kind="mergesort")
        (frozen_dir / f"{name}.csv").write_bytes(canonical_bytes(out, columns))
        content[name] = sha256_frame(out, columns)
        d = pd.to_datetime(out["issueDate"])
        stats[name] = {
            "rows": int(len(out)),
            "positives": int(out["isDefault"].sum()),
            "positive_rate": round(float(out["isDefault"].mean()), 6),
            "date_range": [str(d.min().date()), str(d.max().date())],
            "content_sha256": content[name],
        }
        print(
            f"{name:<8}: rows={stats[name]['rows']:>5} pos={stats[name]['positives']:>4} "
            f"rate={stats[name]['positive_rate']:.4f} range={stats[name]['date_range']} "
            f"sha={content[name][:12]}..."
        )

    now = datetime.now(UTC).isoformat()
    frozen_meta = {
        "spec_version": 1,
        "generated_at": now,
        "source": {"path": str(raw_path), "sha256": raw_sha, "rows": int(len(df))},
        "seed": seed,
        "config_sha256": config_sha256(args.config),
        "features_sha256": sha256_file(args.features),
        "columns": columns,
        "tables": stats,
    }
    (frozen_dir / "FROZEN.json").write_text(
        json.dumps(frozen_meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    manifest = {
        "source_sha256": raw_sha,
        "rows": {k: v["rows"] for k, v in stats.items()},
        "positives": {k: v["positives"] for k, v in stats.items()},
        "date_range": {k: v["date_range"] for k, v in stats.items()},
        "content_sha256": content,
        "columns": columns,
        "builder": {"name": "scripts/prepare.py", "version": 1, "git_sha": _git_sha()},
        "config_sha256": config_sha256(args.config),
        "built_at": now,
    }
    (processed_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    pd.DataFrame(ledger).to_csv(processed_dir / "cleaning_ledger.csv", index=False)
    print(f"ledger        : {processed_dir / 'cleaning_ledger.csv'} ({len(ledger)} rules)")
    print(f"frozen        : {frozen_dir}  manifest: {processed_dir / 'manifest.json'}")
    print("OK prepare")
    return 0


def _git_sha() -> str:
    import subprocess

    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True, check=False
        )
        return out.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
