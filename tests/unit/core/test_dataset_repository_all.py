"""
Тесты для метода DatasetRepository.all()

Проверяет корректность работы метода all() в различных сценариях.
"""
import unittest
from unittest.mock import Mock, patch
from tests import test_context
from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._types.field import Field
from b3sdk._core.query_builder import QuerySet


@test_context(
    purpose="Тестирует метод DatasetRepository.all() во всех сценариях",
    covers=["b3sdk._core.dataset_service.DatasetRepository.all"],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "repository"],
    ai_hints={
        "when_to_modify": "При изменении логики метода all() или схемы датасета",
        "when_to_delete": "Если метод all() будет удален из API",
        "when_to_add": "При добавлении новых edge cases для all()"
    }
)
class TestDatasetRepositoryAll(unittest.TestCase):
    """Комплексные тесты для метода DatasetRepository.all()."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
        
        # Mock схемы с полями
        self.schema = Mock()
        self.schema.model_code = "participant"
        self.schema.dataset_code = "participant"
        self.schema.validate_data = Mock()
        
        # Базовый набор полей
        self.base_fields = [
            Field(code="id", name="ID", field_type=int, type_string="int", required=True),
            Field(code="name", name="Name", field_type=str, type_string="text", required=True),
            Field(code="inn", name="INN", field_type=str, type_string="text", required=False),
            Field(code="is_active", name="Active", field_type=bool, type_string="bool", required=False),
            Field(code="created_at", name="Created", field_type=str, type_string="date_time", required=False),
        ]
        self.schema.get_fields.return_value = self.base_fields
        self.schema.get_fields_names.return_value = [f.code for f in self.base_fields]
        
        self.repository = DatasetRepository("participant", self.transport, self.schema)
    
    def test_all_returns_queryset_with_all_fields(self):
        """all() должен возвращать QuerySet со всеми полями из схемы."""
        # Act
        qs = self.repository.all()
        
        # Assert
        self.assertIsInstance(qs, QuerySet)
        # Проверяем что QuerySet создан с правильными параметрами
        qs.execute()
        
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={'query': '{id,name,inn,is_active,created_at}'}
        )
    
    def test_all_preserves_field_order_from_schema(self):
        """all() должен сохранять порядок полей из схемы."""
        # Arrange - изменим порядок полей
        reordered_fields = [
            Field(code="created_at", name="Created", field_type=str, type_string="date_time", required=False),
            Field(code="id", name="ID", field_type=int, type_string="int", required=True),
            Field(code="is_active", name="Active", field_type=bool, type_string="bool", required=False),
            Field(code="inn", name="INN", field_type=str, type_string="text", required=False),
            Field(code="name", name="Name", field_type=str, type_string="text", required=True),
        ]
        self.schema.get_fields.return_value = reordered_fields
        self.schema.get_fields_names.return_value = [f.code for f in reordered_fields]
        
        # Act
        qs = self.repository.all()
        qs.execute()
        
        # Assert - порядок полей должен соответствовать схеме
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={'query': '{created_at,id,is_active,inn,name}'}
        )
    
    def test_all_works_with_empty_schema(self):
        """all() должен работать со схемой без полей."""
        # Arrange
        self.schema.get_fields.return_value = []
        self.schema.get_fields_names.return_value = []
        
        # Act
        qs = self.repository.all()
        qs.execute()
        
        # Assert - query содержит только id (добавляется по умолчанию)
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={'query': '{id}'}
        )
    
    def test_all_with_complex_field_types(self):
        """all() должен работать со сложными типами полей."""
        # Arrange
        complex_fields = [
            Field(code="id", name="ID", field_type=int, type_string="int", required=True),
            Field(code="metadata", name="Metadata", field_type=dict, type_string="json", required=False),
            Field(code="tags", name="Tags", field_type=list, type_string="array", required=False),
            Field(code="config", name="Config", field_type=dict, type_string="object", required=False),
            Field(code="status", name="Status", field_type=str, type_string="enum", required=False),
        ]
        self.schema.get_fields.return_value = complex_fields
        self.schema.get_fields_names.return_value = [f.code for f in complex_fields]
        
        # Act
        qs = self.repository.all()
        qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={'query': '{id,metadata,tags,config,status}'}
        )
    
    def test_all_result_contains_all_fields(self):
        """Результат all() должен содержать все поля из данных."""
        # Arrange
        mock_data = [
            {
                "id": 1,
                "name": "Test Company",
                "inn": "1234567890",
                "is_active": True,
                "created_at": "2024-01-01T00:00:00Z"
            },
            {
                "id": 2,
                "name": "Another Company",
                "inn": "0987654321",
                "is_active": False,
                "created_at": "2024-01-02T00:00:00Z"
            }
        ]
        self.transport.request.return_value = {
            "success": True,
            "json": {"results": mock_data}
        }
        
        # Act
        qs = self.repository.all()
        results = qs.execute()
        
        # Assert
        self.assertEqual(len(results), 2)
        # Проверяем что все поля присутствуют
        for result in results:
            self.assertIn("id", result)
            self.assertIn("name", result)
            self.assertIn("inn", result)
            self.assertIn("is_active", result)
            self.assertIn("created_at", result)
    
    def test_all_with_null_values(self):
        """all() должен корректно обрабатывать null/None значения."""
        # Arrange
        mock_data = [
            {
                "id": 1,
                "name": "Test Company",
                "inn": None,  # null значение
                "is_active": True,
                "created_at": None  # null значение
            }
        ]
        self.transport.request.return_value = {
            "success": True,
            "json": {"results": mock_data}
        }
        
        # Act
        qs = self.repository.all()
        results = qs.execute()
        
        # Assert
        self.assertEqual(len(results), 1)
        result = results[0]
        self.assertEqual(result["id"], 1)
        self.assertEqual(result["name"], "Test Company")
        self.assertIsNone(result["inn"])
        self.assertTrue(result["is_active"])
        self.assertIsNone(result["created_at"])
    
    def test_all_with_nested_structures(self):
        """all() должен работать с вложенными структурами данных."""
        # Arrange
        nested_fields = [
            Field(code="id", name="ID", field_type=int, type_string="int", required=True),
            Field(code="address", name="Address", field_type=dict, type_string="object", required=False),
            Field(code="contacts", name="Contacts", field_type=list, type_string="array", required=False),
        ]
        self.schema.get_fields.return_value = nested_fields
        self.schema.get_fields_names.return_value = [f.code for f in nested_fields]
        
        mock_data = [
            {
                "id": 1,
                "address": {
                    "city": "Moscow",
                    "street": "Lenina",
                    "building": "1"
                },
                "contacts": [
                    {"type": "phone", "value": "+7900000000"},
                    {"type": "email", "value": "test@example.com"}
                ]
            }
        ]
        self.transport.request.return_value = {
            "success": True,
            "json": {"results": mock_data}
        }
        
        # Act
        qs = self.repository.all()
        results = qs.execute()
        
        # Assert
        self.assertEqual(len(results), 1)
        result = results[0]
        self.assertEqual(result["id"], 1)
        self.assertIsInstance(result["address"], dict)
        self.assertEqual(result["address"]["city"], "Moscow")
        self.assertIsInstance(result["contacts"], list)
        self.assertEqual(len(result["contacts"]), 2)
    
    def test_all_chainable_with_other_methods(self):
        """all() должен быть совместим с другими методами QuerySet."""
        # Act & Assert - проверяем различные цепочки
        
        # all().filter()
        qs1 = self.repository.all().filter(is_active=True)
        qs1.execute()
        call_params = self.transport.request.call_args[1]["params"]
        self.assertIn("query", call_params)
        self.assertEqual(call_params["is_active"], "true")
        
        # all().order_by()
        self.transport.reset_mock()
        qs2 = self.repository.all().order_by("-created_at")
        qs2.execute()
        call_params = self.transport.request.call_args[1]["params"]
        self.assertIn("query", call_params)
        self.assertEqual(call_params["ordering"], "-created_at")
        
        # all().limit().offset()
        self.transport.reset_mock()
        qs3 = self.repository.all().limit(10).offset(20)
        qs3.execute()
        call_params = self.transport.request.call_args[1]["params"]
        self.assertIn("query", call_params)
        self.assertEqual(call_params["limit"], "10")
        self.assertEqual(call_params["offset"], "20")
    
    def test_all_with_schema_returning_none(self):
        """all() должен обрабатывать случай, когда схема возвращает None."""
        # Arrange - схема возвращает None вместо списка
        self.schema.get_fields_names.return_value = None
        
        # Act & Assert
        with self.assertRaises(TypeError):
            # Если get_fields_names возвращает None, будет ошибка при распаковке
            self.repository.all()
    
    def test_all_performance_with_many_fields(self):
        """all() должен эффективно работать с большим количеством полей."""
        # Arrange - создаем 100 полей
        many_fields = [
            Field(code=f"field_{i}", name=f"Field {i}", field_type=str, type_string="text", required=False)
            for i in range(100)
        ]
        self.schema.get_fields.return_value = many_fields
        self.schema.get_fields_names.return_value = [f.code for f in many_fields]
        
        # Act
        qs = self.repository.all()
        qs.execute()
        
        # Assert
        call_params = self.transport.request.call_args[1]["params"]
        query_fields = call_params["query"].strip("{}").split(",")
        # Ожидаем 101 поле - 100 полей из схемы + id
        self.assertEqual(len(query_fields), 101)
        # Проверяем что все поля включены
        for i in range(100):
            self.assertIn(f"field_{i}", query_fields)


if __name__ == '__main__':
    unittest.main()