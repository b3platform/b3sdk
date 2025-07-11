"""
Тесты для метода DatasetRepository.get_fields()

Проверяет корректность получения информации о полях датасета.
"""
import unittest
from unittest.mock import Mock
from tests import test_context
from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._types.field import Field


@test_context(
    purpose="Тестирует метод DatasetRepository.get_fields() для получения информации о полях",
    covers=["b3sdk._core.dataset_service.DatasetRepository.get_fields"],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.field.Field"
    ],
    patterns=["unit", "repository", "schema"],
    ai_hints={
        "when_to_modify": "При изменении формата возвращаемых данных о полях",
        "when_to_delete": "Если метод get_fields() будет удален из API",
        "when_to_add": "При добавлении новых параметров фильтрации полей"
    }
)
class TestDatasetRepositoryGetFields(unittest.TestCase):
    """Тесты для метода DatasetRepository.get_fields()."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.schema = Mock()
        self.schema.model_code = "territories"
        self.schema.dataset_code = "territories"
        self.schema.dataset_name = "Территории"
        
    def test_get_fields_returns_dict_with_field_info(self):
        """Метод должен возвращать словарь с информацией о полях."""
        # Arrange
        fields = [
            Field(
                code="id",
                name="ID",
                field_type=int,
                type_string="integer",
                required=True,
                metadata={"description": "Уникальный идентификатор"}
            ),
            Field(
                code="name",
                name="Название",
                field_type=str,
                type_string="string",
                required=True,
                metadata={"description": "Название территории"}
            ),
            Field(
                code="type",
                name="Тип",
                field_type=str,
                type_string="string",
                required=True,
                metadata={
                    "description": "Тип населенного пункта",
                    "choices": ["city", "town", "village"]
                }
            ),
            Field(
                code="population",
                name="Население",
                field_type=int,
                type_string="integer",
                required=False,
                metadata={"description": "Население"}
            )
        ]
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act
        result = repo.get_fields()
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn("id", result)
        self.assertIn("name", result)
        self.assertIn("type", result)
        self.assertIn("population", result)
        
        # Проверяем структуру поля id
        id_field = result["id"]
        self.assertEqual(id_field["type"], "integer")
        self.assertTrue(id_field["required"])
        self.assertEqual(id_field["description"], "Уникальный идентификатор")
        
        # Проверяем структуру поля type с choices
        type_field = result["type"]
        self.assertEqual(type_field["type"], "string")
        self.assertTrue(type_field["required"])
        self.assertEqual(type_field["description"], "Тип населенного пункта")
        self.assertEqual(type_field["choices"], ["city", "town", "village"])
        
        # Проверяем необязательное поле
        population_field = result["population"]
        self.assertEqual(population_field["type"], "integer")
        self.assertFalse(population_field["required"])
        
    def test_get_fields_filters_system_fields(self):
        """Метод должен фильтровать системные поля."""
        # Arrange
        fields = [
            Field(code="id", name="ID", field_type=int, type_string="integer", required=True),
            Field(code="name", name="Name", field_type=str, type_string="string", required=True),
            Field(code="_id", name="System ID", field_type=int, type_string="integer", required=False),
            Field(code="__v", name="Version", field_type=int, type_string="integer", required=False),
            Field(code="_created_at", name="Created", field_type=str, type_string="datetime", required=False)
        ]
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act
        result = repo.get_fields()
        
        # Assert
        self.assertIn("id", result)
        self.assertIn("name", result)
        self.assertNotIn("_id", result)
        self.assertNotIn("__v", result)
        self.assertNotIn("_created_at", result)
        
    def test_get_fields_handles_fields_without_metadata(self):
        """Метод должен корректно обрабатывать поля без метаданных."""
        # Arrange
        fields = [
            Field(
                code="simple_field",
                name="Simple Field",
                field_type=str,
                type_string="string",
                required=False,
                metadata=None  # Нет метаданных
            )
        ]
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act
        result = repo.get_fields()
        
        # Assert
        self.assertIn("simple_field", result)
        field_info = result["simple_field"]
        self.assertEqual(field_info["type"], "string")
        self.assertFalse(field_info["required"])
        self.assertNotIn("description", field_info)  # Нет описания
        self.assertNotIn("choices", field_info)  # Нет вариантов
        
    def test_get_fields_returns_empty_dict_for_no_fields(self):
        """Метод должен возвращать пустой словарь если нет полей."""
        # Arrange
        self.schema.get_fields.return_value = []
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act
        result = repo.get_fields()
        
        # Assert
        self.assertEqual(result, {})
        
    def test_get_fields_preserves_field_properties_from_metadata(self):
        """Метод должен сохранять дополнительные свойства из метаданных."""
        # Arrange
        fields = [
            Field(
                code="enum_field",
                name="Enum Field",
                field_type=str,
                type_string="enum",
                required=True,
                metadata={
                    "description": "Поле с вариантами",
                    "enum_values": ["option1", "option2", "option3"],
                    "default": "option1",
                    "constraints": {"min_length": 3}
                }
            )
        ]
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act
        result = repo.get_fields()
        
        # Assert
        field_info = result["enum_field"]
        self.assertEqual(field_info["type"], "enum")
        self.assertTrue(field_info["required"])
        self.assertEqual(field_info["description"], "Поле с вариантами")
        # Проверяем что choices берется из enum_values если есть
        self.assertEqual(field_info["choices"], ["option1", "option2", "option3"])
    
    def test_get_fields_handles_circular_references(self):
        """Метод должен корректно обрабатывать поля с циклическими ссылками в метаданных."""
        # Arrange
        # Создаем метаданные с циклической ссылкой (edge case)
        circular_metadata = {"type": "object"}
        circular_metadata["self_ref"] = circular_metadata  # Циклическая ссылка
        
        fields = [
            Field(
                code="complex_field",
                name="Complex Field",
                field_type=dict,
                type_string="object",
                required=False,
                metadata=circular_metadata
            )
        ]
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("territories", self.transport, self.schema)
        
        # Act & Assert - не должно упасть при обработке
        try:
            result = repo.get_fields()
            self.assertIn("complex_field", result)
            # Проверяем базовые поля (циклические ссылки игнорируются)
            self.assertEqual(result["complex_field"]["type"], "object")
        except RecursionError:
            self.fail("Метод не должен падать на циклических ссылках")
    
    def test_get_fields_performance_with_many_fields(self):
        """Метод должен эффективно работать с большим количеством полей."""
        # Arrange - создаем 100+ полей
        import time
        
        fields = []
        for i in range(150):
            fields.append(Field(
                code=f"field_{i}",
                name=f"Field {i}",
                field_type=str,
                type_string="string",
                required=i % 2 == 0,  # Каждое второе поле обязательное
                metadata={
                    "description": f"Description for field {i}",
                    "choices": [f"option_{j}" for j in range(5)] if i % 10 == 0 else None
                }
            ))
        self.schema.get_fields.return_value = fields
        
        repo = DatasetRepository("large_dataset", self.transport, self.schema)
        
        # Act
        start_time = time.time()
        result = repo.get_fields()
        execution_time = time.time() - start_time
        
        # Assert
        self.assertEqual(len(result), 150)
        # Проверяем что метод работает быстро (< 100ms для 150 полей)
        self.assertLess(execution_time, 0.1, 
                       f"Обработка 150 полей заняла {execution_time:.3f}s, должно быть < 0.1s")
        
        # Проверяем корректность данных для некоторых полей
        self.assertEqual(result["field_0"]["required"], True)
        self.assertEqual(result["field_1"]["required"], False)
        self.assertIn("choices", result["field_10"])
        # Поле field_11 не должно иметь choices или choices должно быть None
        field_11_choices = result["field_11"].get("choices")
        self.assertIsNone(field_11_choices, "Поле field_11 не должно иметь choices")


if __name__ == "__main__":
    unittest.main()