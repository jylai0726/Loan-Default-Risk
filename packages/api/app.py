"""FastAPI 应用：健康检查、单条预测、模型信息、批量接口（设计项已落地）。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse

from packages.api.logging import PredictionLog
from packages.api.predictor import Predictor, ValidationFailedError
from packages.core.model_package import load_package

USAGE_NOTICE = "仅用于贷前风险排序，不构成授信决策。"


def create_app(
    package_dir: str | Path,
    prediction_log: str | Path,
    batch_limit: int = 1000,
) -> FastAPI:
    app = FastAPI(title="贷款违约预警 API", version="1.0.0")
    package = load_package(package_dir)
    predictor = Predictor(package, PredictionLog(prediction_log))
    stats: dict[str, Any] = {
        "requests": 0,
        "errors": 0,
        "total_ms": 0.0,
        "latency_buckets": [(10.0, 0), (50.0, 0), (100.0, 0), (500.0, 0)],
    }

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/")
    def index() -> RedirectResponse:
        """根路径直接进页面，避免打开 8000 端口看到 404。"""
        return RedirectResponse(url="/app/", status_code=307)

    @app.get("/favicon.ico")
    def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/ready")
    def ready() -> JSONResponse:
        loaded = predictor.package is not None
        payload = {"ready": loaded, "model_version": package.version}
        return JSONResponse(payload, status_code=200 if loaded else 503)

    @app.get("/v1/model")
    def model_info() -> dict[str, Any]:
        return {
            "version": package.version,
            "metrics": package.metrics,
            "trained_at": package.training.get("built_at", ""),
            "data_fingerprint": package.training.get("data_fingerprint", ""),
            "fields": package.schema["columns"],
            "usage_notice": USAGE_NOTICE,
        }

    @app.post("/v1/predict")
    def predict(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            prediction = predictor.predict(payload)
        except ValidationFailedError as exc:
            stats["errors"] += 1
            raise HTTPException(status_code=422, detail=[e.to_dict() for e in exc.errors]) from exc
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            stats["requests"] += 1
            stats["total_ms"] += elapsed_ms
            stats["latency_buckets"] = [
                (bound, count + (1 if elapsed_ms <= bound else 0))
                for bound, count in stats["latency_buckets"]
            ]
        return prediction.to_dict()

    @app.post("/v1/predict/batch")
    def predict_batch(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        items = payload.get("items")
        if not isinstance(items, list) or not items:
            raise HTTPException(
                status_code=422,
                detail=[{"field": "items", "reason": "invalid", "message": "items 必须是非空数组"}],
            )
        if len(items) > batch_limit:
            raise HTTPException(
                status_code=422,
                detail=[
                    {
                        "field": "items",
                        "reason": "too_many",
                        "message": f"批量上限 {batch_limit} 条",
                        "max": batch_limit,
                    }
                ],
            )
        results: list[dict[str, Any]] = []
        for index, item in enumerate(items):
            try:
                results.append(predictor.predict(item).to_dict())
            except ValidationFailedError as exc:
                results.append({"index": index, "errors": [e.to_dict() for e in exc.errors]})
        return {"count": len(results), "results": results}

    # 优先用 Vite 构建产物；没有构建环境时退回等价的零构建页面（同一套 HTTP 契约）
    web_dir = Path("apps/web/dist")
    if not web_dir.is_dir():
        web_dir = Path("apps/web/static")
    if web_dir.is_dir():
        from fastapi.staticfiles import StaticFiles

        app.mount("/app", StaticFiles(directory=str(web_dir), html=True), name="web")

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        """Prometheus 文本格式（v0.0.4）：每个指标带 HELP / TYPE 行。"""
        req = stats["requests"]
        err = stats["errors"]
        total_ms = stats["total_ms"]
        buckets = stats["latency_buckets"]
        lines = [
            "# HELP predict_requests_total 预测请求总数（含失败）",
            "# TYPE predict_requests_total counter",
            f"predict_requests_total {req}",
            "# HELP predict_errors_total 入口校验失败的请求数（422）",
            "# TYPE predict_errors_total counter",
            f"predict_errors_total {err}",
            "# HELP predict_latency_ms_bucket 预测耗时分布（毫秒）",
            "# TYPE predict_latency_ms_bucket histogram",
        ]
        cumulative = 0
        for bound, count in buckets:
            cumulative += count
            lines.append(f'predict_latency_ms_bucket{{le="{bound}"}} {cumulative}')
        lines.append(f'predict_latency_ms_bucket{{le="+Inf"}} {req}')
        lines.append("# HELP predict_latency_ms_sum 预测耗时总和（毫秒）")
        lines.append("# TYPE predict_latency_ms_sum counter")
        lines.append(f"predict_latency_ms_sum {total_ms:.3f}")
        lines.append("# HELP predict_latency_ms_count 预测耗时样本数")
        lines.append("# TYPE predict_latency_ms_count counter")
        lines.append(f"predict_latency_ms_count {req}")
        lines.append("# HELP model_loaded 模型包是否加载成功（1=就绪）")
        lines.append("# TYPE model_loaded gauge")
        lines.append(f"model_loaded {1 if predictor.package is not None else 0}")
        lines.append("# HELP model_version_info 当前模型版本（标签携带版本号）")
        lines.append("# TYPE model_version_info gauge")
        lines.append(f'model_version_info{{version="{package.version}"}} 1')
        return "\n".join(lines) + "\n"

    return app
