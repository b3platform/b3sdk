"""Типы результатов для Dataset Platform API."""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass(frozen=True)
class PlatformOperationResult:
    """
    Результат операции с платформой.
    
    Immutable для thread-safety и предотвращения
    случайных изменений.
    """
    success: bool
    message: str
    dataset_id: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __bool__(self) -> bool:
        """Позволяет использовать в if выражениях."""
        return self.success
    
    def __post_init__(self):
        """Валидация инвариантов."""
        if not self.success and self.dataset_id:
            raise ValueError("dataset_id должен быть None при success=False")


@dataclass(frozen=True)
class ValidationResult:
    """
    Результат валидации схемы.
    
    Содержит структурированную информацию об ошибках
    и предупреждениях валидации.
    """
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Валидация инвариантов."""
        if self.is_valid and self.errors:
            raise ValueError("errors должны быть пусты при is_valid=True")