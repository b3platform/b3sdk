"""
Query Builder для построения сложных запросов с F() объектами.

Архитектурное решение:
- F() объекты для создания field expressions с поддержкой Django lookups
- FilterCondition для унифицированной обработки условий
- Immutable QuerySet с fluent API
- Поддержка сложных логических условий (AND, OR, NOT)
- Интеграция с DatasetRepository

Примеры использования:
    from b3sdk import B3Client, F
    
    client = B3Client("https://api.big3.ru", "token")
    territories = client.dataset("territories")
    
    # Простые фильтры
    big_cities = territories.filter(F("population") > 1000000)
    
    # Django-style lookups
    results = territories.filter(
        F("name__icontains") == "москв",
        F("population__gte") == 500000
    ).execute()
    
    # Сложные условия
    results = territories.filter(
        (F("type") == "city") & (F("population") > 500000)
    ).only("id", "name", "population").order_by("-population").execute()
"""
from typing import Any, Dict, List, Optional, Union, Tuple, TYPE_CHECKING
from abc import ABC, abstractmethod

if TYPE_CHECKING:
    from b3sdk._transport.base import Transport
    
from b3sdk._types.exceptions import ValidationError
from b3sdk._types.query_types import (
    FilterOperator, 
    QueryParam,
    FieldCondition as FieldConditionType,
    FilterOperatorCompat
)


class FilterExpression(ABC):
    """Базовый класс для всех выражений фильтрации."""
    
    @abstractmethod
    def to_filter_expression(self) -> str:
        """Преобразование в строковое представление фильтра."""
        pass


class FilterCondition:
    """
    Представляет одно условие фильтрации.
    
    Унифицированное представление для всех типов фильтров,
    включая Django-style lookups.
    
    Attributes:
        field: Путь к полю (например, "participant__name")
        lookup: Django lookup тип (например, "icontains")
        value: Значение для фильтрации
    """
    
    def __init__(self, field: str, lookup: FilterOperatorCompat, value: QueryParam):
        """
        Инициализация условия фильтрации.
        
        Args:
            field: Путь к полю
            lookup: Тип lookup (по умолчанию "exact")
            value: Значение для фильтрации
        """
        self.field = field
        self.lookup = lookup or "exact"
        self.value = value
    
    def to_param(self) -> Tuple[str, QueryParam]:
        """
        Преобразование в URL параметр.
        
        Returns:
            Кортеж (имя_параметра, значение_параметра)
            
        Examples:
            ("name__icontains", "test")
            ("status", "active")
            ("id__in", "1,2,3")
        """
        # Формируем имя параметра
        if self.lookup == "exact":
            param_name = self.field
        else:
            param_name = f"{self.field}__{self.lookup}"
        
        # Преобразуем значение
        param_value = self._transform_value()
        
        return param_name, param_value
    
    def _transform_value(self) -> QueryParam:
        """
        Преобразование значения в зависимости от типа lookup.
        
        Использует ValueTransformers для декомпозиции сложной логики.
        Цикломатическая сложность снижена с 12 до < 5.
        """
        from b3sdk._core.value_transformers import ValueTransformers
        
        return ValueTransformers.transform(self.lookup, self.value)


