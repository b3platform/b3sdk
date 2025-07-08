"""
Platform API для интеграции с внешними системами.

Этот модуль предоставляет типы данных и API для работы с платформой Portal Builder.
"""
from .types import (
    PlatformOperationResult,
    ValidationError,
    ValidationResult
)
from .adapter import PortalBuilderAdapter
from .api import DatasetPlatformAPI

__all__ = [
    "PlatformOperationResult",
    "ValidationError", 
    "ValidationResult",
    "PortalBuilderAdapter",
    "DatasetPlatformAPI"
]