"""
Общие типы для построения запросов в B3SDK.

Этот модуль предоставляет централизованное хранилище типов для query подсистемы,
обеспечивая type safety и единообразие во всех модулях SDK.

Архитектурное решение:
- TypedDict для структурированных типов данных
- Literal для строго типизированных констант
- Union для гибких параметров запросов

Примеры использования:
    from b3sdk._types.query_types import FilterOperator, FilterExpression
    
    # Создание типизированного фильтра
    filter_expr: FilterExpression = {
        "type": "gt",
        "field": "population",
        "value": 1000000
    }
    
    # Проверка оператора
    def validate_operator(op: FilterOperator) -> bool:
        return op in get_args(FilterOperator)
"""
from typing import TypedDict, Literal, Any, Union, List, Dict, Optional
from typing_extensions import NotRequired

# Поддерживаемые операторы фильтрации (Django-style lookups)
FilterOperator = Literal[
    # Базовые операторы сравнения
    "exact",      # Точное совпадение (по умолчанию)
    "eq",         # Равно (алиас для exact)
    "ne",         # Не равно
    "not",        # Не равно (алиас для ne)
    "gt",         # Больше
    "gte",        # Больше или равно
    "lt",         # Меньше
    "lte",        # Меньше или равно
    
    # Операторы для работы с коллекциями
    "in",         # Входит в список
    "not_in",     # Не входит в список
    "nin",        # Не входит в список (алиас для not_in)
    "contains",   # Содержит (для массивов/JSON)
    "contained_by",  # Содержится в
    
    # Текстовые операторы
    "icontains",  # Содержит подстроку (case-insensitive)
    "startswith", # Начинается с
    "istartswith",# Начинается с (case-insensitive)
    "endswith",   # Заканчивается на
    "iendswith",  # Заканчивается на (case-insensitive)
    "regex",      # Регулярное выражение
    "iregex",     # Регулярное выражение (case-insensitive)
    
    # Специальные операторы
    "isnull",     # Проверка на NULL
    "range",      # В диапазоне (включительно)
    
    # Дополнительные операторы для совместимости
    "iexact",     # Точное совпадение (case-insensitive)
]

# Типы значений для параметров запросов
QueryParam = Union[str, int, float, bool, None, List[Any], Dict[str, Any]]

# Направление сортировки
SortDirection = Literal["asc", "desc"]


class FilterExpression(TypedDict):
    """
    Структура для представления условия фильтрации.
    
    Используется для типизированного представления фильтров
    во всей query подсистеме SDK.
    
    Attributes:
        type: Оператор фильтрации
        field: Путь к полю (поддерживает вложенные поля через __)
        value: Значение для сравнения
        
    Examples:
        # Простой фильтр
        filter1: FilterExpression = {
            "type": "gt",
            "field": "population",
            "value": 1000000
        }
        
        # Фильтр по вложенному полю
        filter2: FilterExpression = {
            "type": "icontains",
            "field": "participant__name",
            "value": "москв"
        }
    """
    type: FilterOperator
    field: str
    value: QueryParam


class SortExpression(TypedDict):
    """
    Структура для представления параметров сортировки.
    
    Attributes:
        field: Поле для сортировки
        direction: Направление сортировки (опционально, по умолчанию "asc")
        
    Examples:
        sort1: SortExpression = {
            "field": "name",
            "direction": "asc"
        }
        
        sort2: SortExpression = {
            "field": "population",
            "direction": "desc"
        }
    """
    field: str
    direction: NotRequired[SortDirection]


class QueryParams(TypedDict):
    """
    Полная структура параметров запроса.
    
    Представляет все возможные параметры для построения запроса
    к универсальному эндпоинту API платформы Big3.
    
    Attributes:
        filters: Список условий фильтрации
        excludes: Список исключающих условий
        only_fields: Список полей для выборки
        order_by: Параметры сортировки
        limit: Ограничение количества результатов
        offset: Смещение для пагинации
        search: Текст для полнотекстового поиска
        
    Examples:
        params: QueryParams = {
            "filters": [
                {"type": "gt", "field": "population", "value": 1000000}
            ],
            "only_fields": ["id", "name", "population"],
            "order_by": [
                {"field": "population", "direction": "desc"}
            ],
            "limit": 10
        }
    """
    filters: NotRequired[List[FilterExpression]]
    excludes: NotRequired[List[FilterExpression]]
    only_fields: NotRequired[List[str]]
    order_by: NotRequired[List[SortExpression]]
    limit: NotRequired[int]
    offset: NotRequired[int]
    search: NotRequired[str]


