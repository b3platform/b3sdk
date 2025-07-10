"""
Тесты для системы валидации лукапов Django-style.

Тестирует:
- Распознавание валидных/невалидных лукапов
- Парсинг field__lookup синтаксиса
- Преобразование типов для разных лукапов
- Генерацию предупреждений
"""
import unittest
import warnings
from typing import Any, Optional

from tests import test_context

# Тестовые классы будем писать перед реализацией (TDD)


@test_context(
    purpose="Тестирует валидацию Django-style lookup операторов для Query API",
    covers=["b3sdk._core.validators"],
    depends_on=[
        "b3sdk._core.validators.is_valid_lookup",
        "b3sdk._core.validators.validate_lookup",
        "warnings",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При добавлении новых lookup операторов или изменении правил валидации",
        "when_to_delete": "Если Query API переходит на другой синтаксис (не Django-style)",
        "when_to_add": "При добавлении новых Django lookups или кастомных операторов",
        "key_assumptions": "Поддерживаются 18 стандартных Django lookups",
        "common_failures": "Case sensitivity - lookups должны быть в lowercase"
    }
)
class TestLookupValidation(unittest.TestCase):
    """Тесты валидации лукапов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Будем импортировать после создания модуля
        pass
    
    def test_valid_lookups_recognized(self):
        """Тест распознавания валидных лукапов."""
        from b3sdk._core.validators import is_valid_lookup
        
        # Все 18 поддерживаемых лукапов должны быть валидными
        valid_lookups = [
            "exact", "iexact",
            "contains", "icontains", 
            "startswith", "istartswith",
            "endswith", "iendswith",
            "gt", "gte", "lt", "lte",
            "in", "not_in", "range",
            "isnull", "not", "date"
        ]
        
        for lookup in valid_lookups:
            with self.subTest(lookup=lookup):
                self.assertTrue(is_valid_lookup(lookup))
    
    def test_invalid_lookups_rejected(self):
        """Тест отклонения невалидных лукапов."""
        from b3sdk._core.validators import is_valid_lookup
        
        invalid_lookups = [
            "unknown", "invalid", "custom",
            "exact_", "_exact", "",
            "EXACT", "Exact"  # case sensitive
        ]
        
        for lookup in invalid_lookups:
            with self.subTest(lookup=lookup):
                self.assertFalse(is_valid_lookup(lookup))
    
    def test_lookup_warning_for_unknown(self):
        """Тест генерации предупреждения для неизвестных лукапов."""
        from b3sdk._core.validators import validate_lookup
        
        # Должно генерировать предупреждение для неизвестного лукапа
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            validate_lookup("field", "unknown_lookup")
            
            self.assertEqual(len(w), 1)
            self.assertIn("Unknown lookup", str(w[0].message))
            self.assertIn("unknown_lookup", str(w[0].message))
            self.assertIn("field", str(w[0].message))


@test_context(
    purpose="Тестирует парсинг field__lookup синтаксиса Django Query API",
    covers=["b3sdk._core.validators"],
    depends_on=[
        "b3sdk._core.validators.parse_field_lookup",
        "b3sdk._core.validators.split_lookup",
        "b3sdk._core.validators.SUPPORTED_LOOKUPS",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении правил парсинга или поддержке новых форматов",
        "when_to_delete": "Если отказываемся от double underscore синтаксиса",
        "when_to_add": "При добавлении поддержки вложенных полей или новых разделителей",
        "key_assumptions": "Разделитель __ (double underscore) как в Django ORM",
        "edge_cases": "Вложенные поля типа attrs_vals.city__exact"
    }
)
class TestFieldLookupParsing(unittest.TestCase):
    """Тесты парсинга field__lookup синтаксиса."""
    
    def test_parse_simple_field_lookup(self):
        """Тест парсинга простого field__lookup."""
        from b3sdk._core.validators import parse_field_lookup
        
        # Простые случаи
        test_cases = [
            ("name__exact", ("name", "exact")),
            ("price__gt", ("price", "gt")),
            ("status__in", ("status", "in")),
            ("description__icontains", ("description", "icontains")),
        ]
        
        for input_str, expected in test_cases:
            with self.subTest(input=input_str):
                field, lookup = parse_field_lookup(input_str)
                self.assertEqual((field, lookup), expected)
    
    def test_parse_nested_field_lookup(self):
        """Тест парсинга вложенных полей с лукапами."""
        from b3sdk._core.validators import parse_field_lookup
        
        # Вложенные поля
        test_cases = [
            ("attrs_vals.city__exact", ("attrs_vals.city", "exact")),
            ("data.nested.field__icontains", ("data.nested.field", "icontains")),
            ("very.deep.nesting.field__gt", ("very.deep.nesting.field", "gt")),
        ]
        
        for input_str, expected in test_cases:
            with self.subTest(input=input_str):
                field, lookup = parse_field_lookup(input_str)
                self.assertEqual((field, lookup), expected)
    
    def test_parse_field_without_lookup(self):
        """Тест парсинга поля без лукапа (по умолчанию exact)."""
        from b3sdk._core.validators import parse_field_lookup
        
        # Поля без лукапа должны использовать exact по умолчанию
        test_cases = [
            ("name", ("name", "exact")),
            ("status", ("status", "exact")),
            ("attrs_vals.city", ("attrs_vals.city", "exact")),
        ]
        
        for input_str, expected in test_cases:
            with self.subTest(input=input_str):
                field, lookup = parse_field_lookup(input_str)
                self.assertEqual((field, lookup), expected)
    
    def test_parse_edge_cases(self):
        """Тест граничных случаев парсинга."""
        from b3sdk._core.validators import parse_field_lookup
        
        # Множественные __ в поле
        field, lookup = parse_field_lookup("field__with__underscores__exact")
        self.assertEqual(field, "field__with__underscores")
        self.assertEqual(lookup, "exact")
        
        # Поле заканчивается на __ но нет лукапа
        field, lookup = parse_field_lookup("field__")
        self.assertEqual(field, "field__")
        self.assertEqual(lookup, "exact")


@test_context(
    purpose="Тестирует преобразование значений для различных Django-style lookup операторов",
    covers=["b3sdk._core.validators"],
    depends_on=[
        "b3sdk._core.validators.convert_value_for_lookup",
        "builtins.ValueError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении правил преобразования типов для lookup операторов",
        "when_to_delete": "Если преобразование значений перенесено на уровень транспорта",
        "when_to_add": "При добавлении поддержки новых типов данных для lookup операторов",
        "edge_cases": "Преобразование списков для in/not_in, валидация range с 2 элементами",
        "common_failures": "Неправильное количество элементов в range lookup"
    }
)
class TestValueConversion(unittest.TestCase):
    """Тесты преобразования значений для разных лукапов."""
    
    def test_boolean_conversion(self):
        """Тест преобразования булевых значений."""
        from b3sdk._core.validators import convert_value_for_lookup
        
        # isnull принимает True/False
        self.assertEqual(convert_value_for_lookup("isnull", True), True)
        self.assertEqual(convert_value_for_lookup("isnull", False), False)
        self.assertEqual(convert_value_for_lookup("isnull", 1), True)
        self.assertEqual(convert_value_for_lookup("isnull", 0), False)
        self.assertEqual(convert_value_for_lookup("isnull", "true"), True)
        self.assertEqual(convert_value_for_lookup("isnull", "false"), False)
    
    def test_list_conversion(self):
        """Тест преобразования списков."""
        from b3sdk._core.validators import convert_value_for_lookup
        
        # in/not_in должны преобразовывать в список
        self.assertEqual(convert_value_for_lookup("in", [1, 2, 3]), [1, 2, 3])
        self.assertEqual(convert_value_for_lookup("in", "single"), ["single"])
        self.assertEqual(convert_value_for_lookup("not_in", [1, 2]), [1, 2])
        
        # range должен проверять что список из 2 элементов
        self.assertEqual(convert_value_for_lookup("range", [1, 10]), [1, 10])
        
        with self.assertRaises(ValueError):
            convert_value_for_lookup("range", [1])  # слишком мало
        
        with self.assertRaises(ValueError):
            convert_value_for_lookup("range", [1, 2, 3])  # слишком много
    
    def test_string_conversion(self):
        """Тест преобразования строк."""
        from b3sdk._core.validators import convert_value_for_lookup
        
        # Строковые лукапы (кроме exact, который сохраняет тип)
        lookups = ["iexact", "contains", "icontains", 
                  "startswith", "istartswith", "endswith", "iendswith"]
        
        for lookup in lookups:
            # Строка остается строкой
            self.assertEqual(convert_value_for_lookup(lookup, "test"), "test")
            # Числа преобразуются в строку для строковых операций
            self.assertEqual(convert_value_for_lookup(lookup, 123), "123")
        
        # exact сохраняет исходный тип
        self.assertEqual(convert_value_for_lookup("exact", "test"), "test")
        self.assertEqual(convert_value_for_lookup("exact", 123), 123)
        self.assertEqual(convert_value_for_lookup("exact", True), True)
    
    def test_numeric_preservation(self):
        """Тест сохранения числовых типов."""
        from b3sdk._core.validators import convert_value_for_lookup
        
        # Числовые лукапы должны сохранять тип
        numeric_lookups = ["gt", "gte", "lt", "lte"]
        
        for lookup in numeric_lookups:
            self.assertEqual(convert_value_for_lookup(lookup, 42), 42)
            self.assertEqual(convert_value_for_lookup(lookup, 3.14), 3.14)
            # Строки с числами могут быть преобразованы
            self.assertEqual(convert_value_for_lookup(lookup, "42"), 42)
            self.assertEqual(convert_value_for_lookup(lookup, "3.14"), 3.14)


@test_context(
    purpose="Тестирует маппинг Django-style lookup операторов на внутренние операторы",
    covers=["b3sdk._core.validators"],
    depends_on=[
        "b3sdk._core.validators.get_operator_for_lookup",
        "builtins.ValueError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении маппинга lookup операторов на внутренние операторы",
        "when_to_delete": "Если маппинг операторов перенесен в другой модуль",
        "when_to_add": "При добавлении поддержки новых lookup операторов или операторов сравнения",
        "edge_cases": "Обработка невалидных lookup операторов",
        "common_failures": "Несоответствие между поддерживаемыми lookups и операторами"
    }
)
class TestLookupToOperatorMapping(unittest.TestCase):
    """Тесты маппинга лукапов на операторы."""
    
    def test_get_operator_for_lookup(self):
        """Тест получения оператора для лукапа."""
        from b3sdk._core.validators import get_operator_for_lookup
        
        # Маппинг лукапов на операторы
        mappings = {
            "exact": "==",
            "iexact": "iexact",
            "contains": "contains", 
            "icontains": "icontains",
            "startswith": "startswith",
            "istartswith": "istartswith",
            "endswith": "endswith",
            "iendswith": "iendswith",
            "gt": ">",
            "gte": ">=",
            "lt": "<",
            "lte": "<=",
            "in": "in",
            "not_in": "not_in",
            "range": "range",
            "isnull": "isnull",
            "not": "not",
            "date": "date"
        }
        
        for lookup, expected_op in mappings.items():
            with self.subTest(lookup=lookup):
                operator = get_operator_for_lookup(lookup)
                self.assertEqual(operator, expected_op)
    
    def test_invalid_lookup_operator(self):
        """Тест обработки невалидного лукапа."""
        from b3sdk._core.validators import get_operator_for_lookup
        
        # Невалидный лукап должен вернуть None или выбросить исключение
        with self.assertRaises(ValueError):
            get_operator_for_lookup("invalid_lookup")


if __name__ == '__main__':
    unittest.main()