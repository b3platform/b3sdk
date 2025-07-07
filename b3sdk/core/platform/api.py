"""API для операций с датасетом в платформе."""

import logging
from typing import Optional

from b3sdk.core.platform.adapter import PortalBuilderAdapter
from b3sdk.core.platform.types import PlatformOperationResult, ValidationResult
from b3sdk.types.exceptions import ValidationError


logger = logging.getLogger(__name__)


class DatasetPlatformAPI:
    """
    API для операций с датасетом в платформе.
    
    Предоставляет методы для управления жизненным циклом датасета:
    создание, проверка существования, валидация схемы.
    """
    
    def __init__(self, dataset_code: str, schema: 'DatasetSchema', transport: 'Transport'):
        """
        Инициализация Platform API.
        
        Args:
            dataset_code: Код датасета
            schema: Схема датасета  
            transport: Транспорт для HTTP запросов
        """
        self._dataset_code = dataset_code
        self._schema = schema
        self._adapter = PortalBuilderAdapter(transport)
    
    def create(self) -> PlatformOperationResult:
        """
        Создает датасет в платформе используя локальную схему.
        
        Архитектурное примечание:
        Изначально планировался отдельный класс DatasetRegistrator,
        но согласно ADR-023 его функциональность интегрирована
        в DatasetPlatformAPI и PortalBuilderAdapter для упрощения
        архитектуры (операции с платформой выполняются редко).
        
        Автоматически:
        1. Находит файл схемы через DatasetRegistry
        2. Загружает схему (поддерживает legacy формат)
        3. Регистрирует в Portal Builder
        
        Операция идемпотентна - повторный вызов для существующего
        датасета вернет успех.
        
        Returns:
            PlatformOperationResult с информацией о создании
            
        Example:
            # Автоматическое создание при 404
            try:
                results = camera_dataset.all().execute()
            except NotFoundError:
                result = camera_dataset.platform.create()
                if result.success:
                    results = camera_dataset.all().execute()  # Теперь работает
        """
        try:
            # Проверяем существование для идемпотентности
            if self._adapter.check_exists(self._dataset_code):
                return PlatformOperationResult(
                    success=True,
                    message=f"Датасет '{self._dataset_code}' уже существует в платформе",
                    dataset_id=self._dataset_code
                )
            
            # Находим файл схемы
            from b3sdk.core.dataset_registry import DatasetRegistry
            schema_path = DatasetRegistry._find_schema_file(self._dataset_code)
            
            if not schema_path:
                from b3sdk.types.exceptions import SchemaNotFoundError
                raise SchemaNotFoundError(
                    f"Cannot create dataset '{self._dataset_code}': "
                    f"schema file not found in ./datasets/ or ~/datasets/"
                )
            
            logger.debug(f"Found schema file: {schema_path}")
            
            # Загружаем схему из файла
            import json
            try:
                with open(schema_path, 'r', encoding='utf-8') as f:
                    schema_dict = json.load(f)
                    logger.debug(f"Loaded schema from {schema_path}")
            except (IOError, json.JSONDecodeError) as e:
                raise RuntimeError(f"Failed to load schema: {e}")
            
            # Регистрируем схему через адаптер
            # который автоматически обрабатывает legacy формат
            result = self._adapter.register_dataset_from_dict(schema_dict)
            
            if result.get("success"):
                # Обработка ответа от import_schema
                created_info = result.get("created", {})
                created_datasets = created_info.get("datasets", []) if isinstance(created_info, dict) else created_info
                updated_info = result.get("updated", {})
                
                logger.info(
                    f"Dataset table created successfully: "
                    f"created={created_info}, updated={updated_info}"
                )
                
                return PlatformOperationResult(
                    success=True,
                    message=f"Датасет '{self._dataset_code}' успешно создан",
                    dataset_id=self._dataset_code,
                    warnings=result.get('warnings', [])
                )
            else:
                return PlatformOperationResult(
                    success=False,
                    message=f"Failed to create dataset: {result}"
                )
            
        except Exception as e:
            logger.error(f"Ошибка создания датасета '{self._dataset_code}': {e}")
            return PlatformOperationResult(
                success=False,
                message=self._adapter.sanitize_error(str(e))
            )
    
    def exists(self) -> bool:
        """
        Проверяет существование датасета в платформе.
        
        Returns:
            True если датасет существует в платформе
        """
        try:
            return self._adapter.check_exists(self._dataset_code)
        except Exception as e:
            logger.warning(f"Ошибка проверки существования '{self._dataset_code}': {e}")
            # При ошибке считаем что не существует
            return False
    
    def validate(self) -> ValidationResult:
        """
        Валидирует схему датасета на стороне платформы.
        
        Выполняет как локальную, так и удаленную валидацию.
        
        Returns:
            ValidationResult с деталями валидации
        """
        errors = []
        warnings = []
        
        # Локальная валидация
        try:
            self._schema.validate_structure()
        except ValidationError as e:
            errors.append(f"Локальная валидация: {str(e)}")
        
        # Удаленная валидация если локальная прошла
        if not errors:
            try:
                result = self._adapter.validate_schema(self._dataset_code, self._schema)
                if not result.get('valid', False):
                    errors.extend(result.get('errors', []))
                warnings.extend(result.get('warnings', []))
            except Exception as e:
                errors.append(f"Ошибка валидации платформы: {self._adapter.sanitize_error(str(e))}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            suggestions=[]  # Может быть расширено в будущем
        )