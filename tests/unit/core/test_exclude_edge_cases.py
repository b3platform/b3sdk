"""
Тесты edge cases для метода exclude() в QuerySet.

Проверяет граничные случаи и ошибки при использовании exclude().
"""
import unittest
from unittest.mock import Mock
from b3sdk._core.query_builder import QuerySet
from tests import test_context


@test_context(
    purpose="Тестирует граничные случаи и обработку ошибок метода exclude() в QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.field.F",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["unit", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики exclude() или добавлении новых lookups",
        "when_to_delete": "Если метод exclude() удален из QuerySet",
        "when_to_add": "При добавлении новых edge cases для exclude()",
        "edge_cases": "Пустые kwargs, неподдерживаемые lookups, F выражения, None значения"
    }
)
class TestExcludeEdgeCases(unittest.TestCase):
    """Тесты граничных случаев для exclude()."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.qs = QuerySet("wf__test_model__test_dataset", self.transport)
    
    def test_exclude_empty_kwargs(self):
        """exclude() без аргументов не должен менять queryset."""
        qs = self.qs.exclude()
        
        self.assertEqual(len(qs._filters), 0)
        self.assertEqual(len(qs._excludes), 0)
    
    def test_exclude_with_unsupported_lookups(self):
        """exclude() должен выбрасывать исключение для неподдерживаемых lookups."""
        # contains не поддерживается для exclude
        with self.assertRaises(NotImplementedError) as cm:
            self.qs.exclude(name__contains="test")
        
        self.assertIn("exclude() поддерживает только", str(cm.exception))
        self.assertIn("contains", str(cm.exception))
    
    def test_exclude_with_f_expressions_raises_error(self):
        """exclude() с F выражениями должен выбрасывать исключение."""
        from b3sdk import F
        
        with self.assertRaises(NotImplementedError) as cm:
            self.qs.exclude(F("price") > 100)
        
        self.assertIn("не поддерживает F выражения", str(cm.exception))
    
    def test_exclude_chaining(self):
        """Цепочка exclude() вызовов должна работать корректно."""
        qs = self.qs\
            .exclude(status="deleted")\
            .exclude(status="archived")\
            .exclude(role__in=["banned", "suspended"])
        
        # Все exclude преобразуются в фильтры с __not lookups
        self.assertEqual(len(qs._filters), 3)
        
        params = qs._build_params()
        self.assertEqual(params["status__not"], "archived")  # Последний перезаписывает
        self.assertEqual(params["role__not_in"], "banned,suspended")
    
    def test_exclude_with_mixed_types(self):
        """exclude() должен корректно обрабатывать разные типы значений."""
        qs = self.qs.exclude(
            active=True,
            count=42,
            tags__in=["a", "b", "c"]
        )
        
        params = qs._build_params()
        
        # Булевы преобразуются в строки
        self.assertEqual(params["active__not"], "true")
        # Числа остаются числами
        self.assertEqual(params["count__not"], 42)
        # Списки преобразуются через запятую
        self.assertEqual(params["tags__not_in"], "a,b,c")
    
    def test_exclude_combined_with_filter(self):
        """exclude() в комбинации с filter() должен работать корректно."""
        qs = self.qs\
            .filter(type="user", is_active=True)\
            .exclude(role="admin")\
            .filter(created__date="2024-01-15")
        
        # Все добавляется в _filters
        self.assertEqual(len(qs._filters), 4)
        
        params = qs._build_params()
        self.assertEqual(params["type"], "user")
        self.assertEqual(params["is_active"], "true")
        self.assertEqual(params["role__not"], "admin")
        self.assertEqual(params["created__date"], "2024-01-15")
    
    def test_exclude_overwrite_behavior(self):
        """Повторный exclude() для того же поля должен перезаписывать значение."""
        qs = self.qs\
            .exclude(status="deleted")\
            .exclude(status="archived")
        
        params = qs._build_params()
        
        # Только последнее значение должно остаться
        self.assertEqual(params["status__not"], "archived")
        self.assertNotEqual(params.get("status__not"), "deleted")
    
    def test_exclude_with_none_values(self):
        """exclude() с None значениями."""
        qs = self.qs.exclude(
            field1=None,
            field2__in=[None, "value"]
        )
        
        params = qs._build_params()
        
        # None обрабатывается как None
        self.assertEqual(params["field1__not"], None)
        # None в списке преобразуется в "null"
        self.assertEqual(params["field2__not_in"], "null,value")
    
    def test_exclude_immutability(self):
        """exclude() должен возвращать новый QuerySet."""
        qs1 = self.qs.filter(status="active")
        qs2 = qs1.exclude(role="admin")
        
        # qs1 не должен измениться
        self.assertEqual(len(qs1._filters), 1)
        self.assertEqual(len(qs2._filters), 2)
        
        # Разные объекты
        self.assertIsNot(qs1, qs2)
        self.assertIsNot(qs1._filters, qs2._filters)
    
    def test_exclude_error_messages(self):
        """Проверка информативности сообщений об ошибках."""
        # Неподдерживаемый lookup
        with self.assertRaises(NotImplementedError) as cm:
            self.qs.exclude(name__startswith="test")
        
        error_msg = str(cm.exception)
        self.assertIn("exclude()", error_msg)
        self.assertIn("startswith", error_msg)
        self.assertIn("filter()", error_msg)  # Предлагает альтернативу
        self.assertIn("__not", error_msg)


if __name__ == '__main__':
    unittest.main()