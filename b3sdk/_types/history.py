"""
Типы данных для истории HTTP запросов.

Определяет структуру записей истории для обеспечения type safety.
"""
from typing import TypedDict, Optional, Dict, Any


class HistoryEntry(TypedDict):
    """
    Структура записи в истории HTTP запросов.
    
    Все поля обязательны для консистентности данных.
    """
    timestamp: str  # ISO формат строки для сериализации
    method: str  # HTTP метод (GET, POST, PUT, DELETE)
    url: str  # Полный URL запроса
    params: Dict[str, Any]  # Query параметры
    status_code: Optional[int]  # HTTP код ответа или None при ошибке
    response_time_ms: float  # Время выполнения в миллисекундах
    error: Optional[str]  # Сообщение об ошибке или None при успехе