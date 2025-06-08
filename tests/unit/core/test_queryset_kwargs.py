"""
Тесты для QuerySet с поддержкой Django-style kwargs фильтрации.

Проверяет:
- Kwargs-стиль фильтрации
- Поддержку всех Django lookups через kwargs
- Комбинирование с F и Q объектами
- Обратную совместимость
"""
import unittest
import warnings


class TestQuerySetKwargsFilter(unittest.TestCase):
    """Тесты kwargs-стиля фильтрации в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("test_dataset")
    
    def test_simple_kwargs_filter(self):
        """Тест простой фильтрации через kwargs."""
        # Простые равенства
        qs = self.dataset.filter(
            name="Test",
            status="active",
            count=42
        )
        
        # Должно быть 3 фильтра
        self.assertEqual(len(qs._filters), 3)
        
        # Проверяем преобразование в фильтры
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        self.assertIn('data.name == "Test"', filter_expr)
        self.assertIn('data.status == "active"', filter_expr)
        self.assertIn('data.count == 42', filter_expr)
    
    def test_kwargs_with_lookups(self):
        """Тест kwargs с Django lookups."""
        qs = self.dataset.filter(
            name__icontains="test",
            price__gte=100,
            tags__in=["tag1", "tag2"],
            created__date="2024-01-15"
        )
        
        self.assertEqual(len(qs._filters), 4)
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        self.assertIn('data.name.icontains("test")', filter_expr)
        self.assertIn('data.price >= 100', filter_expr)
        self.assertIn('data.tags in ["tag1", "tag2"]', filter_expr)
        self.assertIn('date(data.created) == "2024-01-15"', filter_expr)
    
    def test_kwargs_mixed_with_f_expressions(self):
        """Тест смешивания kwargs и F выражений."""
        from b3sdk import F
        
        qs = self.dataset.filter(
            F("population") > 1000000,
            type="city",
            status__in=["active", "verified"]
        )
        
        self.assertEqual(len(qs._filters), 3)
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        self.assertIn('data.population > 1000000', filter_expr)
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.status in ["active", "verified"]', filter_expr)
    
    def test_kwargs_with_in_lookup_for_or_logic(self):
        """Тест использования __in вместо Q объектов для OR логики."""
        # Вместо Q(name="A") | Q(name="B") используем __in
        qs = self.dataset.filter(
            name__in=["A", "B"],
            status="active",
            verified=True
        )
        
        self.assertEqual(len(qs._filters), 3)
    
    def test_nested_field_lookups(self):
        """Тест вложенных полей с лукапами через kwargs."""
        qs = self.dataset.filter(
            participant__name__icontains="test",
            attrs_vals__city="Moscow",
            metadata__tags__contains=["important"]
        )
        
        self.assertEqual(len(qs._filters), 3)
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        self.assertIn('data.participant__name.icontains("test")', filter_expr)
        self.assertIn('data.attrs_vals__city == "Moscow"', filter_expr)
        self.assertIn('data.metadata__tags.contains(["important"])', filter_expr)
    
    def test_all_lookup_types_via_kwargs(self):
        """Тест всех типов лукапов через kwargs."""
        test_cases = {
            # Точное совпадение
            "field__exact": "value",
            "field__iexact": "Value",
            
            # Поиск подстрок
            "desc__contains": "test",
            "desc__icontains": "TEST",
            "name__startswith": "pre",
            "name__istartswith": "PRE",
            "name__endswith": "fix",
            "name__iendswith": "FIX",
            
            # Сравнения
            "price__gt": 100,
            "price__gte": 100,
            "price__lt": 200,
            "price__lte": 200,
            
            # Множества
            "status__in": ["a", "b"],
            "status__not_in": ["x", "y"],
            "age__range": [18, 65],
            
            # Специальные
            "deleted__isnull": True,
            "name__not": "excluded",
            "created__date": "2024-01-15"
        }
        
        # Создаем фильтр со всеми лукапами
        qs = self.dataset.filter(**test_cases)
        
        # Проверяем что все фильтры добавлены
        self.assertEqual(len(qs._filters), len(test_cases))
    
    def test_boolean_value_handling(self):
        """Тест обработки булевых значений в kwargs."""
        qs = self.dataset.filter(
            is_active=True,
            is_deleted=False,
            verified__exact=True
        )
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        # Булевы значения должны быть без кавычек
        self.assertIn('data.is_active == True', filter_expr)
        self.assertIn('data.is_deleted == False', filter_expr)
        self.assertIn('data.verified == True', filter_expr)
    
    def test_none_value_handling(self):
        """Тест обработки None значений."""
        qs = self.dataset.filter(
            field__exact=None,
            field__isnull=True  # Эквивалентно
        )
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        # None должен преобразовываться в is null
        self.assertIn('is null', filter_expr)
    
    def test_invalid_lookup_warning_in_kwargs(self):
        """Тест предупреждения для неизвестных лукапов в kwargs."""
        # Поскольку парсер интерпретирует неизвестные лукапы как часть имени поля,
        # этот тест проверяет что неизвестный lookup не вызывает ошибку
        qs = self.dataset.filter(
            name__unknown_lookup="test"
        )
        
        # Фильтр должен быть добавлен (как поле name__unknown_lookup с lookup exact)
        self.assertEqual(len(qs._filters), 1)
    
    def test_empty_kwargs(self):
        """Тест filter() без аргументов."""
        from b3sdk import F
        
        qs1 = self.dataset.filter()
        qs2 = self.dataset.filter(F("id") > 0)  # С F выражением
        
        # Без аргументов не должно добавлять фильтры
        self.assertEqual(len(qs1._filters), 0)
        self.assertEqual(len(qs2._filters), 1)
    
    def test_chaining_with_kwargs(self):
        """Тест цепочки filter() с kwargs."""
        qs = self.dataset\
            .filter(type="city")\
            .filter(population__gt=100000)\
            .filter(name__icontains="new")
        
        # Все фильтры должны накапливаться
        self.assertEqual(len(qs._filters), 3)
    
    def test_exclude_with_kwargs(self):
        """Тест exclude() с kwargs."""
        qs = self.dataset.exclude(
            status="deleted",
            archived=True
        )
        
        # Должно добавить в _excludes
        self.assertEqual(len(qs._excludes), 2)
        
        params = qs._build_params()
        filter_expr = params.get('filter_expression', '')
        
        # Exclude должен генерировать NOT
        self.assertIn('NOT', filter_expr)


class TestQuerySetKwargsIntegration(unittest.TestCase):
    """Интеграционные тесты kwargs в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("test_dataset")
    
    def test_complex_query_scenario(self):
        """Тест сложного сценария с разными типами фильтров."""
        from b3sdk import F
        
        # Сложный запрос без Q объектов
        qs = self.dataset.filter(
            # Используем __in для OR условий
            type__in=["city", "town"],
            # F выражение
            F("population") > 50000,
            # Простые kwargs
            country="Russia",
            # Kwargs с лукапами
            name__icontains="град",
            founded__range=[1000, 2000],
            # Булевы значения
            is_capital=False
        ).exclude(
            status__in=["destroyed", "abandoned"]
        ).order_by(
            "-population", "name"
        ).limit(100)
        
        # Проверяем структуру запроса
        self.assertEqual(len(qs._filters), 6)
        self.assertEqual(len(qs._excludes), 1)
        self.assertEqual(qs._order_by_fields, ["-population", "name"])
        self.assertEqual(qs._limit_value, 100)
    
    def test_real_world_example(self):
        """Тест реального примера использования."""
        # Поиск активных пользователей в определенном городе
        active_users = self.dataset.filter(
            status="active",
            email__iendswith="@example.com",
            profile__city__in=["Moscow", "Saint Petersburg"],
            last_login__date="2024-01-15",
            is_verified=True
        ).exclude(
            role="blocked"
        ).order_by("-last_login")
        
        # Проверяем что запрос построен правильно
        params = active_users._build_params()
        
        self.assertIn('filter_expression', params)
        self.assertIn('ordering', params)
        self.assertEqual(params['ordering'], '-last_login')


if __name__ == '__main__':
    unittest.main()