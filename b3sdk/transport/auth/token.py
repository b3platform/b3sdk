"""
TokenAuthProvider - провайдер для готового Bearer токена.

Архитектурное решение:
- Простейшая реализация для обратной совместимости
- Токен статический и не требует обновления
- force_refresh выбрасывает NotImplementedError
"""
from typing import Dict
from .base import AuthProvider


class TokenAuthProvider(AuthProvider):
    """
    Провайдер для готового Bearer токена.
    
    Самый простой случай - токен уже есть и не требует обновления.
    Используется для обратной совместимости.
    """
    
    def __init__(self, token: str):
        """
        Args:
            token: Готовый Bearer токен
        """
        if not token:
            raise ValueError("Токен не может быть пустым")
        self._token = token.strip()
        
    def get_auth_headers(self) -> Dict[str, str]:
        """Возвращает заголовок Authorization с Bearer токеном."""
        return {"Authorization": f"Bearer {self._token}"}
        
    def refresh_if_needed(self) -> None:
        """Статический токен не требует обновления."""
        pass
        
    def force_refresh(self) -> None:
        """Статический токен не может быть обновлен."""
        raise NotImplementedError(
            "Готовый токен не может быть обновлен. "
            "Используйте CredentialsAuthProvider для автоматического обновления."
        )