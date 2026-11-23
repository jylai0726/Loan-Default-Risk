"""特征目录：所有字段的唯一出处。数据检查、训练、接口、前端都从它读。"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

from packages.core.errors import CatalogError

Role = Literal["feature", "derived", "split_only", "forbidden"]
DType = Literal["numeric", "ordinal", "category", "bool"]


class FieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    dtype: DType
    label_zh: str
    role: Role
    min: float | None = None
    max: float | None = None
    enum: tuple[object, ...] | None = None
    required: bool = True
    missing_policy: str = "median"
    note: str = ""
    reason: str = ""


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: int
    defaults: dict[str, object]
    fields: tuple[FieldSpec, ...]

    # ---- 查询 ----
    def by_name(self, name: str) -> FieldSpec:
        for f in self.fields:
            if f.name == name:
                return f
        raise CatalogError(f"特征目录里没有字段: {name}")

    def names(self, role: Role | None = None) -> list[str]:
        return [f.name for f in self.fields if role is None or f.role == role]

    @property
    def model_inputs(self) -> tuple[FieldSpec, ...]:
        """进模型的字段（feature + derived），按目录顺序。"""
        return tuple(f for f in self.fields if f.role in ("feature", "derived"))

    @property
    def forbidden(self) -> tuple[FieldSpec, ...]:
        return tuple(f for f in self.fields if f.role == "forbidden")

    @property
    def split_only(self) -> tuple[FieldSpec, ...]:
        return tuple(f for f in self.fields if f.role == "split_only")

    def drop(self, names: tuple[str, ...]) -> Catalog:
        """派生一个去掉指定字段的目录，用于消融对照。"""
        return Catalog(
            version=self.version,
            defaults=self.defaults,
            fields=tuple(f for f in self.fields if f.name not in names),
        )


def load_catalog(path: str | Path = "configs/features.yaml") -> Catalog:
    p = Path(path)
    if not p.is_file():
        raise CatalogError(f"特征目录不存在: {p}")
    raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    try:
        catalog = Catalog.model_validate(raw)
    except ValidationError as exc:
        raise CatalogError(f"特征目录校验失败: {exc}") from exc
    _validate(catalog)
    return catalog


def _validate(catalog: Catalog) -> None:
    seen: set[str] = set()
    for f in catalog.fields:
        if f.name in seen:
            raise CatalogError(f"特征目录字段重复: {f.name}")
        seen.add(f.name)
        if f.role == "forbidden" and not f.reason:
            raise CatalogError(f"禁用列必须写理由: {f.name}")
        if f.role == "feature" and f.min is None and f.max is None and f.enum is None:
            if f.dtype == "numeric":
                raise CatalogError(f"数值特征必须写范围或枚举: {f.name}")
    inputs = {f.name for f in catalog.model_inputs}
    overlap = inputs & {f.name for f in catalog.forbidden}
    if overlap:
        raise CatalogError(f"禁用列同时出现在模型输入: {sorted(overlap)}")
