"""模型包：模型 + 输入列 + 决策规则 + 训练来源 + 指标 + 校验和。

服务只认这个契约；包被改过就报错，缺列就拒绝预测。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from packages.core.decision import DecisionRule
from packages.core.errors import MissingColumnsError, ModelIntegrityError

PACKAGE_FILES = (
    "model.joblib",
    "schema.json",
    "decision.json",
    "training.json",
    "metrics.json",
)
MANIFEST = "MANIFEST.sha256"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class ModelPackage:
    path: Path
    version: str
    model: Any
    schema: dict[str, Any]
    decision: DecisionRule
    training: dict[str, Any]
    metrics: dict[str, Any]

    @property
    def input_columns(self) -> list[str]:
        """真正需要外部传入的列。派生特征由 Pipeline 内部计算，不算输入。"""
        return [str(c["name"]) for c in self.schema["columns"] if c.get("role") != "derived"]

    @property
    def derived_columns(self) -> list[str]:
        return [str(c["name"]) for c in self.schema["columns"] if c.get("role") == "derived"]

    def predict_scores(self, frame: pd.DataFrame) -> pd.Series:
        missing = [c for c in self.input_columns if c not in frame.columns]
        if missing:
            raise MissingColumnsError(missing)
        proba = self.model.predict_proba(frame.loc[:, self.input_columns])
        return pd.Series(proba[:, 1], index=frame.index, name="score")


def save_package(
    root: str | Path,
    version: str,
    model: Any,
    schema: dict[str, Any],
    decision: DecisionRule,
    training: dict[str, Any],
    metrics: dict[str, Any],
    extra: dict[str, Any] | None = None,
) -> Path:
    target = Path(root) / version
    if target.exists():
        raise ModelIntegrityError(f"模型包目录已存在，不覆盖旧版本: {target}")
    target.mkdir(parents=True)
    joblib.dump(model, target / "model.joblib")
    (target / "schema.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2), "utf-8")
    (target / "decision.json").write_text(
        json.dumps(decision.to_dict(), ensure_ascii=False, indent=2), "utf-8"
    )
    (target / "training.json").write_text(
        json.dumps(training, ensure_ascii=False, indent=2), "utf-8"
    )
    (target / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), "utf-8")
    for name, payload in (extra or {}).items():
        (target / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), "utf-8")
    manifest = {
        path.name: _sha256(path)
        for path in sorted(target.iterdir())
        if path.is_file() and path.name != MANIFEST
    }
    (target / MANIFEST).write_text(json.dumps(manifest, indent=2), "utf-8")
    return target


def load_package(path: str | Path) -> ModelPackage:
    root = Path(path)
    if not root.is_dir():
        raise ModelIntegrityError(f"模型包目录不存在: {root}")
    manifest_path = root / MANIFEST
    if not manifest_path.is_file():
        raise ModelIntegrityError(f"模型包缺少校验和文件: {manifest_path}")
    expected: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name in PACKAGE_FILES:
        if not (root / name).is_file():
            raise ModelIntegrityError(f"模型包缺少文件: {name}")
    for name, digest in expected.items():
        f = root / name
        if not f.is_file():
            raise ModelIntegrityError(f"模型包缺少文件: {name}")
        if _sha256(f) != digest:
            raise ModelIntegrityError(f"模型包文件被修改: {name}")
    return ModelPackage(
        path=root,
        version=root.name,
        model=joblib.load(root / "model.joblib"),
        schema=json.loads((root / "schema.json").read_text(encoding="utf-8")),
        decision=DecisionRule.from_dict(
            json.loads((root / "decision.json").read_text(encoding="utf-8"))
        ),
        training=json.loads((root / "training.json").read_text(encoding="utf-8")),
        metrics=json.loads((root / "metrics.json").read_text(encoding="utf-8")),
    )
