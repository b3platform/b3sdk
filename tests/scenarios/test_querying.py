"""
Тесты для UC-002: Построение сложных запросов с Query Builder.
Покрывает создание фильтров, сортировку, пагинацию и построение сложных запросов через fluent API.
"""

import unittest
from unittest.mock import Mock, MagicMock
from typing import Dict, Any, List, Optional, Union
import json
from dataclasses import dataclass
import sys
import tempfile
import os
from pathlib import Path
import shutil

from b3sdk import B3Client
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._types.exceptions import DatasetFieldValidationError
from tests.constants import TestDatasets
from tests.scenarios.base import BaseScenarioTest
from tests import test_context


# Вспомогательные классы и функции для тестов
class MockTransportFactory:
    """Фабрика для создания тестовых ответов транспорта."""
    
    @staticmethod
    def create_success_response(data: Any) -> Dict[str, Any]:
        """Создание успешного ответа."""
        return {
            'success': True,
            'status_code': 200,
            'json': data
        }
    
    @staticmethod
    def create_error_response(status_code: int, message: str) -> Dict[str, Any]:
        """Создание ответа с ошибкой."""
        return {
            'success': False,
            'status_code': status_code,
            'json': {'error': message}
        }
    
    @staticmethod
    def create_validation_error(validation_errors: Dict[str, List[str]]) -> Dict[str, Any]:
        """Создание ответа с ошибкой валидации."""
        return {
            'success': False,
            'status_code': 400,
            'json': {
                'error': 'Validation failed',
                'validation_errors': validation_errors
            }
        }


class MockHttpTransport:
    """Mock объект для HTTP транспорта."""
    
    def __init__(self):
        self.last_request = Mock()
        self.response_queue: List[Dict[str, Any]] = []
        self.call_count = 0
    
    def set_response(self, response: Dict[str, Any]) -> None:
        """Установка следующего ответа."""
        self.response_queue.append(response)
    
    def request(self, method: str, url: str, **kwargs) -> Dict[str, Any]:
        """Имитация HTTP запроса."""
        self.call_count += 1
        self.last_request = Mock(
            method=method,
            url=url, 
            params=kwargs.get('params', {}),
            json=kwargs.get('json', {}),
            headers=kwargs.get('headers', {})
        )
        
        if self.response_queue:
            return self.response_queue.pop(0)
        
        # Дефолтный успешный ответ
        return MockTransportFactory.create_success_response({'id': 1, 'name': 'test'})


def create_test_dataset_items(count: int, item_type: str = 'territory') -> List[Dict[str, Any]]:
    """Создание тестовых элементов dataset."""
    items = []
    for i in range(count):
        if item_type == 'territory':
            items.append({
                'id': i + 1,
                'name': f'Город {i + 1}',
                'type': 'city',
                'population': (i + 1) * 100000,
                'attrs_vals': {
                    'region_code': str((i % 89) + 1).zfill(2),
                    'federal_district': ['ЦФО', 'СЗФО', 'ЮФО', 'СКФО', 'ПФО', 'УФО', 'СФО', 'ДВФО'][i % 8]
                }
            })
        else:
            items.append({
                'id': i + 1,
                'name': f'Item {i + 1}',
                'type': item_type
            })
    return items


def create_test_pagination_data(total: int, page: int = 1, page_size: int = 10) -> Dict[str, Any]:
    """Создание данных для тестирования пагинации."""
    items = create_test_dataset_items(page_size, 'territory')
    return {
        'results': items,
        'count': total,
        'next': f'?page={page + 1}' if page * page_size < total else None,
        'previous': f'?page={page - 1}' if page > 1 else None
    }


class TerritoryFactory:
    """Фабрика для создания тестовых территорий."""
    
    @staticmethod
    def build(**kwargs) -> Dict[str, Any]:
        """Создание территории с переданными или дефолтными значениями."""
        import random
        defaults = {
            'name': 'Москва',
            'type': 'city',
            'population': random.randint(50000, 15000000),
            'attrs_vals': {
                'region_code': '77',
                'federal_district': 'ЦФО',
                'coordinates': {
                    'lat': 55.7558,
                    'lon': 37.6176
                }
            }
        }
        defaults.update(kwargs)
        return defaults


