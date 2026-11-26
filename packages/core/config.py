"""配置加载与强校验：拼错键立刻报错，并给出键名。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from packages.core.errors import ConfigError


class StrictModel(BaseModel):
    """未知键一律拒绝。"""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ProjectCfg(StrictModel):
    name: str
    random_seed: int


class DataCfg(StrictModel):
    raw_path: str
    raw_sha256: str = ""
    frozen_dir: str
    processed_dir: str
    modeling_start: str
    modeling_end: str
    drift_replay_start: str
    drift_replay_end: str


class SampleCfg(StrictModel):
    total: int
    by_month: bool
    train_rows: int
    valid_rows: int
    test_rows: int
    holdout_rows: int


class SplitCfg(StrictModel):
    train: tuple[str, str]
    buffer: tuple[str, str]
    valid: tuple[str, str]
    test: tuple[str, str]
    holdout_from: tuple[str, str]


class LabelCfg(StrictModel):
    column: str
    definition: str


class DecisionCfg(StrictModel):
    type: str
    quota_ratio: float


class MetricsCfg(StrictModel):
    primary: str
    secondary: tuple[str, ...]


class ModelCfg(StrictModel):
    type: str
    max_iter: int
    class_weight: str | None
    categorical_min_frequency: float


class PackageCfg(StrictModel):
    serving_dir: str
    version_scheme: str


class ServiceCfg(StrictModel):
    host: str
    port: int
    prediction_log: str
    batch_limit: int


class SlicesCfg(StrictModel):
    by: tuple[str, ...]
    min_rows: int
    gap_warn: float


class DriftCfg(StrictModel):
    bins: int
    features: tuple[str, ...]
    psi_warn: float
    psi_alert: float


class BaseConfig(StrictModel):
    project: ProjectCfg
    data: DataCfg
    sample: SampleCfg
    split: SplitCfg
    label: LabelCfg
    decision: DecisionCfg
    metrics: MetricsCfg
    model: ModelCfg
    package: PackageCfg
    service: ServiceCfg
    slices: SlicesCfg
    drift: DriftCfg


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"配置文件不存在: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ConfigError(f"配置文件顶层必须是映射: {path}")
    return raw


def load_config(path: str | Path = "configs/base.yaml") -> BaseConfig:
    p = Path(path)
    raw = _read_yaml(p)
    try:
        return BaseConfig.model_validate(raw)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        raise ConfigError(f"配置校验失败（拼错键或类型不符）: {details}") from exc


def config_sha256(path: str | Path = "configs/base.yaml") -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