class FieldExpression(FilterExpression):
    """
    Django-compatible field expression (F-объект).
    
    Поддерживает Django-style lookups через синтаксис field__lookup.
    
    Examples:
        F("name")                    # Простое поле
        F("participant__name")       # Связанное поле
        F("name__icontains")        # Поле с lookup
    """
    
    def __init__(self, field_path: str):
        """
        Инициализация выражения поля с поддержкой Django lookups.
        
        Args:
            field_path: Путь к полю с опциональным lookup (например, "name__icontains")
        """
        self.field_path = field_path
        self.conditions: List[FieldConditionType] = []
        self._parse_field_path()
    
    def _parse_field_path(self) -> None:
        """Парсинг пути к полю для извлечения поля и lookup."""
        from b3sdk._core.validators import is_valid_lookup, validate_lookup
        
        # Если есть __, проверяем является ли последняя часть lookup'ом
        if "__" in self.field_path:
            parts = self.field_path.split("__")
            potential_lookup = parts[-1]
            
            if is_valid_lookup(potential_lookup):
                self.field = "__".join(parts[:-1])
                self.lookup = potential_lookup
            else:
                # Все части - это путь к полю (связанные поля)
                self.field = self.field_path
                self.lookup = "exact"
        else:
            self.field = self.field_path
            self.lookup = "exact"
    
    @property
    def field_name(self) -> str:
        """Обратная совместимость - возвращает имя поля."""
        return self.field
    
    def __eq__(self, value: QueryParam) -> 'FieldExpression':
        """
        Оператор равенства с поддержкой Django lookups.
        
        Examples:
            F("name") == "test"              # name=test
            F("name__icontains") == "test"   # name__icontains=test
            F("price__gt") == 100            # price > 100
        """
        from b3sdk._core.validators import validate_lookup, process_lookup_value
        
        # Валидация и обработка lookup
        validate_lookup(self.field, self.lookup)
        operator, processed_value = process_lookup_value(self.field, self.lookup, value)
        
        # Создаем новое выражение
        expr = FieldExpression(self.field_path)
        expr.conditions = self.conditions + [{'operator': operator, 'value': processed_value}]
        return expr
    
    def __ne__(self, value: QueryParam) -> 'FieldExpression':
        """Оператор неравенства."""
        expr = FieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': '!=', 'value': value}]
        return expr
    
    def __gt__(self, value: QueryParam) -> 'FieldExpression':
        """Оператор больше (только для полей без явного lookup)."""
        if "__" in self.field_path and self.lookup != "exact":
            raise ValueError(
                f"Cannot use > operator with explicit lookup '{self.lookup}'. "
                f"Use F('{self.field}__gt') == {value} instead."
            )
        expr = FieldExpression(self.field_path)
        expr.conditions = self.conditions + [{'operator': '>', 'value': value}]
        return expr
    
    def __ge__(self, value: QueryParam) -> 'FieldExpression':
        """Оператор больше или равно (только для полей без явного lookup)."""
        if "__" in self.field_path and self.lookup != "exact":
            raise ValueError(
                f"Cannot use >= operator with explicit lookup '{self.lookup}'. "
                f"Use F('{self.field}__gte') == {value} instead."
            )
        expr = FieldExpression(self.field_path)
        expr.conditions = self.conditions + [{'operator': '>=', 'value': value}]
        return expr
    
    def __lt__(self, value: QueryParam) -> 'FieldExpression':
        """Оператор меньше (только для полей без явного lookup)."""
        if "__" in self.field_path and self.lookup != "exact":
            raise ValueError(
                f"Cannot use < operator with explicit lookup '{self.lookup}'. "
                f"Use F('{self.field}__lt') == {value} instead."
            )
        expr = FieldExpression(self.field_path)
        expr.conditions = self.conditions + [{'operator': '<', 'value': value}]
        return expr
    
    def __le__(self, value: QueryParam) -> 'FieldExpression':
        """Оператор меньше или равно (только для полей без явного lookup)."""
        if "__" in self.field_path and self.lookup != "exact":
            raise ValueError(
                f"Cannot use <= operator with explicit lookup '{self.lookup}'. "
                f"Use F('{self.field}__lte') == {value} instead."
            )
        expr = FieldExpression(self.field_path)
        expr.conditions = self.conditions + [{'operator': '<=', 'value': value}]
        return expr
    
    def __and__(self, other: FilterExpression) -> 'LogicalExpression':
        """Логическое И."""
        return LogicalExpression('AND', [self, other])
    
    def __or__(self, other: FilterExpression) -> 'LogicalExpression':
        """Логическое ИЛИ."""
        return LogicalExpression('OR', [self, other])
    
    def icontains(self, value: str) -> 'FieldExpression':
        """Поиск подстроки (case-insensitive)."""
        expr = FieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'icontains', 'value': value}]
        return expr
    
    def contains(self, value: QueryParam) -> 'FieldExpression':
        """Проверка содержания (для массивов/JSON)."""
        expr = FieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'contains', 'value': value}]
        return expr
    
    def in_(self, values: List[QueryParam]) -> 'FieldExpression':
        """Оператор IN."""
        expr = FieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'in', 'value': values}]
        return expr
    
    def isnull(self) -> 'FieldExpression':
        """Проверка на NULL."""
        expr = FieldExpression(self.field_name)
        expr.conditions = self.conditions + [{'operator': 'isnull', 'value': True}]
        return expr
    
    def to_filter_expression(self) -> str:
        """
        Преобразование в строковое представление фильтра.
        
        Использует LookupRegistry для декомпозиции сложной логики.
        Цикломатическая сложность снижена с 32 до < 10.
        """
        from b3sdk._core.lookup_registry import LookupRegistry
        
        parts = []
        for condition in self.conditions:
            field_ref = f"data.{self.field}"
            op = condition['operator']
            value = condition['value']
            
            # Делегируем обработку в LookupRegistry
            filter_part = LookupRegistry.handle(field_ref, op, value)
            parts.append(filter_part)
        
        return ' AND '.join(parts) if len(parts) > 1 else parts[0] if parts else ''


