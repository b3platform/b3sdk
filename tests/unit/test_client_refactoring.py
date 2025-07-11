"""
Тесты для рефакторинга B3Client с устранением дублирования и нарушений инкапсуляции.

Проверяет что новые приватные методы корректно извлекают информацию о полях.
"""
import unittest
from unittest.mock import Mock, patch
from typing import Dict, Any
from b3sdk.client import B3Client
from b3sdk._core.dataset_registry import DatasetRegistry
from tests import test_context


@test_context(
    purpose="Тестирует рефакторинг B3Client после архитектурного ревью",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "refactoring", "encapsulation"],
    ai_hints={
        "when_to_modify": "При изменении логики извлечения информации о полях",
        "when_to_delete": "Если архитектура изменится существенно",
        "when_to_add": "При добавлении новых методов извлечения данных"
    }
)
class TestB3ClientRefactoring(unittest.TestCase):
    """Тесты рефакторинга B3Client."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем mock для схемы
        self.mock_schema = Mock()
        self.mock_schema.dataset_name = "Test Dataset"
        self.mock_schema.get_description = Mock(return_value="Test description")
        
        # Создаем mock для поля
        self.mock_field = Mock()
        self.mock_field.code = "test_field"
        self.mock_field.type_string = "string"
        self.mock_field.required = True
        self.mock_field.metadata = {
            "description": "Test field description",
            "choices": ["option1", "option2"]
        }
        
        # Системное поле
        self.mock_system_field = Mock()
        self.mock_system_field.code = "_system_field"
        self.mock_system_field.type_string = "string"
        self.mock_system_field.required = False
        
        # Мокаем get_fields чтобы вернуть поля
        self.mock_schema.get_fields = Mock(return_value=[self.mock_field, self.mock_system_field])
        
        # Патчим DatasetRegistry
        self.registry_patcher = patch('b3sdk.client.DatasetRegistry.get_schema')
        self.mock_get_schema = self.registry_patcher.start()
        self.mock_get_schema.return_value = self.mock_schema
        
        # Создаем клиент
        self.client = B3Client.from_token("https://api.test.com", "test_token")
        
    def tearDown(self):
        """Очистка после тестов."""
        self.registry_patcher.stop()
        
    def test_get_dataset_structure_uses_public_method_for_description(self):
        """Тест что get_dataset_structure использует публичный метод get_description()."""
        # Act
        structure = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        self.mock_schema.get_description.assert_called_once()
        self.assertEqual(structure["description"], "Test description")
        
    def test_get_dataset_structure_handles_none_description(self):
        """Тест обработки None в описании."""
        # Arrange
        self.mock_schema.get_description.return_value = None
        
        # Act
        structure = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        self.assertIsNone(structure["description"])
        
    def test_extract_field_info_private_method(self):
        """Тест что приватный метод _extract_field_info корректно извлекает информацию."""
        # Поскольку метод приватный, тестируем через публичный API
        # Act
        structure = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        # Проверяем что системное поле отфильтровано
        self.assertNotIn("_system_field", structure["fields"])
        
        # Проверяем что обычное поле включено с правильной информацией
        self.assertIn("test_field", structure["fields"])
        field_info = structure["fields"]["test_field"]
        self.assertEqual(field_info["type"], "string")
        self.assertTrue(field_info["required"])
        self.assertEqual(field_info["description"], "Test field description")
        self.assertEqual(field_info["choices"], ["option1", "option2"])
        
    def test_enum_values_fallback(self):
        """Тест что enum_values используется когда choices отсутствует."""
        # Arrange
        self.mock_field.metadata = {
            "description": "Test field",
            "enum_values": ["val1", "val2"]
        }
        
        # Act
        structure = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        field_info = structure["fields"]["test_field"]
        self.assertEqual(field_info["choices"], ["val1", "val2"])
        
    def test_no_metadata_field(self):
        """Тест поля без метаданных."""
        # Arrange
        self.mock_field.metadata = None
        
        # Act
        structure = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        field_info = structure["fields"]["test_field"]
        self.assertNotIn("description", field_info)
        self.assertNotIn("choices", field_info)
        
    def test_empty_structure_private_method(self):
        """Тест приватного метода _empty_structure через публичный API."""
        # Arrange
        self.mock_get_schema.return_value = None
        
        # Act
        structure = self.client.get_dataset_structure("missing_dataset")
        
        # Assert
        self.assertEqual(structure["code"], "missing_dataset")
        self.assertEqual(structure["name"], "Missing Dataset")
        self.assertEqual(structure["fields"], {})
        self.assertIsNone(structure["description"])
        

if __name__ == "__main__":
    unittest.main()