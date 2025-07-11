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
            
    def test_all_dataset_formats_return_consistent_fields(self):
        """Проверка что все форматы датасетов возвращают поля в едином формате."""
        test_cases = [
            {
                "dataset": "territories",
                "expected_name": "Territories",
                "expected_description": "Территории для демонстрации",
                "check_fields": {
                    "id": {"type": "number", "required": True},
                    "name": {"type": "string", "required": True},
                    "type": {"type": "string", "required": False}
                }
            },
            {
                "dataset": "waste_site",
                "expected_name": "МНО (места накопления отходов)",
                "expected_description": None,  # Не все датасеты имеют описание
                "check_fields": {
                    "id": {"type": "int", "required": False},
                    "address": {"type": "text", "required": False},
                    "category": {"type": "enum", "required": False, "has_choices": True}
                }
            }
        ]
        
        for case in test_cases:
            with self.subTest(dataset=case["dataset"]):
                # Act
                structure = self.client.get_dataset_structure(case["dataset"])
                
                # Assert базовая структура
                self.assertEqual(structure["code"], case["dataset"])
                self.assertEqual(structure["name"], case["expected_name"])
                if case["expected_description"]:
                    self.assertEqual(structure["description"], case["expected_description"])
                
                # Assert поля
                fields = structure["fields"]
                for field_name, expected in case["check_fields"].items():
                    self.assertIn(field_name, fields, f"Поле {field_name} должно быть в структуре")
                    field = fields[field_name]
                    
                    self.assertEqual(field["type"], expected["type"])
                    self.assertEqual(field["required"], expected["required"])
                    
                    if expected.get("has_choices"):
                        self.assertIn("choices", field, f"Поле {field_name} должно содержать choices")
            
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
            


if __name__ == "__main__":
    unittest.main()