"""
Публичный API для работы с датасетами B3SDK.

Этот модуль предоставляет основные компоненты для работы с датасетами:
- F(): Функция для построения выражений фильтрации
- DatasetRepository: Основной класс для работы с датасетами

Примеры использования:
    from b3sdk.datasets import F, DatasetRepository
    
    # F выражения для фильтров
    territories.filter(F("population") > 1000000)
    territories.filter(F("name__icontains") == "москв")
    
    # Сложные условия
    results = territories.filter(
        (F("type") == "city") & (F("population") > 500000)
    ).only("id", "name").execute()

Заметка по архитектуре:
- Q объекты были удалены из-за несовместимости с универсальным эндпоинтом
- Используйте filter() с __in lookups для OR логики
- Count, Sum и другие агрегатные функции будут добавлены в будущих версиях
"""

# Экспорт F функции для построения запросов
from b3sdk._core.field_function import F

# Экспорт DatasetRepository - основного класса для работы с датасетами
from b3sdk._core.dataset_service import DatasetRepository, DataValidationResult

# TODO (2025-01): Добавить Count, Sum, Avg, Max, Min когда будут реализованы
# from b3sdk._core.aggregates import Count, Sum, Avg, Max, Min

__all__ = [
    'F',
    'DatasetRepository',
    'DataValidationResult',
    # Будущие экспорты:
    # 'Count',
    # 'Sum', 
    # 'Avg',
    # 'Max',
    # 'Min',
]

# Обратная совместимость для старого имени
ValidationResult = DataValidationResult