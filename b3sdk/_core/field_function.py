"""
Функция F для создания Field Expression в Fluent Query API.

Архитектурное решение:
- Выделена в отдельный модуль для улучшения cohesion
- Импортирует FieldExpression из query_builder
- Сохраняет обратную совместимость через re-export
"""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from b3sdk._core.query_builder import FieldExpression


def F(field_path: str) -> 'FieldExpression':
    """
    Создаёт Field Expression для Fluent Query API.
    
    F-объекты позволяют создавать динамические выражения с полями,
    используя Django-friendly синтаксис для lookups.
    
    Args:
        field_path: Путь к полю с опциональным lookup (field или field__lookup)
        
    Returns:
        FieldExpression объект для построения фильтров
        
    Examples:
        # Простые фильтры
        F("status") == "active"
        F("population") > 1000000
        
        # Django-style lookups
        F("name__icontains") == "москв"
        F("price__gte") == 100
        F("tags__in") == ["tag1", "tag2"]
        F("created__date") == "2024-01-15"
        
        # Сложные условия
        (F("type") == "city") & (F("population__gt") == 500000)
        
        # Связанные поля
        F("participant__ownership_mode") == "ООО"
        F("addresses__city__icontains") == "москв"
    """
    from b3sdk._core.query_builder import FieldExpression
    return FieldExpression(field_path)