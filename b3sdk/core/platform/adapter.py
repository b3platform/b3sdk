"""Адаптер для работы с Portal Builder API."""

import re
import json
import logging
from typing import Dict, Any

from b3sdk.transport.base import Transport
from b3sdk.types.exceptions import NotFoundError


logger = logging.getLogger(__name__)


class PortalBuilderAdapter:
    """
    Адаптер для работы с Portal Builder API.
    
    Изолирует детали Portal Builder API и обеспечивает
    единообразный интерфейс для platform операций.
    """
    
    def __init__(self, transport: Transport):
        """
        Args:
            transport: Транспорт для HTTP запросов
        """
        self._transport = transport
        self._base_path = "/api/portal-builder"
    
    def register_schema(self, dataset_code: str, schema: 'DatasetSchema') -> Dict[str, Any]:
        """
        Регистрирует схему датасета в Portal Builder.
        
        DEPRECATED: Используйте register_dataset_from_dict вместо этого метода.
        
        Args:
            dataset_code: Код датасета
            schema: Схема для регистрации
            
        Returns:
            Результат регистрации от Portal Builder
        """
        # Преобразуем в словарь и делегируем
        schema_dict = {
            'code': dataset_code,
            'name': getattr(schema, 'name', dataset_code),
            'attributes': []
        }
        
        # Преобразуем атрибуты схемы
        for attr in schema.attributes:
            schema_dict['attributes'].append({
                'code': attr.name,
                'name': getattr(attr, 'description', attr.name),
                'type': attr.type,
                'required': getattr(attr, 'required', False)
            })
        
        return self.register_dataset_from_dict(schema_dict)
    
    def check_exists(self, dataset_code: str) -> bool:
        """
        Проверяет существование датасета в Portal Builder.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            True если датасет существует
        """
        try:
            self._transport.request(
                'HEAD',
                f"{self._base_path}/{dataset_code}"
            )
            return True
        except NotFoundError:
            return False
        except Exception as e:
            logger.warning(f"Ошибка проверки существования: {e}")
            return False
    
    def validate_schema(self, dataset_code: str, schema: 'DatasetSchema') -> Dict[str, Any]:
        """
        Валидирует схему через Portal Builder.
        
        Args:
            dataset_code: Код датасета
            schema: Схема для валидации
            
        Returns:
            Результат валидации
        """
        portal_schema = self._transform_schema(schema)
        
        response = self._transport.request(
            'POST',
            f"{self._base_path}/validate",
            json={
                'dataset_code': dataset_code,
                'schema': portal_schema
            }
        )
        
        return response.get('json', {})
    
    def sanitize_error(self, error: str) -> str:
        """
        Очищает сообщение об ошибке от внутренних деталей.
        
        Anti-Corruption Layer функция.
        
        Args:
            error: Исходное сообщение об ошибке
            
        Returns:
            Очищенное сообщение
        """
        # Удаляем технические детали
        error = re.sub(r'/[\w/.-]+', '[path]', error)
        error = re.sub(r'\b\d+\.\d+\.\d+\.\d+\b', '[ip]', error)
        error = re.sub(r':[0-9]+', ':[port]', error)
        
        # Заменяем технические термины на понятные
        replacements = {
            'Connection refused': 'Сервис временно недоступен',
            'timeout': 'превышено время ожидания',
            'SCHEMA_INVALID': 'Схема не соответствует требованиям',
            'PERMISSION_DENIED': 'Недостаточно прав для операции'
        }
        
        for tech_term, user_term in replacements.items():
            error = error.replace(tech_term, user_term)
        
        return error
    
    def _transform_schema(self, schema: 'DatasetSchema') -> Dict[str, Any]:
        """
        Преобразует внутренний формат схемы в формат Portal Builder.
        
        Args:
            schema: Внутренняя схема
            
        Returns:
            Схема в формате Portal Builder
        """
        # Базовая трансформация
        portal_schema = {
            'attributes': [],
            'indexes': [],
            'validators': []
        }
        
        # Преобразуем атрибуты
        for attr in schema.attributes:
            portal_attr = {
                'name': attr.name,
                'type': self._map_field_type(attr.type),
                'required': attr.required,
                'description': attr.description
            }
            
            # Добавляем валидаторы если есть
            if hasattr(attr, 'validators'):
                portal_attr['validators'] = attr.validators
            
            portal_schema['attributes'].append(portal_attr)
        
        # Добавляем индексы если есть
        if hasattr(schema, 'indexes'):
            portal_schema['indexes'] = schema.indexes
        
        return portal_schema
    
    def _map_field_type(self, internal_type: str) -> str:
        """Маппинг внутренних типов на типы Portal Builder."""
        type_mapping = {
            'string': 'text',
            'integer': 'number',
            'boolean': 'bool',
            'datetime': 'timestamp',
            'json': 'jsonb'
        }
        return type_mapping.get(internal_type, internal_type)
    
    def register_dataset_from_dict(self, schema_dict: Dict[str, Any]) -> Dict[str, Any]:
        """
        Регистрирует датасет из словаря схемы.
        
        Поддерживает два формата:
        1. Legacy формат с code/name/attributes
        2. Portal Builder формат с datasets
        
        Args:
            schema_dict: Словарь со схемой датасета
            
        Returns:
            Результат регистрации от Portal Builder
            
        Raises:
            ValueError: Если формат схемы не распознан
        """
        # Проверяем формат схемы
        if 'datasets' in schema_dict:
            # Portal Builder формат - отправляем как есть
            payload = schema_dict
        elif 'code' in schema_dict and 'attributes' in schema_dict:
            # Legacy формат - преобразуем
            payload = self._convert_legacy_to_portal_format(schema_dict)
        else:
            raise ValueError(
                "Неизвестный формат схемы. Ожидается либо Portal Builder формат "
                "с ключом 'datasets', либо legacy формат с ключами 'code' и 'attributes'"
            )
        
        # Отправляем на регистрацию
        response = self._transport.request(
            'POST',
            '/api/portal-builder/import_schema/',
            json=payload
        )
        
        return response.get('json', {})
    
    def _convert_legacy_to_portal_format(self, legacy_schema: Dict[str, Any]) -> Dict[str, Any]:
        """
        Преобразует legacy формат схемы в Portal Builder формат.
        
        Args:
            legacy_schema: Схема в legacy формате
            
        Returns:
            Схема в Portal Builder формате
        """
        # Преобразуем атрибуты
        fields = []
        for attr in legacy_schema.get('attributes', []):
            field = {
                'code': attr['code'],
                'name': attr.get('name', attr['code']),
                'field_type': self._map_legacy_field_type(attr.get('type', 'text'))
            }
            
            # Добавляем дополнительные свойства если есть
            if 'required' in attr:
                field['required'] = attr['required']
            if 'description' in attr:
                field['description'] = attr['description']
            
            fields.append(field)
        
        # Формируем Portal Builder структуру
        portal_schema = {
            'datasets': [{
                'doc_type': legacy_schema['code'],
                'name': legacy_schema.get('name', legacy_schema['code']),
                'fields': fields
            }]
        }
        
        # Добавляем опциональные поля
        if 'default_status' in legacy_schema:
            portal_schema['datasets'][0]['default_status'] = legacy_schema['default_status']
        
        return portal_schema
    
    def _map_legacy_field_type(self, legacy_type: str) -> str:
        """Маппинг legacy типов на типы Portal Builder."""
        type_mapping = {
            'text': 'string',
            'string': 'string',
            'int': 'number',
            'integer': 'number',
            'float': 'number',
            'bool': 'boolean',
            'boolean': 'boolean',
            'date': 'date',
            'datetime': 'datetime',
            'json': 'jsonb'
        }
        return type_mapping.get(legacy_type, 'string')