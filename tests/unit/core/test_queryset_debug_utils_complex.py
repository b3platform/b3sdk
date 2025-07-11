"""
Тесты для утилит отладки запросов в QuerySet - сложные случаи.

Проверяет методы to_params() и to_url() для сложных запросов
с F выражениями и filter_expression.
"""
import unittest
from unittest.mock import Mock
from tests import test_context
from b3sdk._core.query_builder import QuerySet
from b3sdk._core.field_function import F


@test_context(
    purpose="Тестирует методы отладки для сложных запросов с F выражениями",
    covers=["b3sdk._core.query_builder.QuerySet.to_params", "b3sdk._core.query_builder.QuerySet.to_url"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.field_function.F",
        "b3sdk._core.param_builders.ParamBuilders"
    ],
    patterns=["unit", "debug", "query-building", "complex"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки F выражений или filter_expression",
        "when_to_delete": "Если F выражения больше не поддерживаются",
        "when_to_add": "При добавлении новых типов сложных запросов"
    }
)
class TestQuerySetDebugUtilsComplex(unittest.TestCase):
    """Тесты для методов отладки сложных запросов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
    
    def test_to_params_with_f_expression_gt(self):
        """to_params() должен обрабатывать F выражения с оператором >."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(F("population") > 1000000)
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"population__gt": 1000000})
    
    def test_to_params_with_f_expression_django_lookup(self):
        """to_params() должен обрабатывать F выражения с Django lookups."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(F("name__icontains") == "москв")
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"name__icontains": "москв"})
    
    def test_to_params_mixed_f_and_kwargs(self):
        """to_params() должен обрабатывать смесь F выражений и kwargs."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(
            F("population") > 500000,
            type="city",
            status="active"
        )
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {
            "population__gt": 500000,
            "type": "city",
            "status": "active"
        })
    
    def test_to_params_with_search(self):
        """to_params() должен обрабатывать поисковый запрос."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        search_qs = qs.search("Москва")
        
        # Act
        params = search_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"search": "Москва"})
    
    def test_to_params_f_expression_with_in_lookup(self):
        """to_params() должен обрабатывать F выражения с __in lookup."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(F("type__in") == ["city", "town"])
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"type__in": "city,town"})
    
    def test_to_params_f_expression_chained_lookups(self):
        """to_params() должен обрабатывать F выражения с вложенными полями."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(F("region__name__icontains") == "московск")
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"region__name__icontains": "московск"})
    
    def test_to_url_with_f_expressions(self):
        """to_url() должен правильно формировать URL для F выражений."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(
            F("population") >= 100000,
            F("area") < 1000
        )
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        self.assertIn("/api/wf__territories__territory/?", url)
        self.assertIn("population__gte=100000", url)
        self.assertIn("area__lt=1000", url)
    
    def test_to_url_complex_query_all_features(self):
        """to_url() должен обрабатывать все возможности QuerySet."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        complex_qs = (qs
            .filter(F("population") > 1000000, type="city")
            .exclude(status="deleted")
            .search("центр")
            .only("id", "name", "population")
            .order_by("-population", "name")
            .limit(25)
            .offset(50)
        )
        
        # Act
        url = complex_qs.to_url()
        
        # Assert
        # Проверяем наличие всех параметров в URL
        self.assertIn("/api/wf__territories__territory/?", url)
        self.assertIn("population__gt=1000000", url)
        self.assertIn("type=city", url)
        self.assertIn("status__not=deleted", url)
        self.assertIn("search=%D1%86%D0%B5%D0%BD%D1%82%D1%80", url)  # центр в URL encoding
        self.assertIn("query=%7Bid%2Cname%2Cpopulation%7D", url)  # {id,name,population}
        self.assertIn("ordering=-population%2Cname", url)
        self.assertIn("limit=25", url)
        self.assertIn("offset=50", url)
    
    def test_to_params_with_boolean_values(self):
        """to_params() должен правильно преобразовывать булевы значения."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(is_active=True, is_verified=False)
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {
            "is_active": "true",
            "is_verified": "false"
        })
    
    def test_to_params_with_none_value(self):
        """to_params() должен правильно обрабатывать None значения."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(parent_id__isnull=True)
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"parent_id__isnull": "true"})
    
    def test_to_url_preserves_dataset_code(self):
        """to_url() должен сохранять полный код датасета."""
        # Arrange
        qs = QuerySet("wf__custom_dataset__model_name", self.transport)
        
        # Act
        url = qs.to_url()
        
        # Assert
        self.assertEqual(url, "/api/wf__custom_dataset__model_name/")
    
    def test_to_params_empty_filters(self):
        """to_params() должен возвращать пустой словарь для запроса без фильтров."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        
        # Act
        params = qs.to_params()
        
        # Assert
        self.assertEqual(params, {})
    
    def test_to_url_with_cyrillic_in_different_positions(self):
        """to_url() должен правильно кодировать кириллицу в разных позициях."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(
            name="Москва",
            description__contains="Столица России"
        )
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        # Проверяем что кириллица закодирована
        self.assertIn("name=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0", url)  # Москва
        self.assertIn("description__contains=%D0%A1%D1%82%D0%BE%D0%BB%D0%B8%D1%86%D0%B0+%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8", url)  # Столица России


if __name__ == '__main__':
    unittest.main()