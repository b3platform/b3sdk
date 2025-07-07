"""Unit тесты для DatasetPlatformAPI."""

import unittest
from unittest.mock import Mock, patch, mock_open, MagicMock
import logging


class TestDatasetPlatformAPI(unittest.TestCase):
    """Тесты для основного API платформы."""
    
    def setUp(self):
        """Подготовка к тестам."""
        self.dataset_code = "test_dataset"
        self.schema = Mock()
        self.schema.model_code = "test_model"
        self.schema.validate_structure = Mock()
        self.transport = Mock()
        
        # RED: DatasetPlatformAPI не существует
        from b3sdk.core.platform.api import DatasetPlatformAPI
        self.api = DatasetPlatformAPI(
            self.dataset_code,
            self.schema,
            self.transport
        )
    
    def test_init(self):
        """Тест инициализации API."""
        from b3sdk.core.platform.api import DatasetPlatformAPI
        
        api = DatasetPlatformAPI("dataset", self.schema, self.transport)
        self.assertEqual(api._dataset_code, "dataset")
        self.assertEqual(api._schema, self.schema)
        self.assertIsNotNone(api._adapter)
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', mock_open(read_data='{"code": "test_dataset", "attributes": [{"code": "name", "type": "text"}]}'))
    def test_create_success_new_dataset(self, mock_find_schema):
        """Тест успешного создания нового датасета."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Arrange
        mock_find_schema.return_value = "/path/to/test_dataset.json"
        self.api._adapter.check_exists = Mock(return_value=False)
        self.api._adapter.register_dataset_from_dict = Mock(return_value={
            'success': True,
            'created': ['test_dataset'],
            'updated': [],
            'warnings': ['Рекомендуется добавить индексы']
        })
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertTrue(result.success)
        self.assertIn("успешно создан", result.message)
        self.assertEqual(result.dataset_id, "test_dataset")
        self.assertEqual(result.warnings, ['Рекомендуется добавить индексы'])
        
        # Проверяем вызовы
        self.api._adapter.check_exists.assert_called_once_with(self.dataset_code)
        self.api._adapter.register_dataset_from_dict.assert_called_once()
    
    def test_create_with_import_schema_response_format(self):
        """Тест создания с обработкой ответа от import_schema эндпоинта."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=False)
        # Ответ в формате import_schema
        self.api._adapter.register_dataset_from_dict = Mock(return_value={
            'success': True,
            'created': {
                'datasets': ['test_dataset'],
                'statuses': [],
                'forms': []
            },
            'updated': {},
            'warnings': ['Рекомендуется добавить индексы']
        })
        
        # Act
        with patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file', return_value="/path/to/test_dataset.json"):
            with patch('builtins.open', mock_open(read_data='{"code": "test_dataset", "attributes": []}')):
                result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertTrue(result.success)
        self.assertIn("успешно создан", result.message)
        self.assertEqual(result.dataset_id, "test_dataset")
        self.assertEqual(result.warnings, ['Рекомендуется добавить индексы'])
    
    def test_create_idempotent_existing_dataset(self):
        """Тест идемпотентности - датасет уже существует."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=True)
        self.api._adapter.register_schema = Mock()  # Не должен вызываться
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertTrue(result.success)
        self.assertIn("уже существует", result.message)
        self.assertEqual(result.dataset_id, self.dataset_code)
        
        # register_schema не должен вызываться
        self.api._adapter.register_schema.assert_not_called()
    
    def test_create_error_handling(self):
        """Тест обработки ошибок при создании."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=False)
        self.api._adapter.register_dataset_from_dict = Mock(
            side_effect=Exception("Connection refused")
        )
        self.api._adapter.sanitize_error = Mock(
            return_value="Сервис временно недоступен"
        )
        
        # Act
        with patch('b3sdk.core.platform.api.logger') as mock_logger:
            result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertFalse(result.success)
        self.assertEqual(result.message, "Сервис временно недоступен")
        self.assertIsNone(result.dataset_id)
        
        # Проверяем логирование
        mock_logger.error.assert_called_once()
    
    def test_create_failed_response(self):
        """Тест обработки неудачного ответа от платформы."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=False)
        self.api._adapter.register_dataset_from_dict = Mock(return_value={
            'success': False,
            'error': 'Schema validation failed',
            'details': 'Missing required fields'
        })
        
        # Act
        with patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file', return_value="/path/to/test_dataset.json"):
            with patch('builtins.open', mock_open(read_data='{"code": "test_dataset", "attributes": []}')):
                result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertFalse(result.success)
        self.assertIn("Failed to create dataset", result.message)
        self.assertIsNone(result.dataset_id)
    
    def test_create_schema_not_found(self):
        """Тест обработки отсутствующей схемы."""
        from b3sdk.core.platform.types import PlatformOperationResult
        from b3sdk.types.exceptions import SchemaNotFoundError
        
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=False)
        
        # Act
        with patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file', return_value=None):
            result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertFalse(result.success)
        self.assertIn("schema file not found", result.message)
    
    def test_exists_true(self):
        """Тест проверки существования - датасет существует."""
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=True)
        
        # Act
        exists = self.api.exists()
        
        # Assert
        self.assertTrue(exists)
        self.api._adapter.check_exists.assert_called_once_with(self.dataset_code)
    
    def test_exists_false(self):
        """Тест проверки существования - датасет не существует."""
        # Arrange
        self.api._adapter.check_exists = Mock(return_value=False)
        
        # Act
        exists = self.api.exists()
        
        # Assert
        self.assertFalse(exists)
    
    def test_exists_error_handling(self):
        """Тест обработки ошибок при проверке существования."""
        # Arrange
        self.api._adapter.check_exists = Mock(
            side_effect=Exception("Network error")
        )
        
        # Act
        with patch('b3sdk.core.platform.api.logger') as mock_logger:
            exists = self.api.exists()
        
        # Assert
        self.assertFalse(exists)  # При ошибке возвращаем False
        mock_logger.warning.assert_called_once()
    
    def test_validate_success(self):
        """Тест успешной валидации."""
        from b3sdk.core.platform.types import ValidationResult
        
        # Arrange
        # Локальная валидация проходит
        self.schema.validate_structure.return_value = None
        
        # Удаленная валидация
        self.api._adapter.validate_schema = Mock(return_value={
            'valid': True,
            'errors': [],
            'warnings': ['Рекомендуется добавить описание поля']
        })
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertTrue(result.is_valid)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.warnings, ['Рекомендуется добавить описание поля'])
        
        # Проверяем вызовы
        self.schema.validate_structure.assert_called_once()
        self.api._adapter.validate_schema.assert_called_once_with(
            self.dataset_code,
            self.schema
        )
    
    def test_validate_local_error(self):
        """Тест валидации с локальной ошибкой."""
        from b3sdk.types.exceptions import ValidationError
        from b3sdk.core.platform.types import ValidationResult
        
        # Arrange
        self.schema.validate_structure.side_effect = ValidationError(
            {'name': ["Поле обязательно для заполнения"]},
            "Поле 'name' обязательно"
        )
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("Локальная валидация:", result.errors[0])
        self.assertIn("Поле 'name' обязательно", result.errors[0])
        
        # Удаленная валидация не должна вызываться при локальной ошибке
        # (проверим это косвенно - не мокаем validate_schema)
    
    def test_validate_remote_error(self):
        """Тест валидации с удаленной ошибкой."""
        from b3sdk.core.platform.types import ValidationResult
        
        # Arrange
        self.schema.validate_structure.return_value = None  # Локальная OK
        
        self.api._adapter.validate_schema = Mock(return_value={
            'valid': False,
            'errors': ['Неверный формат поля INN', 'Недопустимый тип поля'],
            'warnings': []
        })
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(result.errors, ['Неверный формат поля INN', 'Недопустимый тип поля'])
    
    def test_validate_platform_error(self):
        """Тест валидации при ошибке платформы."""
        from b3sdk.core.platform.types import ValidationResult
        
        # Arrange
        self.schema.validate_structure.return_value = None  # Локальная OK
        
        self.api._adapter.validate_schema = Mock(
            side_effect=Exception("Platform error")
        )
        self.api._adapter.sanitize_error = Mock(
            return_value="Ошибка платформы"
        )
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("Ошибка валидации платформы:", result.errors[0])
        self.assertIn("Ошибка платформы", result.errors[0])
    
    def test_adapter_initialization(self):
        """Тест что адаптер правильно инициализируется."""
        from b3sdk.core.platform.adapter import PortalBuilderAdapter
        
        # Проверяем что адаптер создан с правильным транспортом
        self.assertIsInstance(self.api._adapter, PortalBuilderAdapter)
        self.assertEqual(self.api._adapter._transport, self.transport)


if __name__ == '__main__':
    unittest.main()