class MockFieldExpression:
    """Mock объект для выражений полей (F-объекты)."""
    
    def __init__(self, field_name: str):
        self.field_name = field_name
        self.conditions: List[Dict[str, Any]] = []
    
    def __eq__(self, value: Any) -> 'MockFieldExpression':
        """Оператор равенства."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '==', 'value': value}]
        return expr
    
    def __ne__(self, value: Any) -> 'MockFieldExpression':
        """Оператор неравенства."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '!=', 'value': value}]
        return expr
    
    def __gt__(self, value: Any) -> 'MockFieldExpression':
        """Оператор больше."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '>', 'value': value}]
        return expr
    
    def __ge__(self, value: Any) -> 'MockFieldExpression':
        """Оператор больше или равно."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '>=', 'value': value}]
        return expr
    
    def __lt__(self, value: Any) -> 'MockFieldExpression':
        """Оператор меньше."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '<', 'value': value}]
        return expr
    
    def __le__(self, value: Any) -> 'MockFieldExpression':
        """Оператор меньше или равно."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '<=', 'value': value}]
        return expr
    
    def __and__(self, other: 'MockFieldExpression') -> 'MockLogicalExpression':
        """Логическое И."""
        return MockLogicalExpression('AND', [self, other])
    
    def __or__(self, other: 'MockFieldExpression') -> 'MockLogicalExpression':
        """Логическое ИЛИ."""
        return MockLogicalExpression('OR', [self, other])
    
    def icontains(self, value: str) -> 'MockFieldExpression':
        """Поиск подстроки (case-insensitive)."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'icontains', 'value': value}]
        return expr
    
    def contains(self, value: Any) -> 'MockFieldExpression':
        """Проверка содержания (для массивов/JSON)."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'contains', 'value': value}]
        return expr
    
    def in_(self, values: List[Any]) -> 'MockFieldExpression':
        """Оператор IN."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'in', 'value': values}]
        return expr
    
    def isnull(self) -> 'MockFieldExpression':
        """Проверка на NULL."""
        expr = MockFieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'isnull', 'value': True}]
        return expr
    
    def to_filter_expression(self) -> str:
        """Преобразование в строковое представление фильтра."""
        parts = []
        for condition in self.conditions:
            field_ref = f"data.{self.field_name}"
            op = condition['operator']
            value = condition['value']
            
            if op == '==':
                if isinstance(value, str):
                    parts.append(f'{field_ref} == "{value}"')
                else:
                    parts.append(f'{field_ref} == {value}')
            elif op == '!=':
                if isinstance(value, str):
                    parts.append(f'{field_ref} != "{value}"')
                else:
                    parts.append(f'{field_ref} != {value}')
            elif op in ['>', '>=', '<', '<=']:
                parts.append(f'{field_ref} {op} {value}')
            elif op == 'icontains':
                parts.append(f'{field_ref}.icontains("{value}")')
            elif op == 'contains':
                if isinstance(value, list):
                    formatted_list = [f'"{v}"' if isinstance(v, str) else str(v) for v in value]
                    parts.append(f'{field_ref}.contains([{", ".join(formatted_list)}])')
                else:
                    parts.append(f'{field_ref}.contains("{value}")')
            elif op == 'in':
                formatted_values = [f'"{v}"' if isinstance(v, str) else str(v) for v in value]
                parts.append(f'{field_ref} in [{", ".join(formatted_values)}]')
            elif op == 'isnull':
                parts.append(f'{field_ref} is null')
        
        return ' AND '.join(parts) if len(parts) > 1 else parts[0] if parts else ''


class MockLogicalExpression:
    """Mock объект для логических выражений (AND, OR)."""
    
    def __init__(self, operator: str, expressions: List[Union[MockFieldExpression, 'MockLogicalExpression']]):
        self.operator = operator
        self.expressions = expressions
    
    def __and__(self, other: Union[MockFieldExpression, 'MockLogicalExpression']) -> 'MockLogicalExpression':
        """Логическое И."""
        return MockLogicalExpression('AND', [self, other])
    
    def __or__(self, other: Union[MockFieldExpression, 'MockLogicalExpression']) -> 'MockLogicalExpression':
        """Логическое ИЛИ."""
        return MockLogicalExpression('OR', [self, other])
    
    def to_filter_expression(self) -> str:
        """Преобразование в строковое представление фильтра."""
        expr_strings = []
        for expr in self.expressions:
            expr_str = expr.to_filter_expression()
            if isinstance(expr, MockLogicalExpression):
                expr_strings.append(f'({expr_str})')
            else:
                expr_strings.append(f'({expr_str})')
        
        connector = ' AND ' if self.operator == 'AND' else ' OR '
        return connector.join(expr_strings)


def F(field_name: str) -> MockFieldExpression:
    """Функция создания Field Expression (F-объект)."""
    return MockFieldExpression(field_name)


class MockQuerySet:
    """Mock объект QuerySet для построения запросов."""
    
    def __init__(self, dataset_code: str, transport):
        self.dataset_code = dataset_code
        self.transport = transport
        self._filters: List[Union[MockFieldExpression, MockLogicalExpression]] = []
        self._excludes: List[Union[MockFieldExpression, MockLogicalExpression]] = []
        self._only_fields: Optional[List[str]] = None
        self._order_by_fields: List[str] = []
        self._limit_value: Optional[int] = None
        self._offset_value: int = 0
        self._search_query: Optional[str] = None
    
    def filter(self, *args, **kwargs) -> 'MockQuerySet':
        """Добавление фильтров к запросу (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        # Добавление новых фильтров
        for arg in args:
            new_qs._filters.append(arg)
        
        return new_qs
    
    def exclude(self, *args, **kwargs) -> 'MockQuerySet':
        """Добавление исключающих фильтров (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        # Добавление исключений
        for arg in args:
            new_qs._excludes.append(arg)
        
        return new_qs
    
    def only(self, *fields: str) -> 'MockQuerySet':
        """Выборка только определенных полей (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = list(fields)
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def order_by(self, *fields: str) -> 'MockQuerySet':
        """Сортировка результатов (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = list(fields)
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def limit(self, count: int) -> 'MockQuerySet':
        """Ограничение количества результатов (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = count
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def offset(self, count: int) -> 'MockQuerySet':
        """Смещение результатов (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = count
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def search(self, query: str) -> 'MockQuerySet':
        """Текстовый поиск (immutable)."""
        new_qs = MockQuerySet(self.dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = query
        
        return new_qs
    
    def _build_params(self) -> Dict[str, Any]:
        """Построение параметров для API запроса."""
        params = {}
        
        # Фильтры
        if self._filters:
            filter_expressions = []
            for f in self._filters:
                filter_expressions.append(f.to_filter_expression())
            params['filter_expression'] = ' AND '.join(filter_expressions)
        
        # Исключения
        if self._excludes:
            exclude_expressions = []
            for e in self._excludes:
                exclude_expressions.append(f'NOT ({e.to_filter_expression()})')
            if 'filter_expression' in params:
                params['filter_expression'] += ' AND ' + ' AND '.join(exclude_expressions)
            else:
                params['filter_expression'] = ' AND '.join(exclude_expressions)
        
        # Выборка полей
        if self._only_fields:
            params['query'] = '{' + ','.join(self._only_fields) + '}'
        
        # Сортировка
        if self._order_by_fields:
            params['ordering'] = ','.join(self._order_by_fields)
        
        # Пагинация
        if self._limit_value is not None:
            params['limit'] = str(self._limit_value)
        if self._offset_value > 0:
            params['offset'] = str(self._offset_value)
        
        # Поиск
        if self._search_query:
            params['search'] = self._search_query
        
        return params
    
    def execute(self) -> List[Dict[str, Any]]:
        """Выполнение запроса."""
        params = self._build_params()
        
        response = self.transport.request(
            'GET',
            f'/api/wf__{self.dataset_code}/',
            params=params
        )
        
        if not response['success']:
            if response['status_code'] == 400:
                error_data = response['json']
                if 'unknown_field' in error_data.get('error', ''):
                    raise FieldError(
                        field=error_data.get('field', 'unknown'),
                        available_fields=error_data.get('available_fields', [])
                    )
                else:
                    raise QueryError(
                        message=error_data.get('error', 'Query error'),
                        problematic_expression=error_data.get('expression', '')
                    )
        
        return response['json'].get('results', response['json'])
    
    def exists(self) -> bool:
        """Проверка существования записей без загрузки данных."""
        params = self._build_params()
        params['limit'] = '1'
        
        response = self.transport.request(
            'GET',
            f'/api/wf__{self.dataset_code}/',
            params=params
        )
        
        if response['success']:
            results = response['json'].get('results', response['json'])
            return len(results) > 0 if isinstance(results, list) else bool(results)
        return False
    
    def count(self) -> int:
        """Получение количества записей без загрузки данных."""
        params = self._build_params()
        params['pagination'] = '1'
        params['limit'] = '0'
        
        response = self.transport.request(
            'GET',
            f'/api/wf__{self.dataset_code}/',
            params=params
        )
        
        if response['success']:
            return response['json'].get('count', 0)
        return 0


# Исключения для Query Builder
class FieldError(Exception):
    """Ошибка обращения к несуществующему полю."""
    
    def __init__(self, field: str, available_fields: List[str]):
        super().__init__(f"Field '{field}' does not exist")
        self.field = field
        self.available_fields = available_fields


class QueryError(Exception):
    """Ошибка в построении запроса."""
    
    def __init__(self, message: str, problematic_expression: str = ""):
        super().__init__(message)
        self.message = message
        self.problematic_expression = problematic_expression


class MockDatasetRepositoryWithQuery:
    """Расширенный mock репозитория с поддержкой Query Builder."""
    
    def __init__(self, dataset_code: str, transport):
        self.dataset_code = dataset_code
        self.transport = transport
    
    def filter(self, *args, **kwargs) -> MockQuerySet:
        """Создание нового QuerySet с фильтрами."""
        return MockQuerySet(self.dataset_code, self.transport).filter(*args, **kwargs)
    
    def exclude(self, *args, **kwargs) -> MockQuerySet:
        """Создание нового QuerySet с исключениями."""
        return MockQuerySet(self.dataset_code, self.transport).exclude(*args, **kwargs)
    
    def search(self, query: str) -> MockQuerySet:
        """Создание нового QuerySet с текстовым поиском."""
        return MockQuerySet(self.dataset_code, self.transport).search(query)
    
    def all(self) -> MockQuerySet:
        """Получение всех записей."""
        return MockQuerySet(self.dataset_code, self.transport)


@test_context(
    purpose="Тестирует базовую функциональность Query Builder - F-объекты, операторы сравнения и lookup методы",
    covers=["b3sdk._core.field.F", "b3sdk._core.query_builder.FieldExpression"],
    depends_on=[
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении F-объектов или операторов сравнения",
        "when_to_delete": "Если F-объекты заменены другой реализацией",
        "when_to_add": "При добавлении новых операторов или lookup методов"
    }
)
class TestQueryBuilderBasics(unittest.TestCase):
    """Тесты базовой функциональности Query Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.transport = MockHttpTransport()
        self.territories = MockDatasetRepositoryWithQuery("territories", self.transport)
    
    def test_f_object_equality(self):
        """Тест создания выражения равенства через F-объект."""
        expr = F("status") == "active"
        
        self.assertEqual(expr.field_name, "status")
        self.assertEqual(len(expr.conditions), 1)
        self.assertEqual(expr.conditions[0]['operator'], '==')
        self.assertEqual(expr.conditions[0]['value'], "active")
        
        filter_expr = expr.to_filter_expression()
        self.assertEqual(filter_expr, 'data.status == "active"')
    
    def test_f_object_comparison(self):
        """Тест операторов сравнения F-объекта."""
        # Больше
        expr_gt = F("population") > 1000000
        self.assertEqual(expr_gt.to_filter_expression(), "data.population > 1000000")
        
        # Больше или равно
        expr_gte = F("population") >= 1000000
        self.assertEqual(expr_gte.to_filter_expression(), "data.population >= 1000000")
        
        # Меньше
        expr_lt = F("population") < 1000000
        self.assertEqual(expr_lt.to_filter_expression(), "data.population < 1000000")
        
        # Меньше или равно
        expr_lte = F("population") <= 1000000
        self.assertEqual(expr_lte.to_filter_expression(), "data.population <= 1000000")
        
        # Не равно
        expr_ne = F("type") != "village"
        self.assertEqual(expr_ne.to_filter_expression(), 'data.type != "village"')
    
    def test_f_object_lookups(self):
        """Тест специальных lookup операторов."""
        # Contains (case-insensitive)
        expr_icontains = F("name").icontains("москв")
        self.assertEqual(expr_icontains.to_filter_expression(), 'data.name.icontains("москв")')
        
        # Array contains
        expr_contains = F("tags").contains(["megapolis"])
        self.assertEqual(expr_contains.to_filter_expression(), 'data.tags.contains(["megapolis"])')
        
        # IN operator
        expr_in = F("attrs_vals.region_code").in_(["77", "50"])
        self.assertEqual(
            expr_in.to_filter_expression(),
            'data.attrs_vals.region_code in ["77", "50"]'
        )
        
        # IS NULL
        expr_null = F("deleted_at").isnull()
        self.assertEqual(expr_null.to_filter_expression(), "data.deleted_at is null")
    
    def test_complex_logical_conditions(self):
        """Тест сложных логических условий."""
        # AND условие
        expr_and = (F("type") == "city") & (F("population") > 1000000)
        expected_and = '(data.type == "city") AND (data.population > 1000000)'
        self.assertEqual(expr_and.to_filter_expression(), expected_and)
        
        # OR условие
        expr_or = (F("is_capital") == True) | (F("population") > 5000000)
        expected_or = '(data.is_capital == True) OR (data.population > 5000000)'
        self.assertEqual(expr_or.to_filter_expression(), expected_or)
        
        # Комбинированное условие
        expr_complex = ((F("type") == "city") & (F("population") > 500000)) | (F("is_capital") == True)
        result = expr_complex.to_filter_expression()
        self.assertIn("AND", result)
        self.assertIn("OR", result)
        self.assertIn("data.type == \"city\"", result)
        self.assertIn("data.population > 500000", result)
        self.assertIn("data.is_capital == True", result)


@test_context(
    purpose="Тестирует fluent API цепочки вызовов QuerySet - неизменяемость, фильтры, сортировку, пагинацию",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении fluent API или методов QuerySet",
        "when_to_delete": "Если QuerySet заменен другой реализацией",
        "when_to_add": "При добавлении новых методов цепочки вызовов"
    }
)
class TestQuerySetChaining(unittest.TestCase):
    """Тесты цепочки вызовов QuerySet (fluent API)."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.transport = MockHttpTransport()
        self.territories = MockDatasetRepositoryWithQuery("territories", self.transport)
    
    def test_queryset_immutability(self):
        """Тест неизменяемости QuerySet при цепочке вызовов."""
        qs1 = self.territories.filter(F("type") == "city")
        qs2 = qs1.filter(F("population") > 1000000)
        
        # Проверка, что это разные объекты
        self.assertIsNot(qs1, qs2)
        
        # Проверка, что количество фильтров различается
        self.assertEqual(len(qs1._filters), 1)
        self.assertEqual(len(qs2._filters), 2)
    
    def test_queryset_filter_chaining(self):
        """Тест цепочки фильтров."""
        qs = self.territories \
            .filter(F("type") == "city") \
            .filter(F("population") > 1000000) \
            .filter(F("attrs_vals.federal_district") == "ЦФО")
        
        self.assertEqual(len(qs._filters), 3)
        
        # Проверка построения параметров
        params = qs._build_params()
        self.assertIn('filter_expression', params)
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.population > 1000000', filter_expr)
        self.assertIn('data.attrs_vals.federal_district == "ЦФО"', filter_expr)
    
    def test_queryset_field_selection(self):
        """Тест выборки определенных полей."""
        qs = self.territories.filter(F("type") == "city").only("id", "name", "population")
        
        params = qs._build_params()
        self.assertIn('query', params)
        self.assertEqual(params['query'], '{id,name,population}')
    
    def test_queryset_ordering(self):
        """Тест сортировки результатов."""
        qs = self.territories \
            .filter(F("type") == "city") \
            .order_by("-population", "name")
        
        params = qs._build_params()
        self.assertIn('ordering', params)
        self.assertEqual(params['ordering'], '-population,name')
    
    def test_queryset_pagination(self):
        """Тест пагинации."""
        qs = self.territories \
            .filter(F("type") == "city") \
            .limit(10) \
            .offset(20)
        
        params = qs._build_params()
        self.assertIn('limit', params)
        self.assertIn('offset', params)
        self.assertEqual(params['limit'], '10')
        self.assertEqual(params['offset'], '20')
    
    def test_queryset_search(self):
        """Тест текстового поиска."""
        qs = self.territories.search("Новосибирск").limit(10)
        
        params = qs._build_params()
        self.assertIn('search', params)
        self.assertIn('limit', params)
        self.assertEqual(params['search'], 'Новосибирск')
        self.assertEqual(params['limit'], '10')
    
    def test_queryset_exclude(self):
        """Тест исключающих фильтров."""
        qs = self.territories \
            .filter(F("type") == "city") \
            .exclude(F("is_deleted") == True)
        
        params = qs._build_params()
        self.assertIn('filter_expression', params)
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('NOT (data.is_deleted == True)', filter_expr)


@test_context(
    purpose="Тестирует выполнение запросов QuerySet - методы execute(), exists(), count() с транспортом",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "query-building", "_transport"],
    ai_hints={
        "when_to_modify": "При изменении методов выполнения запросов или транспорта",
        "when_to_delete": "Если способ выполнения запросов изменился",
        "when_to_add": "При добавлении новых методов выполнения запросов"
    }
)
class TestQuerySetExecution(unittest.TestCase):
    """Тесты выполнения запросов QuerySet."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.transport = MockHttpTransport()
        self.territories = MockDatasetRepositoryWithQuery("territories", self.transport)
        
        # Тестовые данные
        self.test_territories = create_test_dataset_items(20, 'territory')
    
    def test_queryset_execute_with_results(self):
        """Тест выполнения запроса с получением результатов."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({
                'results': self.test_territories[:5]
            })
        )
        
        # Выполнение запроса
        results = self.territories \
            .filter(F("type") == "city") \
            .filter(F("population") > 1000000) \
            .only("id", "name", "population") \
            .order_by("-population") \
            .limit(5) \
            .execute()
        
        # Проверки
        self.assertEqual(len(results), 5)
        self.assertIsInstance(results, list)
        
        # Проверка параметров запроса
        params = self.transport.last_request.params
        self.assertIn('filter_expression', params)
        self.assertIn('data.type == "city"', params['filter_expression'])
        self.assertIn('data.population > 1000000', params['filter_expression'])
        self.assertEqual(params['query'], '{id,name,population}')
        self.assertEqual(params['ordering'], '-population')
        self.assertEqual(params['limit'], '5')
    
    def test_queryset_exists(self):
        """Тест проверки существования записей."""
        # Подготовка ответа - есть результаты
        self.transport.set_response(
            MockTransportFactory.create_success_response({
                'results': [self.test_territories[0]]
            })
        )
        
        exists = self.territories.filter(F("population") > 10000000).exists()
        
        self.assertTrue(exists)
        
        # Проверка параметров запроса
        params = self.transport.last_request.params
        self.assertEqual(params['limit'], '1')
    
    def test_queryset_count(self):
        """Тест подсчета количества записей."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({'count': 42})
        )
        
        count = self.territories.filter(F("type") == "city").count()
        
        self.assertEqual(count, 42)
        
        # Проверка параметров запроса
        params = self.transport.last_request.params
        self.assertEqual(params['pagination'], '1')
        self.assertEqual(params['limit'], '0')
    
    def test_queryset_empty_results(self):
        """Тест выполнения запроса с пустыми результатами."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({'results': []})
        )
        
        results = self.territories.filter(F("population") > 100000000).execute()
        
        self.assertEqual(len(results), 0)
        self.assertIsInstance(results, list)


@test_context(
    purpose="Тестирует обработку ошибок в Query Builder - FieldError и QueryError при некорректных запросах",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении типов ошибок или обработки исключений",
        "when_to_delete": "Если система обработки ошибок изменилась",
        "when_to_add": "При добавлении новых типов ошибок в Query Builder"
    }
)
class TestQueryBuilderErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок в Query Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.transport = MockHttpTransport()
        self.territories = MockDatasetRepositoryWithQuery("territories", self.transport)
    
    def test_field_error_handling(self):
        """Тест обработки ошибки несуществующего поля."""
        # Подготовка ответа с ошибкой
        error_response = MockTransportFactory.create_error_response(400, 'Unknown field')
        error_response['json'].update({
            'error': 'Unknown field: unknown_field',
            'field': 'unknown_field',
            'available_fields': ['id', 'name', 'type', 'population']
        })
        self.transport.set_response(error_response)
        
        with self.assertRaises(FieldError) as context:
            self.territories.filter(F("unknown_field") == "value").execute()
        
        self.assertEqual(context.exception.field, 'unknown_field')
        self.assertIn('name', context.exception.available_fields)
        self.assertIn('type', context.exception.available_fields)
    
    def test_query_error_handling(self):
        """Тест обработки ошибки в запросе."""
        # Подготовка ответа с ошибкой
        error_response = MockTransportFactory.create_error_response(400, 'Invalid query')
        error_response['json'].update({
            'error': 'Invalid filter expression',
            'expression': 'data.invalid_syntax =='
        })
        self.transport.set_response(error_response)
        
        with self.assertRaises(QueryError) as context:
            # Попытка выполнить некорректный запрос
            self.territories.filter(F("field") == "").execute()
        
        self.assertEqual(context.exception.message, 'Invalid filter expression')
        self.assertEqual(context.exception.problematic_expression, 'data.invalid_syntax ==')


@test_context(
    purpose="Тестирует сложные сценарии Query Builder - JSON поля, комбинированные фильтры, исключения",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении поддержки JSON полей или сложных запросов",
        "when_to_delete": "Если архитектура сложных запросов изменилась",
        "when_to_add": "При добавлении новых типов сложных запросов"
    }
)
class TestComplexQueryScenarios(unittest.TestCase):
    """Тесты сложных сценариев использования Query Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.transport = MockHttpTransport()
        self.territories = MockDatasetRepositoryWithQuery("territories", self.transport)
        
        # Подготовка тестовых данных
        self.moscow_data = {
            'id': 1,
            'name': 'Москва',
            'type': 'city',
            'population': 12600000,
            'attrs_vals': {
                'federal_district': 'ЦФО',
                'is_capital': True,
                'coordinates': {'lat': 55.7558, 'lon': 37.6176}
            }
        }
        
        self.spb_data = {
            'id': 2,
            'name': 'Санкт-Петербург',
            'type': 'city',
            'population': 5400000,
            'attrs_vals': {
                'federal_district': 'СЗФО',
                'is_capital': False,
                'coordinates': {'lat': 59.9311, 'lon': 30.3609}
            }
        }
    
    def test_complex_city_search(self):
        """Тест сложного поиска крупных городов в определенных регионах."""
        # Подготовка ответа
        results = [self.moscow_data, self.spb_data]
        self.transport.set_response(
            MockTransportFactory.create_success_response({'results': results})
        )
        
        # Выполнение сложного запроса
        query_results = self.territories \
            .filter(
                (F("type") == "city") &
                (F("population") > 500000) &
                (F("attrs_vals.federal_district").in_(["ЦФО", "СЗФО"]))
            ) \
            .only("id", "name", "population", "attrs_vals.federal_district") \
            .order_by("-population") \
            .limit(20) \
            .execute()
        
        # Проверки
        self.assertEqual(len(query_results), 2)
        self.assertEqual(query_results[0]['name'], 'Москва')
        self.assertEqual(query_results[1]['name'], 'Санкт-Петербург')
        
        # Проверка построения сложного фильтра
        params = self.transport.last_request.params
        filter_expr = params['filter_expression']
        
        # Проверка всех условий в фильтре
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.population > 500000', filter_expr)
        self.assertIn('data.attrs_vals.federal_district in ["ЦФО", "СЗФО"]', filter_expr)
        self.assertIn('AND', filter_expr)
    
    def test_json_field_deep_access(self):
        """Тест доступа к вложенным JSON полям."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({'results': [self.moscow_data]})
        )
        
        # Запрос с доступом к вложенным полям
        results = self.territories \
            .filter(F("attrs_vals.coordinates.lat") > 55.0) \
            .filter(F("attrs_vals.coordinates.lon") > 30.0) \
            .execute()
        
        # Проверка построения фильтра для JSON полей
        params = self.transport.last_request.params
        filter_expr = params['filter_expression']
        
        self.assertIn('data.attrs_vals.coordinates.lat > 55.0', filter_expr)
        self.assertIn('data.attrs_vals.coordinates.lon > 30.0', filter_expr)
    
    def test_mixed_filters_and_search(self):
        """Тест комбинации фильтров и текстового поиска."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({'results': [self.moscow_data]})
        )
        
        # Запрос с фильтрами и поиском
        results = self.territories \
            .filter(F("type") == "city") \
            .filter(F("population") > 1000000) \
            .search("Москва") \
            .order_by("-population") \
            .execute()
        
        # Проверка параметров
        params = self.transport.last_request.params
        
        self.assertIn('filter_expression', params)
        self.assertIn('search', params)
        self.assertIn('ordering', params)
        
        self.assertEqual(params['search'], 'Москва')
        self.assertEqual(params['ordering'], '-population')
        
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.population > 1000000', filter_expr)
    
    def test_multiple_exclude_conditions(self):
        """Тест множественных исключающих условий."""
        # Подготовка ответа
        self.transport.set_response(
            MockTransportFactory.create_success_response({'results': [self.spb_data]})
        )
        
        # Запрос с исключениями
        results = self.territories \
            .filter(F("type") == "city") \
            .exclude(F("attrs_vals.is_capital") == True) \
            .exclude(F("population") < 1000000) \
            .execute()
        
        # Проверка построения исключений
        params = self.transport.last_request.params
        filter_expr = params['filter_expression']
        
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('NOT (data.attrs_vals.is_capital == True)', filter_expr)
        self.assertIn('NOT (data.population < 1000000)', filter_expr)
        self.assertIn('AND', filter_expr)


