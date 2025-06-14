"""
Helper методы для упрощения работы с датасетами в тестах.

Архитектурное решение:
- Выносим повторяющийся код в отдельный модуль  
- Причина: DRY принцип, улучшение читаемости
- Migration path: при росте helpers > 200 строк - разбить по категориям
"""
import json
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Any, List, Optional
from unittest.mock import patch

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry


@contextmanager
def isolated_schemas(schema_dir: Path, clear_cache: bool = True):
    """
    Context manager для работы с изолированными схемами.
    
    Архитектурное решение:
    - Изолирует схемы для каждого теста
    - Автоматически очищает кеш
    - Возвращает готовый клиент
    
    Example:
        with isolated_schemas(temp_dir) as client:
            datasets = client.discover_datasets()
            assert len(datasets) == 0
    """
    with patch.object(DatasetRegistry, '_get_search_paths', return_value=[schema_dir]):
        if clear_cache:
            DatasetRegistry.clear_cache()
        
        client = B3Client.from_token("https://app.test.big3.ru", "test_token")
        
        try:
            yield client
        finally:
            if clear_cache:
                DatasetRegistry.clear_cache()


def create_simple_schema(
    code: str,
    fields: List[Dict[str, Any]],
    name: Optional[str] = None,
    statuses: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Создать минимальную схему для тестов.
    
    Args:
        code: Код датасета и модели
        fields: Список полей (атрибутов)
        name: Название датасета (по умолчанию "Test {code}")
        statuses: Список статусов (опционально)
    
    Returns:
        Словарь схемы в формате Big3
    
    Example:
        schema = create_simple_schema("users", [
            {"code": "name", "name": "Имя", "type": "text", "required": True},
            {"code": "email", "name": "Email", "type": "text", "required": True}
        ])
    """
    schema = {
        "model": code,
        "datasets": [{
            "code": code,
            "name": name or f"Test {code}",
            "attributes": fields
        }]
    }
    
    if statuses:
        schema["statuses"] = statuses
    
    return schema


def save_schema(schema: Dict[str, Any], directory: Path, filename: Optional[str] = None):
    """
    Сохранить схему в файл.
    
    Args:
        schema: Схема для сохранения
        directory: Директория для сохранения
        filename: Имя файла (по умолчанию "{code}_dataset.json")
    """
    if not filename:
        code = schema["datasets"][0]["code"]
        filename = f"{code}_dataset.json"
    
    filepath = directory / filename
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(schema, f, ensure_ascii=False, indent=2)


def create_test_data_batch(
    valid_count: int = 3,
    invalid_count: int = 2,
    dataset_type: str = "generic"
) -> List[Dict[str, Any]]:
    """
    Создать батч тестовых данных с заданным соотношением валидных/невалидных.
    
    Args:
        valid_count: Количество валидных записей
        invalid_count: Количество невалидных записей
        dataset_type: Тип датасета для специфичных данных
    
    Returns:
        Список тестовых записей
    """
    data = []
    
    if dataset_type == "real_estate":
        # Валидные записи
        for i in range(valid_count):
            data.append({
                "address": f"ул. Тестовая, д. {i+1}",
                "area": 40.0 + i * 10,
                "rooms": i + 1,
                "price": 3000000 + i * 1000000,
                "type": ["apartment", "house", "studio"][i % 3]
            })
        
        # Невалидные записи
        invalid_variants = [
            {"address": "ул. Невалидная", "area": "большая", "price": 1000000},  # wrong type
            {"address": "", "area": 30, "price": 2000000},  # empty required field
            {"address": "ул. Типовая", "area": 50, "type": "unknown"},  # invalid enum
        ]
        
        for i in range(invalid_count):
            data.append(invalid_variants[i % len(invalid_variants)])
    
    else:
        # Генерический датасет
        for i in range(valid_count):
            data.append({
                "name": f"Valid Item {i+1}",
                "value": i + 1,
                "is_active": True
            })
        
        for i in range(invalid_count):
            data.append({
                "name": None if i == 0 else "",  # missing/empty required
                "value": "not a number" if i == 1 else None
            })
    
    return data


class SchemaBuilder:
    """
    Builder для пошагового создания схем.
    
    Архитектурное решение:
    - Fluent interface для читаемости
    - Валидация на этапе build()
    - Дефолтные значения для упрощения
    
    Example:
        schema = (SchemaBuilder("products")
                 .add_field("name", "text", required=True)
                 .add_field("price", "float", required=True)
                 .add_enum_field("category", ["food", "electronics"])
                 .build())
    """
    
    def __init__(self, code: str, name: Optional[str] = None):
        """Инициализация builder'а."""
        self.code = code
        self.name = name or f"Test {code}"
        self.fields = []
        self.statuses = []
    
    def add_field(
        self,
        code: str,
        field_type: str,
        name: Optional[str] = None,
        required: bool = False,
        **kwargs
    ) -> 'SchemaBuilder':
        """Добавить обычное поле."""
        field = {
            "code": code,
            "name": name or code.replace("_", " ").title(),
            "type": field_type,
            "required": required
        }
        field.update(kwargs)
        self.fields.append(field)
        return self
    
    def add_enum_field(
        self,
        code: str,
        values: List[str],
        name: Optional[str] = None,
        required: bool = False
    ) -> 'SchemaBuilder':
        """Добавить enum поле."""
        return self.add_field(
            code, "enum", name, required,
            enum_values=values
        )
    
    def add_status(self, code: str, name: str, color: str = "default") -> 'SchemaBuilder':
        """Добавить статус."""
        self.statuses.append({
            "code": code,
            "name": name,
            "color": color
        })
        return self
    
    def build(self) -> Dict[str, Any]:
        """Построить финальную схему."""
        if not self.fields:
            raise ValueError("Schema must have at least one field")
        
        return create_simple_schema(
            self.code,
            self.fields,
            self.name,
            self.statuses if self.statuses else None
        )