"""
MockHttpClient - мок HTTP клиент для тестирования авторизации.

Архитектурное решение:
- Минималистичная реализация для auth endpoints
- Возвращает предсказуемые ответы для тестирования
- Не требует сетевых соединений
- Thread-safe для параллельных тестов
"""
import time
from typing import Dict, Any, Optional
from datetime import datetime, timedelta, timezone


class MockHttpClient:
    """
    Mock HTTP клиент для тестирования авторизации.
    
    Эмулирует поведение реального API для endpoints:
    - POST /api/token-auth/ - получение токена по credentials
    - POST /api/token/refresh/ - обновление токена
    """
    
    def __init__(self):
        """Инициализация mock клиента."""
        self._request_count = 0
        self._token_counter = 0
        
    def post(self, url: str, *, json: Optional[Dict[str, Any]] = None, 
             headers: Optional[Dict[str, str]] = None, data: Optional[Dict[str, Any]] = None) -> 'MockResponse':
        """
        Mock POST запрос.
        
        Args:
            url: URL endpoint
            json: JSON body для token-auth
            headers: HTTP заголовки 
            data: Form data для refresh
            
        Returns:
            MockResponse с результатом
        """
        self._request_count += 1
        
        # Обработка /api/token-auth/
        if url.endswith('/api/token-auth/'):
            if not json:
                return MockResponse(400, {"error": "Missing credentials"})
                
            username = json.get('username')
            password = json.get('password')
            
            if not username or not password:
                return MockResponse(400, {"error": "Username and password required"})
                
            # Генерируем уникальный токен
            self._token_counter += 1
            token = f"mock_token_{self._token_counter}"
            refresh_token = f"mock_refresh_{self._token_counter}"
            
            # Токен действует час
            expire_time = datetime.now(timezone.utc) + timedelta(hours=1)
            
            return MockResponse(200, {
                "token": token,
                "token_refresh": refresh_token,
                "token_expire": expire_time.isoformat()
            })
            
        # Обработка /api/token/refresh/
        elif url.endswith('/api/token/refresh/'):
            if not data or 'refresh' not in data:
                return MockResponse(400, {"error": "Refresh token required"})
                
            # Генерируем новый токен
            self._token_counter += 1
            new_token = f"mock_token_refreshed_{self._token_counter}"
            new_refresh = f"mock_refresh_refreshed_{self._token_counter}"
            
            expire_time = datetime.now(timezone.utc) + timedelta(hours=1)
            
            return MockResponse(200, {
                "token": new_token,
                "token_refresh": new_refresh,
                "token_expire": expire_time.isoformat()
            })
            
        # Неизвестный endpoint
        return MockResponse(404, {"error": "Not found"})
        
    def close(self):
        """Mock закрытие соединения."""
        pass


class MockResponse:
    """Mock HTTP response."""
    
    def __init__(self, status_code: int, json_data: Dict[str, Any]):
        """
        Args:
            status_code: HTTP код ответа
            json_data: JSON данные ответа
        """
        self.status_code = status_code
        self._json_data = json_data
        
    def json(self) -> Dict[str, Any]:
        """Возвращает JSON данные."""
        return self._json_data
        
    def raise_for_status(self):
        """Проверка статуса ответа."""
        if self.status_code >= 400:
            import httpx
            raise httpx.HTTPError(f"HTTP {self.status_code}: {self._json_data.get('error', 'Unknown error')}")