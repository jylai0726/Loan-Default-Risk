"""冒烟测试：/health、/v1/model、/v1/predict（正常与 422）、/v1/predict/batch。

用法：uv run python scripts/smoke_api.py [--base http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from typing import Any


def call(method: str, url: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body.startswith("{") else body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        return exc.code, json.loads(body) if body.startswith("{") else body


def sample_features(fields: list[dict[str, Any]]) -> dict[str, Any]:
    features: dict[str, Any] = {}
    for f in fields:
        name = str(f["name"])
        enum = f.get("enum")
        if enum:
            features[name] = enum[0]
        elif f.get("min") is not None and f.get("max") is not None:
            features[name] = round((float(f["min"]) + float(f["max"])) / 2.0, 4)
        elif f.get("min") is not None:
            features[name] = float(f["min"]) + 1.0
        else:
            features[name] = 0
    return features


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args(argv)
    ok = True

    status, body = call("GET", args.base + "/health")
    print(f"[1] /health -> {status} {body}")
    ok &= status == 200

    status, body = call("GET", args.base + "/v1/model")
    fields = body["fields"] if status == 200 else []
    print(f"[2] /v1/model -> {status} version={body.get('version')} fields={len(fields)}")
    ok &= status == 200 and len(fields) > 0

    features = sample_features(fields)
    status, body = call("POST", args.base + "/v1/predict", {"features": features})
    print(
        "[3] /v1/predict -> "
        f"{status} score={body.get('score')} level={body.get('level')} "
        f"factors={[f['name'] for f in body.get('top_factors', [])]}"
    )
    ok &= status == 200 and 0.0 <= float(body.get("score", -1)) <= 1.0

    bad = dict(features)
    bad["loanAmnt"] = 10_000_000
    status, body = call("POST", args.base + "/v1/predict", {"features": bad})
    detail = body.get("detail") if isinstance(body, dict) else None
    print(f"[4] 越界 -> {status} detail={detail}")
    ok &= status == 422 and isinstance(detail, list) and detail[0]["field"] == "loanAmnt"

    status, body = call(
        "POST",
        args.base + "/v1/predict/batch",
        {"items": [{"features": features}, {"features": features}]},
    )
    print(f"[5] /v1/predict/batch -> {status} count={body.get('count')}")
    ok &= status == 200 and body.get("count") == 2

    print("SMOKE OK" if ok else "SMOKE FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
