"""
CredentialsAuthProvider - провайдер авторизации через логин и пароль.

Архитектурное решение:
- Автоматическое получение токена через POST /api/token-auth/
- Управление жизненным циклом токена (refresh при истечении)
- Fallback на новый токен если refresh не работает
"""
import time
import logging
import threading
from typing import Dict, Optional, Any
import httpx
from .base import AuthProvider
from ..._types.exceptions import AuthenticationError

logger = logging.getLogger(__name__)


class CredentialsAuthProvider(AuthProvider):
    """
    Провайдер авторизации через логин и пароль.
    
    Автоматически получает токен через POST /api/token-auth/
    и обновляет его при необходимости.
    """
    
    def __init__(
        self, 
        base_url: str, 
        username: str, 
        password: str,
        *,
        token_refresh_margin: int = 300,  # 5 минут до истечения
        http_client: Optional[Any] = None  # Dependency injection для тестирования
    ):
        """
        Args:
            base_url: Базовый URL API
            username: Имя пользователя  
            password: Пароль
            token_refresh_margin: За сколько секунд до истечения обновлять токен
            http_client: HTTP клиент для запросов (опционально, для мокирования)
        """
        # Валидация входных параметров
        if not username:
            raise ValueError("Username не может быть пустым")
        if not password:
            raise ValueError("Password не может быть пустым")
            
        self._base_url = base_url.rstrip('/')
        self._username = username
        self._password = password
        self._refresh_margin = token_refresh_margin
        
        # Состояние токена
        self._current_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._token_expires_at: Optional[float] = None
        
        # HTTP клиент для auth запросов
        if http_client is not None:
            self._http_client = http_client
        else:
            self._http_client = httpx.Client(timeout=30.0)
        
        # Синхронизация для защиты от конкурентных refresh
        self._refresh_lock = threading.Lock()
        self._refreshing = False
        
    def get_auth_headers(self) -> Dict[str, str]:
        """Возвращает заголовки авторизации с текущим токеном."""
        if not self._current_token:
            self._obtain_initial_token()
        else:
            # Проверяем необходимость обновления токена
            self.refresh_if_needed()
            
        return {"Authorization": f"Bearer {self._current_token}"}
        
    def refresh_if_needed(self) -> None:
        """Обновляет токен если он скоро истечет."""
        if not self._current_token:
            return  # Токен будет получен в get_auth_headers()
            
        if self._is_token_expiring():
            # Используем lock для защиты от конкурентных refresh
            with self._refresh_lock:
                # Проверяем еще раз под lock - возможно другой поток уже обновил
                if self._is_token_expiring():
                    try:
                        self._refresh_token_using_refresh()
                    except Exception as e:
                        logger.warning(f"Не удалось обновить токен: {e}")
                
    def force_refresh(self) -> None:
        """Принудительно обновляет токен."""
        try:
            if self._refresh_token:
                self._refresh_token_using_refresh()
            else:
                self._obtain_initial_token()
        except Exception as e:
            raise AuthenticationError(
                f"Не удалось обновить токен: {e}"
            ) from e
            
    def _obtain_initial_token(self) -> None:
        """Получает начальный токен через логин/пароль."""
        url = f"{self._base_url}/api/token-auth/"
        data = {
            "username": self._username,
            "password": self._password
        }
        
        try:
            response = self._http_client.post(url, json=data)
            response.raise_for_status()
            
            token_data = response.json()
            self._update_token_data(token_data)
            
            logger.info("Успешно получен токен через credentials")
            
        except httpx.HTTPError as e:
            raise AuthenticationError(
                f"Не удалось получить токен по логину/паролю: {e}"
            ) from e
            
    def _refresh_token_using_refresh(self) -> None:
        """Обновляет токен используя refresh token."""
        if not self._refresh_token:
            raise AuthenticationError("Отсутствует refresh token")
            
        url = f"{self._base_url}/api/token/refresh/"
        headers = {"Authorization": f"Bearer {self._current_token}"}
        data = {"refresh": self._refresh_token}
        
        try:
            response = self._http_client.post(url, headers=headers, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            self._update_token_data(token_data)
            
            logger.info("Успешно обновлен токен")
            
        except httpx.HTTPError as e:
            # Если refresh не удался, получаем новый токен
            logger.warning(f"Refresh token не сработал: {e}, получаем новый токен")
            self._obtain_initial_token()
            
    def _update_token_data(self, token_data: Dict) -> None:
        """Обновляет внутреннее состояние токена."""
        self._current_token = token_data["token"]
        self._refresh_token = token_data.get("token_refresh")
        
        # Парсинг времени истечения
        if "token_expire" in token_data:
            from datetime import datetime
            expire_time = datetime.fromisoformat(
                token_data["token_expire"].replace('Z', '+00:00')
            )
            self._token_expires_at = expire_time.timestamp()
        else:
            # Если время не указано, считаем что токен действует час
            self._token_expires_at = time.time() + 3600
            
    def _is_token_expiring(self) -> bool:
        """Проверяет, истекает ли токен в ближайшее время."""
        if not self._token_expires_at:
            return False
            
        time_until_expiry = self._token_expires_at - time.time()
        return time_until_expiry <= self._refresh_margin