"""
Тесты для метода get_description() в DatasetSchema.

Проверяет корректное извлечение описания датасета из различных форматов схем.
"""
import unittest
from unittest.mock import Mock, patch
from b3sdk._core.dataset_schema import DatasetSchema
from tests import test_context


@test_context(
    purpose="Тестирует публичный метод get_description() для DatasetSchema",
    covers=["b3sdk._core.dataset_schema.DatasetSchema.get_description"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "refactoring", "encapsulation"],
    ai_hints={
        "when_to_modify": "При изменении логики извлечения описания датасета",
        "when_to_delete": "Если описание будет храниться по-другому",
        "when_to_add": "При добавлении новых форматов схем"
    }
)
class TestDatasetSchemaGetDescription(unittest.TestCase):
    """Тесты для метода get_description()."""
    
    def test_get_description_from_multi_dataset_format(self):
        """Тест получения описания из multi-dataset формата."""
        # Arrange
        schema_data = {
            "datasets": [
                {
                    "code": "test_dataset",
                    "name": "Test Dataset",
                    "description": "Тестовое описание датасета"
                }
            ]
        }
        schema = DatasetSchema(schema_data, "test_dataset")
        
        # Act
        description = schema.get_description()
        
        # Assert
        self.assertEqual(description, "Тестовое описание датасета")
        
    def test_get_description_missing_description_field(self):
        """Тест когда поле description отсутствует."""
        # Arrange
        schema_data = {
            "datasets": [
                {
                    "code": "test_dataset",
                    "name": "Test Dataset"
                    # description отсутствует
                }
            ]
        }
        schema = DatasetSchema(schema_data, "test_dataset")
        
        # Act
        description = schema.get_description()
        
        # Assert
        self.assertIsNone(description)
        
    def test_get_description_from_single_dataset_format(self):
        """Тест получения описания из single dataset формата."""
        # Arrange
        schema_data = {
            "datasets": [
                {
                    "code": "territories",
                    "name": "Territories",
                    "description": "Территории для демонстрации",
                    "attributes": []
                }
            ]
        }
        schema = DatasetSchema(schema_data, "territories")
        
        # Act
        description = schema.get_description()
        
        # Assert
        self.assertEqual(description, "Территории для демонстрации")
        
    def test_get_description_empty_datasets(self):
        """Тест когда список датасетов пуст."""
        # Arrange
        schema_data = {
            "datasets": []
        }
        schema = DatasetSchema(schema_data, "test_dataset")
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            description = schema.get_description()
            
        # Assert error message
        self.assertIn("No datasets found", str(context.exception))
            
    def test_get_description_dataset_not_found(self):
        """Тест когда датасет не найден в схеме."""
        # Arrange
        schema_data = {
            "datasets": [
                {
                    "code": "other_dataset",
                    "name": "Other Dataset"
                }
            ]
        }
        schema = DatasetSchema(schema_data, "test_dataset")
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            description = schema.get_description()
            
        # Assert error message
        self.assertIn("Dataset with code 'test_dataset' not found", str(context.exception))
            

if __name__ == "__main__":
    unittest.main()