"""预测器：加载模型包、校验输入、打分、解释、留痕。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from packages.api.logging import PredictionLog
from packages.api.schema import FieldError, SchemaValidator
from packages.core.explain import top_factors
from packages.core.model_package import ModelPackage

USAGE_NOTICE = "仅用于贷前风险排序，不构成授信决策。"


class ValidationFailedError(Exception):
    def __init__(self, errors: list[FieldError]) -> None:
        self.errors = errors
        super().__init__("输入校验未通过")


@dataclass
class Prediction:
    request_id: str
    score: float
    level: str
    in_quota: bool
    top_factors: list[dict[str, object]]
    model_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "score": round(self.score, 6),
            "level": self.level,
            "in_quota": self.in_quota,
            "top_factors": self.top_factors,
            "model_version": self.model_version,
            "usage_notice": USAGE_NOTICE,
        }


class Predictor:
    def __init__(self, package: ModelPackage, log: PredictionLog) -> None:
        self.package = package
        self.validator = SchemaValidator(package.schema)
        self.labels = self.validator.labels()
        self.log = log

    def predict(self, payload: dict[str, Any]) -> Prediction:
        request_id = str(payload.get("request_id") or uuid.uuid4())
        features = payload.get("features")
        if not isinstance(features, dict):
            raise ValidationFailedError([FieldError("features", "missing", "缺少 features 对象")])
        frame, errors = self.validator.build(features)
        if errors:
            raise ValidationFailedError(errors)
        score = float(self.package.predict_scores(frame).iloc[0])
        rule = self.package.decision
        prediction = Prediction(
            request_id=request_id,
            score=score,
            level=rule.level_for(score),
            in_quota=rule.in_quota(score),
            top_factors=top_factors(self.package.model, self.labels, frame),
            model_version=self.package.version,
        )
        self.log.append(
            {
                "request_id": request_id,
                "model_version": prediction.model_version,
                "score": prediction.score,
                "level": prediction.level,
                "in_quota": prediction.in_quota,
                "is_control": False,
            }
        )
        return prediction
