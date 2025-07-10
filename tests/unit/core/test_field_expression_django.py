"""
Тесты для FieldExpression в Fluent Query API.

Проверяет:
- Парсинг field__lookup синтаксиса (Django-style lookups)
- Поддержку всех 18 стандартных lookups
- Валидацию и преобразование значений
- Генерацию правильных фильтр выражений
"""
import unittest
import warnings

from tests import test_context


@test_context(
    purpose="Тестирует Django-style lookups в Fluent Query API с поддержкой 18 стандартных lookups",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk._core.validators.validate_lookup",
        "unittest.TestCase"
    ],
    patterns=["unit", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При добавлении новых Django lookups или изменении логики парсинга field__lookup",
        "when_to_delete": "Если отказались от Django-style синтаксиса в пользу другого API",
        "when_to_add": "При поддержке новых типов lookups или операторов фильтрации"
    }
)
class TestFieldExpressionDjangoLookups(unittest.TestCase):
    """Тесты Django-style lookups в Fluent Query API."""
    
    def test_field_expression_with_simple_lookup(self):
        """Тест создания F выражения с простым лукапом."""
        from b3sdk import F
        
        # Простой лукап
        f_expr = F("name__icontains")
        result = f_expr == "test"
        
        # Проверяем что лукап был правильно распознан
        filter_str = result.to_filter_expression()
        self.assertIn("data.name.icontains(\"test\")", filter_str)
    
    def test_field_expression_with_numeric_lookups(self):
        """Тест числовых лукапов."""
        from b3sdk import F
        
        # Числовые лукапы через __eq__
        test_cases = [
            (F("price__gt") == 100, "data.price > 100"),
            (F("price__gte") == 100, "data.price >= 100"),
            (F("price__lt") == 100, "data.price < 100"),
            (F("price__lte") == 100, "data.price <= 100"),
        ]
        
        for expr, expected in test_cases:
            with self.subTest(expected=expected):
                filter_str = expr.to_filter_expression()
                self.assertEqual(filter_str, expected)
    
    def test_field_expression_without_lookup(self):
        """Тест поля без явного лукапа (по умолчанию exact)."""
        from b3sdk import F
        
        # Без лукапа используется exact
        f_expr = F("status")
        result = f_expr == "active"
        
        filter_str = result.to_filter_expression()
        self.assertEqual(filter_str, 'data.status == "active"')
    
    def test_field_expression_nested_fields(self):
        """Тест вложенных полей с лукапами."""
        from b3sdk import F
        
        # Вложенное поле с лукапом
        f_expr = F("attrs_vals.city__icontains")
        result = f_expr == "москв"
        
        filter_str = result.to_filter_expression()
        self.assertIn("data.attrs_vals.city.icontains(\"москв\")", filter_str)
        
        # Вложенное поле без лукапа
        f_expr2 = F("attrs_vals.city")
        result2 = f_expr2 == "Москва"
        
        filter_str2 = result2.to_filter_expression()
        self.assertEqual(filter_str2, 'data.attrs_vals.city == "Москва"')
    
    def test_field_expression_all_lookups(self):
        """Тест всех поддерживаемых Django лукапов."""
        from b3sdk import F
        
        test_cases = [
            # Точное совпадение
            (F("name__exact") == "test", 'data.name == "test"'),
            (F("name__iexact") == "Test", 'data.name.iexact("Test")'),
            
            # Поиск подстрок
            (F("desc__contains") == "word", 'data.desc.contains("word")'),
            (F("desc__icontains") == "Word", 'data.desc.icontains("Word")'),
            
            # Начало/конец
            (F("name__startswith") == "pre", 'data.name.startswith("pre")'),
            (F("name__istartswith") == "Pre", 'data.name.istartswith("Pre")'),
            (F("name__endswith") == "fix", 'data.name.endswith("fix")'),
            (F("name__iendswith") == "Fix", 'data.name.iendswith("Fix")'),
            
            # Множества
            (F("status__in") == ["a", "b"], 'data.status in ["a", "b"]'),
            (F("status__not_in") == [1, 2], 'data.status not in [1, 2]'),
            (F("age__range") == [18, 65], 'data.age.range(18, 65)'),
            
            # Специальные
            (F("deleted__isnull") == True, 'data.deleted is null'),
            (F("status__not") == "deleted", 'NOT (data.status == "deleted")'),
            (F("created__date") == "2024-01-15", 'date(data.created) == "2024-01-15"'),
        ]
        
        for expr, expected in test_cases:
            with self.subTest(expected=expected):
                filter_str = expr.to_filter_expression()
                self.assertEqual(filter_str, expected)
    
    def test_invalid_lookup_warning(self):
        """Тест предупреждения для неизвестных лукапов."""
        from b3sdk import F
        from b3sdk._core.validators import validate_lookup
        
        # Должно генерировать предупреждение при явной валидации
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            validate_lookup("name", "unknown_lookup")
            
            # Проверяем предупреждение
            self.assertEqual(len(w), 1)
            self.assertIn("Unknown lookup", str(w[0].message))
            self.assertIn("unknown_lookup", str(w[0].message))
    
    def test_field_with_double_underscore(self):
        """Тест полей с __ в имени."""
        from b3sdk import F
        
        # Поле с __ в имени и лукапом
        f_expr = F("field__with__underscores__icontains")
        result = f_expr == "test"
        
        filter_str = result.to_filter_expression()
        self.assertIn("data.field__with__underscores.icontains(\"test\")", filter_str)
        
        # Поле с __ без лукапа
        f_expr2 = F("field__with__underscores")
        result2 = f_expr2 == "value"
        
        filter_str2 = result2.to_filter_expression()
        self.assertEqual(filter_str2, 'data.field__with__underscores == "value"')
    
    def test_operator_restrictions_with_lookups(self):
        """Тест ограничений операторов при явных лукапах."""
        from b3sdk import F
        
        # Нельзя использовать > с явным лукапом
        f_expr = F("price__icontains")
        
        with self.assertRaises(ValueError) as cm:
            f_expr > 100
        
        self.assertIn("Cannot use > operator", str(cm.exception))
        self.assertIn("price__gt", str(cm.exception))
    
    def test_value_conversion_for_lookups(self):
        """Тест преобразования значений для разных лукапов."""
        from b3sdk import F
        
        # isnull с разными значениями
        test_cases = [
            (F("field__isnull") == 1, "data.field is null"),
            (F("field__isnull") == 0, "data.field is not null"),
            (F("field__isnull") == "true", "data.field is null"),
            (F("field__isnull") == False, "data.field is not null"),
        ]
        
        for expr, expected in test_cases:
            with self.subTest(expr=expr):
                filter_str = expr.to_filter_expression()
                self.assertEqual(filter_str, expected)
    
    def test_backward_compatibility(self):
        """Тест обратной совместимости со старым синтаксисом."""
        from b3sdk import F
        
        # Старый синтаксис должен продолжать работать
        f_expr = F("population")
        
        # Операторы сравнения
        self.assertEqual((f_expr > 1000).to_filter_expression(), "data.population > 1000")
        self.assertEqual((f_expr >= 1000).to_filter_expression(), "data.population >= 1000")
        self.assertEqual((f_expr < 1000).to_filter_expression(), "data.population < 1000")
        self.assertEqual((f_expr <= 1000).to_filter_expression(), "data.population <= 1000")
        self.assertEqual((f_expr == 1000).to_filter_expression(), "data.population == 1000")
        self.assertEqual((f_expr != 1000).to_filter_expression(), "data.population != 1000")
        
        # Старые методы
        self.assertEqual(f_expr.icontains("test").to_filter_expression(), 
                        'data.population.icontains("test")')
        self.assertEqual(f_expr.in_([1, 2, 3]).to_filter_expression(),
                        'data.population in [1, 2, 3]')
        self.assertEqual(f_expr.isnull().to_filter_expression(),
                        'data.population is null')


