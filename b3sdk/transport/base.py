"""
Transport Protocol - минимальный интерфейс для HTTP коммуникации.

Архитектурное решение:
- Один метод request() для всех HTTP операций
- Protocol вместо ABC для лучшей совместимости
- Минимальная сигнатура для легкого mocking
"""
from typing import Protocol, Optional, Dict, Any


class Transport(Protocol):
    """Протокол для выполнения HTTP запросов."""
    
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Выполнить HTTP запрос.
        
        Args:
            method: HTTP метод (GET, POST, PUT, DELETE)
            path: Путь относительно base_url (например '/api/wf__territories/')
            params: Query параметры для GET запросов
            json: JSON данные для POST/PUT запросов
            headers: HTTP заголовки
            
        Returns:
            Словарь с результатом запроса
            
        Raises:
            NetworkError: При сетевых ошибках
        """
        ...
