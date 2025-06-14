"""
Константы для тестирования B3SDK.

Архитектурное решение:
- Централизованное хранение всех названий датасетов
- Причина: избежать захардкоженных строк в тестах
- Migration path: при добавлении новых датасетов - добавить сюда

Example:
    from tests.constants import TestDatasets
    
    # Вместо захардкоженной строки:
    # dataset = client.dataset("waste_site")
    
    # Используем константу:
    dataset = client.dataset(TestDatasets.WASTE_SITE)
"""
from enum import Enum
from typing import Final


class TestDatasets(str, Enum):
    """Названия датасетов для тестирования."""
    
    # Реальные датасеты из tests/datasets/
    WASTE_SITE = "waste_site"
    PARTICIPANT = "participant"
    PARTICIPANTS = "participants"  # альтернативное название
    TYPE_COMPANY = "type_company"
    EMPLOYEES = "employees"
    REGIONS = "regions"
    BOROUGHS = "boroughs"
    OKVED = "okved"
    
    # Служебные датасеты
    FEDERAL_SUBJECTS = "federal_subjects"
    DISTRICTS = "districts"
    DOC_STATUSES = "doc_statuses"
    USERS = "users"
    
    # Тестовые датасеты (для unit-тестов)
    TEST_MODEL = "test_model"
    TEST_DATASET = "test_dataset"
    TEST_VALIDATION = "test_validation"
    NONEXISTENT = "nonexistent"  # для тестов с несуществующими датасетами
    
    # Legacy названия (deprecated)
    TERRITORIES = "territories"  # использовать REGIONS
    PRODUCTS = "products"  # нет в реальных схемах
    DOCITEM = "docitem"  # значение по умолчанию


# Пути к схемам
SCHEMA_PATHS: Final = {
    "PARTICIPANT": "tests/datasets/participant_dataset.json",
    "WASTE_SITE": "tests/datasets/waste_sites_dataset.json"
}


# Deprecated предупреждения
DEPRECATED_DATASETS: Final = {
    "territories": "Используйте TestDatasets.REGIONS вместо 'territories'",
    "products": "Dataset 'products' не существует в реальных схемах",
    "docitem": "Используйте явное указание dataset_code вместо значения по умолчанию"
}