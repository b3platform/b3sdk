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
import json
from typing import Dict, List, Any, Optional
from requests import HTTPError, ConnectionError, Timeout

from b3sdk._transport.authenticated import AuthenticatedTransport
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._core.platform.types import (
    PlatformOperationResult, 
    SchemaValidationResult, 
    ValidationError
)
from b3sdk._types.exceptions import DatasetNotFoundError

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
        """
        Проверить существование датасета через универсальный API.
        
        Использует GET /api/wf__doctype/?code={code} для эффективной проверки.
        Это естественный для B3SDK способ работы с платформой.
        """
        try:
            # Используем универсальный API платформы
            response = self._transport.request(
                method="GET",
                path="/api/wf__doctype/",
                params={
                    "code": dataset_code,
                    "query": "{code}",  # Минимальный набор полей
                    "limit": 1
                }
            )
            
            # Обрабатываем ответ
            if isinstance(response, dict):
                # Извлекаем JSON данные из обертки транспорта
                if 'json' in response and 'status_code' in response:
                    # Это обертка от транспорта
                    data = response['json']
                else:
                    # Это уже распакованные данные
                    data = response
                    
                results = data.get("results", [])
                found = any(item.get("code") == dataset_code for item in results)
                
                # Если не найдено через универсальный API, проверяем через Portal Builder
                if not found:
                    logger.debug(f"Dataset {dataset_code} not found in universal API, checking Portal Builder")
                    return self._check_exists_via_portal_builder(dataset_code)
                    
                return found
            
            return False
            
        except Exception as e:
            # Логируем для отладки
            logger.debug(f"Universal API check failed: {e}")
            
            # Если это 404 или not found - датасет не существует
            error_msg = str(e).lower()
            if any(phrase in error_msg for phrase in ["404", "not found", "does not exist"]):
                return False
                
            # Другие ошибки - пробуем fallback на Portal Builder API
            logger.warning(f"Falling back to Portal Builder API due to: {e}")
            
            # Всегда делаем fallback на Portal Builder для надежности
            return self._check_exists_via_portal_builder(dataset_code)
            
    def _check_exists_via_portal_builder(self, dataset_code: str) -> bool:
        """Резервный метод проверки через Portal Builder API."""
        try:
            # Минимальная схема для check_existence
            check_schema = {
                "schema": {
                    "datasets": [{
                        "code": dataset_code,
                        "name": "Check",
                        "attributes": []
                    }]
                }
            }
            
            response = self._make_request(
                "POST",
                "check_existence/",
                check_schema
            )
            
            existing = response.get("existing_objects", {})
            return dataset_code in existing.get("datasets", [])
            
        except Exception:
            # В случае ошибки считаем что не существует
            return False
            
    def _validate_schema(self, schema: DatasetSchema) -> SchemaValidationResult:
        """Валидировать схему датасета.
        
        POST /api/portal-builder/validate_schema/
        Body: {"schema": {"datasets": [schema_dict]}}
        
        Returns:
            SchemaValidationResult с ошибками если есть
        """
        try:
            # Преобразуем схему в формат Portal Builder
            request_body = self._transform_to_portal_format(schema)
            
            # Отправляем на валидацию
            response = self._make_request("POST", "validate_schema/", request_body)
            
            # Парсим результат валидации
            errors = []
            warnings = []
            existing_datasets = []
            
            # Извлекаем предупреждения
            for warning in response.get("warnings", []):
                if isinstance(warning, dict):
                    warnings.append(warning.get("message", str(warning)))
                else:
                    warnings.append(str(warning))
            
            # Извлекаем существующие датасеты
            existing_objects = response.get("existing_objects", {})
            existing_datasets = existing_objects.get("datasets", [])
            
            # Если есть ошибки
            if not response.get("valid", True):
                for error_dict in response.get("errors", []):
                    errors.append(ValidationError(
                        field=error_dict.get("field", "unknown"),
                        message=error_dict.get("message", "Validation error"),
                        code=error_dict.get("code", "validation_error")
                    ))
                
                return SchemaValidationResult(
                    is_valid=False,
                    errors=errors,
                    warnings=warnings,
                    existing_datasets=existing_datasets
                )
            
            # Валидация прошла успешно
            return SchemaValidationResult(
                is_valid=True,
                warnings=warnings,
                existing_datasets=existing_datasets
            )
            
        except Exception as e:
            # При ошибке возвращаем результат с описанием проблемы
            return SchemaValidationResult(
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
            
            # Дополнительный отладочный вывод перед импортом
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"Importing schema for dataset '{schema.dataset_code}'...")
                
            response = self._make_request("POST", "import_schema/", request_body)
            
            # Извлекаем информацию о созданных сущностях
            entities_info = self._extract_entities_info(response)
            
            # Формируем сообщение об успешном импорте
            return PlatformOperationResult(
                success=True,
                message=f"Dataset '{schema.dataset_name}' imported successfully ({entities_info})",
                operation="create",
                dataset_code=schema.dataset_code
            )
            
        except Exception as e:
            error_msg = str(e).lower()
            
            # Другие ошибки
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
                "statuses": [...],  # Статусы на верхнем уровне
                "datasets": [...]   # Датасеты без статусов внутри
            }
        }
        """
        # Получаем полную схему со статусами
        full_schema = schema.get_full_schema()
        
        # Получаем информацию только о текущем датасете
        dataset_info = schema.to_dict()
        
        # Формируем результат с правильной структурой
        result = {
            "schema": {
                "datasets": [dataset_info]
            }
        }
        
        # Добавляем статусы из полной схемы если они есть
        if "statuses" in full_schema:
            result["schema"]["statuses"] = full_schema["statuses"]
            
        # Отладочный вывод для анализа структуры запроса
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"Transformed schema for Portal Builder: {json.dumps(result, indent=2, ensure_ascii=False)}")
            if "statuses" in result["schema"]:
                logger.debug(f"Found {len(result['schema']['statuses'])} statuses in schema")
            else:
                logger.debug("No statuses found in schema")
            
        return result
        
    def _sanitize_error(self, error: Exception) -> str:
        """
        Преобразует технические ошибки в user-friendly сообщения.
        
        Скрывает детали Portal Builder и технические подробности.
        """
        error_str = str(error).lower()
        
        # Специфичные для Portal Builder фразы заменяем на generic
        replacements = {
            "portal builder": "platform",
            "import_schema": "dataset creation",
            "validate_schema": "validation",
            "doctype": "dataset",
            "typecompany": "workspace"
        }
        
        sanitized = str(error)
        for old, new in replacements.items():
            if old in error_str:
                # Заменяем все варианты регистра
                import re
                pattern = re.compile(re.escape(old), re.IGNORECASE)
                sanitized = pattern.sub(new, sanitized)
        
        # Обрезаем технические детали
        if "Traceback" in sanitized:
            sanitized = sanitized.split("Traceback")[0].strip()
            
        return sanitized or "Platform operation failed"
        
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
        """Извлечь информацию об импортированных сущностях.
        
        Обрабатывает ответ формата: {'action': 'import', 'imported': {...}}
        
        Returns:
            Например: "3 datasets, 5 attributes, 2 statuses"
        """
        if not isinstance(response_data, dict):
            return "entities processed"
            
        # Проверяем, что это ответ импорта
        if response_data.get("action") != "import":
            return "operation completed"
            
        # Извлекаем информацию об импортированных сущностях
        imported = response_data.get("imported", {})
        if not imported:
            return "schema imported (no entities)"
            
        # Формируем список импортированных сущностей
        parts = []
        for entity_type, count in imported.items():
            # Защита от некорректных данных
            if isinstance(count, int) and count > 0:
                parts.append(f"{count} {entity_type}")
                
        if parts:
            return ", ".join(parts)
        else:
            return "schema imported"
            
    def _make_request(self, method: str, endpoint: str, json_data: dict = None) -> dict:
        """
        Выполняет HTTP запрос с обработкой специфичных для Portal Builder ответов.
        
        Portal Builder API имеет особенности:
        - 409 Conflict возвращает existing_objects
        - 422 для ошибок схемы с детальной информацией
        - Специальные форматы валидационных ошибок
        
        Этот метод инкапсулирует эти особенности, обеспечивая
        единообразную обработку для всех операций Portal Builder.
        
        Args:
            method: HTTP метод
            endpoint: Эндпоинт Portal Builder API (без префикса)
            json_data: Данные для POST запросов
            
        Returns:
            Распарсенный JSON ответ
            
        Raises:
            RuntimeError: С санитизированным сообщением об ошибке
        """
        try:
            # Формируем полный путь
            url = f"{self._api_prefix}/{endpoint}"
            
            # Отладочный вывод запроса
            if logger.isEnabledFor(logging.DEBUG) and json_data:
                logger.debug(f"Request to {method} {url}:")
                logger.debug(f"Request body: {json.dumps(json_data, indent=2, ensure_ascii=False)}")
            
            # Выполняем запрос через транспорт
            response = self._transport.request(
                method=method,
                path=url,
                json=json_data
            )
            
            # Если response это словарь с информацией об ответе
            if isinstance(response, dict) and 'status_code' in response:
                status_code = response['status_code']
                
                # 404 - это особый случай для проверки существования
                if status_code == 404:
                    raise RuntimeError("Not found")
                    
                # 409 - конфликт, объекты уже существуют
                elif status_code == 409:
                    error_data = response.get('json', {})
                    # Извлекаем информацию о существующих объектах для более понятного сообщения
                    existing = error_data.get('existing_objects', {})
                    if existing.get('datasets'):
                        # Если датасет уже существует - это не ошибка для идемпотентности
                        raise RuntimeError(f"Dataset already exists")
                    # Иначе это реальный конфликт
                    error_msg = error_data.get('message', 'Conflict - objects already exist')
                    raise RuntimeError(error_msg)
                    
                # Другие ошибки клиента
                elif 400 <= status_code < 500:
                    error_msg = response.get('json', {}).get('message', f"HTTP {status_code} error")
                    raise RuntimeError(error_msg)
                    
                # Серверные ошибки  
                elif status_code >= 500:
                    raise RuntimeError(f"Platform internal error (HTTP {status_code})")
                    
                # Успешный ответ - возвращаем JSON
                result = response.get('json', {})
                
                # Отладочный вывод ответа
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(f"Response from {url}: {json.dumps(result, indent=2, ensure_ascii=False)}")
                    
                return result
            
            # Если это просто данные - возвращаем как есть
            return response
            
        except RuntimeError:
            # Пробрасываем RuntimeError как есть
            raise
        except Exception as e:
            # Преобразуем любое другое исключение в RuntimeError с санитизированным сообщением
            raise RuntimeError(self._sanitize_error(e)) from e
    
    def _export_dataset_schema(self, dataset_code: str) -> dict:
        """
        Экспортировать схему датасета из платформы.
        
        Получает полную схему датасета включая атрибуты, формы, представления.
        
        Args:
            dataset_code: Код датасета для экспорта
            
        Returns:
            Словарь со схемой датасета
            
        Raises:
            DatasetNotFoundError: Датасет не найден
            RuntimeError: Другие ошибки платформы
        """
        try:
            # Выполняем запрос
            response = self._transport.request(
                method="GET",
                path=f"{self._api_prefix}/export_dataset_schema/",
                params={"dataset_code": dataset_code}
            )
            
            # Обрабатываем ответ с 404
            if isinstance(response, dict) and response.get('status_code') == 404:
                message = response.get('json', {}).get('message', f"Dataset '{dataset_code}' not found")
                raise DatasetNotFoundError(message)
            
            # Извлекаем данные из обертки транспорта
            if isinstance(response, dict) and 'json' in response:
                data = response['json']
                # Извлекаем схему датасета из ответа API
                if isinstance(data, dict) and 'schema' in data:
                    schema = data['schema']
                    # Извлекаем первый датасет из массива datasets
                    if 'datasets' in schema and isinstance(schema['datasets'], list) and schema['datasets']:
                        return schema['datasets'][0]
                return data
            
            return response
            
        except DatasetNotFoundError:
            # Пробрасываем как есть
            raise
        except Exception as e:
            # Санитизируем другие ошибки
            raise RuntimeError(self._sanitize_error(e)) from e
    
    def _list_datasets(self) -> List[dict]:
        """
        Получить список доступных датасетов на платформе.
        
        Использует универсальный API для получения списка всех датасетов
        из системного датасета doctypes.
        
        Returns:
            Список словарей с информацией о датасетах
            
        Raises:
            RuntimeError: При ошибках платформы
        """
        try:
            # Получаем список датасетов через универсальный API
            # wf__doctype - это системный датасет, содержащий информацию о всех датасетах
            response = self._transport.request(
                method="GET",
                path="/api/wf__doctype/",
                params={
                    "query": "{code,name,title}",  # Запрашиваем только нужные поля
                    "limit": 2000,  # Увеличиваем лимит чтобы точно получить все датасеты
                    "is_active": True  # Только активные датасеты
                }
            )
            
            # Обрабатываем ответ
            if isinstance(response, dict):
                # Извлекаем JSON данные из обертки транспорта
                if 'json' in response and 'status_code' in response:
                    # Это обертка от транспорта
                    data = response['json']
                else:
                    # Это уже распакованные данные
                    data = response
                
                # Проверяем формат данных
                if isinstance(data, list):
                    # API вернул список напрямую
                    results = data
                elif isinstance(data, dict):
                    # API вернул объект с results
                    results = data.get("results", [])
                else:
                    results = []
                    
            elif isinstance(response, list):
                # response сам является списком
                results = response
            else:
                logger.warning(f"Unexpected response type: {type(response)}")
                return []
            
            # Преобразуем в ожидаемый формат
            datasets = []
            for item in results:
                # Пропускаем записи без кода
                code = item.get("code", "")
                if not code:
                    continue
                    
                dataset = {
                    "name": code,  # code используется как уникальный идентификатор
                    "label": item.get("title") or item.get("name", ""),  # title или name как label
                    "description": None  # В doctypes нет описания
                }
                datasets.append(dataset)
            
            logger.debug(f"Found {len(datasets)} active datasets from doctypes")
            return datasets
            
        except Exception as e:
            # Санитизируем ошибки
            raise RuntimeError(self._sanitize_error(e)) from e