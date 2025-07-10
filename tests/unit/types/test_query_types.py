"""
Тесты для модуля _types/query_types.py.

Проверяют корректность типов, констант и вспомогательных функций
для query подсистемы.
"""
import unittest
from typing import get_args

from b3sdk._types.query_types import (
    FilterOperator,
    QueryParam,
    FilterExpression,
    SortExpression,
    QueryParams,
    FieldCondition,
    LogicalOperator,
    LogicalExpressionType,
    is_valid_operator,
    normalize_operator,
    COMPARISON_OPERATORS,
    COLLECTION_OPERATORS,
    TEXT_OPERATORS,
    SPECIAL_OPERATORS,
    ALL_OPERATORS,
)


class TestQueryTypes(unittest.TestCase):
    """Тесты для типов query подсистемы."""
    
    def test_filter_operator_literal(self):
        """Проверка что FilterOperator содержит все ожидаемые операторы."""
        operators = get_args(FilterOperator)
        
        # Базовые операторы
        self.assertIn("exact", operators)
        self.assertIn("eq", operators)
        self.assertIn("ne", operators)
        self.assertIn("not", operators)
        self.assertIn("gt", operators)
        self.assertIn("gte", operators)
        self.assertIn("lt", operators)
        self.assertIn("lte", operators)
        
        # Операторы коллекций
        self.assertIn("in", operators)
        self.assertIn("not_in", operators)
        self.assertIn("nin", operators)
        self.assertIn("contains", operators)
        self.assertIn("contained_by", operators)
        
        # Текстовые операторы
        self.assertIn("icontains", operators)
        self.assertIn("startswith", operators)
        self.assertIn("istartswith", operators)
        self.assertIn("endswith", operators)
        self.assertIn("iendswith", operators)
        self.assertIn("regex", operators)
        self.assertIn("iregex", operators)
        self.assertIn("iexact", operators)
        
        # Специальные операторы
        self.assertIn("isnull", operators)
        self.assertIn("range", operators)
    
    def test_operator_constants(self):
        """Проверка констант операторов."""
        # Проверяем что константы не пересекаются
        all_operators = COMPARISON_OPERATORS | COLLECTION_OPERATORS | TEXT_OPERATORS | SPECIAL_OPERATORS
        self.assertEqual(all_operators, ALL_OPERATORS)
        
        # Проверяем отсутствие пересечений между группами
        self.assertEqual(len(COMPARISON_OPERATORS & COLLECTION_OPERATORS), 0)
        self.assertEqual(len(COMPARISON_OPERATORS & TEXT_OPERATORS), 0)
        self.assertEqual(len(COMPARISON_OPERATORS & SPECIAL_OPERATORS), 0)
        self.assertEqual(len(COLLECTION_OPERATORS & TEXT_OPERATORS), 0)
        self.assertEqual(len(COLLECTION_OPERATORS & SPECIAL_OPERATORS), 0)
        self.assertEqual(len(TEXT_OPERATORS & SPECIAL_OPERATORS), 0)
        
        # Проверяем что все операторы из Literal есть в константах
        literal_operators = set(get_args(FilterOperator))
        self.assertEqual(literal_operators, ALL_OPERATORS)
    
    def test_is_valid_operator(self):
        """Тест функции is_valid_operator."""
        # Валидные операторы
        self.assertTrue(is_valid_operator("exact"))
        self.assertTrue(is_valid_operator("gt"))
        self.assertTrue(is_valid_operator("icontains"))
        self.assertTrue(is_valid_operator("in"))
        self.assertTrue(is_valid_operator("isnull"))
        
        # Невалидные операторы
        self.assertFalse(is_valid_operator("invalid"))
        self.assertFalse(is_valid_operator("unknown"))
        self.assertFalse(is_valid_operator(""))
        self.assertFalse(is_valid_operator("123"))
    
    def test_normalize_operator(self):
        """Тест функции normalize_operator."""
        # Проверка алиасов
        self.assertEqual(normalize_operator("eq"), "exact")
        self.assertEqual(normalize_operator("ne"), "not")
        self.assertEqual(normalize_operator("nin"), "not_in")
        
        # Проверка что остальные операторы не меняются
        self.assertEqual(normalize_operator("gt"), "gt")
        self.assertEqual(normalize_operator("icontains"), "icontains")
        self.assertEqual(normalize_operator("isnull"), "isnull")
        
        # Проверка исключения для невалидных операторов
        with self.assertRaises(ValueError) as cm:
            normalize_operator("invalid")
        self.assertIn("Invalid filter operator: invalid", str(cm.exception))
    
    def test_filter_expression_structure(self):
        """Тест структуры FilterExpression."""
        # Создаем валидный FilterExpression
        filter_expr: FilterExpression = {
            "type": "gt",
            "field": "population",
            "value": 1000000
        }
        
        # Проверяем что это dict с нужными полями
        self.assertIsInstance(filter_expr, dict)
        self.assertIn("type", filter_expr)
        self.assertIn("field", filter_expr)
        self.assertIn("value", filter_expr)
        
        # Проверка с вложенным полем
        nested_filter: FilterExpression = {
            "type": "icontains",
            "field": "participant__name",
            "value": "test"
        }
        self.assertEqual(nested_filter["field"], "participant__name")
    
    def test_sort_expression_structure(self):
        """Тест структуры SortExpression."""
        # С явным направлением
        sort_expr: SortExpression = {
            "field": "name",
            "direction": "asc"
        }
        self.assertEqual(sort_expr["field"], "name")
        self.assertEqual(sort_expr["direction"], "asc")
        
        # Без направления (NotRequired)
        sort_minimal: SortExpression = {
            "field": "population"
        }
        self.assertEqual(sort_minimal["field"], "population")
        self.assertNotIn("direction", sort_minimal)
    
    def test_query_params_structure(self):
        """Тест структуры QueryParams."""
        # Полная структура
        params: QueryParams = {
            "filters": [
                {"type": "gt", "field": "population", "value": 1000000}
            ],
            "only_fields": ["id", "name"],
            "order_by": [
                {"field": "population", "direction": "desc"}
            ],
            "limit": 10,
            "offset": 20,
            "search": "москва"
        }
        
        self.assertIsInstance(params, dict)
        self.assertEqual(len(params["filters"]), 1)
        self.assertEqual(params["limit"], 10)
        
        # Минимальная структура (все поля NotRequired)
        minimal_params: QueryParams = {}
        self.assertIsInstance(minimal_params, dict)
        self.assertEqual(len(minimal_params), 0)
    
    def test_field_condition_structure(self):
        """Тест структуры FieldCondition."""
        condition: FieldCondition = {
            'operator': '>',
            'value': 100
        }
        
        self.assertEqual(condition['operator'], '>')
        self.assertEqual(condition['value'], 100)
    
    def test_logical_expression_structure(self):
        """Тест структуры LogicalExpressionType."""
        # Простое логическое выражение
        logical_expr: LogicalExpressionType = {
            "operator": "AND",
            "expressions": [
                {"type": "exact", "field": "type", "value": "city"},
                {"type": "gt", "field": "population", "value": 500000}
            ]
        }
        
        self.assertEqual(logical_expr["operator"], "AND")
        self.assertEqual(len(logical_expr["expressions"]), 2)
        
        # Вложенное логическое выражение
        nested_logical: LogicalExpressionType = {
            "operator": "OR",
            "expressions": [
                {"type": "exact", "field": "status", "value": "active"},
                {
                    "operator": "AND",
                    "expressions": [
                        {"type": "gt", "field": "priority", "value": 5},
                        {"type": "isnull", "field": "deleted_at", "value": True}
                    ]
                }
            ]
        }
        
        self.assertEqual(nested_logical["operator"], "OR")
        self.assertEqual(len(nested_logical["expressions"]), 2)
        # Проверяем вложенное выражение
        nested = nested_logical["expressions"][1]
        self.assertIsInstance(nested, dict)
        self.assertEqual(nested["operator"], "AND")  # type: ignore
    
    def test_query_param_types(self):
        """Тест что QueryParam принимает все ожидаемые типы."""
        # Все эти присваивания должны проходить type check
        param1: QueryParam = "string"
        param2: QueryParam = 123
        param3: QueryParam = 45.67
        param4: QueryParam = True
        param5: QueryParam = None
        param6: QueryParam = [1, 2, 3]
        param7: QueryParam = {"key": "value"}
        
        # Проверяем что значения корректны
        self.assertEqual(param1, "string")
        self.assertEqual(param2, 123)
        self.assertEqual(param3, 45.67)
        self.assertEqual(param4, True)
        self.assertIsNone(param5)
        self.assertEqual(param6, [1, 2, 3])
        self.assertEqual(param7, {"key": "value"})
    
    def test_logical_operator_values(self):
        """Тест значений LogicalOperator."""
        operators = get_args(LogicalOperator)
        self.assertEqual(set(operators), {"AND", "OR", "NOT"})
        self.assertEqual(len(operators), 3)


if __name__ == '__main__':
    unittest.main()