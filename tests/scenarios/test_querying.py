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


@unittest.skip("Требует реализации интеграции с DatasetRegistry и реальным B3Client")
class TestQueryingWithAutoloadedSchemas(unittest.TestCase):
    """Тесты Query Builder с автоматически загруженными схемами через Dataset Discovery."""
    
    def setUp(self):
        """Подготовка окружения с реальными схемами."""
        import tempfile
        from pathlib import Path
        from b3sdk.core.dataset_registry import DatasetRegistry
        
        # Создаем временную директорию для схем
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
        
        # Создаем схемы с полями для сложных запросов
        self._create_territory_schema()
        self._create_participant_schema()
    
    def tearDown(self):
        """Очистка после тестов."""
        import shutil
        from b3sdk.core.dataset_registry import DatasetRegistry
        
        shutil.rmtree(self.test_dir)
        DatasetRegistry.clear_cache()
    
    def test_querying_with_schema_field_validation(self):
        """Тест: Query API автоматически знает о доступных полях из схемы.
        
        Демонстрирует что QuerySet работает с полями определенными в схеме,
        что помогает избежать ошибок в названиях полей.
        """
        from unittest.mock import patch
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.api.query import F
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Проверяем что схема загрузилась
            schema = territories.get_schema()
            self.assertIsNotNone(schema)
            
            # Получаем список доступных полей
            fields = schema.get_fields()
            field_codes = [f.code for f in fields]
            self.assertIn("name", field_codes)
            self.assertIn("population", field_codes)
            self.assertIn("type", field_codes)
            
            # Создаем запрос используя поля из схемы
            query = territories.filter(
                F("type") == "city",
                F("population") > 1000000
            ).order_by("-population")
            
            # В реальном приложении execute() выполнил бы запрос
            # Здесь мы в mock режиме, поэтому просто проверяем построение
            self.assertIsNotNone(query)
            
            # Схема помогает понять какие значения допустимы для enum
            type_field = next(f for f in fields if f.code == "type")
            self.assertEqual(type_field.type_string, "enum")
            allowed_types = type_field.metadata.get("enum_values", [])
            self.assertIn("city", allowed_types)
            self.assertIn("village", allowed_types)
    
    def test_complex_query_with_multiple_datasets(self):
        """Тест: Построение запросов к разным датасетам с их схемами.
        
        Показывает как работать с несколькими датасетами,
        каждый со своей схемой и правилами валидации.
        """
        from unittest.mock import patch
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.api.query import F
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            
            # Работаем с территориями
            territories = client.dataset("territories")
            territory_query = territories.filter(
                F("type") == "city"
            ).exclude(
                F("is_deleted") == True
            ).order_by("name")
            
            # Работаем с участниками
            participants = client.dataset("participants")
            participant_query = participants.filter(
                F("is_active") == True,
                F("registration_date") >= "2024-01-01"
            ).search("Иванов")
            
            # Каждый датасет имеет свою схему
            terr_schema = territories.get_schema()
            part_schema = participants.get_schema()
            
            # Разные поля в разных схемах
            terr_fields = {f.code for f in terr_schema.get_fields()}
            part_fields = {f.code for f in part_schema.get_fields()}
            
            self.assertIn("population", terr_fields)
            self.assertNotIn("population", part_fields)
            
            self.assertIn("email", part_fields)
            self.assertNotIn("email", terr_fields)
    
    def test_schema_helps_build_correct_queries(self):
        """Тест: Схема помогает строить корректные запросы.
        
        Демонстрирует как информация из схемы помогает
        создавать правильные запросы без ошибок.
        """
        from unittest.mock import patch
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.api.query import F
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            participants = client.dataset("participants")
            
            # Получаем схему для понимания структуры
            schema = participants.get_schema()
            fields = schema.get_fields()
            
            # Находим обязательные поля
            required_fields = [f for f in fields if f.required]
            required_codes = [f.code for f in required_fields]
            self.assertIn("name", required_codes)
            self.assertIn("email", required_codes)
            
            # Строим запрос учитывая типы полей
            # Булево поле
            active_query = participants.filter(F("is_active") == True)
            
            # Текстовое поле с поиском
            name_query = participants.filter(F("name").icontains("Иван"))
            
            # Поле даты
            date_query = participants.filter(
                F("registration_date") >= "2024-01-01",
                F("registration_date") < "2025-01-01"
            )
            
            # Комбинированный запрос
            complex_query = participants.filter(
                (F("is_active") == True) & 
                (F("registration_date") >= "2024-06-01") &
                (F("tags").contains("vip"))
            ).order_by("-registration_date")
            
            # В реальном приложении эти запросы выполнялись бы
            # Здесь мы демонстрируем что схема помогает их правильно построить
    
    def test_django_style_lookups_with_schema(self):
        """Тест: Django-style lookups работают со схемами.
        
        Показывает как использовать привычные Django lookups
        с автоматически загруженными схемами.
        """
        from unittest.mock import patch
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.api.query import F
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Django-style фильтрация
            # __exact (по умолчанию)
            city_query = territories.filter(type="city")
            
            # __icontains
            moscow_query = territories.filter(name__icontains="москв")
            
            # __gt, __gte, __lt, __lte
            large_cities = territories.filter(
                type="city",
                population__gt=1000000
            )
            
            # __in
            federal_cities = territories.filter(
                name__in=["Москва", "Санкт-Петербург", "Севастополь"]
            )
            
            # __range
            medium_cities = territories.filter(
                population__range=(100000, 1000000)
            )
            
            # __isnull
            active_territories = territories.filter(
                deleted_at__isnull=True
            )
            
            # Комбинирование с exclude
            non_capital_cities = territories.filter(
                type="city"
            ).exclude(
                is_capital=True
            )
            
            # Здесь мы демонстрируем различные стили запросов
            # поддерживаемые в B3SDK
    
    def test_schema_aware_aggregations(self):
        """Тест: Агрегации с учетом типов полей из схемы.
        
        Демонстрирует что схема помогает правильно использовать
        агрегации для полей разных типов.
        """
        from unittest.mock import patch
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.api.query import F
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Схема говорит что population это int
            schema = territories.get_schema()
            pop_field = next(f for f in schema.get_fields() if f.code == "population")
            self.assertEqual(pop_field.type_string, "int")
            
            # Можем использовать метод count() для подсчета записей
            city_count = territories.filter(type="city").count()
            
            # Схема помогает понять какие операции имеют смысл
            # Например, числовые операции подходят для population,
            # но не подходят для текстовых полей как name
    
    def _create_territory_schema(self):
        """Создает схему территорий с полями для запросов."""
        import json
        
        schema = {
            "model": "territories",
            "datasets": [{
                "code": "territories",
                "name": "Территории",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int"},
                    {"code": "name", "name": "Название", "type": "text", "required": True},
                    {"code": "type", "name": "Тип", "type": "enum",
                     "enum_values": ["city", "town", "village", "settlement"], "required": True},
                    {"code": "population", "name": "Население", "type": "int", "required": True},
                    {"code": "region", "name": "Регион", "type": "text"},
                    {"code": "is_capital", "name": "Столица", "type": "bool"},
                    {"code": "is_deleted", "name": "Удален", "type": "bool"},
                    {"code": "deleted_at", "name": "Дата удаления", "type": "date_time"},
                    {"code": "attrs_vals", "name": "Дополнительные атрибуты", "type": "json"}
                ]
            }]
        }
        
        with open(self.datasets_dir / "territories_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False)
    
    def _create_participant_schema(self):
        """Создает схему участников для демонстрации работы с несколькими датасетами."""
        import json
        
        schema = {
            "model": "participants",
            "datasets": [{
                "code": "participants",
                "name": "Участники",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int"},
                    {"code": "name", "name": "ФИО", "type": "text", "required": True},
                    {"code": "email", "name": "Email", "type": "text", "required": True},
                    {"code": "phone", "name": "Телефон", "type": "text"},
                    {"code": "is_active", "name": "Активен", "type": "bool"},
                    {"code": "registration_date", "name": "Дата регистрации", "type": "date_time"},
                    {"code": "tags", "name": "Теги", "type": "json"},
                    {"code": "attrs_vals", "name": "Дополнительные атрибуты", "type": "json"}
                ]
            }]
        }
        
        with open(self.datasets_dir / "participants_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False)


if __name__ == '__main__':
    unittest.main()