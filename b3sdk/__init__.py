"""
B3SDK - Python SDK для интеграций с Big3 Platform.

Основные компоненты:
- B3Client: Главный клиент для работы с API
- F(): Функция для построения сложных запросов
- Исключения: Иерархия ошибок для отладки

Basic Example:
    from b3sdk import B3Client
    
    client = B3Client("https://api.big3.ru", "your_token")
    territories = client.dataset("territories")
    
Query Builder Example:
    from b3sdk import B3Client, F
    
    client = B3Client("https://api.big3.ru", "your_token")
    territories = client.dataset("territories")
    
    # Простые фильтры
    big_cities = territories.filter(F("population") > 1000000)
    
    # Сложные условия
    results = territories.filter(
        (F("type") == "city") & (F("population") > 500000)
    ).only("id", "name", "population").order_by("-population").execute()
"""

# Основные компоненты
from b3sdk.client import B3Client

# Query Builder - импорт из публичного модуля datasets
from b3sdk.datasets import F

# Исключения - импорт из публичного модуля exceptions
from b3sdk.exceptions import (
    B3SDKException,
    ValidationError,
    NotFoundError,
    ResourceNotFoundError,
    NetworkError,
    SchemaValidationError,
    SchemaNotFoundError,
    PermissionDeniedError,
    ConfigurationError,
    InitializationError,
    AuthenticationError,
    TokenExpiredError,
    InvalidCredentialsError,
    JWTError,
    FieldError,
    QueryError
)

# Публичный API согласно ADR-028
# Самые частые экспорты в корневом модуле
__all__ = [
    # Основные классы (90% случаев использования)
    'B3Client',
    'F',
    
    # Часто используемые исключения
    'B3SDKException',
    'ValidationError', 
    'NotFoundError',
    'ResourceNotFoundError',
    'NetworkError',
    'AuthenticationError',
    'FieldError',
    'QueryError',
    
    # Остальные исключения (реже используются)
    'SchemaValidationError',
    'SchemaNotFoundError',
    'PermissionDeniedError',
    'ConfigurationError',
    'InitializationError',
    'TokenExpiredError',
    'InvalidCredentialsError',
    'JWTError',
]

# Метаинформация
__version__ = "0.1.dev1"
__author__ = "Нестеренко Михаил Васильевич"
