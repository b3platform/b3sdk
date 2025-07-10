"""
Тесты ETL сценариев с валидацией данных.

Архитектурное решение:
- Выделено из test_dataset_discovery.py для разделения ответственности
- Каждый тест < 30 строк для соответствия TDD
- Минималистичный подход: все helpers встроены локально
"""
import unittest
import json
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from typing import List, Dict, Any

from tests import test_context
from tests.scenarios.base import BaseScenarioTest
from b3sdk._types.exceptions import DatasetFieldValidationError
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk import B3Client


@test_context(
    purpose="Тестирует ETL сценарии валидации данных с обработкой ошибок",
    covers=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk.client.B3Client"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "validation", "crud", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики валидации данных в ETL или алгоритмов обработки ошибок",
        "when_to_delete": "Если ETL валидация перенесена на уровень API или отказались от сценарного тестирования",
        "when_to_add": "При добавлении новых типов валидационных ошибок или сложных ETL сценариев",
        "common_failures": "Изменение структуры исключений валидации, изменение API схем",
        "edge_cases": "Пустые батчи, смешанные валидные/невалидные данные, различные типы ошибок полей"
    }
)
class TestETLDataValidation(BaseScenarioTest):
    """Тесты валидации данных в ETL процессах."""
    
    @contextmanager
    def _isolated_schemas(self, schema_dir):
        """Простой helper для изоляции схем в тестах."""
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[schema_dir]):
            DatasetRegistry.clear_cache()
            yield B3Client.from_token("https://app.test.big3.ru", "test_token")
    
    def setUp(self):
        """Подготовка схемы real_estate для ETL тестов."""
        super().setUp()
        
        # Создаем схему напрямую через dict
        self.real_estate_schema = {
            "model": "real_estate",
            "datasets": [{
                "code": "real_estate",
                "name": "Объекты недвижимости",
                "attributes": [
                    {"code": "address", "name": "Адрес", "type": "text", "required": True},
                    {"code": "area", "name": "Площадь", "type": "float", "required": True},
                    {"code": "rooms", "name": "Комнат", "type": "int"},
                    {"code": "price", "name": "Цена", "type": "float", "required": True},
                    {"code": "type", "name": "Тип", "type": "enum", 
                     "enum_values": ["apartment", "house", "studio"]}
                ]
            }]
        }
        
        # Сохраняем схему
        with open(self.schemas_dir / "real_estate_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(self.real_estate_schema, f)
    
    def _create_test_data_batch(self, valid_count=3, invalid_count=2):
        """Создать батч тестовых данных для real estate."""
        data = []
        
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
            {"address": "ул. Типовая", "area": 50, "type": "unknown"},  # invalid enum + missing price
        ]
        
        for i in range(invalid_count):
            data.append(invalid_variants[i % len(invalid_variants)])
        
        return data
    
    def test_etl_validates_each_record(self):
        """ETL процесс валидирует каждую запись отдельно."""
        # Given: Батч данных разного качества
        test_data = self._create_test_data_batch(valid_count=3, invalid_count=2)
        
        # When: Валидируем каждую запись
        with self._isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            schema = real_estate.get_schema()
            
            valid_count = sum(
                1 for record in test_data 
                if self._try_validate(schema, record)
            )
        
        # Then: Правильное количество валидных записей
        self.assertEqual(valid_count, 3)
    
    def test_etl_collects_validation_errors(self):
        """ETL собирает детальную информацию об ошибках."""
        # Given: Данные с известными ошибками
        invalid_data = [
            {"address": "ул. Тестовая", "area": "большая", "price": 1000000},
            {"address": "", "area": 30, "price": 2000000},
        ]
        
        # When: Обрабатываем с отслеживанием ошибок
        with self._isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            errors = self._collect_validation_errors(real_estate, invalid_data)
        
        # Then: Собраны все ошибки с деталями
        self.assertEqual(len(errors), 2)
        self.assertTrue(all(e["field"] for e in errors))
        self.assertTrue(all(e["error"] for e in errors))
    
    def test_etl_identifies_specific_field_errors(self):
        """ETL правильно идентифицирует поля с ошибками."""
        # Given: Данные с разными типами ошибок
        test_data = [
            {"address": "Адрес", "area": "текст", "price": 100},  # area wrong type
            {"area": 50, "price": 200},  # missing address
        ]
        
        # When: Собираем ошибки
        with self._isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            errors = self._collect_validation_errors(real_estate, test_data)
        
        # Then: Правильно определены проблемные поля
        error_fields = {e["field"] for e in errors}
        self.assertEqual(error_fields, {"area", "address"})
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_etl_provides_helpful_error_messages(self):
        """ETL предоставляет понятные сообщения об ошибках."""
        # Given: Запись с невалидным enum
        invalid_record = {
            "address": "ул. Тестовая",
            "area": 50,
            "price": 1000000,
            "type": "cottage"  # не в списке разрешенных
        }
        
        # When/Then: Проверяем сообщение об ошибке
        with self._isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                real_estate.create(invalid_record)
            
            self.assertEqual(ctx.exception.field_name, "type")
            self.assertIn("must be one of", ctx.exception.message)
    
    def test_etl_handles_empty_batches(self):
        """ETL корректно обрабатывает пустые батчи."""
        # Given: Пустой батч
        empty_batch = []
        
        # When: Обрабатываем
        with self._isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            errors = self._collect_validation_errors(real_estate, empty_batch)
        
        # Then: Нет ошибок
        self.assertEqual(len(errors), 0)
    
    # Helper методы (короткие и сфокусированные)
    
    def _try_validate(self, schema, record):
        """Попытаться валидировать запись."""
        try:
            schema.validate_data(record)
            return True
        except DatasetFieldValidationError:
            return False
    
    def _collect_validation_errors(self, dataset, records):
        """Собрать ошибки валидации для батча записей."""
        errors = []
        schema = dataset.get_schema()
        
        for i, record in enumerate(records):
            try:
                schema.validate_data(record)
            except DatasetFieldValidationError as e:
                errors.append({
                    "index": i,
                    "field": e.field_name,
                    "error": str(e.message),
                    "value": getattr(e, 'value', None)
                })
        
        return errors


