"""决策规则：分数 → 等级；名额制阈值。规则必须能随模型包保存与复现。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Level:
    name: str
    min_score: float


@dataclass(frozen=True)
class DecisionRule:
    type: str
    quota_ratio: float
    threshold: float
    levels: tuple[Level, ...]

    def level_for(self, score: float) -> str:
        best = self.levels[0].name
        for lv in self.levels:
            if score >= lv.min_score:
                best = lv.name
        return best

    def in_quota(self, score: float) -> bool:
        return score >= self.threshold

    def to_dict(self) -> dict[str, object]:
        return {
            "type": self.type,
            "quota_ratio": self.quota_ratio,
            "threshold": self.threshold,
            "levels": [{"name": lv.name, "min_score": lv.min_score} for lv in self.levels],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> DecisionRule:
        levels = tuple(Level(str(item["name"]), float(item["min_score"])) for item in raw["levels"])
        return cls(
            type=str(raw["type"]),
            quota_ratio=float(raw["quota_ratio"]),
            threshold=float(raw["threshold"]),
            levels=levels,
        )


def quota_threshold(scores: np.ndarray, quota_ratio: float) -> float:
    """名额制：取分数的 (1 - ratio) 分位作为阈值。"""
    if scores.size == 0:
        raise ValueError("空分数数组无法计算名额阈值")
    ratio = min(max(quota_ratio, 0.0), 1.0)
    return float(np.quantile(scores, 1.0 - ratio))


def build_rule(scores: np.ndarray, quota_ratio: float) -> DecisionRule:
    """高等级 = 名额内；中/低 以中位数与名额阈值分档。"""
    threshold = quota_threshold(scores, quota_ratio)
    median = float(np.median(scores))
    return DecisionRule(
        type="quota",
        quota_ratio=quota_ratio,
        threshold=threshold,
        levels=(
            Level("低", 0.0),
            Level("中", min(median, threshold)),
            Level("高", threshold),
        ),
    )
