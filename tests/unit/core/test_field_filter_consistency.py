"""
Тесты консистентности между FieldExpression и FilterCondition.

Проверяет что оба механизма дают одинаковые результаты для одинаковых фильтров.
"""
import unittest
from unittest.mock import Mock, patch
from b3sdk import F, B3Client
from b3sdk._core.query_builder import FilterCondition, QuerySet
from tests import test_context


@test_context(
    purpose="Тестирует консистентность между F выражениями и kwargs фильтрами в QuerySet",
    covers=[
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.FilterCondition",
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.FilterCondition",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.mock.Mock",
        "unittest.mock.patch"
    ],
    patterns=["unit", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики построения запросов или F выражений",
        "when_to_delete": "Если отказались от поддержки F выражений или kwargs фильтров",
        "when_to_add": "При добавлении новых lookups или операторов фильтрации",
        "edge_cases": "Проверяет consistency между разными способами фильтрации, вложенные поля, None handling"
    }
)
class TestFieldFilterConsistency(unittest.TestCase):
    """Тесты консистентности преобразования фильтров."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Загружаем переменные окружения для тестов
        import os
        os.environ['B3SDK_DATASET_PATHS'] = './tests/datasets'
        
        # Очищаем кэш DatasetRegistry
        from b3sdk._core.dataset_registry import DatasetRegistry
        DatasetRegistry.discover_datasets.cache_clear()
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("participants")
    
    def test_simple_equality_consistency(self):
        """F выражение и kwargs должны давать одинаковые параметры."""
        # Через F выражение
        qs1 = self.dataset.filter(F("name") == "Test")
        params1 = qs1._build_params()
        
        # Через kwargs
        qs2 = self.dataset.filter(name="Test")
        params2 = qs2._build_params()
        
        # Должны быть идентичны
        self.assertEqual(params1, params2)
        self.assertEqual(params1["name"], "Test")
    
    def test_lookup_consistency(self):
        """Lookups должны работать одинаково через F и kwargs."""
        test_cases = [
            # F выражение vs kwargs
            (F("name__icontains") == "test", {"name__icontains": "test"}),
            (F("inn__startswith") == "77", {"inn__startswith": "77"}),
            (F("ownership_mode__in") == ["ООО", "ПАО"], {"ownership_mode__in": ["ООО", "ПАО"]}),
            (F("kpp__isnull") == True, {"kpp__isnull": True}),
        ]
        
        for f_expr, kwargs in test_cases:
            with self.subTest(f_expr=f_expr, kwargs=kwargs):
                # Через F
                qs1 = self.dataset.filter(f_expr)
                params1 = qs1._build_params()
                
                # Через kwargs
                qs2 = self.dataset.filter(**kwargs)
                params2 = qs2._build_params()
                
                # Должны быть идентичны
                self.assertEqual(params1, params2)
    
    def test_value_transformation_consistency(self):
        """Преобразование значений должно быть одинаковым."""
        # Булевы значения
        qs1 = self.dataset.filter(F("is_active") == True)
        qs2 = self.dataset.filter(is_active=True)
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1["is_active"], params2["is_active"])
        self.assertEqual(params1["is_active"], "true")
        
        # Списки для __in
        qs3 = self.dataset.filter(F("id__in") == [1, 2, 3])
        qs4 = self.dataset.filter(id__in=[1, 2, 3])
        
        params3 = qs3._build_params()
        params4 = qs4._build_params()
        
        self.assertEqual(params3["id__in"], params4["id__in"])
        self.assertEqual(params3["id__in"], "1,2,3")
    
    def test_nested_field_consistency(self):
        """Вложенные поля должны работать одинаково."""
        # F выражение с вложенным полем
        qs1 = self.dataset.filter(F("legal_address__city__icontains") == "moscow")
        # kwargs с вложенным полем
        qs2 = self.dataset.filter(legal_address__city__icontains="moscow")
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1, params2)
        self.assertEqual(params1["legal_address__city__icontains"], "moscow")
    
    def test_mixed_filters_consistency(self):
        """Смешанные F и kwargs должны работать корректно."""
        qs = self.dataset.filter(
            F("inn__startswith") == "77",
            F("ownership_mode__in") == ["ООО", "ПАО"],
            name__icontains="test",
            is_active=True
        )
        
        params = qs._build_params()
        
        # Все параметры должны присутствовать
        self.assertEqual(params["inn__startswith"], "77")
        self.assertEqual(params["name__icontains"], "test")
        self.assertEqual(params["ownership_mode__in"], "ООО,ПАО")
        self.assertEqual(params["is_active"], "true")
    
    def test_operator_mapping_consistency(self):
        """Операторы должны правильно мапиться на lookups."""
        # Старый стиль с операторами
        test_cases = [
            (F("okpo") > "10000000", "okpo__gt", "10000000"),
            (F("okpo") >= "10000000", "okpo__gte", "10000000"),
            (F("okpo") < "10000000", "okpo__lt", "10000000"),
            (F("okpo") <= "10000000", "okpo__lte", "10000000"),
        ]
        
        for f_expr, expected_param, expected_value in test_cases:
            with self.subTest(f_expr=f_expr):
                qs = self.dataset.filter(f_expr)
                params = qs._build_params()
                
                self.assertIn(expected_param, params)
                self.assertEqual(params[expected_param], expected_value)
    
    def test_none_handling_consistency(self):
        """None должен обрабатываться одинаково."""
        # None через F
        qs1 = self.dataset.filter(F("kpp") == None)
        # None через kwargs
        qs2 = self.dataset.filter(kpp=None)
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1, params2)
        self.assertEqual(params1["kpp"], None)
    
    def test_filter_condition_direct_usage(self):
        """Прямое использование FilterCondition для проверки."""
        # Создаем FilterCondition напрямую
        fc1 = FilterCondition("name", "icontains", "test")
        param_name1, param_value1 = fc1.to_param()
        
        # Через kwargs в filter
        qs = self.dataset.filter(name__icontains="test")
        params = qs._build_params()
        
        # Должны совпадать
        self.assertEqual(param_name1, "name__icontains")
        self.assertEqual(param_value1, "test")
        self.assertEqual(params[param_name1], param_value1)
    
    def test_special_lookups_consistency(self):
        """Специальные lookups должны работать одинаково."""
        # range lookup с ОКПО
        qs1 = self.dataset.filter(F("okpo__range") == ["10000000", "99999999"])
        qs2 = self.dataset.filter(okpo__range=["10000000", "99999999"])
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1["okpo__range"], params2["okpo__range"])
        self.assertEqual(params1["okpo__range"], "10000000,99999999")
        
        # date lookup
        qs3 = self.dataset.filter(F("registration_date__date") == "2024-01-15")
        qs4 = self.dataset.filter(registration_date__date="2024-01-15")
        
        params3 = qs3._build_params()
        params4 = qs4._build_params()
        
        self.assertEqual(params3["registration_date__date"], params4["registration_date__date"])
        self.assertEqual(params3["registration_date__date"], "2024-01-15")


if __name__ == '__main__':
    unittest.main()