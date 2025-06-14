"""
Базовый класс для сценарных тестов.

Предоставляет настройку окружения и helper методы.
"""
import unittest
import tempfile
import shutil
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from tests.constants import TestDatasets


class BaseScenarioTest(unittest.TestCase):
    """Базовый класс для сценарных тестов."""
    
    def setUp(self):
        """Подготовка окружения для сценариев."""
        # Создаем временную директорию для схем
        self.temp_dir = tempfile.mkdtemp()
        self.schemas_dir = Path(self.temp_dir) / "datasets"
        self.schemas_dir.mkdir()
        
        # Копируем реальные схемы
        self._copy_real_schemas()
        
        # Настраиваем окружение
        os.environ['B3SDK_DATASET_PATHS'] = str(self.schemas_dir)
        os.environ['B3SDK_USE_MOCK_TRANSPORT'] = 'true'
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
        
        # Создаем клиент (с mock transport для сценариев)
        self.client = B3Client(
            base_url="https://app.test.big3.ru",
            token="test_token"
        )
        
    def tearDown(self):
        """Очистка после тестов."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        DatasetRegistry.clear_cache()
        # Восстанавливаем окружение
        if 'B3SDK_DATASET_PATHS' in os.environ:
            del os.environ['B3SDK_DATASET_PATHS']
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
        
    def _copy_real_schemas(self):
        """Копировать реальные схемы в тестовую директорию."""
        # Путь к реальным схемам
        real_schemas_dir = Path(__file__).parent.parent / "datasets"
        
        if real_schemas_dir.exists():
            # Копируем все файлы схем
            for schema_file in real_schemas_dir.glob("*_dataset.json"):
                shutil.copy(schema_file, self.schemas_dir)
                
            # Если схем не нашлось, создаем минимальные
            if not list(self.schemas_dir.glob("*.json")):
                self._create_minimal_test_schemas()
        else:
            # Если реальных схем нет, создаем минимальные тестовые
            self._create_minimal_test_schemas()
    
    def _create_minimal_test_schemas(self):
        """Создать минимальные схемы для тестирования."""
        # Минимальная схема waste_site
        waste_site_schema = {
            "model": TestDatasets.WASTE_SITE.value,
            "datasets": [{
                "code": TestDatasets.WASTE_SITE.value,
                "name": "МНО (места накопления отходов)",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int", "required": False},
                    {"code": "address", "name": "Адрес", "type": "text", "required": True},
                    {"code": "category", "name": "Категория", "type": "enum", "required": True,
                     "enum_values": ["1", "2", "3", "4", "5"]},
                    {"code": "lat", "name": "Широта", "type": "float", "required": False},
                    {"code": "lon", "name": "Долгота", "type": "float", "required": False},
                    {"code": "container_quantity", "name": "Количество контейнеров", "type": "int", "required": False},
                    {"code": "waste_volume", "name": "Объем отходов", "type": "float", "required": False},
                    {"code": "is_deleted", "name": "Удален", "type": "bool", "required": False}
                ]
            }]
        }
        
        # Минимальная схема participant
        participant_schema = {
            "model": TestDatasets.PARTICIPANTS.value,
            "datasets": [{
                "code": TestDatasets.PARTICIPANTS.value,
                "name": "Участники",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int", "required": False},
                    {"code": "name", "name": "Наименование", "type": "text", "required": True},
                    {"code": "short_name", "name": "Краткое наименование", "type": "text", "required": False},
                    {"code": "inn", "name": "ИНН", "type": "text", "required": True},
                    {"code": "kpp", "name": "КПП", "type": "text", "required": False},
                    {"code": "ownership_mode", "name": "ОПФ", "type": "enum", "required": True,
                     "enum_values": ["ООО", "ИП", "АО", "ПАО"]},
                    {"code": "is_active", "name": "Активен", "type": "bool", "required": False},
                    {"code": "is_resident", "name": "Резидент", "type": "bool", "required": False},
                    {"code": "registration_date", "name": "Дата регистрации", "type": "date", "required": False},
                    {"code": "comment", "name": "Комментарий", "type": "text", "required": False}
                ]
            }]
        }
        
        # Схема employees для тестов
        employees_schema = {
            "model": TestDatasets.EMPLOYEES.value,
            "datasets": [{
                "code": TestDatasets.EMPLOYEES.value,
                "name": "Сотрудники",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int", "required": False},
                    {"code": "name", "name": "ФИО", "type": "text", "required": True},
                    {"code": "email", "name": "Email", "type": "text", "required": True},
                    {"code": "department", "name": "Отдел", "type": "text", "required": False},
                    {"code": "is_active", "name": "Активен", "type": "bool", "required": False}
                ]
            }]
        }
        
        # Сохраняем схемы
        for name, schema in [
            ("waste_sites_dataset.json", waste_site_schema),
            ("participant_dataset.json", participant_schema),
            ("employees_dataset.json", employees_schema)
        ]:
            with open(self.schemas_dir / name, 'w', encoding='utf-8') as f:
                json.dump(schema, f, ensure_ascii=False, indent=2)
    
    def assert_schema_compliance(self, data: Dict[str, Any], dataset_code: str):
        """
        Проверить соответствие данных схеме.
        
        Args:
            data: Данные для проверки
            dataset_code: Код датасета
        """
        schema = DatasetRegistry.get_schema(dataset_code)
        self.assertIsNotNone(schema, f"Схема {dataset_code} не найдена")
        
        # Проверяем обязательные поля
        required_fields = {field.code for field in schema.get_fields() if field.required}
        data_fields = set(data.keys())
        
        missing_fields = required_fields - data_fields
        self.assertEqual(len(missing_fields), 0, 
                        f"Отсутствуют обязательные поля: {missing_fields}")
        
        # Проверяем типы полей
        for field in schema.get_fields():
            if field.code in data:
                value = data[field.code]
                if value is not None:
                    # Базовая проверка типов
                    if field.field_type == "int":
                        self.assertIsInstance(value, int, 
                                            f"Поле {field.code} должно быть int")
                    elif field.field_type == "float":
                        self.assertIsInstance(value, (int, float), 
                                            f"Поле {field.code} должно быть float")
                    elif field.field_type == "bool":
                        self.assertIsInstance(value, bool, 
                                            f"Поле {field.code} должно быть bool")
                    elif field.field_type == "text":
                        self.assertIsInstance(value, str, 
                                            f"Поле {field.code} должно быть str")
    
    def get_test_dataset(self, dataset_code: str):
        """
        Получить датасет для тестирования.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            DatasetRepository
        """
        try:
            return self.client.dataset(dataset_code=dataset_code)
        except Exception as e:
            self.skipTest(f"Не удалось получить датасет {dataset_code}: {e}")
    
    def create_test_data(self, dataset_code: str, **overrides) -> Dict[str, Any]:
        """
        Создать тестовые данные по схеме.
        
        Args:
            dataset_code: Код датасета
            **overrides: Поля для переопределения
            
        Returns:
            Тестовые данные
        """
        # Базовые данные для известных датасетов
        base_data = {
            TestDatasets.PARTICIPANTS.value: {
                "name": "ООО Тестовая компания",
                "inn": "1234567890",
                "kpp": "123456789",
                "ownership_mode": "ООО",
                "is_active": True
            },
            TestDatasets.WASTE_SITE.value: {
                "address": "г. Москва, ул. Тестовая, д. 1",
                "category": "2",
                "lat": 55.7558,
                "lon": 37.6173,
                "container_quantity": 3,
                "waste_volume": 15.5
            },
            TestDatasets.EMPLOYEES.value: {
                "name": "Иванов Иван Иванович",
                "email": "ivanov@test.ru",
                "department": "IT",
                "is_active": True
            }
        }
        
        # Получаем базовые данные или создаем пустые
        data = base_data.get(dataset_code, {}).copy()
        
        # Применяем переопределения
        data.update(overrides)
        
        return data