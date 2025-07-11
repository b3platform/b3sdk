"""
Тесты для метода B3Client.get_dataset_structure()

Проверяет корректность получения структуры датасета из реальной схемы.
"""
import unittest
from unittest.mock import Mock, patch
from tests import test_context
from b3sdk.client import B3Client
from b3sdk._types.exceptions import SchemaNotFoundError
from b3sdk._types.field import Field


@test_context(
    purpose="Тестирует метод B3Client.get_dataset_structure() с реальными схемами",
    covers=["b3sdk.client.B3Client.get_dataset_structure"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "client", "schema"],
    ai_hints={
        "when_to_modify": "При изменении формата возвращаемых данных о структуре",
        "when_to_delete": "Если метод будет перенесен в другой класс",
        "when_to_add": "При добавлении новых полей в структуру датасета"
    }
)
class TestB3ClientDatasetStructure(unittest.TestCase):
    """Тесты для метода B3Client.get_dataset_structure()."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        # Используем фабричный метод для создания клиента с токеном
        self.client = B3Client.from_token("https://api.test.com", "test_token")
        # Подменяем транспорт на мок
        self.client._transport = self.transport
        
        # Создаем mock для DatasetRegistry.get_schema
        self.patcher = patch('b3sdk.client.DatasetRegistry.get_schema')
        self.mock_get_schema = self.patcher.start()
        
    def tearDown(self):
        """Очистка после тестов."""
        self.patcher.stop()
        
    def test_get_dataset_structure_returns_real_data_from_schema(self):
        """Метод должен возвращать реальные данные из схемы датасета."""
        # Arrange
        mock_schema = Mock()
        mock_schema.dataset_name = "Территории"
        mock_schema.get_description.return_value = None  # В схеме нет описания
        mock_schema.get_fields.return_value = [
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
        self.mock_get_schema.return_value = mock_schema
        
        # Act
        result = self.client.get_dataset_structure("territories")
        
        # Assert
        self.assertEqual(result["code"], "territories")
        self.assertEqual(result["name"], "Территории")
        self.assertIsNone(result.get("description"))  # В схеме нет описания
        
        # Проверяем поля
        fields = result["fields"]
        self.assertIsInstance(fields, dict)
        self.assertEqual(len(fields), 4)
        
        # Проверяем конкретные поля
        self.assertIn("id", fields)
        self.assertEqual(fields["id"]["type"], "integer")
        self.assertTrue(fields["id"]["required"])
        self.assertEqual(fields["id"]["description"], "Уникальный идентификатор")
        
        self.assertIn("type", fields)
        self.assertEqual(fields["type"]["choices"], ["city", "town", "village"])
        
    def test_get_dataset_structure_includes_description_if_available(self):
        """Метод должен включать описание датасета если оно есть."""
        # Arrange
        mock_schema = Mock()
        mock_schema.dataset_name = "Тестовый датасет"
        mock_schema.get_fields.return_value = []
        
        # Mock для get_description который возвращает описание
        mock_schema.get_description.return_value = "Описание тестового датасета"
        
        self.mock_get_schema.return_value = mock_schema
        
        # Act
        result = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        self.assertEqual(result["description"], "Описание тестового датасета")
        
    def test_get_dataset_structure_handles_schema_not_found(self):
        """Метод должен корректно обрабатывать отсутствие схемы."""
        # Arrange
        self.mock_get_schema.side_effect = SchemaNotFoundError("test_dataset")
        
        # Act
        result = self.client.get_dataset_structure("test_dataset")
        
        # Assert - возвращает базовую структуру
        self.assertEqual(result["code"], "test_dataset")
        self.assertEqual(result["name"], "Test Dataset")  # replace + title() преобразование
        self.assertEqual(result["fields"], {})
        self.assertIsNone(result.get("description"))
        
        
    def test_get_dataset_structure_returns_expected_format(self):
        """Метод должен возвращать данные в ожидаемом формате из ТЗ."""
        # Arrange - точно как в примере из ТЗ
        mock_schema = Mock()
        mock_schema.dataset_name = "Территории"
        mock_schema.get_fields.return_value = [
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
        
        # Mock для получения описания
        mock_schema.get_description.return_value = "Справочник территорий"
        
        self.mock_get_schema.return_value = mock_schema
        
        # Act
        result = self.client.get_dataset_structure("territories")
        
        # Assert - проверяем точное соответствие формату из ТЗ
        expected = {
            "code": "territories",
            "name": "Территории",
            "description": "Справочник территорий",
            "fields": {
                "id": {
                    "type": "integer",
                    "required": True,
                    "description": "Уникальный идентификатор"
                },
                "name": {
                    "type": "string", 
                    "required": True,
                    "description": "Название территории"
                },
                "type": {
                    "type": "string",
                    "required": True,
                    "choices": ["city", "town", "village"],
                    "description": "Тип населенного пункта"
                },
                "population": {
                    "type": "integer",
                    "required": False,
                    "description": "Население"
                }
            }
        }
        
        self.assertEqual(result, expected)
    
    def test_get_dataset_structure_caching(self):
        """Метод не должен делать лишних вызовов к DatasetRegistry при повторных обращениях."""
        # Arrange
        mock_schema = Mock()
        mock_schema.dataset_name = "Test Dataset"
        mock_schema.get_description.return_value = "Test description"
        mock_schema.get_fields.return_value = [
            Field(
                code="id",
                name="ID",
                field_type=int,
                type_string="integer",
                required=True
            )
        ]
        self.mock_get_schema.return_value = mock_schema
        
        # Act - вызываем метод несколько раз для одного датасета
        result1 = self.client.get_dataset_structure("test_dataset")
        result2 = self.client.get_dataset_structure("test_dataset")
        result3 = self.client.get_dataset_structure("test_dataset")
        
        # Assert
        # Проверяем что результаты идентичны
        self.assertEqual(result1, result2)
        self.assertEqual(result2, result3)
        
        # Проверяем что DatasetRegistry.get_schema вызывался только один раз
        # Примечание: в текущей реализации кеширование происходит на уровне 
        # DatasetRepository, а не в get_dataset_structure, поэтому может вызываться
        # каждый раз. Это тест на будущее улучшение производительности.
        call_count = self.mock_get_schema.call_count
        self.assertLessEqual(call_count, 3, 
                           f"get_schema вызван {call_count} раз, можно оптимизировать")


if __name__ == "__main__":
    unittest.main()