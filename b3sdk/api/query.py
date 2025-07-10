"""
Fluent Query API для B3SDK.

Предоставляет публичный интерфейс для построения запросов с использованием
fluent interface и Django-friendly синтаксиса.

Включает:
- F() функцию для создания field expressions
- Специализированные исключения для обработки ошибок

ВАЖНО: Q объекты были удалены из-за несовместимости с универсальным эндпоинтом.
Используйте filter() с __in lookups для OR логики.

Примеры использования:
    from b3sdk import B3Client, F
    from b3sdk.exceptions import FieldError, QueryError
    
    # F выражения для фильтров
    territories.filter(F("population") > 1000000)
    
    # Вместо Q объектов используйте __in
    territories.filter(name__in=["Москва", "Санкт-Петербург"])
    
    # Обработка ошибок
    try:
        results = territories.filter(F("invalid_field") == "value").execute()
    except FieldError as e:
        print(f"Field '{e.field}' not found. Available: {e.available_fields}")
    except QueryError as e:
        print(f"Query error: {e.message}")
"""
# Обратная совместимость: реэкспорт из новых публичных модулей
# TODO (2025-03): Deprecated - используйте b3sdk.datasets и b3sdk.exceptions
from typing import List, Dict, Any, Union
from b3sdk.datasets import F
from b3sdk._core.query_builder import FieldExpression, FilterExpression, LogicalExpression
from b3sdk.exceptions import B3SDKException, FieldError, QueryError


__all__ = [
    'F',
    'FilterExpression',
    'FieldExpression',
    'LogicalExpression',
    'FieldError',
    'B3SDKException',
    'QueryError',
]
