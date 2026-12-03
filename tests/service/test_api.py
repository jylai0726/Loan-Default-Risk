"""服务契约：健康检查、正常预测、422 字段级错误、记录追加。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from packages.api.app import create_app


def latest_package() -> Path:
    root = Path("models/serving")
    candidates = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    if not candidates:
        pytest.skip("还没有模型包，先跑 scripts/train.py")
    return candidates[-1]


@pytest.fixture()
def client(work_tmp: Path) -> TestClient:
    app = create_app(latest_package(), work_tmp / "predictions.jsonl", batch_limit=10)
    return TestClient(app)


def sample_features(client: TestClient) -> dict[str, object]:
    fields = client.get("/v1/model").json()["fields"]
    features: dict[str, object] = {}
    for f in fields:
        if f.get("enum"):
            features[f["name"]] = f["enum"][0]
        elif f.get("min") is not None and f.get("max") is not None:
            features[f["name"]] = (float(f["min"]) + float(f["max"])) / 2
        else:
            features[f["name"]] = 0
    return features


def test_health_endpoint(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready_endpoint(client: TestClient) -> None:
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["ready"] is True


def test_predict_and_log(client: TestClient, work_tmp: Path) -> None:
    feats = sample_features(client)
    r = client.post("/v1/predict", json={"features": feats})
    assert r.status_code == 200
    body = r.json()
    assert 0.0 <= body["score"] <= 1.0
    assert body["level"] in {"低", "中", "高"}
    assert len(body["top_factors"]) == 3
    log = (work_tmp / "predictions.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(log) == 1
    assert json.loads(log[0])["model_version"] == body["model_version"]


def test_out_of_range_returns_422(client: TestClient) -> None:
    feats = sample_features(client)
    feats["loanAmnt"] = 10_000_000
    r = client.post("/v1/predict", json={"features": feats})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert detail[0]["field"] == "loanAmnt"
    assert detail[0]["reason"] == "out_of_range"


def test_missing_field_returns_422(client: TestClient) -> None:
    feats = sample_features(client)
    del feats["annualIncome"]
    r = client.post("/v1/predict", json={"features": feats})
    assert r.status_code == 422
    fields = {item["field"] for item in r.json()["detail"]}
    assert "annualIncome" in fields


def test_metrics_is_prometheus_format(client: TestClient) -> None:
    feats = sample_features(client)
    client.post("/v1/predict", json={"features": feats})
    resp = client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text
    assert "# TYPE predict_requests_total counter" in body
    assert "# TYPE predict_latency_ms_bucket histogram" in body
    assert 'predict_latency_ms_bucket{le="100.0"}' in body
    assert "# TYPE model_loaded gauge" in body
    assert "model_version_info{" in body


def test_metrics_counts_422(client: TestClient) -> None:
    feats = sample_features(client)
    feats["loanAmnt"] = 10_000_000
    client.post("/v1/predict", json={"features": feats})
    body = client.get("/metrics").text
    assert "predict_errors_total 1" in body
