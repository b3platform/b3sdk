"""
Dataset Platform API для управления датасетами в платформе.

Предоставляет операции:
- create() - создание датасета
- exists() - проверка существования
- validate() - валидация схемы
"""

from b3sdk.core.platform.api import DatasetPlatformAPI
from b3sdk.core.platform.types import (
    PlatformOperationResult,
    ValidationResult
)

__all__ = [
    'DatasetPlatformAPI',
    'PlatformOperationResult',
    'ValidationResult'
]