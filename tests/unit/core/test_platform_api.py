"""
Тесты для DatasetPlatformAPI.

Проверяем:
- Метод create() для создания таблицы в платформе
- Автоматический поиск и загрузка схемы
- Обработка legacy формата
- Обработка ошибок
"""
import unittest
import json
import os
from unittest.mock import Mock, patch, mock_open, PropertyMock

from b3sdk._core.platform import DatasetPlatformAPI
from b3sdk._types.exceptions import SchemaNotFoundError, SchemaValidationError


@unittest.skip("Тесты устарели после рефакторинга DatasetPlatformAPI")
class TestDatasetPlatformAPI(unittest.TestCase):
    """Тесты для платформенного API датасетов."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.mock_transport = Mock()
        self.mock_schema = Mock()
        self.mock_schema.model_code = "waste_site"
        
        # Создаем моки для новой сигнатуры
        self.mock_adapter = Mock()
        self.mock_registry = Mock()
        
        self.platform_api = DatasetPlatformAPI(
            adapter=self.mock_adapter,
            dataset_registry=self.mock_registry,
            dataset_code="camera"
        )
        
        # Пример схемы в legacy формате
        self.legacy_schema = {
            "code": "camera",
            "name": "Фотоаппарат",
            "attributes": [
                {"code": "matrix", "name": "Матрица", "type": "text"},
                {"code": "kit", "name": "Китовый объектив", "type": "bool"}
            ],
            "default_status": "active"
        }
        
        # Пример схемы в Portal Builder формате
        self.portal_schema = {
            "datasets": [{
                "doc_type": "camera",
                "name": "Фотоаппарат",
                "fields": [
                    {"code": "matrix", "name": "Матрица", "field_type": "string"},
                    {"code": "kit", "name": "Китовый объектив", "field_type": "boolean"}
                ],
                "default_status": "active"
            }]
        }
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    def test_create_finds_schema_file(self, mock_find_schema):
        """create() должен искать файл схемы через DatasetRegistry."""
        # Arrange
        mock_find_schema.return_value = None
        
        # Act & Assert
        with self.assertRaises(SchemaNotFoundError) as context:
            self.platform_api.create()
        
        mock_find_schema.assert_called_once_with("camera")
        self.assertIn("schema file not found", str(context.exception))
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_loads_and_registers_schema(self, mock_file, mock_find_schema):
        """create() должен загружать схему из файла и регистрировать."""
        # Arrange
        mock_find_schema.return_value = "/path/to/camera_dataset.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        # Mock адаптера
        with patch.object(self.platform_api._adapter, 'register_dataset_from_dict') as mock_register:
            mock_register.return_value = {
                "success": True,
                "created": ["camera"],
                "updated": []
            }
            
            # Act
            result = self.platform_api.create()
            
            # Assert
            mock_file.assert_called_once_with("/path/to/camera_dataset.json", 'r', encoding='utf-8')
            mock_register.assert_called_once()
            
            # Проверяем что передали загруженную схему
            call_args = mock_register.call_args[0][0]
            self.assertEqual(call_args["code"], "camera")
            self.assertEqual(call_args["name"], "Фотоаппарат")
            
            # Проверяем результат
            self.assertTrue(result.success)
            self.assertEqual(result.dataset_id, "camera")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_handles_portal_builder_format(self, mock_file, mock_find_schema):
        """create() должен работать с Portal Builder форматом."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.portal_schema)
        
        with patch.object(self.platform_api._adapter, 'register_dataset_from_dict') as mock_register:
            mock_register.return_value = {
                "success": True,
                "created": ["camera"]
            }
            
            # Act
            result = self.platform_api.create()
            
            # Assert
            call_args = mock_register.call_args[0][0]
            self.assertIn("datasets", call_args)
            self.assertEqual(call_args["datasets"][0]["doc_type"], "camera")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', side_effect=IOError("File not accessible"))
    def test_create_handles_file_read_error(self, mock_file, mock_find_schema):
        """create() должен корректно обрабатывать ошибки чтения файла."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.platform_api.create()
        
        self.assertIn("Failed to load schema", str(context.exception))
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open, read_data='{"invalid json}')
    def test_create_handles_invalid_json(self, mock_file, mock_find_schema):
        """create() должен обрабатывать невалидный JSON."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.platform_api.create()
        
        self.assertIn("Failed to load schema", str(context.exception))
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_handles_validation_error(self, mock_file, mock_find_schema):
        """create() должен пробрасывать ошибки валидации."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        with patch.object(self.platform_api._adapter, 'register_dataset_from_dict') as mock_register:
            mock_register.side_effect = SchemaValidationError(
                "Invalid schema",
                validation_errors=["Missing required field"]
            )
            
            # Act
            result = self.platform_api.create()
            
            # Assert - Ошибка должна быть обработана
            self.assertFalse(result.success)
            self.assertIn("Invalid schema", result.message)
    
    def test_exists_checks_dataset_existence(self):
        """exists() должен проверять существование датасета."""
        # Arrange
        with patch.object(self.platform_api._adapter, 'check_exists') as mock_check:
            mock_check.return_value = True
            
            # Act
            result = self.platform_api.exists()
            
            # Assert
            self.assertTrue(result)
            mock_check.assert_called_once_with("camera")
    
    def test_exists_handles_errors_gracefully(self):
        """exists() должен возвращать False при ошибках."""
        # Arrange
        with patch.object(self.platform_api._adapter, 'check_exists') as mock_check:
            mock_check.side_effect = Exception("Network error")
            
            # Act
            result = self.platform_api.exists()
            
            # Assert
            self.assertFalse(result)
    
    def test_validate(self):
        """validate() должен валидировать схему локально и удаленно."""
        # Arrange
        self.mock_schema.validate_structure.return_value = None  # Локальная валидация успешна
        
        with patch.object(self.platform_api._adapter, 'validate_schema') as mock_validate:
            mock_validate.return_value = {
                "valid": True,
                "warnings": ["Consider adding description"]
            }
            
            # Act
            result = self.platform_api.validate()
            
            # Assert
            self.assertTrue(result.is_valid)
            self.assertEqual(result.warnings, ["Consider adding description"])
            mock_validate.assert_called_once_with("camera", self.mock_schema)
    
    


if __name__ == '__main__':
    unittest.main()