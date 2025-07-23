"""
Базовые типы данных для Platform API.

Immutable типы для результатов операций с платформой Portal Builder.
Все типы реализованы как frozen dataclasses для thread-safety.
"""
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional


@dataclass(frozen=True)
class PlatformOperationResult:
    """Результат операции с платформой.
    
    Immutable результат любой операции платформы.
    Содержит статус, человекочитаемое сообщение и метаданные.
    
    Attributes:
        success: Успешность операции
        message: Человекочитаемое сообщение (без технических деталей)
        operation: Тип операции ("create", "validate", "check")
        dataset_code: Код датасета
    """
    success: bool
    message: str
    operation: str
    dataset_code: str
    
    def __post_init__(self):
        """Валидация обязательных полей."""
        if not self.dataset_code:
            raise ValueError("dataset_code cannot be empty")
        if not self.message:
            raise ValueError("message cannot be empty")


@dataclass(frozen=True)
class ValidationError:
    """Ошибка валидации схемы.
    
    Attributes:
        field: Путь к полю с ошибкой (например, "fields.name.type")
        message: Описание ошибки
        code: Код ошибки для программной обработки
    """
    field: str
    message: str
    code: str


@dataclass(frozen=True)
class SchemaValidationResult:
    """Результат валидации схемы датасета на платформе.
    
    Attributes:
        is_valid: Прошла ли схема валидацию
        errors: Список ошибок валидации
        warnings: Список предупреждений (необязательные замечания)
        existing_datasets: Список существующих датасетов (из portal builder)
    """
    is_valid: bool
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    # Внутреннее поле - не документировать в публичном API
    existing_datasets: List[str] = field(default_factory=list, repr=False)
    
    def get_error_summary(self, max_errors: int = 3) -> str:
        """Получить краткое описание ошибок.
        
        Returns:
            Форматированная строка с ошибками
        """
        if not self.errors:
            return ""
        
        # Показываем первые max_errors ошибок
        error_messages = []
        for i, error in enumerate(self.errors[:max_errors]):
            error_messages.append(f"{error.field}: {error.message}")
        
        result = "; ".join(error_messages)
        
        # Если есть еще ошибки - добавляем информацию
        remaining = len(self.errors) - max_errors
        if remaining > 0:
            result += f" and {remaining} more error{'s' if remaining > 1 else ''}"
        
        return result


@dataclass(frozen=True)
class GetDatasetResult:
    """
    Результат операции получения датасета.
    
    Immutable результат для thread-safety.
    """
    success: bool
    dataset_code: str
    saved_path: Path
    message: str
    timestamp: datetime


@dataclass(frozen=True)
class DatasetInfo:
    """
    Информация о датасете.
    
    Используется для list_datasets() в будущих версиях.
    """
    code: str
    name: str
    description: Optional[str]
    available: bool


# Placeholder types для будущих методов
@dataclass(frozen=True)
class SyncResult:
    """Результат синхронизации датасета."""
    success: bool
    message: str


@dataclass(frozen=True)
class DeleteResult:
    """Результат удаления датасета."""
    success: bool
    message: str