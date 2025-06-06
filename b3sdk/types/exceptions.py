"""
Иерархия исключений B3SDK.

Архитектурное решение:
- Простая иерархия с базовым B3SDKException
- Каждое исключение содержит детали для отладки
- Совместимость с unittest.TestCase assertions
"""
from typing import Any, Dict, List, Optional


class B3SDKException(Exception):
    """Базовое исключение для всех ошибок B3SDK."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(B3SDKException):
    """Ошибка валидации данных на стороне API."""
    
    def __init__(self, validation_errors: Dict[str, List[str]], message: str = "Validation failed"):
        super().__init__(message, {'validation_errors': validation_errors})
        self.validation_errors = validation_errors


class NotFoundError(B3SDKException):
    """Объект не найден."""
    
    def __init__(self, resource_type: str, resource_id: Any):
        message = f"{resource_type} with id {resource_id} not found"
        super().__init__(message, {
            'resource_type': resource_type,
            'resource_id': resource_id
        })


class PermissionError(B3SDKException):
    """Недостаточно прав для выполнения операции."""
    
    def __init__(self, required_permission: str, message: str = "Permission denied"):
        super().__init__(message, {'required_permission': required_permission})
        self.required_permission = required_permission


class NetworkError(B3SDKException):
    """Сетевая ошибка при выполнении запроса."""
    
    def __init__(self, status_code: int, message: str):
        super().__init__(message, {'status_code': status_code})
        self.status_code = status_code


class SchemaValidationError(B3SDKException):
    """Ошибка валидации схемы интеграции."""
    
    def __init__(self, errors: List[str]):
        message = "Schema validation failed: " + "; ".join(errors)
        super().__init__(message, {'errors': errors})
        self.errors = errors


class PermissionDeniedError(B3SDKException):
    """Доступ запрещен."""
    pass


class ConfigurationError(B3SDKException):
    """Ошибка конфигурации интеграции."""
    pass


class InitializationError(B3SDKException):
    """Ошибка инициализации интеграции."""
    pass


# Исключения для системы авторизации

class AuthenticationError(B3SDKException):
    """Базовая ошибка авторизации."""
    pass


class TokenExpiredError(AuthenticationError):
    """Токен истек и требует обновления."""
    pass


class InvalidCredentialsError(AuthenticationError):
    """Неверные учетные данные (логин/пароль)."""
    pass


class JWTError(AuthenticationError):
    """Ошибка работы с JWT токенами."""
    pass
