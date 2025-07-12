"""
Публичный API исключений B3SDK.

Этот модуль предоставляет все исключения, которые могут возникнуть при работе с B3SDK.
Исключения организованы в логическую иерархию с базовым B3SDKException.

Примеры использования:
    from b3sdk.exceptions import ValidationError, ResourceNotFoundError, AuthenticationError
    
    try:
        result = dataset.get(123)
    except ResourceNotFoundError as e:
        print(f"Объект не найден: {e.message}")
    except ValidationError as e:
        print(f"Ошибка валидации: {e.validation_errors}")
    except AuthenticationError as e:
        print(f"Ошибка авторизации: {e.message}")

Иерархия исключений:
    B3SDKException - базовое исключение
    ├── ValidationError - ошибки валидации данных
    ├── ResourceNotFoundError - запрашиваемый ресурс не найден
    ├── NetworkError - сетевые ошибки
    ├── ServerError - серверные ошибки (5xx)
    ├── SchemaValidationError - ошибки валидации схемы
    ├── ConfigurationError - ошибки конфигурации
    ├── InitializationError - ошибки инициализации
    ├── AuthenticationError - базовая ошибка авторизации
    │   ├── TokenExpiredError - токен истек
    │   ├── InvalidCredentialsError - неверные учетные данные
    │   └── JWTError - ошибки JWT
    ├── SchemaDiscoveryError - ошибки обнаружения схемы
    │   └── SchemaConflictError - конфликт схем
    ├── SchemaNotFoundError - схема не найдена
    ├── DatasetFieldValidationError - ошибка валидации поля
    ├── FieldError - ошибка обращения к несуществующему полю
    └── QueryError - ошибка построения запроса
"""

# Реэкспорт всех исключений из приватного модуля
from b3sdk._types.exceptions import (
    # Базовое исключение
    B3SDKException,
    
    # Основные ошибки
    ValidationError,
    NotFoundError,
    ResourceNotFoundError,
    NetworkError,
    ServerError,
    SchemaValidationError,
    PermissionDeniedError,
    ConfigurationError,
    InitializationError,
    
    # Ошибки авторизации
    AuthenticationError,
    TokenExpiredError,
    InvalidCredentialsError,
    JWTError,
    
    # Ошибки работы со схемами
    SchemaDiscoveryError,
    SchemaConflictError,
    SchemaNotFoundError,
    DatasetFieldValidationError,
    
    # Ошибки Query API
    FieldError,
    QueryError,
)

__all__ = [
    # Базовое исключение
    'B3SDKException',
    
    # Основные ошибки
    'ValidationError',
    'NotFoundError',
    'ResourceNotFoundError',
    'NetworkError',
    'ServerError',
    'SchemaValidationError',
    'PermissionDeniedError',
    'ConfigurationError',
    'InitializationError',
    
    # Ошибки авторизации
    'AuthenticationError',
    'TokenExpiredError',
    'InvalidCredentialsError',
    'JWTError',
    
    # Ошибки работы со схемами
    'SchemaDiscoveryError',
    'SchemaConflictError',
    'SchemaNotFoundError',
    'DatasetFieldValidationError',
    
    # Ошибки Query API
    'FieldError',
    'QueryError',
]