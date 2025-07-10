"""
Тесты для рефакторинга метода _build_params() в QuerySet.

Проверяет генерацию корректных URL параметров вместо filter_expression.
"""
import unittest
from unittest.mock import Mock
from b3sdk._core.query_builder import QuerySet, FilterCondition
from tests import test_context


@test_context(
    purpose="Тестирует рефакторинг метода _build_params() в QuerySet для корректной генерации URL параметров",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.query_builder.FilterCondition",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики построения URL параметров в QuerySet._build_params()",
        "when_to_delete": "Если метод _build_params() кардинально изменится или удалится",
        "when_to_add": "При добавлении новых типов lookups или параметров запроса",
        "common_failures": "Изменение формата URL параметров, новые Django lookups"
    }
)
class TestBuildParamsRefactored(unittest.TestCase):
    """Тесты для правильной генерации URL параметров."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.qs = QuerySet("wf__test_model__test_dataset", self.transport)
    
    def test_simple_filter_generates_url_params(self):
        """Простые фильтры должны генерировать отдельные URL параметры."""
        # Arrange
        self.qs._filters = [
            FilterCondition("name", "exact", "Test"),
            FilterCondition("status", "exact", "active")
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["name"], "Test")
        self.assertEqual(params["status"], "active")
        self.assertNotIn("filter_expression", params)
    
    def test_lookups_generate_correct_params(self):
        """Django lookups должны генерировать правильные параметры."""
        # Arrange
        self.qs._filters = [
            FilterCondition("name", "icontains", "test"),
            FilterCondition("price", "gte", 100),
            FilterCondition("tags", "in", ["tag1", "tag2"])
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["name__icontains"], "test")
        self.assertEqual(params["price__gte"], 100)
        self.assertEqual(params["tags__in"], "tag1,tag2")
    
    def test_exclude_transforms_to_not_lookups(self):
        """exclude() должен преобразовываться в __not lookups."""
        # Arrange - exclude через __not
        self.qs._filters = [
            FilterCondition("status", "not", "deleted"),
            FilterCondition("type", "not_in", ["archived", "draft"])
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["status__not"], "deleted")
        self.assertEqual(params["type__not_in"], "archived,draft")
    
    def test_ordering_pagination_search(self):
        """Дополнительные параметры должны правильно добавляться."""
        # Arrange
        self.qs._order_by_fields = ["-created", "name"]
        self.qs._limit_value = 10
        self.qs._offset_value = 20
        self.qs._search_query = "test query"
        self.qs._only_fields = ["id", "name", "status"]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["ordering"], "-created,name")
        self.assertEqual(params["limit"], "10")
        self.assertEqual(params["offset"], "20")
        self.assertEqual(params["search"], "test query")
        self.assertEqual(params["query"], "{id,name,status}")
    
    def test_boolean_values_transform(self):
        """Булевы значения должны преобразовываться в строки."""
        # Arrange
        self.qs._filters = [
            FilterCondition("is_active", "exact", True),
            FilterCondition("deleted", "isnull", False)
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["is_active"], "true")
        self.assertEqual(params["deleted__isnull"], "false")
    
    def test_range_lookup_formatting(self):
        """Range lookup должен форматироваться через запятую."""
        # Arrange
        self.qs._filters = [
            FilterCondition("age", "range", (18, 65))
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertEqual(params["age__range"], "18,65")
    
    def test_no_filter_expression_generated(self):
        """filter_expression НЕ должен генерироваться."""
        # Arrange
        self.qs._filters = [
            FilterCondition("field1", "exact", "value1"),
            FilterCondition("field2", "gt", 100),
            FilterCondition("field3", "in", ["a", "b", "c"])
        ]
        
        # Act
        params = self.qs._build_params()
        
        # Assert
        self.assertNotIn("filter_expression", params)
        self.assertIn("field1", params)
        self.assertIn("field2__gt", params)
        self.assertIn("field3__in", params)


if __name__ == '__main__':
    unittest.main()