"""推理入口（M7）：加载模型包 → 校验输入 → 输出预测、决策与解释。

用法：
    uv run python scripts/predict.py --input samples/sample_application.csv
    uv run python scripts/predict.py --input samples/sample_application.csv --limit 3 --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.core.errors import DomainError  # noqa: E402
from packages.core.explain import explain_row  # noqa: E402
from packages.core.model_package import load_package  # noqa: E402

USAGE_NOTICE = "仅用于贷前风险排序，不构成授信决策。"


def latest_package(serving_dir: str | Path) -> Path:
    root = Path(serving_dir)
    candidates = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not candidates:
        raise SystemExit(f"没有模型包，请先运行 scripts/train.py（目录: {root}）")
    return candidates[-1]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="用模型包对新数据打分并解释")
    parser.add_argument("--input", required=True, help="待预测 CSV（每行一条申请）")
    parser.add_argument(
        "--package", default="", help="模型包目录，缺省取 models/serving 下最新一版"
    )
    parser.add_argument("--features", default="configs/features.yaml")
    parser.add_argument("--limit", type=int, default=0, help="只输出前 N 条（0 表示全部）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出（便于管道处理）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    package_dir = Path(args.package) if args.package else latest_package("models/serving")
    package = load_package(package_dir)

    from packages.core.features import load_catalog

    catalog = load_catalog(args.features)
    labels = {f.name: f.label_zh for f in catalog.model_inputs}

    frame = pd.read_csv(args.input, low_memory=False)
    if frame.empty:
        raise SystemExit(f"输入为空: {args.input}")
    if args.limit > 0:
        frame = frame.head(args.limit)

    try:
        scores = package.predict_scores(frame)
    except DomainError as exc:
        # 缺列/类型问题由模型包契约拦截，报错要指出具体列
        print(f"预测失败: {exc}", file=sys.stderr)
        return 2

    rule = package.decision
    records: list[dict[str, Any]] = []
    for idx in frame.index:
        score = float(scores.loc[idx])
        explanation = explain_row(package.model, labels, frame.loc[[idx]], top_k=5)
        records.append(
            {
                "row": int(idx),
                "score": round(score, 6),
                "level": rule.level_for(score),
                "in_quota": rule.in_quota(score),
                "model_version": package.version,
                "base_value": round(explanation.base_value, 6),
                "raw_output": round(explanation.raw_output, 6),
                "contribution_unit": "log_odds",
                "contributions": [dict(c) for c in explanation.contributions],
            }
        )

    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        print(f"package : {package.version}  rows={len(records)}  quota_ratio={rule.quota_ratio}")
        print(f"threshold={rule.threshold:.4f}  notice: {USAGE_NOTICE}")
        for rec in records:
            top = "、".join(
                f"{c['label_zh']}({c['direction']}{abs(c['contribution']):.3f})"
                for c in rec["contributions"][:3]
            )
            print(
                f"[{rec['row']:>3}] score={rec['score']:.4f} level={rec['level']} "
                f"in_quota={'Y' if rec['in_quota'] else 'N'} | {top}"
            )
        first = records[0]
        total = first["base_value"] + sum(c["contribution"] for c in first["contributions"])
        print(
            f"additivity check (row 0): base={first['base_value']:.6f} + "
            f"sum(contrib, top5)={total - first['base_value']:.6f} "
            f"→ {total:.6f} vs raw={first['raw_output']:.6f}（top5 之外的贡献未列出时不等，属正常）"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
