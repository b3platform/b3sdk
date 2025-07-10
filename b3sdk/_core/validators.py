"""
Система валидации лукапов Django-style для B3SDK.

Поддерживает все 18 стандартных Django лукапов:
- exact, iexact - точное совпадение
- contains, icontains - содержит подстроку
- startswith, istartswith - начинается с
- endswith, iendswith - заканчивается на
- gt, gte, lt, lte - сравнения
- in, not_in - вхождение в список
- range - диапазон значений
- isnull - проверка на NULL
- not - отрицание
- date - фильтр по дате

Архитектурное решение:
- Централизованная валидация лукапов
- Автоматическое преобразование типов
- Генерация предупреждений для неизвестных лукапов
- Маппинг на внутренние операторы системы
"""
import warnings
from typing import Any, Dict, List, Optional, Tuple, Union
from b3sdk._types.query_types import (
    FilterOperator, FilterOperatorCompat, 
    is_valid_operator as is_valid_operator_impl,
    normalize_operator
)


# Поддерживаемые лукапы
VALID_LOOKUPS = {
    # Точное совпадение
    "exact",      # field__exact="value" -> field == "value"
    "iexact",     # field__iexact="Value" -> field iexact "value" (case-insensitive)
    
    # Поиск подстрок
    "contains",   # field__contains="test" -> field contains "test"
    "icontains",  # field__icontains="Test" -> field icontains "test"
    
    # Начало/конец строки
    "startswith",   # field__startswith="pre" -> field startswith "pre"
    "istartswith",  # field__istartswith="Pre" -> field istartswith "pre"
    "endswith",     # field__endswith="fix" -> field endswith "fix"
    "iendswith",    # field__iendswith="Fix" -> field iendswith "fix"
    
    # Сравнения
    "gt",   # field__gt=5 -> field > 5
    "gte",  # field__gte=5 -> field >= 5
    "lt",   # field__lt=5 -> field < 5
    "lte",  # field__lte=5 -> field <= 5
    
    # Множества
    "in",      # field__in=[1,2,3] -> field in [1,2,3]
    "not_in",  # field__not_in=[1,2,3] -> field not in [1,2,3]
    "range",   # field__range=[1,10] -> field >= 1 AND field <= 10
    
    # Специальные
    "isnull",  # field__isnull=True -> field is null
    "not",     # field__not="value" -> NOT (field == "value")
    "date",    # field__date="2024-01-15" -> date(field) == "2024-01-15"
}


