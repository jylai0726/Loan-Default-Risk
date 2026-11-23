"""入口校验：缺字段、类型错、越界都返回字段级错误，不进入模型。"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dc_field
from typing import Any

import pandas as pd


@dataclass
class FieldError:
    field: str
    reason: str
    message: str
    extra: dict[str, Any] = dc_field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "field": self.field,
            "reason": self.reason,
            "message": self.message,
        }
        payload.update(self.extra)
        return payload


class SchemaValidator:
    def __init__(self, schema: dict[str, Any]) -> None:
        self.columns: list[dict[str, Any]] = list(schema["columns"])
        self.by_name = {str(c["name"]): c for c in self.columns}

    @property
    def names(self) -> list[str]:
        return list(self.by_name)

    def labels(self) -> dict[str, str]:
        return {name: str(col.get("label_zh", name)) for name, col in self.by_name.items()}

    def build(self, features: dict[str, Any]) -> tuple[pd.DataFrame, list[FieldError]]:
        errors: list[FieldError] = []
        unknown = sorted(set(features) - set(self.by_name))
        for name in unknown:
            errors.append(FieldError(name, "unknown_field", f"未知字段: {name}"))
        row: dict[str, Any] = {}
        for name, col in self.by_name.items():
            if col.get("required", True) and name not in features:
                errors.append(
                    FieldError(name, "missing", f"缺少必填字段: {col.get('label_zh', name)}")
                )
                continue
            if name not in features:
                row[name] = None
                continue
            value = features[name]
            if value is None:
                row[name] = None
                continue
            numeric = col.get("dtype") == "numeric"
            if numeric:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    errors.append(FieldError(name, "type", f"{name} 必须是数值"))
                    continue
                value = float(value)
                lo, hi = col.get("min"), col.get("max")
                if lo is not None and value < float(lo):
                    errors.append(
                        FieldError(
                            name, "out_of_range", f"{name} 不能小于 {lo}", {"range": [lo, hi]}
                        )
                    )
                    continue
                if hi is not None and value > float(hi):
                    errors.append(
                        FieldError(
                            name, "out_of_range", f"{name} 不能大于 {hi}", {"range": [lo, hi]}
                        )
                    )
                    continue
            elif col.get("dtype") == "bool":
                if value not in (0, 1, True, False):
                    errors.append(FieldError(name, "type", f"{name} 必须是 0/1"))
                    continue
                value = int(value)
            else:
                enum = col.get("enum")
                if enum is not None and value not in enum:
                    errors.append(
                        FieldError(name, "not_in_enum", f"{name} 取值不在枚举内", {"enum": enum})
                    )
                    continue
            row[name] = value
        if errors:
            return pd.DataFrame(), errors
        return pd.DataFrame([row]), errors
