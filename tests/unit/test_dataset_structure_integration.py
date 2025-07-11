"""
Интеграционные тесты для проверки работы со структурой датасетов.

Проверяет работу с разными форматами схем (doc_type и multi-dataset).
"""
import unittest
import os
from pathlib import Path
from tests import test_context
from b3sdk.client import B3Client
from b3sdk._core.dataset_service import DatasetRepository


@test_context(
    purpose="Интеграционные тесты для работы со структурой датасетов в разных форматах",
    covers=[
        "b3sdk.client.B3Client.get_dataset_structure",
        "b3sdk._core.dataset_service.DatasetRepository.get_fields"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["integration", "schema", "formats"],
    ai_hints={
        "when_to_modify": "При изменении форматов схем или добавлении новых",
        "when_to_delete": "Если будет унифицирован формат схем",
        "when_to_add": "При добавлении поддержки новых форматов схем"
    }
)
class TestDatasetStructureIntegration(unittest.TestCase):
    """Интеграционные тесты для работы со структурой датасетов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Устанавливаем переменную окружения для поиска схем
        self.original_paths = os.environ.get('B3SDK_DATASET_PATHS')
        test_datasets_path = Path(__file__).parent.parent / "datasets"
        datasets_path = Path(__file__).parent.parent.parent / "datasets"
        os.environ['B3SDK_DATASET_PATHS'] = f"{test_datasets_path}:{datasets_path}"
        
        # Создаем клиент в mock режиме
        self.client = B3Client.from_token("https://api.test.com", "test_token", use_mock=True)
        
    def tearDown(self):
        """Восстановление окружения."""
        if self.original_paths:
            os.environ['B3SDK_DATASET_PATHS'] = self.original_paths
        else:
            os.environ.pop('B3SDK_DATASET_PATHS', None)
            
    def test_get_dataset_structure_with_single_dataset_format(self):
        """Проверка работы с форматом single dataset (territories)."""
        # Act
        structure = self.client.get_dataset_structure("territories")
        
        # Assert
        self.assertEqual(structure["code"], "territories")
        self.assertEqual(structure["name"], "Territories")
        self.assertEqual(structure["description"], "Территории для демонстрации")
        
        # Проверяем поля
        fields = structure["fields"]
        self.assertIn("id", fields)
        self.assertIn("name", fields)
        self.assertIn("type", fields)
        self.assertIn("status", fields)
        
        # Проверяем характеристики полей
        self.assertEqual(fields["id"]["type"], "number")
        self.assertTrue(fields["id"]["required"])
        
        self.assertEqual(fields["name"]["type"], "string")
        self.assertTrue(fields["name"]["required"])
        
        self.assertEqual(fields["type"]["type"], "string")
        self.assertFalse(fields["type"]["required"])
        
    def test_get_dataset_structure_with_multi_dataset_format(self):
        """Проверка работы с форматом multi-dataset (waste_site)."""
        # Act
        structure = self.client.get_dataset_structure("waste_site")
        
        # Assert
        self.assertEqual(structure["code"], "waste_site")
        self.assertEqual(structure["name"], "МНО (места накопления отходов)")
        
        # Проверяем некоторые поля
        fields = structure["fields"]
        self.assertIn("id", fields)
        self.assertIn("address", fields)
        self.assertIn("category", fields)
        
        # Проверяем типы
        self.assertEqual(fields["id"]["type"], "int")
        self.assertEqual(fields["address"]["type"], "text")
        self.assertEqual(fields["category"]["type"], "enum")
        
        # Проверяем enum values
        # В схеме указано enum_values, проверим что оно преобразовалось в choices
        if "choices" in fields["category"]:
            self.assertEqual(fields["category"]["choices"], ["1", "2", "3", "4", "5"])
            
    def test_get_fields_method_on_repository(self):
        """Проверка метода get_fields() на DatasetRepository."""
        # Arrange
        dataset = self.client.dataset("test_b3sdk")
        
        # Act
        fields = dataset.get_fields()
        
        # Assert
        self.assertIsInstance(fields, dict)
        self.assertIn("name", fields)
        self.assertIn("description", fields)
        self.assertIn("value", fields)
        self.assertIn("is_active", fields)
        
        # Проверяем структуру поля
        name_field = fields["name"]
        self.assertEqual(name_field["type"], "text")
        self.assertTrue(name_field["required"])
        
    def test_get_dataset_structure_handles_missing_schema(self):
        """Проверка обработки отсутствующей схемы."""
        # Act
        structure = self.client.get_dataset_structure("non_existent_dataset")
        
        # Assert
        self.assertEqual(structure["code"], "non_existent_dataset")
        self.assertEqual(structure["name"], "Non Existent Dataset")
        self.assertEqual(structure["fields"], {})
        self.assertIsNone(structure["description"])
        
    def test_system_fields_are_filtered(self):
        """Проверка фильтрации системных полей."""
        # Создаем тестовую схему с системными полями
        # Для этого теста используем существующий датасет
        dataset = self.client.dataset("test_b3sdk")
        fields = dataset.get_fields()
        
        # Assert - системные поля не должны быть в результате
        for field_name in fields:
            self.assertFalse(field_name.startswith('_'), 
                           f"Системное поле {field_name} не должно быть в результате")
            
    def test_dataset_with_description_in_schema(self):
        """Проверка получения описания из схемы."""
        # Act
        structure = self.client.get_dataset_structure("territories")
        
        # Assert
        self.assertIsNotNone(structure.get("description"))
        self.assertEqual(structure["description"], "Территории для демонстрации")


if __name__ == "__main__":
    unittest.main()