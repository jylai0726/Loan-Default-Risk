"""领域异常。消息必须能直接给人看，不吞上下文。"""

from __future__ import annotations


class DomainError(Exception):
    """本项目所有可预期错误的基类。"""


class ConfigError(DomainError):
    """配置缺失、拼错键或多键。"""


class CatalogError(DomainError):
    """特征目录不合法（重复字段、未知角色、禁用列出现在模型输入里）。"""


class DataIntegrityError(DomainError):
    """数据与期望不符（行数、指纹、必填列）。"""


class ModelIntegrityError(DomainError):
    """模型包被篡改或文件缺失。"""


class MissingColumnsError(DomainError):
    """预测输入缺少模型包声明的列。"""

    def __init__(self, missing: list[str]) -> None:
        self.missing = list(missing)
        super().__init__("缺少必填字段: " + ", ".join(self.missing))


class RangeError(DomainError):
    """字段越界。"""
