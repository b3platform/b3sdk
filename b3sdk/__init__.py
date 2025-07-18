"""
B3SDK - Python SDK для интеграций с Big3 Platform.

Основные компоненты:
- B3Client: Главный клиент для работы с API
- F(): Функция для построения сложных запросов

Basic Example:
    from b3sdk import B3Client
    from b3sdk.exceptions import ResourceNotFoundError
    
    client = B3Client("https://api.big3.ru", "your_token")
    territories = client.dataset("territories")
    
    try:
        territory = territories.get(123)
    except ResourceNotFoundError:
        print("Territory not found")
    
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

# Исключения импортируются только из b3sdk.exceptions
# from b3sdk.exceptions import ValidationError, ResourceNotFoundError, ...

# Публичный API согласно ADR-028
# Самые частые экспорты в корневом модуле
__all__ = [
    # Основные классы (90% случаев использования)
    'B3Client',
    'F',
]

# Метаинформация
__version__ = "0.1.dev1"
__author__ = "Нестеренко Михаил Васильевич"


def __dir__():
    """Возвращает список доступных атрибутов для автокомплита в IDE."""
    return __all__