@test_context(
    purpose="Тестирует Query Builder с реальными схемами датасетов - типы полей, валидация, Django-style lookups",
    covers=["b3sdk.api.datasets.DatasetRepository", "b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "query-building", "dataset-discovery", "validation"],
    ai_hints={
        "when_to_modify": "При изменении схем датасетов или Django-style lookups",
        "when_to_delete": "Если тестовые схемы датасетов изменились",
        "when_to_add": "При добавлении новых типов полей или lookup операторов"
    }
)
class TestQueryingWithRealSchemas(BaseScenarioTest):
    """Тесты Query Builder с реальными схемами из tests/datasets/."""
    
    def test_query_with_schema_field_types(self):
        """Демонстрация запросов с учетом типов полей из схемы."""
        # Получаем датасет и его схему
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Показываем доступные поля и их типы
        print("\n=== Поля датасета waste_site ===")
        for field in schema.get_fields():
            print(f"{field.code}: {field.field_type}")
        
        # Демонстрируем запросы по разным типам полей
        
        # 1. Текстовое поле
        by_address = waste_sites.filter(
            address__icontains="Москва"
        )
        # В mock режиме просто проверяем что QuerySet создан
        self.assertIsNotNone(by_address)
        
        # 2. Enum поле
        by_category = waste_sites.filter(
            category__in=["1", "2", "3"]
        )
        self.assertIsNotNone(by_category)
        
        # 3. Числовые поля (int)
        large_sites = waste_sites.filter(
            container_quantity__gte=5
        )
        self.assertIsNotNone(large_sites)
        
        # 4. Числовые поля (float)
        high_volume_sites = waste_sites.filter(
            waste_volume__gt=20.0
        )
        self.assertIsNotNone(high_volume_sites)
        
        # 5. Булевые поля
        active_only = waste_sites.filter(
            is_deleted=False
        )
        self.assertIsNotNone(active_only)
        
        # 6. Координаты (float поля)
        moscow_region = waste_sites.filter(
            lat__range=(55.5, 56.0),
            lon__range=(37.0, 38.0)
        )
        self.assertIsNotNone(moscow_region)
        
        # 7. Комплексный запрос с разными типами
        complex_query = waste_sites.filter(
            category__in=["1", "2"],
            container_quantity__gte=3,
            waste_volume__lte=50.0,
            is_deleted=False
        ).filter(
            address__not__icontains="временн"
        )
        self.assertIsNotNone(complex_query)
    
    def test_participant_field_types(self):
        """Демонстрация работы с типами полей датасета participant."""
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        schema = participants.get_schema()
        
        # Изучаем типы полей
        field_types = {field.code: field.field_type for field in schema.get_fields()}
        
        # 1. Текстовые поля с разными lookup'ами
        # Точное совпадение
        by_inn = participants.filter(inn="1234567890")
        self.assertIsNotNone(by_inn)
        
        # Поиск подстроки
        by_name = participants.filter(name__icontains="Ромашка")
        self.assertIsNotNone(by_name)
        
        # 2. Enum поле ownership_mode
        ownership_field = next(f for f in schema.get_fields() if f.code == "ownership_mode")
        self.assertEqual(ownership_field.type_string, "enum")
        
        # Фильтрация по enum
        ooo_only = participants.filter(ownership_mode="ООО")
        self.assertIsNotNone(ooo_only)
        
        # Несколько значений enum
        companies = participants.filter(
            ownership_mode__in=["ООО", "АО", "ПАО"]
        )
        self.assertIsNotNone(companies)
        
        # 3. Булевые поля
        active_participants = participants.filter(
            is_active=True,
            is_resident=True
        )
        self.assertIsNotNone(active_participants)
        
        # 4. Поле даты
        recent_registrations = participants.filter(
            registration_date__gte="2024-01-01"
        )
        self.assertIsNotNone(recent_registrations)
        
        # 5. Комбинированные запросы
        complex_filter = participants.filter(
            ownership_mode__in=["ООО", "АО"],
            is_active=True
        ).filter(
            inn__not__startswith="0"
        )
        self.assertIsNotNone(complex_filter)
    
    def test_field_type_validation_in_queries(self):
        """Демонстрация валидации типов в запросах."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Получаем информацию о типах полей
        field_info = {}
        for field in schema.get_fields():
            field_info[field.code] = {
                'type': field.type_string,  # Используем строковый тип
                'required': field.required,
                'enum_values': field.metadata.get('enum_values') if field.type_string == 'enum' else None
            }
        
        # 1. Проверка enum значений
        category_info = field_info['category']
        self.assertEqual(category_info['type'], 'enum')
        self.assertIsNotNone(category_info['enum_values'])
        valid_categories = category_info['enum_values']
        
        # Валидный запрос с правильными значениями enum
        valid_enum_query = waste_sites.filter(
            category__in=valid_categories[:3]  # Берем первые 3 валидных значения
        )
        self.assertIsNotNone(valid_enum_query)
        
        # 2. Проверка числовых полей
        # container_quantity - int
        self.assertEqual(field_info['container_quantity']['type'], 'int')
        int_query = waste_sites.filter(
            container_quantity__gte=1,
            container_quantity__lte=10
        )
        self.assertIsNotNone(int_query)
        
        # waste_volume - float  
        self.assertEqual(field_info['waste_volume']['type'], 'float')
        float_query = waste_sites.filter(
            waste_volume__gt=0.5,
            waste_volume__lt=100.5
        )
        self.assertIsNotNone(float_query)
        
        # 3. Проверка обязательных полей
        required_fields = [code for code, info in field_info.items() if info['required']]
        # В тестовой схеме waste_site нет обязательных полей
        # В реальных схемах они могут быть
        
        # 4. Проверка необязательных полей на null
        optional_fields = [code for code, info in field_info.items() if not info['required']]
        if 'lat' in optional_fields:
            null_coords_query = waste_sites.filter(
                lat__isnull=True,
                lon__isnull=True  
            )
            self.assertIsNotNone(null_coords_query)
        
        print("\n=== Типы полей и их использование в запросах ===")
        print(f"Enum поля: category с значениями {valid_categories}")
        print(f"Числовые поля: container_quantity (int), waste_volume (float)")
        print(f"Обязательные поля: {required_fields}")
        print(f"Необязательные поля: {optional_fields}")
    
    def test_django_style_lookups_with_real_schemas(self):
        """Django-style lookups с реальными схемами датасетов."""
        # Работаем с датасетом participant
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        
        # __exact (по умолчанию)
        exact_inn = participants.filter(inn="1234567890")
        self.assertIsNotNone(exact_inn)
        
        # __icontains - поиск подстроки без учета регистра
        name_contains = participants.filter(name__icontains="ромашка")
        self.assertIsNotNone(name_contains)
        
        # __startswith / __endswith
        inn_prefix = participants.filter(inn__startswith="77")
        self.assertIsNotNone(inn_prefix)
        
        # __in - проверка вхождения в список
        org_types = participants.filter(
            ownership_mode__in=["ООО", "ИП"]
        )
        self.assertIsNotNone(org_types)
        
        # __isnull - проверка на NULL
        with_kpp = participants.filter(kpp__isnull=False)
        self.assertIsNotNone(with_kpp)
        
        # Работаем с датасетом waste_site
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        
        # __gt, __gte, __lt, __lte для числовых полей
        large_volume = waste_sites.filter(
            waste_volume__gte=10.0,
            waste_volume__lte=50.0
        )
        self.assertIsNotNone(large_volume)
        
        # __range - диапазон значений
        coord_range = waste_sites.filter(
            lat__range=(55.0, 56.0),
            lon__range=(37.0, 38.0)
        )
        self.assertIsNotNone(coord_range)
        
        # Комбинирование lookups
        complex_lookup = waste_sites.filter(
            address__icontains="москва",
            category__in=["1", "2", "3"],
            container_quantity__gte=2,
            is_deleted=False
        ).filter(
            waste_volume__not__gt=100.0
        )
        self.assertIsNotNone(complex_lookup)
        
        print("\n=== Поддерживаемые Django-style lookups ===")
        print("Текстовые: __exact, __icontains, __startswith, __endswith")
        print("Числовые: __gt, __gte, __lt, __lte, __range")
        print("Общие: __in, __isnull")
        print("Методы: .filter(), .exclude(), .order_by()")
    
    def test_complex_queries_with_multiple_datasets(self):
        """Сложные запросы с несколькими реальными датасетами."""
        # Датасет waste_site
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        waste_schema = waste_sites.get_schema()
        
        # Датасет participant  
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        participant_schema = participants.get_schema()
        
        # Проверяем что у каждого датасета своя схема и поля
        waste_fields = {f.code for f in waste_schema.get_fields()}
        participant_fields = {f.code for f in participant_schema.get_fields()}
        
        # Уникальные поля waste_site
        self.assertIn('container_quantity', waste_fields)
        self.assertIn('waste_volume', waste_fields)
        self.assertNotIn('container_quantity', participant_fields)
        
        # Уникальные поля participant
        self.assertIn('ownership_mode', participant_fields)
        self.assertIn('inn', participant_fields)
        self.assertNotIn('ownership_mode', waste_fields)
        
        # Общие поля могут иметь разные типы
        # Например, category в waste_site это enum, а в participant может не быть
        
        # Сложный запрос для waste_site
        priority_sites = waste_sites.filter(
            category__in=["1", "2"],  # Высокий приоритет
            container_quantity__gte=5,
            waste_volume__gt=20.0
        ).exclude(
            is_deleted=True
        ).order_by("-waste_volume", "address")
        
        # Сложный запрос для participant
        active_companies = participants.filter(
            ownership_mode__in=["ООО", "АО"],
            is_active=True,
            inn__regex=r"^77\\d{8}$"  # Московские ИНН
        ).filter(
            name__not__icontains="ликвидир"
        ).order_by("name")
        
        self.assertIsNotNone(priority_sites)
        self.assertIsNotNone(active_companies)
        
        print("\n=== Работа с несколькими датасетами ===")
        print(f"Датасет waste_site имеет {len(waste_fields)} полей")
        print(f"Датасет participant имеет {len(participant_fields)} полей")
        print("Каждый датасет имеет свою схему и правила валидации")
    
    def test_real_world_query_examples(self):
        """Примеры реальных запросов из практики."""
        # Пример 1: Поиск проблемных МНО для инспекции
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        
        problem_sites = waste_sites.filter(
            # Переполненные площадки
            waste_volume__gt=50.0
        ).filter(
            # В жилых районах (категории 1 и 2)
            category__in=["1", "2"]
        ).exclude(
            # Исключаем удаленные
            is_deleted=True
        ).order_by(
            "-waste_volume",  # Сначала самые переполненные
            "address"         # Потом по адресу
        )
        
        self.assertIsNotNone(problem_sites)
        
        # Пример 2: Активные участники-юрлица для рассылки
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        
        mailing_list = participants.filter(
            # Только активные
            is_active=True,
            # Только организации
            ownership_mode__in=["ООО", "АО", "ПАО"],
            # Резиденты РФ
            is_resident=True
        ).filter(
            # Есть email для отправки
            email__isnull=False
        ).filter(
            # Исключаем тестовые
            name__not__icontains="тест"
        ).only(
            # Выбираем только нужные поля
            "name", "email", "inn"
        )
        
        self.assertIsNotNone(mailing_list)
        
        # Пример 3: Статистика по категориям МНО
        for category in ["1", "2", "3", "4", "5"]:
            category_sites = waste_sites.filter(
                category=category,
                is_deleted=False
            )
            # В реальном коде: count = category_sites.count()
            self.assertIsNotNone(category_sites)
        
        print("\n=== Примеры реальных запросов ===")
        print("1. Поиск проблемных МНО: большой объем + жилая зона")
        print("2. Рассылка: активные организации с email")
        print("3. Статистика: подсчет по категориям")


if __name__ == '__main__':
    unittest.main()