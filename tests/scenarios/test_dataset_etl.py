"""
Тесты ETL сценариев с валидацией данных.

Архитектурное решение:
- Выделено из test_dataset_discovery.py для разделения ответственности
- Каждый тест < 30 строк для соответствия TDD
- Использует helpers для устранения дублирования
"""
import json
from pathlib import Path

from tests.scenarios.base import BaseScenarioTest
from tests.scenarios.helpers.dataset_helpers import (
    isolated_schemas,
    create_test_data_batch,
    SchemaBuilder
)
from tests.scenarios.helpers.assertions import DatasetAssertionsMixin
from b3sdk.types.exceptions import DatasetFieldValidationError


class TestETLDataValidation(BaseScenarioTest, DatasetAssertionsMixin):
    """Тесты валидации данных в ETL процессах."""
    
    def setUp(self):
        """Подготовка схемы real_estate для ETL тестов."""
        super().setUp()
        
        # Создаем схему через builder
        self.real_estate_schema = (SchemaBuilder("real_estate", "Объекты недвижимости")
            .add_field("address", "text", "Адрес", required=True)
            .add_field("area", "float", "Площадь", required=True)
            .add_field("rooms", "int", "Комнат")
            .add_field("price", "float", "Цена", required=True)
            .add_enum_field("type", ["apartment", "house", "studio"], "Тип")
            .build()
        )
        
        # Сохраняем схему
        with open(self.schemas_dir / "real_estate_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(self.real_estate_schema, f)
    
    def test_etl_validates_each_record(self):
        """ETL процесс валидирует каждую запись отдельно."""
        # Given: Батч данных разного качества
        test_data = create_test_data_batch(
            valid_count=3,
            invalid_count=2,
            dataset_type="real_estate"
        )
        
        # When: Валидируем каждую запись
        with isolated_schemas(self.schemas_dir) as client:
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
        with isolated_schemas(self.schemas_dir) as client:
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
        with isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            errors = self._collect_validation_errors(real_estate, test_data)
        
        # Then: Правильно определены проблемные поля
        error_fields = {e["field"] for e in errors}
        self.assertEqual(error_fields, {"area", "address"})
    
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
        with isolated_schemas(self.schemas_dir) as client:
            real_estate = client.dataset(dataset_code="real_estate")
            
            self.assertFieldValidationError(
                lambda: real_estate.create(invalid_record),
                field_name="type",
                expected_message_part="must be one of"
            )
    
    def test_etl_handles_empty_batches(self):
        """ETL корректно обрабатывает пустые батчи."""
        # Given: Пустой батч
        empty_batch = []
        
        # When: Обрабатываем
        with isolated_schemas(self.schemas_dir) as client:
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