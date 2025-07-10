"""
Тесты для QuerySet с поддержкой kwargs фильтрации в Fluent Query API.

Проверяет:
- Kwargs-стиль фильтрации (Django-friendly синтаксис)
- Поддержку всех стандартных lookups через kwargs
- Комбинирование с F объектами
- Обратную совместимость
"""
import unittest
import warnings
from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует kwargs-стиль фильтрации в QuerySet с Django-style lookups",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении kwargs API или Django lookups",
        "when_to_delete": "Если отказались от kwargs-стиля фильтрации",
        "when_to_add": "При добавлении новых lookup типов"
    }
)
class TestQuerySetKwargsFilter(BaseUnitTest):
    """Тесты kwargs-стиля фильтрации в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()  # Вызываем базовую настройку моков
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("regions")
    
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
        
        # Проверяем преобразование в URL параметры
        params = qs._build_params()
        
        # Новый API: отдельные URL параметры вместо filter_expression
        self.assertEqual(params['name'], "Test")
        self.assertEqual(params['status'], "active")
        self.assertEqual(params['count'], 42)
        self.assertNotIn('filter_expression', params)
    
    def test_kwargs_with_lookups(self):
        """Тест kwargs с field lookups (Django-style)."""
        qs = self.dataset.filter(
            name__icontains="test",
            price__gte=100,
            tags__in=["tag1", "tag2"],
            created__date="2024-01-15"
        )
        
        self.assertEqual(len(qs._filters), 4)
        
        params = qs._build_params()
        
        # Новый API: URL параметры с лукапами
        self.assertEqual(params['name__icontains'], "test")
        self.assertEqual(params['price__gte'], 100)
        self.assertEqual(params['tags__in'], "tag1,tag2")
        self.assertEqual(params['created__date'], "2024-01-15")
        self.assertNotIn('filter_expression', params)
    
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
        
        # Новый API: все преобразуется в URL параметры
        self.assertEqual(params['population__gt'], 1000000)
        self.assertEqual(params['type'], "city")
        self.assertEqual(params['status__in'], "active,verified")
        self.assertNotIn('filter_expression', params)
    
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
            metadata__tags__contains="important"  # contains для строк, не списков
        )
        
        self.assertEqual(len(qs._filters), 3)
        
        params = qs._build_params()
        
        # URL параметры для вложенных полей
        self.assertEqual(params['participant__name__icontains'], "test")
        self.assertEqual(params['attrs_vals__city'], "Moscow")
        self.assertEqual(params['metadata__tags__contains'], "important")
    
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
        
        # Булевы значения преобразуются в строки
        self.assertEqual(params['is_active'], "true")
        self.assertEqual(params['is_deleted'], "false")
        self.assertEqual(params['verified'], "true")
    
    def test_none_value_handling(self):
        """Тест обработки None значений."""
        qs = self.dataset.filter(
            field__exact=None,
            field2__isnull=True
        )
        
        params = qs._build_params()
        
        # None остается None, isnull преобразуется в "true"
        self.assertEqual(params['field'], None)
        self.assertEqual(params['field2__isnull'], "true")
    
    def test_invalid_lookup_warning_in_kwargs(self):
        """Тест предупреждения для неизвестных лукапов в kwargs."""
        # Поскольку парсер интерпретирует неизвестные лукапы как часть имени поля,
        # этот тест проверяет что неизвестный lookup не вызывает ошибку
        qs = self.dataset.filter(
            name__unknown_lookup="test"
        )
        
        # Фильтр должен быть добавлен (как поле name__unknown_lookup с lookup exact)
        self.assertEqual(len(qs._filters), 1)
        
        # Проверяем что это интерпретируется как поле, а не lookup
        params = qs._build_params()
        self.assertIn("name__unknown_lookup", params)  # Поле с exact lookup
        self.assertEqual(params["name__unknown_lookup"], "test")
    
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
        
        # exclude() теперь добавляет в _filters с __not lookups
        self.assertEqual(len(qs._filters), 2)
        self.assertEqual(len(qs._excludes), 0)
        
        params = qs._build_params()
        
        # exclude преобразуется в __not lookups
        self.assertEqual(params['status__not'], "deleted")
        self.assertEqual(params['archived__not'], "true")


    def test_duplicate_field_filters(self):
        """Тест поведения при дублирующихся фильтрах для одного поля."""
        # В Python kwargs не может быть дублирующих ключей,
        # но через цепочку filter() можно
        qs = self.dataset\
            .filter(status="active")\
            .filter(status="pending")  # Перезапишет предыдущий
        
        params = qs._build_params()
        
        # В текущей реализации последний фильтр перезаписывает предыдущий
        # TODO: возможно стоит выбрасывать предупреждение?
        self.assertEqual(params["status"], "pending")
    
    def test_special_values_handling(self):
        """Тест обработки специальных значений в kwargs."""
        qs = self.dataset.filter(
            # Пустая строка
            field1="",
            # Ноль
            field2=0,
            # Пустой список для __in
            field3__in=[],
            # Float
            price=99.99
        )
        
        params = qs._build_params()
        
        # Все значения должны сохраняться
        self.assertEqual(params['field1'], "")
        self.assertEqual(params['field2'], 0)
        self.assertEqual(params['field3__in'], "")  # Пустой список -> пустая строка
        self.assertEqual(params['price'], 99.99)


    def test_unicode_and_special_chars(self):
        """Тест обработки unicode и специальных символов."""
        qs = self.dataset.filter(
            # Unicode
            name="Москва",
            city__icontains="Санкт-Петербург",
            # Специальные символы
            description="Test & Demo",
            tags__in=["tag1", "tag/2", "tag:3"],
            # Emoji
            status="✅"
        )
        
        params = qs._build_params()
        
        # Unicode должен передаваться как есть
        self.assertEqual(params['name'], "Москва")
        self.assertEqual(params['city__icontains'], "Санкт-Петербург")
        
        # Специальные символы тоже
        self.assertEqual(params['description'], "Test & Demo")
        self.assertEqual(params['tags__in'], "tag1,tag/2,tag:3")
        self.assertEqual(params['status'], "✅")


@test_context(
    purpose="Тестирует интеграционные сценарии kwargs фильтрации с сложными запросами",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении сложной логики запросов или цепочки методов",
        "when_to_delete": "Если архитектура query building кардинально изменилась",
        "when_to_add": "При добавлении новых сложных сценариев фильтрации"
    }
)
class TestQuerySetKwargsIntegration(BaseUnitTest):
    """Интеграционные тесты kwargs в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()  # Вызываем базовую настройку моков
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("regions")
    
    def test_complex_query_scenario(self):
        """Тест сложного сценария с разными типами фильтров."""
        from b3sdk import F
        
        # Сложный запрос без Q объектов
        qs = self.dataset.filter(
            # F выражение должен идти первым (позиционный аргумент)
            F("population") > 50000,
            # Используем __in для OR условий
            type__in=["city", "town"],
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
        # exclude() добавляет в _filters с __not_in lookup
        self.assertEqual(len(qs._filters), 7)  # 6 фильтров + 1 exclude
        self.assertEqual(len(qs._excludes), 0)
        self.assertEqual(qs._order_by_fields, ["-population", "name"])
        self.assertEqual(qs._limit_value, 100)
        
        # Проверяем параметры
        params = qs._build_params()
        self.assertEqual(params['status__not_in'], "destroyed,abandoned")
    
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
        
        # Новый API: нет filter_expression
        self.assertNotIn('filter_expression', params)
        self.assertIn('ordering', params)
        self.assertEqual(params['ordering'], '-last_login')
        
        # Проверяем все URL параметры
        self.assertEqual(params['status'], 'active')
        self.assertEqual(params['email__iendswith'], '@example.com')
        self.assertEqual(params['profile__city__in'], 'Moscow,Saint Petersburg')
        self.assertEqual(params['last_login__date'], '2024-01-15')
        self.assertEqual(params['is_verified'], 'true')
        self.assertEqual(params['role__not'], 'blocked')


if __name__ == '__main__':
    unittest.main()