class LogicalExpression(FilterExpression):
    """Логическое выражение (AND, OR, NOT)."""
    
    def __init__(self, operator: str, expressions: List[FilterExpression]):
        """
        Инициализация логического выражения.
        
        Args:
            operator: Логический оператор ('AND', 'OR' или 'NOT')
            expressions: Список выражений для объединения
        """
        self.operator = operator
        self.expressions = expressions
    
    def __and__(self, other: FilterExpression) -> 'LogicalExpression':
        """Логическое И."""
        return LogicalExpression('AND', [self, other])
    
    def __or__(self, other: FilterExpression) -> 'LogicalExpression':
        """Логическое ИЛИ."""
        return LogicalExpression('OR', [self, other])
    
    def to_filter_expression(self) -> str:
        """Преобразование в строковое представление фильтра."""
        # Специальная обработка для NOT
        if self.operator == 'NOT':
            if len(self.expressions) != 1:
                raise ValueError("NOT operator requires exactly one expression")
            expr_str = self.expressions[0].to_filter_expression()
            return f'NOT ({expr_str})'
        
        # Обработка AND/OR
        expr_strings = []
        for expr in self.expressions:
            expr_str = expr.to_filter_expression()
            if isinstance(expr, LogicalExpression):
                expr_strings.append(f'({expr_str})')
            else:
                # Всегда оборачиваем в скобки для соответствия тестам
                expr_strings.append(f'({expr_str})')
        
        connector = ' AND ' if self.operator == 'AND' else ' OR '
        return connector.join(expr_strings)


