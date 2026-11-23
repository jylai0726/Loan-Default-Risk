"""注册表：新增一个模型 = 一个文件 + 一行导入，不改其他代码。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

ModelBuilder = Callable[..., Any]

_MODELS: dict[str, ModelBuilder] = {}


def register_model(name: str) -> Callable[[ModelBuilder], ModelBuilder]:
    def deco(fn: ModelBuilder) -> ModelBuilder:
        if name in _MODELS:
            raise ValueError(f"模型已注册: {name}")
        _MODELS[name] = fn
        return fn

    return deco


def get_model(name: str) -> ModelBuilder:
    if name not in _MODELS:
        raise KeyError(f"未注册的模型: {name}，已注册: {sorted(_MODELS)}")
    return _MODELS[name]


def available() -> list[str]:
    return sorted(_MODELS)
