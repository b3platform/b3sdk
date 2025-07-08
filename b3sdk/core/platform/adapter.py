"""
PortalBuilderAdapter - Anti-Corruption Layer для изоляции Portal Builder API.

Архитектурное решение:
- Anti-Corruption Layer паттерн для изоляции внешней системы
- ВСЕ методы приватные - никакие детали Portal Builder не утекают наружу
- Полная санитизация ошибок от технических деталей
- Преобразование форматов между B3SDK и Portal Builder

Упрощение:
- Простые HTTP запросы через существующий транспорт
- Минимум логики - только преобразование и санитизация
- YAGNI: только необходимые методы для текущих требований
"""
import logging
from typing import Dict, List, Any, Optional
from requests import HTTPError, ConnectionError, Timeout

from b3sdk.transport.authenticated import AuthenticatedTransport
from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.core.platform.types import (
    PlatformOperationResult, 
    ValidationResult, 
    ValidationError
)

logger = logging.getLogger(__name__)


class PortalBuilderAdapter:
    """Адаптер для работы с Portal Builder API.
    
    ВАЖНО: Все методы приватные! Это Anti-Corruption Layer.
    Никакие детали Portal Builder не должны утекать наружу.
    
    Архитектурная заметка:
    - Вместо сложных абстракций используем простые методы
    - Причина: Portal Builder - единственная внешняя система
    - Migration path: при добавлении других систем - ввести интерфейс
    """
    
    def __init__(self, transport: AuthenticatedTransport, api_prefix: str):
        """Инициализация адаптера.
        
        Args:
            transport: Транспорт с авторизацией для выполнения запросов
            api_prefix: Префикс API (например "/api/portal-builder")
        """
        self._transport = transport
        self._api_prefix = api_prefix
        
    def _check_exists(self, dataset_code: str) -> bool:
        """Проверить существование датасета.
        
        GET /api/portal-builder/dataset/{dataset_code}/
        
        Returns:
            True если датасет существует (200 OK)
            False если не существует (404)
            
        Raises:
            RuntimeError: при других ошибках
        """
        try:
            endpoint = f"dataset/{dataset_code}/"
            self._make_request("GET", endpoint)
            return True
        except RuntimeError as e:
            # Если 404 - датасет не существует, это нормально
            if "not found" in str(e).lower():
                return False
            # Другие ошибки пробрасываем
            raise
            
    def _validate_schema(self, schema: DatasetSchema) -> ValidationResult:
        """Валидировать схему датасета.
        
        POST /api/portal-builder/validate_schema/
        Body: {"schema": {"datasets": [schema_dict]}}
        
        Returns:
            ValidationResult с ошибками если есть
        """
        try:
            # Преобразуем схему в формат Portal Builder
            request_body = self._transform_to_portal_format(schema)
            
            # Отправляем на валидацию
            response = self._make_request("POST", "validate_schema/", request_body)
            
            # Парсим результат валидации
            if response.get("valid", True):
                warnings = response.get("warnings", [])
                return ValidationResult(is_valid=True, warnings=warnings)
            
            # Преобразуем ошибки в наш формат
            errors = []
            for error_dict in response.get("errors", []):
                errors.append(ValidationError(
                    field=error_dict.get("field", "unknown"),
                    message=error_dict.get("message", "Validation error"),
                    code=error_dict.get("code", "validation_error")
                ))
                
            warnings = response.get("warnings", [])
            
            return ValidationResult(
                is_valid=False,
                errors=errors,
                warnings=warnings
            )
            
        except Exception as e:
            # При ошибке возвращаем результат с описанием проблемы
            return ValidationResult(
                is_valid=False,
                errors=[ValidationError(
                    field="schema",
                    message=self._sanitize_error(e),
                    code="validation_failed"
                )]
            )
            
    def _register_schema(self, schema: DatasetSchema) -> PlatformOperationResult:
        """Зарегистрировать схему в платформе.
        
        POST /api/portal-builder/import_schema/
        Body: {"schema": {"datasets": [schema_dict]}}
        
        Returns:
            PlatformOperationResult с информацией о созданных сущностях
        """
        try:
            # Сначала валидируем
            validation = self._validate_schema(schema)
            if not validation.is_valid:
                error_summary = validation.get_error_summary()
                return PlatformOperationResult(
                    success=False,
                    message=f"Schema validation failed: {error_summary}",
                    operation="create",
                    dataset_code=schema.dataset_code
                )
            
            # Преобразуем и отправляем
            request_body = self._transform_to_portal_format(schema)
            response = self._make_request("POST", "import_schema/", request_body)
            
            # Извлекаем информацию о созданных сущностях
            entities_info = self._extract_entities_info(response)
            
            return PlatformOperationResult(
                success=True,
                message=f"Dataset '{schema.dataset_name}' created successfully ({entities_info})",
                operation="create",
                dataset_code=schema.dataset_code
            )
            
        except Exception as e:
            return PlatformOperationResult(
                success=False,
                message=self._sanitize_error(e),
                operation="create",
                dataset_code=schema.dataset_code
            )
            
    def _transform_to_portal_format(self, schema: DatasetSchema) -> dict:
        """Преобразовать схему B3SDK в формат Portal Builder.
        
        Portal Builder ожидает:
        {
            "schema": {
                "datasets": [schema.to_dict()]
            }
        }
        """
        # Получаем словарь схемы
        schema_dict = schema.to_dict()
        
        # Оборачиваем в формат Portal Builder
        return {
            "schema": {
                "datasets": [schema_dict]
            }
        }
        
    def _sanitize_error(self, error: Exception) -> str:
        """Очистить техническую ошибку от деталей реализации.
        
        Преобразования:
        - ConnectionError → "Unable to connect to platform"
        - Timeout → "Platform request timed out"  
        - HTTPError(401/403) → "Authentication failed"
        - HTTPError(404) → "Platform endpoint not found"
        - HTTPError(500) → "Platform internal error"
        - Остальное → "Platform operation failed"
        """
        # Логируем оригинальную ошибку для отладки
        logger.error(f"Portal Builder error: {type(error).__name__}: {error}")
        
        # Для RuntimeError проверяем вложенное сообщение (может быть уже санитизировано)
        if isinstance(error, RuntimeError):
            return str(error)
        # Санитизируем для пользователя
        elif isinstance(error, ConnectionError):
            return "Unable to connect to platform"
        elif isinstance(error, Timeout):
            return "Platform request timed out"
        elif isinstance(error, HTTPError):
            status_code = getattr(error.response, 'status_code', None)
            if status_code in (401, 403):
                return "Authentication failed"
            elif status_code == 404:
                return "Platform endpoint not found"
            elif status_code >= 500:
                return "Platform internal error"
        
        # Для всех остальных случаев
        return "Platform operation failed"
        
    def _format_validation_errors(self, errors: List[dict]) -> str:
        """Форматировать ошибки валидации в читаемое сообщение.
        
        Правила:
        - Максимум 3 ошибки в сообщении
        - Формат: "field1: error1; field2: error2"
        - Если больше 3: добавить "and N more errors"
        """
        if not errors:
            return ""
            
        # Берем первые 3 ошибки
        messages = []
        for error in errors[:3]:
            field = error.get("field", "unknown")
            message = error.get("message", "validation error")
            messages.append(f"{field}: {message}")
            
        result = "; ".join(messages)
        
        # Если есть еще ошибки
        remaining = len(errors) - 3
        if remaining > 0:
            result += f" and {remaining} more error{'s' if remaining > 1 else ''}"
            
        return result
        
    def _extract_entities_info(self, response_data: dict) -> str:
        """Извлечь информацию о созданных сущностях.
        
        Из ответа Portal Builder извлекаем:
        - Количество созданных views
        - Количество созданных forms  
        - Другие сущности
        
        Returns:
            Например: "3 views, 2 forms"
        """
        if not isinstance(response_data, dict):
            return "entities created"
            
        # Portal Builder возвращает информацию о созданных объектах
        created = response_data.get("created", {})
        updated = response_data.get("updated", {})
        
        parts = []
        
        # Подсчитываем созданные
        for entity_type, count in created.items():
            if count > 0:
                parts.append(f"{count} {entity_type}")
                
        # Подсчитываем обновленные
        for entity_type, count in updated.items():
            if count > 0:
                parts.append(f"{count} {entity_type} updated")
                
        if parts:
            return ", ".join(parts)
        else:
            return "dataset registered"
            
    def _make_request(self, method: str, endpoint: str, json_data: dict = None) -> dict:
        """Базовый метод для HTTP запросов с обработкой ошибок.
        
        Args:
            method: HTTP метод (GET, POST и т.д.)
            endpoint: Конечная точка API (без префикса)
            json_data: JSON данные для POST запросов
            
        Returns:
            Словарь с ответом сервера
            
        Raises:
            RuntimeError: Санитизированная ошибка
        """
        try:
            # Формируем полный путь
            url = f"{self._api_prefix}/{endpoint}"
            
            # Выполняем запрос через транспорт
            response = self._transport.request(
                method=method,
                path=url,
                json=json_data
            )
            
            # Транспорт должен вернуть словарь или выбросить исключение
            return response
            
        except Exception as e:
            # Преобразуем любое исключение в RuntimeError с санитизированным сообщением
            raise RuntimeError(self._sanitize_error(e)) from e