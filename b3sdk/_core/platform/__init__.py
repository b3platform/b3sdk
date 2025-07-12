"""
Platform API для интеграции с внешними системами.

Этот модуль предоставляет типы данных и API для работы с платформой Portal Builder.
"""
from .types import (
    PlatformOperationResult,
    ValidationError,
    SchemaValidationResult
)
from .adapter import PortalBuilderAdapter
from .api import B3PlatformAPI

__all__ = [
    "PlatformOperationResult",
    "ValidationError", 
    "SchemaValidationResult",
    "B3PlatformAPI"
]