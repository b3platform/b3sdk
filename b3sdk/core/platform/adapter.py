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
        self._base_path = "/api/portal/datasets"
    
    def register_schema(self, dataset_code: str, schema: 'DatasetSchema') -> Dict[str, Any]:
        """
        Регистрирует схему датасета в Portal Builder.
        
        Args:
            dataset_code: Код датасета
            schema: Схема для регистрации
            
        Returns:
            Результат регистрации от Portal Builder
        """
        portal_schema = self._transform_schema(schema)
        
        response = self._transport.request(
            'POST',
            self._base_path,
            json={
                'dataset_code': dataset_code,
                'model_code': schema.model_code,
                'schema': portal_schema
            }
        )
        
        return response.get('json', {})
    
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