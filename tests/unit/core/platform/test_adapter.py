"""Unit тесты для PortalBuilderAdapter."""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any


class TestPortalBuilderAdapter(unittest.TestCase):
    """Тесты для адаптера Portal Builder."""
    
    def setUp(self):
        """Подготовка к тестам."""
        self.transport = Mock()
        # RED: PortalBuilderAdapter не существует
        from b3sdk.core.platform.adapter import PortalBuilderAdapter
        self.adapter = PortalBuilderAdapter(self.transport)
    
    def test_init(self):
        """Тест инициализации адаптера."""
        from b3sdk.core.platform.adapter import PortalBuilderAdapter
        
        adapter = PortalBuilderAdapter(self.transport)
        self.assertEqual(adapter._transport, self.transport)
        self.assertEqual(adapter._base_path, "/api/portal/datasets")
    
    def test_register_schema_success(self):
        """Тест успешной регистрации схемы."""
        # Arrange
        dataset_code = "test_dataset"
        schema = MagicMock()
        schema.model_code = "test_model"
        schema.attributes = []
        # Явно удаляем indexes чтобы hasattr вернул False
        delattr(schema, 'indexes')
        
        expected_response = {
            'json': {
                'status': 'success',
                'dataset_id': 'test_dataset_123',
                'message': 'Схема успешно зарегистрирована'
            }
        }
        self.transport.request.return_value = expected_response
        
        # Act
        result = self.adapter.register_schema(dataset_code, schema)
        
        # Assert
        self.transport.request.assert_called_once_with(
            'POST',
            '/api/portal/datasets',
            json={
                'dataset_code': dataset_code,
                'model_code': 'test_model',
                'schema': {
                    'attributes': [],
                    'indexes': [],
                    'validators': []
                }
            }
        )
        self.assertEqual(result, expected_response['json'])
    
    def test_check_exists_true(self):
        """Тест проверки существования - датасет существует."""
        # Arrange
        dataset_code = "existing_dataset"
        self.transport.request.return_value = {'status': 200}
        
        # Act
        exists = self.adapter.check_exists(dataset_code)
        
        # Assert
        self.transport.request.assert_called_once_with(
            'HEAD',
            f"/api/portal/datasets/{dataset_code}"
        )
        self.assertTrue(exists)
    
    def test_check_exists_false(self):
        """Тест проверки существования - датасет не существует."""
        # Arrange
        from b3sdk.types.exceptions import NotFoundError
        
        dataset_code = "non_existing_dataset"
        self.transport.request.side_effect = NotFoundError("Dataset", dataset_code)
        
        # Act
        exists = self.adapter.check_exists(dataset_code)
        
        # Assert
        self.assertFalse(exists)
    
    def test_check_exists_network_error(self):
        """Тест проверки существования при сетевой ошибке."""
        # Arrange
        dataset_code = "test_dataset"
        self.transport.request.side_effect = Exception("Network error")
        
        # Act
        exists = self.adapter.check_exists(dataset_code)
        
        # Assert
        self.assertFalse(exists)
    
    def test_validate_schema_success(self):
        """Тест успешной валидации схемы."""
        # Arrange
        dataset_code = "test_dataset"
        schema = MagicMock()
        schema.attributes = []
        # Явно удаляем indexes чтобы hasattr вернул False
        delattr(schema, 'indexes')
        
        validation_response = {
            'json': {
                'valid': True,
                'errors': [],
                'warnings': ['Рекомендуется добавить описание']
            }
        }
        self.transport.request.return_value = validation_response
        
        # Act
        result = self.adapter.validate_schema(dataset_code, schema)
        
        # Assert
        self.transport.request.assert_called_once_with(
            'POST',
            '/api/portal/datasets/validate',
            json={
                'dataset_code': dataset_code,
                'schema': {
                    'attributes': [],
                    'indexes': [],
                    'validators': []
                }
            }
        )
        self.assertEqual(result, validation_response['json'])
    
    def test_sanitize_error_technical_details(self):
        """Тест очистки технических деталей из ошибок."""
        # Тест удаления путей
        error = "Failed to connect to /api/portal/datasets/test"
        sanitized = self.adapter.sanitize_error(error)
        self.assertEqual(sanitized, "Failed to connect to [path]")
        
        # Тест удаления IP адресов
        error = "Connection to 192.168.1.100 refused"
        sanitized = self.adapter.sanitize_error(error)
        self.assertEqual(sanitized, "Connection to [ip] refused")
        
        # Тест удаления портов
        error = "Failed to connect to server:8080"
        sanitized = self.adapter.sanitize_error(error)
        self.assertEqual(sanitized, "Failed to connect to server:[port]")
    
    def test_sanitize_error_user_friendly_messages(self):
        """Тест замены технических терминов на понятные пользователю."""
        # Connection refused
        error = "Connection refused at endpoint"
        sanitized = self.adapter.sanitize_error(error)
        self.assertIn("Сервис временно недоступен", sanitized)
        
        # Timeout
        error = "Request timeout after 30 seconds"
        sanitized = self.adapter.sanitize_error(error)
        self.assertIn("превышено время ожидания", sanitized)
        
        # Schema invalid
        error = "SCHEMA_INVALID: Missing required field"
        sanitized = self.adapter.sanitize_error(error)
        self.assertIn("Схема не соответствует требованиям", sanitized)
        
        # Permission denied
        error = "PERMISSION_DENIED: Access forbidden"
        sanitized = self.adapter.sanitize_error(error)
        self.assertIn("Недостаточно прав для операции", sanitized)
    
    def test_transform_schema_basic(self):
        """Тест базовой трансформации схемы."""
        # Arrange
        schema = MagicMock()
        attr1 = MagicMock()
        attr1.name = "title"
        attr1.type = "string"
        attr1.required = True
        attr1.description = "Название"
        # Имитируем отсутствие validators
        del attr1.validators
        
        schema.attributes = [attr1]
        # Имитируем отсутствие indexes
        del schema.indexes
        
        # Act
        result = self.adapter._transform_schema(schema)
        
        # Assert
        expected = {
            'attributes': [{
                'name': 'title',
                'type': 'text',  # string -> text
                'required': True,
                'description': 'Название'
            }],
            'indexes': [],
            'validators': []
        }
        self.assertEqual(result, expected)
    
    def test_transform_schema_with_validators_and_indexes(self):
        """Тест трансформации схемы с валидаторами и индексами."""
        # Arrange
        schema = MagicMock()
        
        attr1 = MagicMock()
        attr1.name = "email"
        attr1.type = "string"
        attr1.required = True
        attr1.description = "Email"
        attr1.validators = ['email']
        
        schema.attributes = [attr1]
        schema.indexes = [{'fields': ['email'], 'unique': True}]
        
        # Act
        result = self.adapter._transform_schema(schema)
        
        # Assert
        self.assertEqual(len(result['attributes']), 1)
        self.assertEqual(result['attributes'][0]['validators'], ['email'])
        self.assertEqual(result['indexes'], [{'fields': ['email'], 'unique': True}])
    
    def test_map_field_type(self):
        """Тест маппинга типов полей."""
        # Проверяем все маппинги
        mappings = {
            'string': 'text',
            'integer': 'number',
            'boolean': 'bool',
            'datetime': 'timestamp',
            'json': 'jsonb'
        }
        
        for internal_type, expected_type in mappings.items():
            result = self.adapter._map_field_type(internal_type)
            self.assertEqual(result, expected_type)
        
        # Проверяем неизвестный тип
        result = self.adapter._map_field_type('unknown_type')
        self.assertEqual(result, 'unknown_type')  # Возвращается без изменений


if __name__ == '__main__':
    unittest.main()