# Тип для представления условий в FieldExpression
FieldCondition = TypedDict('FieldCondition', {
    'operator': str,  # Использует строку для обратной совместимости
    'value': QueryParam
})


# Логические операторы для составных выражений
LogicalOperator = Literal["AND", "OR", "NOT"]


class LogicalExpressionType(TypedDict):
    """
    Структура для логических выражений (AND, OR, NOT).
    
    Позволяет комбинировать несколько условий фильтрации
    с использованием логических операторов.
    
    Attributes:
        operator: Логический оператор
        expressions: Список вложенных выражений
        
    Examples:
        # (type == "city") AND (population > 500000)
        expr: LogicalExpressionType = {
            "operator": "AND",
            "expressions": [
                {"type": "exact", "field": "type", "value": "city"},
                {"type": "gt", "field": "population", "value": 500000}
            ]
        }
    """
    operator: LogicalOperator
    expressions: List[Union[FilterExpression, 'LogicalExpressionType']]


# Типы для обратной совместимости
FilterOperatorCompat = Union[FilterOperator, str]
"""Тип оператора с поддержкой обратной совместимости."""


# Константы для валидации
COMPARISON_OPERATORS = {"eq", "exact", "ne", "not", "gt", "gte", "lt", "lte"}
COLLECTION_OPERATORS = {"in", "not_in", "nin", "contains", "contained_by"}
TEXT_OPERATORS = {"icontains", "startswith", "istartswith", "endswith", "iendswith", "regex", "iregex", "iexact"}
SPECIAL_OPERATORS = {"isnull", "range"}

ALL_OPERATORS = COMPARISON_OPERATORS | COLLECTION_OPERATORS | TEXT_OPERATORS | SPECIAL_OPERATORS


def is_valid_operator(operator: str) -> bool:
    """
    Проверяет, является ли строка валидным оператором фильтрации.
    
    Args:
        operator: Строка для проверки
        
    Returns:
        True если оператор валидный, False иначе
        
    Examples:
        >>> is_valid_operator("gt")
        True
        >>> is_valid_operator("invalid")
        False
    """
    return operator in ALL_OPERATORS


def normalize_operator(operator: str) -> FilterOperator:
    """
    Нормализует оператор к каноническому виду.
    
    Args:
        operator: Исходный оператор
        
    Returns:
        Нормализованный оператор
        
    Raises:
        ValueError: Если оператор невалидный
        
    Examples:
        >>> normalize_operator("eq")
        'exact'
        >>> normalize_operator("nin")
        'not_in'
    """
    # Алиасы для обратной совместимости
    aliases = {
        "eq": "exact",
        "ne": "not",
        "nin": "not_in",
    }
    
    normalized = aliases.get(operator, operator)
    
    if not is_valid_operator(normalized):
        raise ValueError(f"Invalid filter operator: {operator}")
    
    return normalized  # type: ignore


# Экспорт публичного API
__all__ = [
    # Основные типы
    'FilterOperator',
    'QueryParam',
    'SortDirection',
    'FilterExpression',
    'SortExpression',
    'QueryParams',
    'FieldCondition',
    'LogicalOperator',
    'LogicalExpressionType',
    'FilterOperatorCompat',
    
    # Константы для валидации
    'COMPARISON_OPERATORS',
    'COLLECTION_OPERATORS',
    'TEXT_OPERATORS',
    'SPECIAL_OPERATORS',
    'ALL_OPERATORS',
    
    # Вспомогательные функции
    'is_valid_operator',
    'normalize_operator',
]