"""
Реестр обработчиков lookup операций для декомпозиции сложных методов.

Паттерн Strategy для обработки различных типов lookups с низкой
цикломатической сложностью.

Архитектурное решение:
- Каждый lookup обрабатывается отдельной функцией
- Регистрация через декораторы для расширяемости
- Единая точка входа через handle()
- Цикломатическая сложность < 5 для каждого обработчика
"""
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from b3sdk._types.query_types import FilterOperator, QueryParam


class LookupRegistry:
    """
    Реестр обработчиков lookup операций.
    
    Использует паттерн Strategy для декомпозиции сложной логики
    обработки различных типов lookups в отдельные функции с низкой
    цикломатической сложностью.
    """
    
    _handlers: Dict[str, Callable[[str, Any], str]] = {}
    
    @classmethod
    def register(cls, lookup: str) -> Callable:
        """
        Декоратор для регистрации обработчика lookup.
        
        Args:
            lookup: Тип lookup операции
            
        Returns:
            Декоратор функции
        """
        def decorator(func: Callable[[str, Any], str]) -> Callable:
            cls._handlers[lookup] = func
            return func
        return decorator
    
    @classmethod
    def handle(cls, field_ref: str, operator: str, value: Any) -> str:
        """
        Обработка lookup операции.
        
        Args:
            field_ref: Ссылка на поле (например, "data.name")
            operator: Тип операции
            value: Значение для фильтрации
            
        Returns:
            Строковое представление фильтра
        """
        handler = cls._handlers.get(operator)
        if handler:
            return handler(field_ref, value)
        
        # Обработка базовых операторов, если нет специального обработчика
        return cls._default_handler(field_ref, operator, value)
    
    @classmethod
    def _default_handler(cls, field_ref: str, operator: str, value: Any) -> str:
        """
        Обработчик по умолчанию для неизвестных операторов.
        
        Args:
            field_ref: Ссылка на поле
            operator: Тип операции
            value: Значение
            
        Returns:
            Строковое представление фильтра
        """
        # Для неизвестных операторов используем простое равенство
        if isinstance(value, str):
            return f'{field_ref} == "{value}"'
        return f'{field_ref} == {value}'


# Регистрация обработчиков для базовых операторов
@LookupRegistry.register('==')
def handle_eq(field_ref: str, value: Any) -> str:
    """Обработчик оператора равенства."""
    if isinstance(value, str):
        return f'{field_ref} == "{value}"'
    return f'{field_ref} == {value}'


@LookupRegistry.register('!=')
def handle_ne(field_ref: str, value: Any) -> str:
    """Обработчик оператора неравенства."""
    if isinstance(value, str):
        return f'{field_ref} != "{value}"'
    return f'{field_ref} != {value}'


@LookupRegistry.register('>')
def handle_gt(field_ref: str, value: Any) -> str:
    """Обработчик оператора больше."""
    return f'{field_ref} > {value}'


@LookupRegistry.register('>=')
def handle_gte(field_ref: str, value: Any) -> str:
    """Обработчик оператора больше или равно."""
    return f'{field_ref} >= {value}'


@LookupRegistry.register('<')
def handle_lt(field_ref: str, value: Any) -> str:
    """Обработчик оператора меньше."""
    return f'{field_ref} < {value}'


@LookupRegistry.register('<=')
def handle_lte(field_ref: str, value: Any) -> str:
    """Обработчик оператора меньше или равно."""
    return f'{field_ref} <= {value}'


# Регистрация обработчиков для Django lookups
@LookupRegistry.register('iexact')
def handle_iexact(field_ref: str, value: Any) -> str:
    """Обработчик case-insensitive точного совпадения."""
    return f'{field_ref}.iexact("{value}")'


@LookupRegistry.register('contains')
def handle_contains(field_ref: str, value: Any) -> str:
    """Обработчик проверки содержания."""
    if isinstance(value, list):
        formatted_list = [f'"{v}"' if isinstance(v, str) else str(v) for v in value]
        return f'{field_ref}.contains([{", ".join(formatted_list)}])'
    return f'{field_ref}.contains("{value}")'


@LookupRegistry.register('icontains')
def handle_icontains(field_ref: str, value: Any) -> str:
    """Обработчик case-insensitive поиска подстроки."""
    return f'{field_ref}.icontains("{value}")'


@LookupRegistry.register('startswith')
def handle_startswith(field_ref: str, value: Any) -> str:
    """Обработчик проверки начала строки."""
    return f'{field_ref}.startswith("{value}")'


@LookupRegistry.register('istartswith')
def handle_istartswith(field_ref: str, value: Any) -> str:
    """Обработчик case-insensitive проверки начала строки."""
    return f'{field_ref}.istartswith("{value}")'


@LookupRegistry.register('endswith')
def handle_endswith(field_ref: str, value: Any) -> str:
    """Обработчик проверки конца строки."""
    return f'{field_ref}.endswith("{value}")'


@LookupRegistry.register('iendswith')
def handle_iendswith(field_ref: str, value: Any) -> str:
    """Обработчик case-insensitive проверки конца строки."""
    return f'{field_ref}.iendswith("{value}")'


@LookupRegistry.register('in')
def handle_in(field_ref: str, value: List[Any]) -> str:
    """Обработчик оператора IN."""
    formatted_values = [f'"{v}"' if isinstance(v, str) else str(v) for v in value]
    return f'{field_ref} in [{", ".join(formatted_values)}]'


@LookupRegistry.register('not_in')
def handle_not_in(field_ref: str, value: List[Any]) -> str:
    """Обработчик оператора NOT IN."""
    formatted_values = [f'"{v}"' if isinstance(v, str) else str(v) for v in value]
    return f'{field_ref} not in [{", ".join(formatted_values)}]'


@LookupRegistry.register('range')
def handle_range(field_ref: str, value: Tuple[Any, Any]) -> str:
    """Обработчик проверки диапазона."""
    return f'{field_ref}.range({value[0]}, {value[1]})'


@LookupRegistry.register('isnull')
def handle_isnull(field_ref: str, value: bool) -> str:
    """Обработчик проверки на NULL."""
    if value:
        return f'{field_ref} is null'
    return f'{field_ref} is not null'


@LookupRegistry.register('not')
def handle_not(field_ref: str, value: Any) -> str:
    """Обработчик оператора NOT."""
    if isinstance(value, str):
        return f'NOT ({field_ref} == "{value}")'
    elif isinstance(value, bool):
        return f'NOT ({field_ref} == {value})'
    return f'NOT ({field_ref} == {value})'


@LookupRegistry.register('date')
def handle_date(field_ref: str, value: Any) -> str:
    """Обработчик извлечения даты."""
    return f'date({field_ref}) == "{value}"'