@test_context(
    purpose="Тестирует трансформацию данных из внешних источников в ETL процессах",
    covers=["tests.scenarios.test_dataset_etl"],  # Добавил ссылку на сам модуль
    depends_on=[
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении алгоритмов трансформации данных или маппинга полей",
        "when_to_delete": "Если трансформация данных перенесена в отдельный сервис или модуль",
        "when_to_add": "При поддержке новых форматов источников данных или новых правил трансформации",
        "common_failures": "Изменение имен полей в источниках, изменение типов данных",
        "edge_cases": "Отсутствующие обязательные поля, некорректные типы данных, пустые значения"
    }
)
class TestETLDataTransformation(BaseScenarioTest):
    """Тесты трансформации данных из внешних источников."""
    
    def test_transform_csv_field_names(self):
        """Маппинг имен полей из CSV в API формат."""
        # Given: CSV данные с другими именами полей
        csv_row = {
            'location': 'г. Москва, ул. Ленина, д. 1',
            'square_meters': '45.5',
            'room_count': '2',
            'cost': '5000000',
            'property_type': 'apartment'
        }
        
        # When: Трансформируем
        field_mapping = {
            'location': 'address',
            'square_meters': 'area',
            'room_count': 'rooms',
            'cost': 'price',
            'property_type': 'type'
        }
        
        api_data = {
            field_mapping.get(k, k): float(v) if k in ['square_meters', 'cost'] 
                                     else int(v) if k == 'room_count'
                                     else v
            for k, v in csv_row.items()
        }
        
        # Then: Правильная трансформация
        self.assertEqual(api_data['address'], 'г. Москва, ул. Ленина, д. 1')
        self.assertEqual(api_data['area'], 45.5)
        self.assertEqual(api_data['rooms'], 2)
        self.assertEqual(api_data['price'], 5000000.0)
    
    def test_transform_handles_missing_optional_fields(self):
        """Трансформация корректно обрабатывает отсутствующие необязательные поля."""
        # Given: Минимальные данные
        minimal_csv = {
            'location': 'ул. Тестовая',
            'square_meters': '30',
            'cost': '2000000'
        }
        
        # When: Трансформируем с дефолтами
        api_data = {
            'address': minimal_csv['location'],
            'area': float(minimal_csv['square_meters']),
            'price': float(minimal_csv['cost']),
            'type': 'apartment'  # дефолтное значение
        }
        
        # Then: Все обязательные поля заполнены
        required_fields = ['address', 'area', 'price']
        for field in required_fields:
            self.assertIn(field, api_data)
            self.assertIsNotNone(api_data[field])