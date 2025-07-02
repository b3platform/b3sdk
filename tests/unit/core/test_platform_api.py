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

from b3sdk.core.platform import DatasetPlatformAPI
from b3sdk.types.exceptions import SchemaNotFoundError, SchemaValidationError


class TestDatasetPlatformAPI(unittest.TestCase):
    """Тесты для платформенного API датасетов."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.mock_transport = Mock()
        self.mock_schema = Mock()
        self.mock_schema.model_code = "waste_site"
        
        self.platform_api = DatasetPlatformAPI(
            dataset_code="camera",
            schema=self.mock_schema,
            transport=self.mock_transport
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
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    def test_create_finds_schema_file(self, mock_find_schema):
        """create() должен искать файл схемы через DatasetRegistry."""
        # Arrange
        mock_find_schema.return_value = None
        
        # Act & Assert
        with self.assertRaises(SchemaNotFoundError) as context:
            self.platform_api.create()
        
        mock_find_schema.assert_called_once_with("camera")
        self.assertIn("schema file not found", str(context.exception))
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_loads_and_registers_schema(self, mock_file, mock_find_schema):
        """create() должен загружать схему из файла и регистрировать."""
        # Arrange
        mock_find_schema.return_value = "/path/to/camera_dataset.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        # Mock регистратора
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.register_schema.return_value = {
                "success": True,
                "created": ["camera"],
                "updated": []
            }
            
            # Act
            result = self.platform_api.create()
            
            # Assert
            mock_file.assert_called_once_with("/path/to/camera_dataset.json", 'r', encoding='utf-8')
            mock_registrator.register_schema.assert_called_once()
            
            # Проверяем что передали загруженную схему
            call_args = mock_registrator.register_schema.call_args[0][0]
            self.assertEqual(call_args["code"], "camera")
            self.assertEqual(call_args["name"], "Фотоаппарат")
            
            # Проверяем результат
            self.assertTrue(result["success"])
            self.assertEqual(result["created"], ["camera"])
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_handles_portal_builder_format(self, mock_file, mock_find_schema):
        """create() должен работать с Portal Builder форматом."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.portal_schema)
        
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.register_schema.return_value = {
                "success": True,
                "created": ["camera"]
            }
            
            # Act
            result = self.platform_api.create()
            
            # Assert
            call_args = mock_registrator.register_schema.call_args[0][0]
            self.assertIn("datasets", call_args)
            self.assertEqual(call_args["datasets"][0]["doc_type"], "camera")
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', side_effect=IOError("File not accessible"))
    def test_create_handles_file_read_error(self, mock_file, mock_find_schema):
        """create() должен корректно обрабатывать ошибки чтения файла."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.platform_api.create()
        
        self.assertIn("Failed to load schema", str(context.exception))
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open, read_data='{"invalid json}')
    def test_create_handles_invalid_json(self, mock_file, mock_find_schema):
        """create() должен обрабатывать невалидный JSON."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.platform_api.create()
        
        self.assertIn("Failed to load schema", str(context.exception))
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_create_handles_validation_error(self, mock_file, mock_find_schema):
        """create() должен пробрасывать ошибки валидации."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.register_schema.side_effect = SchemaValidationError(
                "Invalid schema",
                validation_errors=["Missing required field"]
            )
            
            # Act & Assert
            with self.assertRaises(SchemaValidationError):
                self.platform_api.create()
    
    def test_exists_checks_dataset_existence(self):
        """exists() должен проверять существование датасета."""
        # Arrange
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.check_dataset_exists.return_value = True
            
            # Act
            result = self.platform_api.exists()
            
            # Assert
            self.assertTrue(result)
            mock_registrator.check_dataset_exists.assert_called_once_with("camera")
    
    def test_exists_handles_errors_gracefully(self):
        """exists() должен возвращать False при ошибках."""
        # Arrange
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.check_dataset_exists.side_effect = Exception("Network error")
            
            # Act
            result = self.platform_api.exists()
            
            # Assert
            self.assertFalse(result)
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_validate_schema(self, mock_file, mock_find_schema):
        """validate_schema() должен валидировать локальную схему."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        with patch('b3sdk.core.platform.DatasetPlatformAPI.registrator', new_callable=PropertyMock) as mock_registrator_prop:
            mock_registrator = Mock()
            mock_registrator_prop.return_value = mock_registrator
            mock_registrator.validate_schema.return_value = {
                "valid": True,
                "warnings": ["Consider adding description"]
            }
            
            # Act
            result = self.platform_api.validate_schema()
            
            # Assert
            self.assertTrue(result["valid"])
            self.assertEqual(result["warnings"], ["Consider adding description"])
            mock_registrator.validate_schema.assert_called_once()
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', new_callable=mock_open)
    def test_get_schema_info(self, mock_file, mock_find_schema):
        """get_schema_info() должен возвращать информацию о схеме."""
        # Arrange
        mock_find_schema.return_value = "/path/to/schema.json"
        mock_file.return_value.read.return_value = json.dumps(self.legacy_schema)
        
        # Act
        info = self.platform_api.get_schema_info()
        
        # Assert
        self.assertEqual(info["dataset_code"], "camera")
        self.assertTrue(info["schema_found"])
        self.assertEqual(info["schema_path"], "/path/to/schema.json")
        self.assertEqual(info["format"], "legacy")
        self.assertEqual(info["attributes_count"], 2)
    
    def test_lazy_registrator_initialization(self):
        """Registrator должен инициализироваться лениво."""
        # Assert - registrator еще не создан  
        # Проверяем через hasattr так как это property
        self.assertFalse(hasattr(self.platform_api, '_registrator'))
        
        # Act - обращение к свойству
        with patch('b3sdk.core.dataset_registrator.DatasetRegistrator') as mock_registrator_class:
            registrator = self.platform_api.registrator
            
            # Assert - registrator создан
            mock_registrator_class.assert_called_once_with(
                transport=self.mock_transport,
                base_url="/api/portal-builder"
            )
            self.assertIsNotNone(registrator)


if __name__ == '__main__':
    unittest.main()