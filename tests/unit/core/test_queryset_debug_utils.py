"""
Тесты для утилит отладки запросов в QuerySet.

Проверяет методы to_params() и to_url() для просмотра 
запроса без его выполнения.
"""
import unittest
from unittest.mock import Mock
from tests import test_context
from b3sdk._core.query_builder import QuerySet


@test_context(
    purpose="Тестирует методы отладки to_params() и to_url() в QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet.to_params", "b3sdk._core.query_builder.QuerySet.to_url"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.param_builders.ParamBuilders",
        "urllib.parse.urlencode"
    ],
    patterns=["unit", "debug", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики формирования параметров или URL в QuerySet",
        "when_to_delete": "Если методы отладки удалены из QuerySet",
        "when_to_add": "При добавлении новых отладочных методов"
    }
)
class TestQuerySetDebugUtils(unittest.TestCase):
    """Тесты для методов отладки запросов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
    
    def test_to_params_simple_filter(self):
        """to_params() должен возвращать параметры для простого фильтра."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city")
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"type": "city"})
    
    def test_to_params_multiple_filters(self):
        """to_params() должен возвращать параметры для нескольких фильтров."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city", status="active")
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"type": "city", "status": "active"})
    
    def test_to_params_with_django_lookups(self):
        """to_params() должен правильно обрабатывать Django lookups."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(
            name__icontains="москв",
            population__gte=50000
        )
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {
            "name__icontains": "москв",
            "population__gte": 50000
        })
    
    def test_to_params_with_exclude(self):
        """to_params() должен правильно обрабатывать exclude."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.exclude(status="deleted")
        
        # Act
        params = filtered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"status__not": "deleted"})
    
    def test_to_params_with_ordering(self):
        """to_params() должен включать параметры сортировки."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        ordered_qs = qs.order_by("-population", "name")
        
        # Act
        params = ordered_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"ordering": "-population,name"})
    
    def test_to_params_with_limit_offset(self):
        """to_params() должен включать limit и offset."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        paginated_qs = qs.limit(10).offset(20)
        
        # Act
        params = paginated_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"limit": "10", "offset": "20"})
    
    def test_to_params_with_only_fields(self):
        """to_params() должен включать query для only()."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        limited_qs = qs.only("id", "name", "population")
        
        # Act
        params = limited_qs.to_params()
        
        # Assert
        self.assertEqual(params, {"query": "{id,name,population}"})
    
    def test_to_params_complex_query(self):
        """to_params() должен правильно формировать параметры для сложного запроса."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        complex_qs = (qs
            .filter(type="city")
            .exclude(status="deleted")
            .only("id", "name")
            .order_by("-population")
            .limit(20)
            .offset(40)
        )
        
        # Act
        params = complex_qs.to_params()
        
        # Assert
        expected = {
            "type": "city",
            "status__not": "deleted",
            "query": "{id,name}",
            "ordering": "-population",
            "limit": "20",
            "offset": "40"
        }
        self.assertEqual(params, expected)
    
    def test_to_url_simple_filter(self):
        """to_url() должен возвращать относительный URL с параметрами."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city")
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        self.assertEqual(url, "/api/wf__territories__territory/?type=city")
    
    def test_to_url_multiple_parameters(self):
        """to_url() должен правильно кодировать несколько параметров."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city", status="active").limit(10)
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        # Параметры могут быть в любом порядке, проверяем наличие всех
        self.assertIn("/api/wf__territories__territory/?", url)
        self.assertIn("type=city", url)
        self.assertIn("status=active", url)
        self.assertIn("limit=10", url)
        # Проверяем что есть разделители
        self.assertEqual(url.count("&"), 2)  # 3 параметра = 2 разделителя
    
    def test_to_url_with_special_characters(self):
        """to_url() должен правильно кодировать специальные символы."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(name__icontains="москва & петербург")
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        # Проверяем что & закодирован как %26
        self.assertIn("name__icontains=%D0%BC%D0%BE%D1%81%D0%BA%D0%B2%D0%B0+%26+%D0%BF%D0%B5%D1%82%D0%B5%D1%80%D0%B1%D1%83%D1%80%D0%B3", url)
    
    def test_to_url_with_list_values(self):
        """to_url() должен правильно кодировать списки значений."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type__in=["city", "town", "village"])
        
        # Act
        url = filtered_qs.to_url()
        
        # Assert
        # Проверяем что список преобразован в строку с запятыми
        self.assertIn("type__in=city%2Ctown%2Cvillage", url)
    
    def test_to_url_empty_query(self):
        """to_url() должен возвращать URL без параметров для пустого запроса."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        
        # Act
        url = qs.to_url()
        
        # Assert
        self.assertEqual(url, "/api/wf__territories__territory/")
    
    def test_to_url_no_side_effects(self):
        """to_url() не должен изменять состояние QuerySet."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city")
        
        # Act
        url1 = filtered_qs.to_url()
        url2 = filtered_qs.to_url()
        
        # Assert - URL должны быть одинаковыми
        self.assertEqual(url1, url2)
        
        # Проверяем что QuerySet все еще работает
        filtered_qs.execute()
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__territories__territory/',
            params={'type': 'city'}
        )
    
    def test_to_params_no_side_effects(self):
        """to_params() не должен изменять состояние QuerySet."""
        # Arrange
        qs = QuerySet("wf__territories__territory", self.transport)
        filtered_qs = qs.filter(type="city")
        
        # Act
        params1 = filtered_qs.to_params()
        params2 = filtered_qs.to_params()
        
        # Assert - параметры должны быть одинаковыми
        self.assertEqual(params1, params2)
        
        # Проверяем что QuerySet все еще работает
        filtered_qs.execute()
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__territories__territory/',
            params={'type': 'city'}
        )


if __name__ == '__main__':
    unittest.main()