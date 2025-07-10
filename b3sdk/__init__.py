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

# Query Builder
from b3sdk.api.query import F

# Исключения  
from b3sdk._types.exceptions import (
    B3SDKException,
    ValidationError,
    NotFoundError,
    PermissionError,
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

# Публичный API
__all__ = [
    # Основные классы
    'B3Client',
    
    # Query Builder
    'F',
    'FieldError',
    'QueryError',
    
    # Исключения
    'B3SDKException',
    'ValidationError', 
    'NotFoundError',
    'PermissionError',
    'NetworkError',
    'SchemaValidationError',
    'SchemaNotFoundError',
    'PermissionDeniedError',
    'ConfigurationError',
    'InitializationError',
    'AuthenticationError',
    'TokenExpiredError',
    'InvalidCredentialsError',
    'JWTError',
]

# Метаинформация
__version__ = "0.1.dev1"
__author__ = "Нестеренко Михаил Васильевич"
