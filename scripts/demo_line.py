"""8 步演示线：从原始数据到页面出分，一条命令走通（答辩用）。

1 prepare → 2 train → 3 起服务 → 4 单条预测 → 5 越界 422
6 预测记录 → 7 PSI 漂移 → 8 质量门
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
BASE = "http://127.0.0.1:8000"
passed: list[str] = []
failed: list[str] = []


def report(step: str, ok: bool, detail: str = "") -> None:
    (passed if ok else failed).append(step)
    print(f"[{'PASS' if ok else 'FAIL'}] {step} {detail}")


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def http(method: str, path: str, payload: dict[str, object] | None = None) -> tuple[int, object]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body)
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def wait_health(timeout: float = 40.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            status, _ = http("GET", "/health")
            if status == 200:
                return True
        except OSError:
            pass
        time.sleep(1.0)
    return False


def main() -> int:
    # 1 数据
    prep = run([PY, "scripts/prepare.py"])
    ok = prep.returncode == 0
    fingerprint = ""
    frozen = ROOT / "data/frozen/FROZEN.json"
    if frozen.is_file():
        fingerprint = json.loads(frozen.read_text(encoding="utf-8"))["tables"]["train"][
            "content_sha256"
        ]
    report("1 prepare", ok, f"train fingerprint={fingerprint[:12]}...")

    # 2 训练
    train = run([PY, "scripts/train.py"])
    report(
        "2 train",
        train.returncode == 0,
        train.stdout.strip().splitlines()[-1] if train.stdout else "",
    )

    # 3 起服务
    proc = subprocess.Popen(
        [PY, "scripts/serve.py"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    up = wait_health()
    report("3 serve", up, BASE)

    try:
        # 4 单条预测
        status, info = http("GET", "/v1/model")
        fields = info["fields"]  # type: ignore[index]
        features: dict[str, object] = {}
        for f in fields:
            if f.get("enum"):
                features[f["name"]] = f["enum"][0]
            elif f.get("min") is not None and f.get("max") is not None:
                features[f["name"]] = (float(f["min"]) + float(f["max"])) / 2
            else:
                features[f["name"]] = 0
        status, body = http("POST", "/v1/predict", {"features": features})
        prediction = body if isinstance(body, dict) else {}
        report(
            "4 predict",
            status == 200,
            f"score={prediction.get('score')} level={prediction.get('level')}",
        )

        # 5 越界 422
        bad = dict(features)
        bad["loanAmnt"] = 10_000_000
        status, body = http("POST", "/v1/predict", {"features": bad})
        detail = body.get("detail") if isinstance(body, dict) else None
        report(
            "5 422",
            status == 422 and isinstance(detail, list) and detail[0]["field"] == "loanAmnt",
            str(detail),
        )

        # 6 预测记录
        log = ROOT / "data/processed/predictions.jsonl"
        lines = log.read_text(encoding="utf-8").strip().splitlines() if log.is_file() else []
        report("6 prediction log", len(lines) >= 2, f"lines={len(lines)}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    # 7 PSI
    mon = run([PY, "scripts/monitor.py"])
    alert = "ALERT" in mon.stdout
    report("7 psi monitor", mon.returncode == 0 and alert, "2018 回放应有 ALERT")

    # 8 质量门
    ci = run([PY, "scripts/ci.py"])
    report(
        "8 quality gate",
        ci.returncode == 0,
        ci.stdout.strip().splitlines()[-1] if ci.stdout else "",
    )

    print(f"SUMMARY pass={len(passed)} fail={len(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