# Маппинг лукапов на внутренние операторы
LOOKUP_TO_OPERATOR: Dict[str, str] = {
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


def is_valid_lookup(lookup: str) -> bool:
    """
    Проверяет, является ли лукап валидным.
    
    Теперь использует централизованную проверку из query_types.
    
    Args:
        lookup: Название лукапа для проверки
        
    Returns:
        True если лукап поддерживается, False иначе
    """
    # Для обратной совместимости проверяем в обоих местах
    return lookup in VALID_LOOKUPS or is_valid_operator_impl(lookup)


def validate_lookup(field: str, lookup: str) -> None:
    """
    Валидирует лукап и генерирует предупреждение для неизвестных.
    
    Args:
        field: Имя поля
        lookup: Название лукапа
        
    Генерирует предупреждение если лукап неизвестен.
    """
    if not is_valid_lookup(lookup):
        warnings.warn(
            f"Unknown lookup '{lookup}' for field '{field}'. "
            f"Valid lookups are: {', '.join(sorted(VALID_LOOKUPS))}",
            UserWarning,
            stacklevel=3
        )


def parse_field_lookup(field_expr: str) -> Tuple[str, str]:
    """
    Парсит выражение field__lookup.
    
    Args:
        field_expr: Строка вида "field__lookup" или просто "field"
        
    Returns:
        Кортеж (field_name, lookup_name)
        Если лукап не указан, используется "exact"
        
    Examples:
        >>> parse_field_lookup("name__icontains")
        ("name", "icontains")
        
        >>> parse_field_lookup("price__gt")
        ("price", "gt")
        
        >>> parse_field_lookup("status")
        ("status", "exact")
        
        >>> parse_field_lookup("attrs_vals.city__exact")
        ("attrs_vals.city", "exact")
    """
    # Ищем последнее вхождение __ для поддержки полей с __ в имени
    parts = field_expr.split("__")
    
    if len(parts) == 1:
        # Нет лукапа, используем exact по умолчанию
        return field_expr, "exact"
    
    # Проверяем, является ли последняя часть валидным лукапом
    potential_lookup = parts[-1]
    if is_valid_lookup(potential_lookup):
        # Это лукап, объединяем остальное как имя поля
        field_name = "__".join(parts[:-1])
        return field_name, potential_lookup
    else:
        # Последняя часть не лукап, значит все это имя поля
        return field_expr, "exact"


def convert_value_for_lookup(lookup: str, value: Any) -> Any:
    """
    Преобразует значение в соответствии с типом лукапа.
    
    Args:
        lookup: Название лукапа
        value: Значение для преобразования
        
    Returns:
        Преобразованное значение
        
    Raises:
        ValueError: Если значение не соответствует требованиям лукапа
    """
    # Булевые лукапы
    if lookup == "isnull":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.lower() in ("true", "1", "yes")
        return bool(value)
    
    # Списковые лукапы
    if lookup in ("in", "not_in"):
        if not isinstance(value, (list, tuple)):
            # Преобразуем одиночное значение в список
            return [value]
        return list(value)
    
    # Range требует список из 2 элементов
    if lookup == "range":
        if not isinstance(value, (list, tuple)):
            raise ValueError(f"Range lookup requires a list of 2 values, got {type(value)}")
        if len(value) != 2:
            raise ValueError(f"Range lookup requires exactly 2 values, got {len(value)}")
        return list(value)
    
    # Строковые операции
    if lookup in ("exact", "iexact", "contains", "icontains", 
                  "startswith", "istartswith", "endswith", "iendswith"):
        # exact может работать с любыми типами без преобразования
        if lookup == "exact":
            return value
        # Для строковых операций преобразуем числа в строки
        if isinstance(value, (int, float)):
            return str(value)
        return value
    
    # Числовые операции - пытаемся преобразовать строки в числа
    if lookup in ("gt", "gte", "lt", "lte"):
        if isinstance(value, str):
            try:
                # Пробуем float для поддержки дробных чисел
                if "." in value:
                    return float(value)
                return int(value)
            except ValueError:
                # Если не получилось преобразовать, оставляем как есть
                pass
    
    # Для остальных лукапов возвращаем значение как есть
    return value


def get_operator_for_lookup(lookup: str) -> str:
    """
    Возвращает внутренний оператор для лукапа.
    
    Args:
        lookup: Название лукапа
        
    Returns:
        Внутренний оператор системы
        
    Raises:
        ValueError: Если лукап неизвестен
    """
    # Сначала пробуем нормализовать через query_types
    try:
        normalized = normalize_operator(lookup)
        # Если нормализация прошла, используем маппинг
        if normalized in LOOKUP_TO_OPERATOR:
            return LOOKUP_TO_OPERATOR[normalized]
    except ValueError:
        pass
    
    # Обратная совместимость
    if lookup not in LOOKUP_TO_OPERATOR:
        raise ValueError(f"Unknown lookup: {lookup}")
    return LOOKUP_TO_OPERATOR[lookup]


def process_lookup_value(field: str, lookup: str, value: Any) -> Tuple[str, Any]:
    """
    Обрабатывает пару лукап-значение.
    
    Args:
        field: Имя поля
        lookup: Название лукапа
        value: Значение
        
    Returns:
        Кортеж (оператор, преобразованное_значение)
    """
    # Валидируем лукап
    validate_lookup(field, lookup)
    
    # Получаем оператор
    try:
        operator = get_operator_for_lookup(lookup)
    except ValueError:
        # Для неизвестных лукапов используем их как есть
        operator = lookup
    
    # Преобразуем значение
    converted_value = convert_value_for_lookup(lookup, value)
    
    return operator, converted_value