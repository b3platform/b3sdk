"""
JWTAuthProvider - провайдер для JWT сквозной авторизации.

Архитектурное решение:
- Создание и подпись JWT токенов
- Обмен JWT на системный токен через POST /api/auth/jwt/
- Автоматическое обновление системного токена
- Валидация JWT payload
"""
import time
import uuid
import logging
from typing import Dict, Any, Union, Optional
import httpx
import jwt  # PyJWT
from .base import AuthProvider
from ..._types.exceptions import AuthenticationError

logger = logging.getLogger(__name__)


class JWTAuthProvider(AuthProvider):
    """
    Провайдер для JWT сквозной авторизации.
    
    Создает и подписывает JWT токен, затем обменивает его
    на системный токен через POST /api/auth/jwt/
    """
    
    def __init__(
        self,
        base_url: str,
        jwt_payload: Dict[str, Any],
        private_key: Union[str, bytes],
        *,
        jwt_algorithm: str = "RS256",
        jwt_expiry_seconds: int = 3600,
        system_token_refresh_margin: int = 300
    ):
        """
        Args:
            base_url: Базовый URL API
            jwt_payload: Payload для JWT (user, roles, org)
            private_key: Приватный ключ для подписи (PEM формат)
            jwt_algorithm: Алгоритм подписи JWT
            jwt_expiry_seconds: Время жизни JWT токена
            system_token_refresh_margin: За сколько секунд до истечения обновлять системный токен
        """
        self._base_url = base_url.rstrip('/')
        self._jwt_payload = jwt_payload.copy()
        self._private_key = private_key
        self._jwt_algorithm = jwt_algorithm
        self._jwt_expiry = jwt_expiry_seconds
        self._refresh_margin = system_token_refresh_margin
        
        # Состояние системного токена
        self._system_token: Optional[str] = None
        self._system_token_expires_at: Optional[float] = None
        
        # HTTP клиент
        self._http_client = httpx.Client(timeout=30.0)
        
        # Валидация payload
        self._validate_jwt_payload()
        
    def get_auth_headers(self) -> Dict[str, str]:
        """Возвращает заголовки с системным токеном."""
        if not self._system_token:
            self._obtain_system_token()
            
        return {"Authorization": f"Bearer {self._system_token}"}
        
    def refresh_if_needed(self) -> None:
        """Обновляет системный токен если необходимо."""
        if not self._system_token:
            return  # Будет получен в get_auth_headers()
            
        if self._is_system_token_expiring():
            try:
                self._obtain_system_token()
            except Exception as e:
                logger.warning(f"Не удалось обновить системный токен: {e}")
                
    def force_refresh(self) -> None:
        """Принудительно получает новый системный токен."""
        try:
            self._obtain_system_token()
        except Exception as e:
            raise AuthenticationError(
                f"Не удалось получить системный токен: {e}"
            ) from e
            
    def _validate_jwt_payload(self) -> None:
        """Валидирует обязательные поля JWT payload."""
        required_fields = ["user", "roles"]
        for field in required_fields:
            if field not in self._jwt_payload:
                raise ValueError(f"Отсутствует обязательное поле в JWT payload: {field}")
                
        user_data = self._jwt_payload["user"]
        if not isinstance(user_data, dict):
            raise ValueError("Поле 'user' должно быть словарем")
            
        # Должен быть либо esiaId, либо email
        if not user_data.get("esiaId") and not user_data.get("email"):
            raise ValueError("В поле 'user' должен быть указан esiaId или email")
            
    def _create_jwt_token(self) -> str:
        """Создает и подписывает JWT токен."""
        now = int(time.time())
        
        # Формируем полный payload
        full_payload = self._jwt_payload.copy()
        full_payload.update({
            "iat": now,  # issued at
            "exp": now + self._jwt_expiry,  # expires
            "jti": str(uuid.uuid4()),  # JWT ID
            "iss": "b3sdk"  # issuer
        })
        
        # Устанавливаем sub если не указан
        if "sub" not in full_payload:
            user_data = full_payload["user"]
            full_payload["sub"] = user_data.get("esiaId") or user_data.get("email")
            
        try:
            return jwt.encode(full_payload, self._private_key, algorithm=self._jwt_algorithm)
        except Exception as e:
            raise AuthenticationError(f"Не удалось создать JWT токен: {e}") from e
            
    def _obtain_system_token(self) -> None:
        """Получает системный токен через JWT авторизацию."""
        jwt_token = self._create_jwt_token()
        
        url = f"{self._base_url}/api/auth/jwt/"
        headers = {"Authorization": f"bearer {jwt_token}"}
        
        try:
            response = self._http_client.post(url, headers=headers)
            response.raise_for_status()
            
            token_data = response.json()
            self._update_system_token(token_data)
            
            logger.info("Успешно получен системный токен через JWT")
            
        except httpx.HTTPError as e:
            raise AuthenticationError(
                f"Не удалось получить системный токен через JWT: {e}"
            ) from e
            
    def _update_system_token(self, token_data: Dict) -> None:
        """Обновляет данные системного токена."""
        self._system_token = token_data["token"]
        
        # Парсинг времени истечения
        if "token_expire" in token_data:
            from datetime import datetime
            expire_time = datetime.fromisoformat(
                token_data["token_expire"].replace('Z', '+00:00')
            )
            self._system_token_expires_at = expire_time.timestamp()
        else:
            # По умолчанию час
            self._system_token_expires_at = time.time() + 3600
            
    def _is_system_token_expiring(self) -> bool:
        """Проверяет, истекает ли системный токен."""
        if not self._system_token_expires_at:
            return False
            
        time_until_expiry = self._system_token_expires_at - time.time()
        return time_until_expiry <= self._refresh_margin