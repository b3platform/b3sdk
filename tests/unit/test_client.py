#!/usr/bin/env python3
"""
Базовые тесты для B3Client.

Проверяет основную функциональность:
- Инициализация клиента
- Создание dataset репозиториев  
- Импорт исключений
- Базовая работа транспорта
"""
import unittest
import sys
from pathlib import Path
from unittest.mock import patch, Mock

# Импортируем константы и базовый класс
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest


class TestB3ClientBasic(BaseUnitTest):
    """Тесты базовой функциональности B3Client."""
    
    def setUp(self):
        """Настройка моков для DatasetRegistry."""
        # Мокаем DatasetRegistry для всех тестов
        self.registry_patcher = patch('b3sdk.client.DatasetRegistry')
        self.mock_registry = self.registry_patcher.start()
        
        # Создаем мок схемы по умолчанию
        from b3sdk.core.dataset_schema import DatasetSchema
        self.mock_schema = Mock(spec=DatasetSchema)
        self.mock_schema.model_code = TestDatasets.TERRITORIES.value
        self.mock_schema.dataset_code = TestDatasets.TERRITORIES.value
        
        # По умолчанию возвращаем схему
        self.mock_registry.get_schema.return_value = self.mock_schema
    
    def tearDown(self):
        """Очистка после тестов."""
        self.registry_patcher.stop()
    
    def test_client_import_and_initialization(self):
        """Тест импорта и инициализации B3Client."""
        # Arrange & Act
        from b3sdk import B3Client
        client = B3Client("https://api.test.com", "test_token")
        
        # Assert
        self.assertEqual(client.base_url, "https://api.test.com")
        self.assertEqual(client.token, "test_token")
        self.assertEqual(client.api_version, "v1")
        self.assertEqual(client.timeout, 30.0)
    
    def test_dataset_repository_creation(self):
        """Тест создания DatasetRepository через B3Client."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client("https://api.test.com", "test_token")
        
        # Act
        boroughs = client.dataset(TestDatasets.BOROUGHS.value)
        
        # Assert
        self.assertEqual(boroughs.dataset_code, TestDatasets.BOROUGHS.value)
        self.assertEqual(boroughs.full_dataset_code, f"wf__{TestDatasets.BOROUGHS.value}__{TestDatasets.BOROUGHS.value}")
        self.assertIsNotNone(boroughs.transport)
    
    def test_dataset_repository_caching(self):
        """Тест кеширования DatasetRepository."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client("https://api.test.com", "test_token")
        
        # Act
        boroughs1 = client.dataset(TestDatasets.BOROUGHS.value)
        boroughs2 = client.dataset(TestDatasets.BOROUGHS.value)
        
        # Assert - должны получить тот же объект
        self.assertIs(boroughs1, boroughs2)
    
    def test_context_manager_support(self):
        """Тест поддержки context manager (with statement)."""
        # Arrange & Act
        from b3sdk import B3Client
        
        with B3Client("https://api.test.com", "test_token") as client:
            boroughs = client.dataset(TestDatasets.BOROUGHS.value)
            
            # Assert - внутри контекста все должно работать
            self.assertIsNotNone(boroughs)
            self.assertEqual(boroughs.dataset_code, TestDatasets.BOROUGHS.value)
    
    def test_custom_transport_injection(self):
        """Тест инъекции кастомного транспорта."""
        # Arrange
        from b3sdk import B3Client
        from unittest.mock import Mock
        
        mock_transport = Mock()
        mock_transport.request.return_value = {
            'success': True,
            'status_code': 200,
            'json': {'id': 1},
            'headers': {}
        }
        
        # Настраиваем схему с валидацией
        self.mock_schema.validate_data = Mock()
        
        # Act
        client = B3Client("https://api.test.com", "test_token", transport=mock_transport)
        
        # Assert
        self.assertIs(client.transport, mock_transport)
        boroughs = client.dataset(TestDatasets.BOROUGHS.value)
        result = boroughs.create({"name": "Test"})
        
        # Проверяем что валидация была вызвана
        self.mock_schema.validate_data.assert_called_once_with({"name": "Test"})
        
        # Проверяем что mock был вызван
        mock_transport.request.assert_called()
        self.assertEqual(result['id'], 1)


class TestB3SDKExceptions(BaseUnitTest):
    """Тесты исключений B3SDK."""
    
    def test_exception_imports(self):
        """Тест импорта всех исключений."""
        # Act & Assert - импорты не должны вызывать ошибок
        from b3sdk import (
            B3SDKException,
            ValidationError,
            NotFoundError,
            PermissionError,
            NetworkError,
            SchemaValidationError,
            PermissionDeniedError,
            ConfigurationError,
            InitializationError
        )
    
    def test_validation_error_creation(self):
        """Тест создания ValidationError с деталями."""
        # Arrange
        from b3sdk import ValidationError
        
        validation_errors = {
            "name": ["Field is required"],
            "email": ["Invalid email format"]
        }
        
        # Act
        error = ValidationError(validation_errors)
        
        # Assert
        self.assertIn("Validation failed", str(error))
        self.assertEqual(error.validation_errors, validation_errors)
        self.assertEqual(error.validation_errors["name"], ["Field is required"])
    
    def test_not_found_error(self):
        """Тест NotFoundError."""
        # Arrange & Act
        from b3sdk import NotFoundError
        error = NotFoundError("User", "123")
        
        # Assert
        self.assertIn("User", str(error))
        self.assertIn("123", str(error))
        # Проверяем через details, так как атрибуты не сохраняются напрямую
        self.assertEqual(error.details.get('resource_type'), "User")
        self.assertEqual(error.details.get('resource_id'), "123")
    
    def test_permission_error(self):
        """Тест PermissionError."""
        # Arrange & Act
        from b3sdk import PermissionError
        error = PermissionError("admin", "Insufficient privileges")
        
        # Assert
        self.assertEqual(error.required_permission, "admin")
        self.assertIn("Insufficient privileges", str(error))
    
    def test_network_error(self):
        """Тест NetworkError."""
        # Arrange & Act
        from b3sdk import NetworkError
        error = NetworkError(404, "Not Found")
        
        # Assert
        # NetworkError сохраняет status_code как атрибут
        self.assertEqual(error.status_code, 404)
        self.assertIn("Not Found", str(error))


class TestHttpTransport(BaseUnitTest):
    """Тесты HTTP транспорта."""
    
    def test_transport_initialization(self):
        """Тест инициализации HttpTransport."""
        # Arrange & Act
        from b3sdk.transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com", "test_token")
        
        # Assert - должен добавить /api к base_url
        self.assertEqual(transport.base_url, "https://api.test.com/api")
        self.assertEqual(transport.token, "test_token")
        self.assertEqual(transport.timeout, 30.0)
    
    def test_transport_with_api_suffix(self):
        """Тест что /api не дублируется если уже есть."""
        # Arrange & Act
        from b3sdk.transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com/api", "test_token")
        
        # Assert - не должен добавить еще один /api
        self.assertEqual(transport.base_url, "https://api.test.com/api")
    
    def test_mock_request_in_test_environment(self):
        """Тест mock поведения в тестовом окружении."""
        # Arrange
        from b3sdk.transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com", "test_token")
        
        # Act - в тестовом окружении должен вернуть mock ответ
        response = transport.request('GET', '/test/')
        
        # Assert
        self.assertTrue(response['success'])
        self.assertEqual(response['status_code'], 200)
        self.assertIn('json', response)
        self.assertIn('headers', response)


if __name__ == '__main__':
    unittest.main(verbosity=2)