@test_context(
    purpose="Тестирует интеграцию F выражений с Django lookups в QuerySet и B3Client",
    covers=["b3sdk._core.field.F", "b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "crud"],
    ai_hints={
        "when_to_modify": "При изменении взаимодействия между F выражениями и QuerySet",
        "when_to_delete": "Если интеграция перенесена в другие тесты",
        "when_to_add": "При добавлении новых методов интеграции или клиентских API"
    }
)
class TestFieldExpressionIntegration(unittest.TestCase):
    """Интеграционные тесты F выражений с Django лукапами."""
    
    def test_complex_filter_with_lookups(self):
        """Тест сложного фильтра с разными лукапами."""
        from b3sdk import F
        
        # Сложное условие с AND/OR
        expr = (
            (F("type__exact") == "city") & 
            (F("population__gte") == 1000000) & 
            (F("name__icontains") == "москв")
        ) | (F("is_capital__exact") == True)
        
        filter_str = expr.to_filter_expression()
        
        # Проверяем все части
        self.assertIn('data.type == "city"', filter_str)
        self.assertIn('data.population >= 1000000', filter_str)
        self.assertIn('data.name.icontains("москв")', filter_str)
        self.assertIn('data.is_capital == True', filter_str)
        self.assertIn('AND', filter_str)
        self.assertIn('OR', filter_str)
    
    def test_queryset_integration(self):
        """Тест интеграции с QuerySet."""
        from b3sdk import B3Client, F
        
        # Загружаем переменные окружения и очищаем кэш
        import os
        os.environ['B3SDK_DATASET_PATHS'] = './tests/datasets'
        
        from b3sdk._core.dataset_registry import DatasetRegistry
        DatasetRegistry.discover_datasets.cache_clear()
        
        client = B3Client("https://api.test.com", "test_token")
        dataset = client.dataset("participants")
        
        # Должно работать в filter()
        qs = dataset.filter(
            F("name__icontains") == "test",
            F("ownership_mode__in") == ["ООО", "ПАО", "АО"],
            F("inn__startswith") == "77"
        )
        
        # Проверяем что фильтры добавлены
        self.assertEqual(len(qs._filters), 3)


if __name__ == '__main__':
    unittest.main()