"""
AuthenticatedTransport - декоратор для добавления авторизации к Transport.

Архитектурное решение:
- Decorator Pattern для оборачивания любого Transport
- Автоматическое добавление заголовков авторизации
- Обработка 401 ошибок с повторной попыткой
- Принцип черного ящика - скрывает детали авторизации
"""
from typing import Any, Dict, Optional, List
import logging
from .base import Transport
from .auth.base import AuthProvider
from .._types.exceptions import AuthenticationError
from .._types.history import HistoryEntry

logger = logging.getLogger(__name__)


class AuthenticatedTransport(Transport):
    """
    Декоратор для Transport, автоматически добавляющий авторизацию.
    
    Применяет принцип черного ящика - скрывает детали авторизации
    от вышестоящих слоев (_core/, api/).
    """
    
    def __init__(self, base_transport: Transport, auth_provider: AuthProvider):
        """
        Args:
            base_transport: Базовый транспорт (обычно HttpTransport)
            auth_provider: Провайдер авторизации (любая реализация)
        """
        self._base_transport = base_transport
        self._auth_provider = auth_provider
        
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Any:
        """
        Выполняет запрос с автоматической авторизацией.
        
        Логика:
        1. Получить заголовки авторизации от провайдера
        2. Объединить с переданными заголовками
        3. Выполнить запрос через базовый транспорт
        4. Если 401 ошибка - попытаться обновить токен и повторить
        5. Если повторная ошибка - выбросить AuthenticationError
        """
        # Обновить токен если необходимо
        try:
            self._auth_provider.refresh_if_needed()
        except Exception as e:
            logger.warning(f"Не удалось обновить авторизацию: {e}")
            
        # Получить заголовки авторизации
        auth_headers = self._auth_provider.get_auth_headers()
        
        # Объединить заголовки
        final_headers = headers.copy() if headers else {}
        final_headers.update(auth_headers)
        
        try:
            # Первая попытка запроса
            return self._base_transport.request(
                method, path,
                params=params,
                json=json, 
                headers=final_headers
            )
        except Exception as e:
            # Проверить, является ли это ошибкой авторизации
            if self._is_auth_error(e):
                logger.info("Получена ошибка авторизации, попытка обновления токена")
                
                # Попытаться обновить токен принудительно
                try:
                    self._auth_provider.force_refresh()
                    auth_headers = self._auth_provider.get_auth_headers()
                    final_headers.update(auth_headers)
                    
                    # Вторая попытка
                    return self._base_transport.request(
                        method, path,
                        params=params,
                        json=json,
                        headers=final_headers
                    )
                except Exception as retry_error:
                    raise AuthenticationError(
                        f"Не удалось авторизоваться после обновления токена: {retry_error}"
                    ) from retry_error
            else:
                # Переброс неавторизационных ошибок
                raise
                
    def _is_auth_error(self, error: Exception) -> bool:
        """Проверяет, является ли ошибка связанной с авторизацией."""
        # Проверка HTTP статуса (зависит от реализации HttpTransport)
        error_str = str(error).lower()
        return (
            "401" in error_str or 
            "unauthorized" in error_str or
            "403" in error_str or
            "forbidden" in error_str
        )
    
    def get_request_history(self, last: Optional[int] = None) -> List[HistoryEntry]:
        """
        Получить историю запросов из базового транспорта.
        
        Args:
            last: Количество последних записей. None = вся история.
            
        Returns:
            Список запросов в обратном хронологическом порядке.
            
        Note:
            Метод просто пробрасывает вызов к базовому транспорту,
            который и хранит всю историю запросов.
        """
        return self._base_transport.get_request_history(last=last)