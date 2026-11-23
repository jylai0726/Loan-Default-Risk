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
    stats = {"requests": 0, "total_ms": 0.0}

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
            raise HTTPException(status_code=422, detail=[e.to_dict() for e in exc.errors]) from exc
        finally:
            stats["requests"] += 1
            stats["total_ms"] += (time.perf_counter() - started) * 1000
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
        avg = stats["total_ms"] / stats["requests"] if stats["requests"] else 0.0
        return f"predict_requests_total {stats['requests']}\npredict_avg_latency_ms {avg:.2f}\n"

    return app
