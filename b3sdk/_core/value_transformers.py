"""
Трансформаторы значений для различных типов lookup операций.

Паттерн Strategy для декомпозиции логики преобразования значений
в зависимости от типа lookup.

Архитектурное решение:
- Каждый тип lookup имеет свой трансформатор
- Регистрация через декораторы
- Единая точка входа через transform()
- Цикломатическая сложность < 5 для каждого трансформатора
"""
from typing import Any, Callable, Dict, List, Optional, Tuple
from b3sdk._types.query_types import FilterOperator, QueryParam


class ValueTransformers:
    """
    Реестр трансформаторов значений для lookup операций.
    
    Использует паттерн Strategy для декомпозиции сложной логики
    преобразования значений в отдельные функции с низкой
    цикломатической сложностью.
    """
    
    _transformers: Dict[str, Callable[[Any], Any]] = {}
    
    @classmethod
    def register(cls, lookup: str) -> Callable:
        """
        Декоратор для регистрации трансформатора.
        
        Args:
            lookup: Тип lookup операции
            
        Returns:
            Декоратор функции
        """
        def decorator(func: Callable[[Any], Any]) -> Callable:
            cls._transformers[lookup] = func
            return func
        return decorator
    
    @classmethod
    def transform(cls, lookup: str, value: Any) -> Any:
        """
        Преобразование значения для указанного lookup.
        
        Args:
            lookup: Тип lookup операции
            value: Значение для преобразования
            
        Returns:
            Преобразованное значение
        """
        transformer = cls._transformers.get(lookup)
        if transformer:
            return transformer(value)
        
        # Обработчик по умолчанию
        return cls._default_transformer(value)
    
    @classmethod
    def _default_transformer(cls, value: Any) -> Any:
        """
        Трансформатор по умолчанию для неизвестных lookups.
        
        Args:
            value: Значение
            
        Returns:
            Значение без изменений или преобразованный bool
        """
        if isinstance(value, bool):
            return "true" if value else "false"
        return value


# Регистрация трансформаторов для коллекций
@ValueTransformers.register('in')
def transform_in(value: List[Any]) -> str:
    """Трансформатор для оператора IN."""
    if value is None or None in value:
        # Обработка NULL в списках
        return ",".join(
            "null" if v is None else str(v) 
            for v in value
        )
    return ",".join(str(v) for v in value)


@ValueTransformers.register('not_in')
def transform_not_in(value: List[Any]) -> str:
    """Трансформатор для оператора NOT IN."""
    # Используем ту же логику, что и для IN
    return transform_in(value)


@ValueTransformers.register('range')
def transform_range(value: Tuple[Any, Any]) -> str:
    """Трансформатор для диапазона значений."""
    return f"{value[0]},{value[1]}"


@ValueTransformers.register('isnull')
def transform_isnull(value: bool) -> str:
    """Трансформатор для проверки на NULL."""
    return "true" if value else "false"


# Специальные трансформаторы можно добавлять по мере необходимости
@ValueTransformers.register('exact')
def transform_exact(value: Any) -> Any:
    """Трансформатор для точного совпадения."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return value