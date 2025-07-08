"""
DatasetPlatformAPI - публичное API для операций с платформой Portal Builder.

Архитектурное решение:
- Единственная публичная точка входа для операций с платформой
- Только 3 публичных метода: exists(), create(), validate()
- Полная инкапсуляция технических деталей Portal Builder
- User-friendly сообщения без технических подробностей

Упрощение:
- Простой класс без сложных паттернов (YAGNI)
- Прямое использование адаптера через приватные методы
- Migration path: при необходимости можно ввести интерфейс
"""
import logging
from typing import TYPE_CHECKING

from b3sdk.core.platform.types import (
    PlatformOperationResult,
    ValidationResult,
    ValidationError
)

if TYPE_CHECKING:
    from b3sdk.core.platform.adapter import PortalBuilderAdapter
    from b3sdk.core.dataset_registry import DatasetRegistry

logger = logging.getLogger(__name__)


class DatasetPlatformAPI:
    """API для операций с датасетами на уровне платформы.
    
    Предоставляет простой интерфейс для проверки существования,
    создания и валидации датасетов в Portal Builder.
    
    Example:
        # Проверка существования
        if dataset.platform.exists():
            print("Dataset already exists")
        
        # Создание датасета
        result = dataset.platform.create()
        if result.success:
            print(result.message)
        
        # Валидация схемы
        validation = dataset.platform.validate()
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
        """Проверить существование датасета в платформе.
        
        Returns:
            True если датасет существует, False если нет
            
        Raises:
            RuntimeError: при ошибках связи с платформой
        
        Example:
            if client.datasets.USERS.platform.exists():
                print("USERS dataset already registered")
        """
        try:
            return self._adapter._check_exists(self._dataset_code)
        except Exception as e:
            # Логируем техническую ошибку
            logger.error(f"Failed to check existence for {self._dataset_code}: {e}")
            # Пробрасываем с понятным сообщением
            raise RuntimeError(f"Failed to check dataset existence: {str(e)}")
    
    def create(self) -> PlatformOperationResult:
        """Создать датасет в платформе (идемпотентная операция).
        
        Если датасет уже существует, возвращает успех с соответствующим сообщением.
        Если схема невалидна, возвращает ошибку с деталями.
        
        Returns:
            PlatformOperationResult с результатом операции
            
        Example:
            result = client.datasets.ORDERS.platform.create()
            if result.success:
                print(f"Success: {result.message}")
            else:
                print(f"Failed: {result.message}")
        """
        try:
            # 1. Получаем схему из реестра
            schema = self._get_schema()
            
            # 2. Проверяем существование
            try:
                exists = self._adapter._check_exists(self._dataset_code)
                if exists:
                    # Идемпотентность - возвращаем успех
                    return PlatformOperationResult(
                        success=True,
                        message=f"Dataset {self._dataset_code} already exists",
                        operation="create",
                        dataset_code=self._dataset_code
                    )
            except Exception as e:
                # Если проверка не удалась - продолжаем с созданием (graceful degradation)
                logger.warning(f"Failed to check existence, proceeding with creation: {e}")
            
            # 3. Валидируем схему
            validation_result = self._adapter._validate_schema(schema)
            if not validation_result.is_valid:
                # Возвращаем ошибку с деталями валидации
                error_summary = validation_result.get_error_summary(max_errors=3)
                return PlatformOperationResult(
                    success=False,
                    message=f"Schema validation failed: {error_summary}",
                    operation="create",
                    dataset_code=self._dataset_code
                )
            
            # 4. Регистрируем схему
            result = self._adapter._register_schema(schema)
            
            # 5. Формируем успешное сообщение
            entities_info = self._extract_entities_info(result)
            message = self._build_success_message(entities_info)
            
            return PlatformOperationResult(
                success=True,
                message=message,
                operation="create",
                dataset_code=self._dataset_code
            )
            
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
    
    def validate(self) -> ValidationResult:
        """Валидировать схему датасета без создания.
        
        Полезно для проверки схемы перед попыткой создания.
        
        Returns:
            ValidationResult с списком ошибок и предупреждений
            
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
            
            return ValidationResult(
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
    
    def _build_success_message(self, entities_info: str) -> str:
        """Построить информативное сообщение об успехе.
        
        Args:
            entities_info: Информация о созданных сущностях
            
        Returns:
            Отформатированное сообщение
        """
        if entities_info:
            return f"Dataset {self._dataset_code} created successfully: {entities_info}"
        else:
            return f"Dataset {self._dataset_code} created successfully"
    
    def _extract_entities_info(self, result: dict) -> str:
        """Извлечь информацию о созданных сущностях из результата.
        
        Args:
            result: Результат от адаптера
            
        Returns:
            Строка с информацией о созданных сущностях
        """
        created = result.get("created", [])
        updated = result.get("updated", [])
        
        parts = []
        if created:
            parts.append(f"{len(created)} entities created")
        if updated:
            parts.append(f"{len(updated)} entities updated")
            
        return ", ".join(parts) if parts else ""
    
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