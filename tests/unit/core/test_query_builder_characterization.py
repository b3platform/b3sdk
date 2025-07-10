"""
Характеризационные тесты для query_builder.py.

Фиксируют текущее поведение перед рефакторингом для повышения cohesion.
"""
import unittest
from tests import test_context


@test_context(
    purpose="Характеризационные тесты FilterCondition._transform_value для рефакторинга",
    covers=["b3sdk._core.query_builder.FilterCondition"],
    depends_on=["b3sdk._core.query_builder.FilterCondition"],
    patterns=["unit", "characterization", "refactoring"],
    ai_hints={
        "when_to_modify": "При изменении логики трансформации значений в FilterCondition",
        "when_to_delete": "После завершения рефакторинга и создания новых тестов",
        "when_to_add": "При обнаружении новых кейсов трансформации"
    }
)
class TestFilterConditionTransformValue(unittest.TestCase):
    """Характеризационные тесты для _transform_value."""
    
    def test_in_lookup_with_values(self):
        """Тест преобразования для in lookup."""
        from b3sdk._core.query_builder import FilterCondition
        
        # Обычные значения
        fc = FilterCondition("status", "in", ["active", "pending"])
        self.assertEqual(fc._transform_value(), "active,pending")
        
        # С числами
        fc = FilterCondition("id", "in", [1, 2, 3])
        self.assertEqual(fc._transform_value(), "1,2,3")
        
    def test_in_lookup_with_none(self):
        """Тест преобразования для in lookup с None."""
        from b3sdk._core.query_builder import FilterCondition
        
        # None в списке
        fc = FilterCondition("status", "in", ["active", None, "pending"])
        self.assertEqual(fc._transform_value(), "active,null,pending")
        
        # Только None
        fc = FilterCondition("status", "in", [None])
        self.assertEqual(fc._transform_value(), "null")
    
    def test_not_in_lookup(self):
        """Тест преобразования для not_in lookup."""
        from b3sdk._core.query_builder import FilterCondition
        
        fc = FilterCondition("status", "not_in", ["deleted", "archived"])
        self.assertEqual(fc._transform_value(), "deleted,archived")
    
    def test_range_lookup(self):
        """Тест преобразования для range lookup."""
        from b3sdk._core.query_builder import FilterCondition
        
        fc = FilterCondition("age", "range", (18, 65))
        self.assertEqual(fc._transform_value(), "18,65")
    
    def test_isnull_lookup(self):
        """Тест преобразования для isnull lookup."""
        from b3sdk._core.query_builder import FilterCondition
        
        # True
        fc = FilterCondition("deleted_at", "isnull", True)
        self.assertEqual(fc._transform_value(), "true")
        
        # False
        fc = FilterCondition("deleted_at", "isnull", False)
        self.assertEqual(fc._transform_value(), "false")
    
    def test_boolean_values(self):
        """Тест преобразования булевых значений."""
        from b3sdk._core.query_builder import FilterCondition
        
        fc = FilterCondition("is_active", "exact", True)
        self.assertEqual(fc._transform_value(), "true")
        
        fc = FilterCondition("is_active", "exact", False)
        self.assertEqual(fc._transform_value(), "false")
    
    def test_regular_values(self):
        """Тест обычных значений."""
        from b3sdk._core.query_builder import FilterCondition
        
        # Строка
        fc = FilterCondition("name", "exact", "test")
        self.assertEqual(fc._transform_value(), "test")
        
        # Число
        fc = FilterCondition("count", "exact", 42)
        self.assertEqual(fc._transform_value(), 42)


@test_context(
    purpose="Характеризационные тесты QuerySet._build_params для рефакторинга",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=["b3sdk._core.query_builder.QuerySet", "b3sdk._transport.base.Transport"],
    patterns=["unit", "characterization", "refactoring"],
    ai_hints={
        "when_to_modify": "При изменении логики построения параметров в QuerySet",
        "when_to_delete": "После завершения рефакторинга и создания новых тестов",
        "when_to_add": "При обнаружении новых сценариев построения параметров"
    }
)
class TestQuerySetBuildParams(unittest.TestCase):
    """Характеризационные тесты для _build_params."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from unittest.mock import Mock
        from b3sdk._core.query_builder import QuerySet
        
        self.mock_transport = Mock()
        self.mock_transport.base_url = "https://api.test.com"
        self.dataset_type = "test_dataset"
        
    def test_simple_filters(self):
        """Тест простых фильтров."""
        from b3sdk._core.query_builder import QuerySet, FilterCondition
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._filters = [
            FilterCondition("name", "exact", "test"),
            FilterCondition("status", "exact", "active")
        ]
        
        params = qs._build_params()
        self.assertEqual(params, {
            "name": "test",
            "status": "active"
        })
    
    def test_filters_with_lookups(self):
        """Тест фильтров с lookups."""
        from b3sdk._core.query_builder import QuerySet, FilterCondition
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._filters = [
            FilterCondition("name", "icontains", "test"),
            FilterCondition("count", "gte", 10)
        ]
        
        params = qs._build_params()
        self.assertEqual(params, {
            "name__icontains": "test",
            "count__gte": 10
        })
    
    def test_with_only_fields(self):
        """Тест с only полями."""
        from b3sdk._core.query_builder import QuerySet
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._only_fields = ["id", "name", "status"]
        
        params = qs._build_params()
        self.assertEqual(params, {
            "query": "{id,name,status}"
        })
    
    def test_with_ordering(self):
        """Тест с сортировкой."""
        from b3sdk._core.query_builder import QuerySet
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._order_by_fields = ["-created", "name"]
        
        params = qs._build_params()
        self.assertEqual(params, {
            "ordering": "-created,name"
        })
    
    def test_with_pagination(self):
        """Тест с пагинацией."""
        from b3sdk._core.query_builder import QuerySet
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._limit_value = 10
        qs._offset_value = 20
        
        params = qs._build_params()
        self.assertEqual(params, {
            "limit": "10",
            "offset": "20"
        })
    
    def test_with_search(self):
        """Тест с поиском."""
        from b3sdk._core.query_builder import QuerySet
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._search_query = "test query"
        
        params = qs._build_params()
        self.assertEqual(params, {
            "search": "test query"
        })
    
    def test_complex_scenario(self):
        """Тест комплексного сценария."""
        from b3sdk._core.query_builder import QuerySet, FilterCondition
        
        qs = QuerySet(self.mock_transport, self.dataset_type)
        qs._filters = [
            FilterCondition("status", "in", ["active", "pending"]),
            FilterCondition("created", "gte", "2024-01-01")
        ]
        qs._only_fields = ["id", "name"]
        qs._order_by_fields = ["-created"]
        qs._limit_value = 50
        
        params = qs._build_params()
        self.assertEqual(params, {
            "status__in": "active,pending",
            "created__gte": "2024-01-01",
            "query": "{id,name}",
            "ordering": "-created",
            "limit": "50"
        })


if __name__ == '__main__':
    unittest.main()