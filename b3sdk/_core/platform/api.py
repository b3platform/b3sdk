"""
B3PlatformAPI - публичное API для операций с платформой Big3.

Архитектурное решение:
- Единственная публичная точка входа для операций с платформой
- Только 3 публичных метода: exists(), push(), validate()
- Полная инкапсуляция технических деталей Portal Builder
- User-friendly сообщения без технических подробностей

Упрощение:
- Простой класс без сложных паттернов (YAGNI)
- Прямое использование адаптера через приватные методы
- Migration path: при необходимости можно ввести интерфейс
"""
import logging
from typing import TYPE_CHECKING

from b3sdk._core.platform.types import (
    PlatformOperationResult,
    SchemaValidationResult,
    ValidationError
)

if TYPE_CHECKING:
    from b3sdk._core.platform.adapter import PortalBuilderAdapter
    from b3sdk._core.dataset_registry import DatasetRegistry

logger = logging.getLogger(__name__)


class B3PlatformAPI:
    """API для операций с датасетами на уровне платформы Big3.
    
    Предоставляет простой интерфейс для проверки существования,
    отправки и валидации датасетов в Portal Builder.
    
    Example:
        # Проверка существования
        if dataset.b3platform.exists():
            print("Dataset already exists")
        
        # Отправка датасета на платформу
        result = dataset.b3platform.push()
        if result.success:
            print(result.message)
        
        # Валидация схемы
        validation = dataset.b3platform.validate()
        if not validation.is_valid:
            print(validation.get_error_summary())
    """
    
    def __init__(
        self,
        adapter: 'PortalBuilderAdapter',
        dataset_registry: 'DatasetRegistry',
        dataset_code: str
    ):
        """Инициализация API.
        
        Args:
            adapter: Адаптер для взаимодействия с Portal Builder
            dataset_registry: Реестр для получения схем датасетов
            dataset_code: Код датасета для операций
        """
        self._adapter = adapter
        self._dataset_registry = dataset_registry
        self._dataset_code = dataset_code
    
    def exists(self) -> bool:
        """
        Проверить существование датасета в платформе.
        
        Returns:
            True если датасет существует, False если нет
            
        Note:
            Использует универсальный API платформы для эффективной проверки.
        """
        try:
            return self._adapter._check_exists(self._dataset_code)
        except Exception as e:
            logger.error(f"Failed to check existence: {e}")
            raise RuntimeError("Failed to check dataset existence in platform")
    
    def push(self) -> PlatformOperationResult:
        """Отправить схему датасета на Платформу Big3 (идемпотентная операция)."""
        try:
            schema = self._get_schema()
            
            # Импортируем схему через Portal Builder
            # Операция идемпотентна - работает как для новых, так и для существующих датасетов
            return self._adapter._register_schema(schema)
            
        except Exception as e:
            # Обработка неожиданных ошибок
            logger.error(f"Failed to create dataset {self._dataset_code}: {e}")
            
            # Определяем user-friendly сообщение
            if "401" in str(e) or "unauthorized" in str(e).lower():
                message = "Authentication failed. Please check your credentials"
            elif "network" in str(e).lower() or "connection" in str(e).lower():
                message = "Network error. Please check your connection"
            else:
                message = f"Failed to create dataset: {self._sanitize_error_message(str(e))}"
            
            return PlatformOperationResult(
                success=False,
                message=message,
                operation="create",
                dataset_code=self._dataset_code
            )
    
    def create(self) -> PlatformOperationResult:
        """DEPRECATED: Используйте push() вместо create()."""
        import warnings
        warnings.warn(
            "b3platform.create() deprecated, используйте b3platform.push()",
            DeprecationWarning,
            stacklevel=2
        )
        return self.push()
    
    def validate(self) -> SchemaValidationResult:
        """Валидировать схему датасета без создания.
        
        Полезно для проверки схемы перед попыткой создания.
        
        Returns:
            SchemaValidationResult с списком ошибок и предупреждений
            
        Example:
            validation = client.datasets.PRODUCTS.platform.validate()
            if not validation.is_valid:
                for error in validation.errors:
                    print(f"{error.field}: {error.message}")
        """
        try:
            # 1. Получаем схему из реестра
            schema = self._get_schema()
            
            # 2. Валидируем через адаптер
            return self._adapter._validate_schema(schema)
            
        except Exception as e:
            # При ошибке возвращаем результат с одной ошибкой
            logger.error(f"Failed to validate schema for {self._dataset_code}: {e}")
            
            error = ValidationError(
                field="schema",
                message=f"Failed to validate: {self._sanitize_error_message(str(e))}",
                code="validation_error"
            )
            
            return SchemaValidationResult(
                is_valid=False,
                errors=[error]
            )
    
    def _get_schema(self):
        """Получить схему из реестра с проверкой.
        
        Returns:
            DatasetSchema объект
            
        Raises:
            ValueError: если датасет не найден в реестре
        """
        schema = self._dataset_registry.get_schema(self._dataset_code)
        if not schema:
            raise ValueError(f"Dataset {self._dataset_code} not found in registry")
        return schema
    
    def _sanitize_error_message(self, error: str) -> str:
        """Очистить сообщение об ошибке от технических деталей.
        
        Args:
            error: Исходное сообщение об ошибке
            
        Returns:
            Очищенное user-friendly сообщение
        """
        # Удаляем технические детали
        sanitized = error
        
        # Убираем stack traces
        if "\n" in sanitized:
            sanitized = sanitized.split("\n")[0]
            
        # Убираем имена классов исключений
        for exc_name in ["Error:", "Exception:", "error:", "exception:"]:
            if exc_name in sanitized:
                sanitized = sanitized.split(exc_name)[-1].strip()
                
        # Ограничиваем длину
        if len(sanitized) > 200:
            sanitized = sanitized[:197] + "..."
            
        return sanitized