class QuerySet:
    """
    Fluent Query API для Big3 Platform.
    
    Предоставляет fluent interface с Django-friendly синтаксисом для построения
    запросов к платформе. Каждый метод возвращает новый экземпляр QuerySet,
    обеспечивая иммутабельность и возможность переиспользования запросов.
    
    Паттерн: Fluent API с поддержкой Django-style lookups.
    """
    
    def __init__(self, full_dataset_code: str, transport: 'Transport'):
        """
        Инициализация QuerySet.
        
        Args:
            full_dataset_code: Полный код датасета (включая префикс и model_name)
            transport: Транспорт для выполнения запросов
        """
        self.full_dataset_code = full_dataset_code
        self.transport = transport
        self._filters: List[FilterExpression] = []
        self._excludes: List[FilterExpression] = []
        self._only_fields: Optional[List[str]] = None
        self._order_by_fields: List[str] = []
        self._limit_value: Optional[int] = None
        self._offset_value: int = 0
        self._search_query: Optional[str] = None
    
    def filter(self, *args, **kwargs) -> 'QuerySet':
        """
        Добавляет условия фильтрации с использованием Fluent Query API.
        
        Поддерживает несколько стилей синтаксиса для удобства разработчиков,
        включая Django-friendly field lookups.
        
        Args:
            *args: F выражения, Q объекты или FilterExpression объекты
            **kwargs: Field lookups в стиле field__lookup=value
            
        Returns:
            Новый QuerySet с добавленными фильтрами (иммутабельность)
            
        Examples:
            # Kwargs стиль (Django-friendly)
            qs.filter(name__icontains="test", status="active")
            
            # F выражения для сложных условий
            qs.filter(F("price") > 100)
            qs.filter(F("price__gt") == 100)
            
            # Смешанный стиль
            qs.filter(F("price") > 100, name__icontains="test", status="active")
        """
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        # Обработка позиционных аргументов (F и Q выражения)
        for arg in args:
            if isinstance(arg, FieldExpression) and hasattr(arg, 'conditions'):
                # F выражения нужно преобразовать в FilterCondition
                for cond in arg.conditions:
                    operator = cond['operator']
                    value = cond['value']
                    
                    # Мапинг операторов на Django lookups
                    operator_to_lookup = {
                        '==': 'exact',
                        '>': 'gt',
                        '>=': 'gte',
                        '<': 'lt',
                        '<=': 'lte',
                        'icontains': 'icontains',
                        'contains': 'contains',
                        'startswith': 'startswith',
                        'endswith': 'endswith',
                        'in': 'in',
                        'isnull': 'isnull',
                    }
                    
                    lookup = operator_to_lookup.get(operator, operator)
                    filter_cond = FilterCondition(arg.field, lookup, value)
                    new_qs._filters.append(filter_cond)
                    
            elif hasattr(arg, 'to_filter_expression'):
                # Q объекты не поддерживаются
                raise NotImplementedError(
                    "Q объекты не поддерживаются универсальным эндпоинтом. "
                    "Используйте простые фильтры или __in для OR логики."
                )
            else:
                raise TypeError(
                    f"Invalid argument type for filter(): {type(arg).__name__}. "
                    f"Expected F() expression."
                )
        
        # Обработка kwargs (Django-style)
        if kwargs:
            from b3sdk._core.validators import parse_field_lookup
            
            for field_lookup, value in kwargs.items():
                # Разбираем field__lookup
                field, lookup = parse_field_lookup(field_lookup)
                
                # Создаем FilterCondition
                filter_cond = FilterCondition(field, lookup, value)
                new_qs._filters.append(filter_cond)
        
        return new_qs
    
    def exclude(self, *args, **kwargs) -> 'QuerySet':
        """
        Django-compatible исключающие фильтры.
        
        ВАЖНО: Из-за ограничений универсального эндпоинта, exclude() работает
        только через __not и __not_in lookups. Сложные выражения не поддерживаются.
        
        Args:
            **kwargs: Django-style field lookups (field__lookup=value)
            
        Returns:
            Новый QuerySet с добавленными исключениями
            
        Examples:
            # Простые исключения
            qs.exclude(status="deleted")  # Преобразуется в status__not=deleted
            
            # Исключение из списка
            qs.exclude(status__in=["deleted", "archived"])  # Преобразуется в status__not_in=deleted,archived
            
        Raises:
            NotImplementedError: При попытке использовать F выражения или Q объекты
        """
        # Проверяем что нет позиционных аргументов
        if args:
            raise NotImplementedError(
                "exclude() не поддерживает F выражения или Q объекты из-за ограничений API. "
                "Используйте filter() с __not или __not_in lookups."
            )
        
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        # Обработка kwargs - преобразуем в __not lookups
        if kwargs:
            from b3sdk._core.validators import parse_field_lookup, process_lookup_value
            
            for field_lookup, value in kwargs.items():
                # Разбираем field__lookup
                field, lookup = parse_field_lookup(field_lookup)
                
                # Преобразуем в __not lookup
                if lookup == "exact":
                    # exact -> not
                    new_lookup = "not"
                elif lookup == "in":
                    # in -> not_in
                    new_lookup = "not_in"
                else:
                    # Другие lookups не поддерживаются для exclude
                    raise NotImplementedError(
                        f"exclude() поддерживает только простые исключения и __in lookup. "
                        f"Получен lookup '{lookup}'. Используйте filter() с __not lookups."
                    )
                
                # Создаем FilterCondition с __not lookup
                filter_cond = FilterCondition(field, new_lookup, value)
                new_qs._filters.append(filter_cond)
        
        return new_qs
    
    def only(self, *fields: str) -> 'QuerySet':
        """
        Выборка только определенных полей (immutable).
        
        Последний вызов only() полностью переопределяет список полей.
        Дубликаты полей автоматически удаляются.
        
        Args:
            *fields: Имена полей для выборки
            
        Returns:
            Новый QuerySet с ограниченными полями
            
        Examples:
            qs.only('id', 'name')           # Выбрать только id и name
            qs.only('id', 'id', 'name')     # То же самое - дубликаты игнорируются
            qs.only('id').only('name')      # Последний only переопределяет - только name
        """
        # Используем OrderedDict или просто сохраняем порядок через dict в Python 3.7+
        # для сохранения порядка полей при удалении дубликатов
        unique_fields = []
        seen = set()
        
        for field in fields:
            if field not in seen:
                unique_fields.append(field)
                seen.add(field)
        
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = unique_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def order_by(self, *fields: str) -> 'QuerySet':
        """
        Сортировка результатов (immutable).
        
        Args:
            *fields: Поля для сортировки (с опциональным префиксом "-" для DESC)
            
        Returns:
            Новый QuerySet с установленной сортировкой
        """
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = list(fields)
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def limit(self, count: int) -> 'QuerySet':
        """
        Ограничение количества результатов (immutable).
        
        Args:
            count: Максимальное количество записей
            
        Returns:
            Новый QuerySet с установленным лимитом
            
        Raises:
            TypeError: Если count не является целым числом
            ValueError: Если count отрицательный
        """
        if not isinstance(count, int):
            raise TypeError(f"Limit must be an integer, got {type(count).__name__}")
        if count < 0:
            raise ValueError(f"Limit must be non-negative, got {count}")
        
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = count
        new_qs._offset_value = self._offset_value
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def offset(self, count: int) -> 'QuerySet':
        """
        Смещение результатов (immutable).
        
        Args:
            count: Количество записей для пропуска
            
        Returns:
            Новый QuerySet с установленным смещением
            
        Raises:
            TypeError: Если count не является целым числом
            ValueError: Если count отрицательный
        """
        if not isinstance(count, int):
            raise TypeError(f"Offset must be an integer, got {type(count).__name__}")
        if count < 0:
            raise ValueError(f"Offset must be non-negative, got {count}")
        
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = count
        new_qs._search_query = self._search_query
        
        return new_qs
    
    def search(self, query: str) -> 'QuerySet':
        """
        Текстовый поиск (immutable).
        
        Args:
            query: Поисковый запрос
            
        Returns:
            Новый QuerySet с установленным поиском
        """
        new_qs = QuerySet(self.full_dataset_code, self.transport)
        new_qs._filters = self._filters.copy()
        new_qs._excludes = self._excludes.copy()
        new_qs._only_fields = self._only_fields
        new_qs._order_by_fields = self._order_by_fields.copy()
        new_qs._limit_value = self._limit_value
        new_qs._offset_value = self._offset_value
        new_qs._search_query = query
        
        return new_qs
    
    def _build_params(self) -> Dict[str, Any]:
        """
        Построение параметров для универсального эндпоинта API.
        
        ВАЖНО: Универсальный эндпоинт НЕ поддерживает filter_expression с AND/OR/NOT.
        Все фильтры передаются как отдельные URL параметры и объединяются через AND.
        
        Использует ParamBuilders для декомпозиции сложной логики.
        Цикломатическая сложность снижена с 12 до < 5.
        
        Returns:
            Словарь URL параметров для запроса
            
        Raises:
            NotImplementedError: При попытке использовать Q объекты или неподдерживаемые выражения
        """
        from b3sdk._core.param_builders import ParamBuilders
        
        return ParamBuilders.build_all(
            filters=self._filters,
            excludes=self._excludes,
            only_fields=self._only_fields,
            order_by_fields=self._order_by_fields,
            limit_value=self._limit_value,
            offset_value=self._offset_value,
            search_query=self._search_query
        )
    
    def execute(self) -> List[Dict[str, Any]]:
        """
        Выполнение запроса.
        
        Returns:
            Список записей, соответствующих запросу
            
        Raises:
            FieldError: При обращении к несуществующему полю
            QueryError: При ошибке в запросе
        """
        params = self._build_params()
        
        response = self.transport.request(
            'GET',
            f'/api/{self.full_dataset_code}/',
            params=params
        )
        
        if not response['success']:
            if response['status_code'] == 400:
                error_data = response['json']
                if 'unknown_field' in error_data.get('error', ''):
                    from b3sdk._types.exceptions import FieldError
                    raise FieldError(
                        field=error_data.get('field', 'unknown'),
                        available_fields=error_data.get('available_fields', [])
                    )
                else:
                    from b3sdk._types.exceptions import QueryError
                    raise QueryError(
                        message=error_data.get('error', 'Query error'),
                        problematic_expression=error_data.get('expression', '')
                    )
        
        # Обработка результатов
        json_data = response['json']
        if 'results' in json_data:
            # Реальный API ответ с пагинацией
            return json_data['results']
        elif isinstance(json_data, list):
            # Уже список объектов
            return json_data
        else:
            # Mock response - один объект, оборачиваем в список
            return [json_data]
    
    def __iter__(self):
        """
        Делает QuerySet итерируемым, автоматически вызывая execute().
        
        Позволяет использовать QuerySet в циклах for без явного вызова execute():
            for item in dataset.filter(status="active"):
                print(item)
        """
        return iter(self.execute())
    
    def exists(self) -> bool:
        """
        Проверка существования записей без загрузки данных.
        
        Returns:
            True если записи существуют, False иначе
        """
        params = self._build_params()
        params['limit'] = '1'
        
        response = self.transport.request(
            'GET',
            f'/api/{self.full_dataset_code}/',
            params=params
        )
        
        if response['success']:
            json_data = response['json']
            if 'results' in json_data:
                # Реальный API ответ
                results = json_data['results']
                return len(results) > 0 if isinstance(results, list) else bool(results)
            elif isinstance(json_data, list):
                # Список объектов
                return len(json_data) > 0
            else:
                # Mock response - один объект означает что записи есть
                return bool(json_data)
        return False
    
    def count(self) -> int:
        """
        Получение количества записей без загрузки данных.
        
        Returns:
            Количество записей, соответствующих запросу
        """
        params = self._build_params()
        params['pagination'] = '1'
        params['limit'] = '0'
        
        response = self.transport.request(
            'GET',
            f'/api/{self.full_dataset_code}/',
            params=params
        )
        
        if response['success']:
            return response['json'].get('count', 0)
        return 0
    
    def update(self, **fields) -> int:
        """
        Обновляет все объекты, соответствующие запросу.
        
        ВАЖНО: Текущая реализация использует цикл с отдельными PUT запросами.
        В будущем будет оптимизирована при поддержке bulk update платформой.
        
        Args:
            **fields: Поля для обновления (field=value)
            
        Returns:
            Количество обновленных объектов
            
        Raises:
            ValidationError: При ошибках валидации
            PermissionDeniedError: При недостатке прав
            
        Examples:
            # Простое обновление
            count = dataset.filter(status="draft").update(status="active")
            
            # Сложная фильтрация
            count = dataset.filter(
                F("population") > 1000000
            ).update(
                category="megapolis",
                verified=True
            )
            
        Архитектурное решение:
        - Используем цикл с отдельными PUT запросами (как в bulk_create)
        - Причина: платформа не поддерживает bulk update
        - Migration path: когда появится bulk эндпоинт, заменим внутреннюю реализацию
        - Fail-fast стратегия: останавливаемся на первой ошибке
        """
        # Если нет полей для обновления, возвращаем 0
        if not fields:
            return 0
            
        # Получаем объекты для обновления
        objects = self.execute()
        updated_count = 0
        
        # TODO (2024-06): Когда платформа поддержит bulk update, заменить на:
        # POST /api/{self.full_dataset_code}/bulk_update/
        # с телом: {"filter": self._build_params(), "update": fields}
        
        for obj in objects:
            obj_id = obj.get('id')
            if obj_id:
                try:
                    response = self.transport.request(
                        'PUT',
                        f'/api/{self.full_dataset_code}/{obj_id}/',
                        json=fields,
                        headers={'Content-Type': 'application/json'}
                    )
                    
                    # Проверяем успешность запроса
                    if response.get('success', False):
                        # PUT успешно возвращает объект с id 
                        if response.get('json', {}).get('id') == obj_id:
                            updated_count += 1
                        else:
                            # Успешный ответ, но без ожидаемого id
                            error_msg = "Unexpected response from server"
                            validation_errors = {'update': [error_msg]}
                            raise ValidationError(
                                validation_errors, 
                                f"Failed to update object {obj_id}: {error_msg}"
                            )
                    else:
                        # Сервер вернул ошибку
                        error_msg = response.get('json', {}).get('error', 'Unknown error')
                        validation_errors = {'update': [error_msg]}
                        raise ValidationError(
                            validation_errors,
                            f"Failed to update object {obj_id}: {error_msg}"
                        )
                except ValidationError:
                    # Пробрасываем ValidationError дальше
                    raise
                except Exception as e:
                    # Любые другие ошибки превращаем в ValidationError
                    validation_errors = {'update': [str(e)]}
                    raise ValidationError(
                        validation_errors,
                        f"Failed to update object {obj_id}: {e}"
                    )
        
        return updated_count
    
    def to_params(self) -> Dict[str, Any]:
        """
        Получить параметры запроса в виде словаря.
        
        Полезно для отладки и понимания того, какие параметры
        будут отправлены на сервер.
        
        Returns:
            Словарь параметров которые будут отправлены
            
        Example:
            >>> params = dataset.filter(type="city").to_params()
            >>> print(params)
            {'type': 'city'}
            
            >>> # С несколькими фильтрами
            >>> params = dataset.filter(
            ...     name__icontains="москв",
            ...     population__gte=50000
            ... ).to_params()
            >>> print(params)
            {'name__icontains': 'москв', 'population__gte': '50000'}
        """
        return self._build_params()
    
    def to_url(self) -> str:
        """
        Получить URL запроса без его выполнения.
        
        Полезно для отладки и логирования. Возвращает относительный URL
        без домена, так как QuerySet не имеет прямого доступа к base_url.
        
        Returns:
            Относительный URL с параметрами
            
        Example:
            >>> query = dataset.filter(type="city").limit(10)
            >>> print(query.to_url())
            /api/wf__territories__territory/?type=city&limit=10
            
            >>> # Сложный запрос
            >>> query = dataset.filter(
            ...     population__gte=100000,
            ...     type__in=["city", "town"]
            ... ).order_by("-population").limit(20)
            >>> print(query.to_url())
            /api/wf__territories__territory/?population__gte=100000&type__in=city%2Ctown&ordering=-population&limit=20
        """
        # Получаем параметры
        params = self._build_params()
        
        # Формируем базовый путь
        url = f"/api/{self.full_dataset_code}/"
        
        # Если есть параметры, добавляем их к URL
        if params:
            # Импортируем здесь чтобы избежать циклических зависимостей
            from urllib.parse import urlencode, quote_plus
            
            # urlencode правильно обработает все типы значений и специальные символы
            query_string = urlencode(params, safe='', quote_via=quote_plus)
            url = f"{url}?{query_string}"
        
        return url


# F функция перенесена в b3sdk._core.field_function для улучшения cohesion
# Для обратной совместимости импортируется в __init__.py
