"""
Оптимизированные тесты для утилит отладки запросов в QuerySet.

Объединяет и улучшает тесты из test_queryset_debug_utils.py 
и test_queryset_debug_utils_complex.py, устраняя дублирование.
"""
import unittest
from unittest.mock import Mock
from tests import test_context
from b3sdk._core.query_builder import QuerySet
from b3sdk._core.field_function import F


@test_context(
    purpose="Тестирует методы отладки to_params() и to_url() в QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet.to_params", "b3sdk._core.query_builder.QuerySet.to_url"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.param_builders.ParamBuilders",
        "b3sdk._core.field_function.F"
    ],
    patterns=["unit", "debug", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики формирования параметров или URL в QuerySet",
        "when_to_delete": "Если методы отладки удалены из QuerySet",
        "when_to_add": "При добавлении новых отладочных методов"
    }
)
class TestQuerySetDebugUtils(unittest.TestCase):
    """Оптимизированные тесты для методов отладки запросов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
        self.qs = QuerySet("wf__territories__territory", self.transport)
    
    # ========== БАЗОВЫЕ ТЕСТЫ TO_PARAMS ==========
    
    def test_to_params_basic_scenarios(self):
        """to_params() для базовых сценариев использования."""
        test_cases = [
            # (описание, queryset, ожидаемые параметры)
            ("пустой запрос", self.qs, {}),
            ("простой фильтр", self.qs.filter(type="city"), {"type": "city"}),
            ("множественные фильтры", self.qs.filter(type="city", status="active"), {"type": "city", "status": "active"}),
            ("exclude", self.qs.exclude(status="deleted"), {"status__not": "deleted"}),
            ("ordering", self.qs.order_by("-population", "name"), {"ordering": "-population,name"}),
            ("limit/offset", self.qs.limit(10).offset(20), {"limit": "10", "offset": "20"}),
            ("only fields", self.qs.only("id", "name"), {"query": "{id,name}"}),
            ("search", self.qs.search("Москва"), {"search": "Москва"}),
        ]
        
        for description, query, expected in test_cases:
            with self.subTest(scenario=description):
                self.assertEqual(query.to_params(), expected)
    
    def test_to_params_django_lookups(self):
        """to_params() с Django lookups."""
        test_cases = [
            # (lookup выражение, ожидаемые параметры)
            ({"name__icontains": "test"}, {"name__icontains": "test"}),
            ({"value__gte": 100}, {"value__gte": 100}),
            ({"type__in": ["city", "town"]}, {"type__in": "city,town"}),
            ({"value__range": (10, 100)}, {"value__range": "10,100"}),
            ({"parent_id__isnull": True}, {"parent_id__isnull": "true"}),
        ]
        
        for kwargs, expected in test_cases:
            with self.subTest(lookup=kwargs):
                query = self.qs.filter(**kwargs)
                self.assertEqual(query.to_params(), expected)
    
    def test_to_params_f_expressions(self):
        """to_params() с F выражениями."""
        test_cases = [
            # (F выражение, ожидаемые параметры)
            (F("value") > 100, {"value__gt": 100}),
            (F("value") >= 100, {"value__gte": 100}),
            (F("value") < 100, {"value__lt": 100}),
            (F("value") <= 100, {"value__lte": 100}),
            (F("name__icontains") == "test", {"name__icontains": "test"}),
            (F("type__in") == ["city", "town"], {"type__in": "city,town"}),
            (F("region__name__icontains") == "московск", {"region__name__icontains": "московск"}),
        ]
        
        for f_expr, expected in test_cases:
            with self.subTest(f_expression=str(f_expr)):
                query = self.qs.filter(f_expr)
                self.assertEqual(query.to_params(), expected)
    
    def test_to_params_value_transformations(self):
        """to_params() с различными типами значений."""
        test_cases = [
            # (фильтры, ожидаемые параметры)
            ({"is_active": True}, {"is_active": "true"}),
            ({"is_active": False}, {"is_active": "false"}),
            ({"value": 123}, {"value": 123}),  # числа остаются числами
            ({"name": "Test"}, {"name": "Test"}),  # строки остаются строками
        ]
        
        for filters, expected in test_cases:
            with self.subTest(filters=filters):
                query = self.qs.filter(**filters)
                self.assertEqual(query.to_params(), expected)
    
    def test_to_params_complex_query(self):
        """to_params() для комплексного запроса со всеми возможностями."""
        query = (self.qs
            .filter(F("value") > 100, type="city")
            .exclude(status="deleted")
            .search("центр")
            .only("id", "name", "value")
            .order_by("-value", "name")
            .limit(25)
            .offset(50)
        )
        
        expected = {
            "value__gt": 100,
            "type": "city",
            "status__not": "deleted",
            "search": "центр",
            "query": "{id,name,value}",
            "ordering": "-value,name",
            "limit": "25",
            "offset": "50"
        }
        
        self.assertEqual(query.to_params(), expected)
    
    # ========== БАЗОВЫЕ ТЕСТЫ TO_URL ==========
    
    def test_to_url_basic_scenarios(self):
        """to_url() для базовых сценариев."""
        test_cases = [
            # (описание, queryset, проверка URL)
            ("пустой запрос", self.qs, "/api/wf__territories__territory/"),
            ("простой фильтр", self.qs.filter(type="city"), "?type=city"),
            ("множественные параметры", self.qs.filter(type="city").limit(10), ["type=city", "limit=10"]),
        ]
        
        for description, query, expected in test_cases:
            with self.subTest(scenario=description):
                url = query.to_url()
                if isinstance(expected, list):
                    for param in expected:
                        self.assertIn(param, url)
                else:
                    self.assertTrue(url.endswith(expected))
    
    def test_to_url_encoding(self):
        """to_url() правильно кодирует различные символы."""
        test_cases = [
            # (значение, ожидаемая кодировка в URL)
            ("москва & петербург", "%D0%BC%D0%BE%D1%81%D0%BA%D0%B2%D0%B0+%26+%D0%BF%D0%B5%D1%82%D0%B5%D1%80%D0%B1%D1%83%D1%80%D0%B3"),
            ("Москва", "%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0"),
            (["city", "town"], "city%2Ctown"),  # запятая кодируется как %2C
        ]
        
        for value, encoded in test_cases:
            with self.subTest(value=value):
                if isinstance(value, list):
                    query = self.qs.filter(type__in=value)
                else:
                    query = self.qs.filter(name=value)
                url = query.to_url()
                self.assertIn(encoded, url)
    
    def test_to_url_preserves_dataset_code(self):
        """to_url() сохраняет полный код датасета."""
        custom_qs = QuerySet("wf__custom_dataset__model_name", self.transport)
        url = custom_qs.to_url()
        self.assertEqual(url, "/api/wf__custom_dataset__model_name/")
    
    def test_to_url_complex_query(self):
        """to_url() для комплексного запроса."""
        query = (self.qs
            .filter(F("value") > 100, type="city")
            .exclude(status="deleted")
            .only("id", "name")
            .order_by("-value")
            .limit(10)
        )
        
        url = query.to_url()
        
        # Проверяем наличие всех параметров
        expected_params = [
            "value__gt=100",
            "type=city", 
            "status__not=deleted",
            "query=%7Bid%2Cname%7D",  # {id,name}
            "ordering=-value",
            "limit=10"
        ]
        
        for param in expected_params:
            self.assertIn(param, url)
    
    # ========== ТЕСТЫ НА ОТСУТСТВИЕ ПОБОЧНЫХ ЭФФЕКТОВ ==========
    
    def test_methods_have_no_side_effects(self):
        """to_params() и to_url() не изменяют состояние QuerySet."""
        query = self.qs.filter(type="city")
        
        # Вызываем методы несколько раз
        params1 = query.to_params()
        url1 = query.to_url()
        params2 = query.to_params()
        url2 = query.to_url()
        
        # Результаты должны быть одинаковыми
        self.assertEqual(params1, params2)
        self.assertEqual(url1, url2)
        
        # QuerySet все еще работает
        query.execute()
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__territories__territory/',
            params={'type': 'city'}
        )


if __name__ == '__main__':
    unittest.main()