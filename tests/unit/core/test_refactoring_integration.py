"""
Интеграционные тесты для проверки корректности рефакторинга.
"""
import unittest
from b3sdk import B3Client, F
from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует интеграционную работу рефакторинга API запросов без Q объектов",
    covers=["b3sdk.client.B3Client", "b3sdk._core.field.F"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.field",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["integration", "query-building", "crud"],
    ai_hints={
        "when_to_modify": "При изменении API запросов или удалении Q объектов",
        "when_to_delete": "Если рефакторинг завершен и стабилен",
        "when_to_add": "При добавлении новых способов построения запросов"
    }
)
class TestRefactoringIntegration(BaseUnitTest):
    """Тесты для проверки что рефакторинг не сломал основную функциональность."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()  # Вызываем базовую настройку моков
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("regions")
    
    def test_kwargs_filter_works(self):
        """Kwargs фильтрация должна работать."""
        qs = self.dataset.filter(
            name="Test",
            status="active",
            count=42
        )
        
        params = qs._build_params()
        self.assertEqual(params["name"], "Test")
        self.assertEqual(params["status"], "active")
        self.assertEqual(params["count"], 42)
    
    def test_f_expressions_converted_to_filter_conditions(self):
        """F выражения должны преобразовываться в FilterCondition."""
        qs = self.dataset.filter(
            F("price") > 100,
            F("name").icontains("test")
        )
        
        # Проверяем что фильтры добавлены
        self.assertEqual(len(qs._filters), 2)
        
        # Проверяем параметры
        params = qs._build_params()
        self.assertEqual(params["price__gt"], 100)
        self.assertEqual(params["name__icontains"], "test")
    
    def test_exclude_with_not_lookups(self):
        """exclude() должен работать через __not lookups."""
        qs = self.dataset.exclude(status="deleted")
        
        params = qs._build_params()
        self.assertEqual(params["status__not"], "deleted")
    
    def test_exclude_with_in_lookup(self):
        """exclude() с __in должен преобразовываться в __not_in."""
        qs = self.dataset.exclude(status__in=["deleted", "archived"])
        
        params = qs._build_params()
        self.assertEqual(params["status__not_in"], "deleted,archived")
    
    def test_complex_query_without_q_objects(self):
        """Сложный запрос без Q объектов должен работать."""
        qs = self.dataset.filter(
            type__in=["city", "town"],  # Вместо Q(type="city") | Q(type="town")
            population__gt=50000
        ).exclude(
            status="abandoned"
        ).order_by("-population").limit(10)
        
        params = qs._build_params()
        
        # Проверяем все параметры
        self.assertEqual(params["type__in"], "city,town")
        self.assertEqual(params["population__gt"], 50000)
        self.assertEqual(params["status__not"], "abandoned")
        self.assertEqual(params["ordering"], "-population")
        self.assertEqual(params["limit"], "10")
    
    def test_q_objects_are_removed(self):
        """Q объекты удалены из API."""
        # Проверяем что Q больше нельзя импортировать
        with self.assertRaises((ImportError, AttributeError)):
            from b3sdk import Q
    
    def test_mixed_kwargs_and_f_expressions(self):
        """Смешанные kwargs и F выражения должны работать."""
        qs = self.dataset.filter(
            F("price") >= 100,
            status="active",
            category__in=["electronics", "books"]
        )
        
        params = qs._build_params()
        self.assertEqual(params["price__gte"], 100)
        self.assertEqual(params["status"], "active")
        self.assertEqual(params["category__in"], "electronics,books")
    
    def test_boolean_and_none_handling(self):
        """Корректная обработка булевых значений и None."""
        qs = self.dataset.filter(
            is_active=True,
            deleted_at__isnull=True,
            verified=False
        )
        
        params = qs._build_params()
        self.assertEqual(params["is_active"], "true")
        self.assertEqual(params["deleted_at__isnull"], "true")
        self.assertEqual(params["verified"], "false")
    
    def test_no_filter_expression_in_params(self):
        """filter_expression НЕ должен появляться в параметрах."""
        qs = self.dataset.filter(
            F("count") > 10,
            name="Test",
            tags__contains="important"
        )
        
        params = qs._build_params()
        self.assertNotIn("filter_expression", params)
        
        # Все должно быть как отдельные параметры
        self.assertIn("name", params)
        self.assertIn("count__gt", params)
        self.assertIn("tags__contains", params)
    
    def test_f_expression_with_lookups_field_name(self):
        """F выражения с лукапами должны правильно извлекать имя поля."""
        qs = self.dataset.filter(
            F("name__icontains") == "test",
            F("price__gte") == 100,
            F("tags__in") == ["a", "b"]
        )
        
        params = qs._build_params()
        
        # Проверяем что имена полей правильные (без дублирования лукапов)
        self.assertEqual(params["name__icontains"], "test")
        self.assertEqual(params["price__gte"], 100)
        self.assertEqual(params["tags__in"], "a,b")
        
        # Не должно быть name__icontains__icontains
        self.assertNotIn("name__icontains__icontains", params)
        self.assertNotIn("price__gte__gte", params)


if __name__ == '__main__':
    unittest.main()