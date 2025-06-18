"""
Fluent Query API для B3SDK.

Предоставляет публичный интерфейс для построения запросов с использованием
fluent interface и Django-friendly синтаксиса.

Включает:
- F() функцию для создания field expressions
- Специализированные исключения для обработки ошибок

ВАЖНО: Q объекты были удалены из-за несовместимости с универсальным эндпоинтом.
Используйте filter() с __in lookups для OR логики.

Примеры использования:
    from b3sdk import B3Client, F
    from b3sdk.api.query import FieldError, QueryError
    
    # F выражения для фильтров
    territories.filter(F("population") > 1000000)
    
    # Вместо Q объектов используйте __in
    territories.filter(name__in=["Москва", "Санкт-Петербург"])
    
    # Обработка ошибок
    try:
        results = territories.filter(F("invalid_field") == "value").execute()
    except FieldError as e:
        print(f"Field '{e.field}' not found. Available: {e.available_fields}")
    except QueryError as e:
        print(f"Query error: {e.message}")
"""
from typing import List, Dict, Any, Union
from b3sdk.core.query_builder import F as _F, FieldExpression, FilterExpression, LogicalExpression
from b3sdk.types.exceptions import B3SDKException


class FieldError(B3SDKException):
    """
    Ошибка обращения к несуществующему полю в запросе.
    
    Возникает когда в фильтре используется поле, которого нет в датасете.
    """
    
    def __init__(self, field: str, available_fields: List[str]):
        """
        Инициализация ошибки поля.
        
        Args:
            field: Имя несуществующего поля
            available_fields: Список доступных полей в датасете
        """
        self.field = field
        self.available_fields = available_fields
        super().__init__(f"Field '{field}' does not exist in dataset")


class QueryError(B3SDKException):
    """
    Ошибка в построении или выполнении запроса.
    
    Возникает при синтаксических ошибках в filter_expression или других проблемах запроса.
    """
    
    def __init__(self, message: str, problematic_expression: str = ""):
        """
        Инициализация ошибки запроса.
        
        Args:
            message: Описание ошибки
            problematic_expression: Проблемное выражение фильтра (если доступно)
        """
        self.message = message
        self.problematic_expression = problematic_expression
        super().__init__(message)


# Публичный экспорт F() функции
def F(field_name: str) -> FieldExpression:
    """
    Создаёт Field Expression для Fluent Query API.
    
    F-объекты являются ключевым элементом Fluent Query API, позволяя создавать
    динамические выражения с полями, используя Django-friendly синтаксис.
    
    Args:
        field_name: Имя поля для создания выражения
        
    Returns:
        FieldExpression объект для построения фильтров
        
    Examples:
        # Простые фильтры
        F("status") == "active"
        F("population") > 1000000
        
        # Сложные условия с логическими операторами  
        (F("type") == "city") & (F("population") > 500000)
        (F("is_capital") == True) | (F("population") > 5000000)
        
        # Специальные операторы
        F("name").icontains("москв")           # case-insensitive поиск
        F("tags").contains(["megapolis"])       # содержит элемент
        F("region_code").in_(["77", "50"])     # IN оператор
        F("deleted_at").isnull()               # IS NULL проверка
        
        # Использование в запросах
        from b3sdk import B3Client, F
        
        client = B3Client("https://api.big3.ru", "token")
        territories = client.dataset("territories")
        
        # Простой фильтр
        big_cities = territories.filter(F("population") > 1000000)
        
        # Цепочка фильтров с сортировкой
        results = territories \\
            .filter(F("type") == "city") \\
            .filter(F("population") > 500000) \\
            .only("id", "name", "population") \\
            .order_by("-population") \\
            .limit(10) \\
            .execute()
        
        # Сложные логические условия
        results = territories.filter(
            ((F("type") == "city") & (F("population") > 500000)) |
            (F("is_capital") == True)
        ).execute()
    """
    return _F(field_name)
