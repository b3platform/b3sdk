"""
Тесты консистентности между FieldExpression и FilterCondition.

Проверяет что оба механизма дают одинаковые результаты для одинаковых фильтров.
"""
import unittest
from unittest.mock import Mock
from b3sdk import F, B3Client
from b3sdk.core.query_builder import FilterCondition, QuerySet


class TestFieldFilterConsistency(unittest.TestCase):
    """Тесты консистентности преобразования фильтров."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("test_dataset")
    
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
            (F("price__gte") == 100, {"price__gte": 100}),
            (F("tags__in") == ["a", "b"], {"tags__in": ["a", "b"]}),
            (F("deleted__isnull") == True, {"deleted__isnull": True}),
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
        qs1 = self.dataset.filter(F("active") == True)
        qs2 = self.dataset.filter(active=True)
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1["active"], params2["active"])
        self.assertEqual(params1["active"], "true")
        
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
        qs1 = self.dataset.filter(F("profile__city__icontains") == "moscow")
        # kwargs с вложенным полем
        qs2 = self.dataset.filter(profile__city__icontains="moscow")
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1, params2)
        self.assertEqual(params1["profile__city__icontains"], "moscow")
    
    def test_mixed_filters_consistency(self):
        """Смешанные F и kwargs должны работать корректно."""
        qs = self.dataset.filter(
            F("price") > 100,
            name__icontains="test",
            F("status__in") == ["active", "pending"],
            is_verified=True
        )
        
        params = qs._build_params()
        
        # Все параметры должны присутствовать
        self.assertEqual(params["price__gt"], 100)
        self.assertEqual(params["name__icontains"], "test")
        self.assertEqual(params["status__in"], "active,pending")
        self.assertEqual(params["is_verified"], "true")
    
    def test_operator_mapping_consistency(self):
        """Операторы должны правильно мапиться на lookups."""
        # Старый стиль с операторами
        test_cases = [
            (F("price") > 100, "price__gt", 100),
            (F("price") >= 100, "price__gte", 100),
            (F("price") < 100, "price__lt", 100),
            (F("price") <= 100, "price__lte", 100),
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
        qs1 = self.dataset.filter(F("field") == None)
        # None через kwargs
        qs2 = self.dataset.filter(field=None)
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1, params2)
        self.assertEqual(params1["field"], None)
    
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
        # range lookup
        qs1 = self.dataset.filter(F("age__range") == [18, 65])
        qs2 = self.dataset.filter(age__range=[18, 65])
        
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        
        self.assertEqual(params1["age__range"], params2["age__range"])
        self.assertEqual(params1["age__range"], "18,65")
        
        # date lookup
        qs3 = self.dataset.filter(F("created__date") == "2024-01-15")
        qs4 = self.dataset.filter(created__date="2024-01-15")
        
        params3 = qs3._build_params()
        params4 = qs4._build_params()
        
        self.assertEqual(params3["created__date"], params4["created__date"])
        self.assertEqual(params3["created__date"], "2024-01-15")


if __name__ == '__main__':
    unittest.main()