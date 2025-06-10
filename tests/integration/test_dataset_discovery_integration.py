"""
Integration тесты для системы Dataset Discovery.

Тестируем полные сценарии:
- Обнаружение схем через B3Client
- Автоматическая загрузка схем при обращении к датасету
- Валидация данных при create/update операциях
- Работа с реальными схемами из demo/data/
"""
import unittest
import tempfile
import shutil
import json
from pathlib import Path
from unittest.mock import patch

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.core.dataset_service import DatasetRepository
from b3sdk.types.exceptions import (
    SchemaDiscoveryError, 
    SchemaNotFoundError, 
    DatasetFieldValidationError
)

from tests.integration.base_integration_test import BaseIntegrationTest


class TestDatasetDiscoveryIntegration(BaseIntegrationTest):
    """Интеграционные тесты для Dataset Discovery."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        
        # Создаем временную директорию для схем
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Очищаем кеш перед каждым тестом
        DatasetRegistry.clear_cache()
        
        # Создаем клиента в mock режиме с токеном
        # from_token не пытается получить токен, что нужно для тестов
        self.client = B3Client.from_token(
            base_url="https://app.test.big3.ru",
            token="test_token_for_mock"
        )
    
    def tearDown(self):
        """Очистка после тестов."""
        super().tearDown()
        
        # Удаляем временную директорию
        shutil.rmtree(self.test_dir)
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
    
    def create_waste_site_schema(self):
        """Создает реальную схему waste_site для тестов."""
        schema = {
            "model": "waste_site",
            "datasets": [{
                "code": "waste_site",
                "name": "МНО (места накопления отходов)",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "address",
                        "name": "Адрес",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "category",
                        "name": "Категория МНО",
                        "type": "enum",
                        "enum_values": ["1", "2", "3", "4", "5"]
                    },
                    {
                        "code": "lat",
                        "name": "Широта",
                        "type": "float"
                    },
                    {
                        "code": "lon",
                        "name": "Долгота",  
                        "type": "float"
                    },
                    {
                        "code": "borough_id",
                        "name": "ID муниципалитета",
                        "type": "int"
                    }
                ]
            }]
        }
        
        schema_path = self.datasets_dir / "waste_site_dataset.json"
        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False, indent=2)
    
    def test_discover_datasets_with_client(self):
        """Тест обнаружения датасетов через клиент."""
        # Подменяем пути поиска
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            # Без схем - возвращается пустой словарь
            schemas = self.client.discover_datasets()
            self.assertEqual(schemas, {})
            
            # Создаем схему
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            # Теперь должна найтись
            schemas = self.client.discover_datasets()
            self.assertEqual(len(schemas), 1)
            self.assertIn("waste_site", schemas)
            
            # Проверяем тип результата
            waste_schema = schemas["waste_site"]
            self.assertEqual(waste_schema.model_code, "waste_site")
            self.assertEqual(waste_schema.dataset_name, "МНО (места накопления отходов)")
    
    def test_dataset_auto_load_schema(self):
        """Тест автоматической загрузки схемы при получении датасета."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            # Без схемы - ошибка
            with self.assertRaises(SchemaNotFoundError) as ctx:
                self.client.dataset("waste_site")
            
            self.assertEqual(ctx.exception.dataset_code, "waste_site")
            
            # Создаем схему
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            # Теперь должно работать
            dataset = self.client.dataset("waste_site")
            self.assertIsInstance(dataset, DatasetRepository)
            
            # Проверяем что схема загрузилась
            schema = dataset.get_schema()
            self.assertIsNotNone(schema)
            self.assertEqual(schema.dataset_code, "waste_site")
    
    def test_validation_on_create(self):
        """Тест валидации при создании объекта."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            dataset = self.client.dataset("waste_site")
            
            # Попытка создать без обязательного поля
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                dataset.create({
                    "category": "1",
                    "lat": 55.7558
                })
            
            error = ctx.exception
            self.assertEqual(error.field_name, "address")
            self.assertIn("Required field", error.message)
            self.assertIn("Адрес", error.message)
            
            # Попытка создать с невалидным типом
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                dataset.create({
                    "address": "ул. Ленина, 1",
                    "lat": "не число"  # Должно быть float
                })
            
            error = ctx.exception
            self.assertEqual(error.field_name, "lat")
            self.assertIn("expects type 'float'", error.message)
            self.assertIn("got 'str'", error.message)
            
            # Попытка создать с невалидным enum
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                dataset.create({
                    "address": "ул. Ленина, 1",
                    "category": "10"  # Не в списке допустимых
                })
            
            error = ctx.exception
            self.assertEqual(error.field_name, "category")
            self.assertIn("must be one of", error.message)
            self.assertIn("['1', '2', '3', '4', '5']", error.message)
    
    def test_validation_on_update(self):
        """Тест частичной валидации при обновлении."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            dataset = self.client.dataset("waste_site")
            
            # Mock транспорт должен вернуть id
            # Сначала создаем валидный объект
            obj = dataset.create({
                "address": "ул. Ленина, 1",
                "category": "3"
            })
            # Mock транспорт возвращает объект с id
            obj_id = obj.get("id", 1)  # Используем 1 как дефолт
            
            # Update без обязательного поля - OK для partial
            # Mock транспорт может не возвращать все поля, главное что нет ошибки
            updated = dataset.update(obj_id, {
                "category": "4"
            })
            # Проверяем что update вернул объект (не упал с ошибкой)
            self.assertIsInstance(updated, dict)
            
            # Update с невалидным значением - ошибка
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                dataset.update(obj_id, {
                    "category": "invalid"
                })
            
            error = ctx.exception
            self.assertEqual(error.field_name, "category")
            self.assertEqual(error.value, "invalid")
    
    def test_schema_info_access(self):
        """Тест доступа к информации о схеме."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            dataset = self.client.dataset("waste_site")
            schema = dataset.get_schema()
            
            # Проверяем метаданные
            self.assertEqual(schema.dataset_name, "МНО (места накопления отходов)")
            self.assertEqual(schema.model_code, "waste_site")
            self.assertEqual(schema.dataset_code, "waste_site")
            
            # Проверяем поля
            fields = schema.get_fields()
            self.assertEqual(len(fields), 6)
            
            # Находим обязательное поле
            address_field = next(f for f in fields if f.code == "address")
            self.assertTrue(address_field.required)
            self.assertEqual(address_field.name, "Адрес")
            self.assertEqual(address_field.type_string, "text")
            
            # Находим enum поле
            category_field = next(f for f in fields if f.code == "category")
            self.assertEqual(category_field.type_string, "enum")
            self.assertEqual(
                category_field.metadata["enum_values"],
                ["1", "2", "3", "4", "5"]
            )
    
    def test_multiple_schemas_discovery(self):
        """Тест обнаружения нескольких схем."""
        # Создаем схему участников
        participant_schema = {
            "model": "participant",
            "datasets": [{
                "code": "participant",
                "name": "Участники",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "name",
                        "name": "ФИО",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "email",
                        "name": "Email",
                        "type": "text"
                    },
                    {
                        "code": "is_active",
                        "name": "Активен",
                        "type": "bool"
                    }
                ]
            }]
        }
        
        with open(self.datasets_dir / "participant_dataset.json", 'w') as f:
            json.dump(participant_schema, f)
        
        # Создаем схему waste_site
        self.create_waste_site_schema()
        
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            DatasetRegistry.clear_cache()
            
            # Обнаруживаем схемы
            schemas = self.client.discover_datasets()
            self.assertEqual(len(schemas), 2)
            self.assertIn("waste_site", schemas)
            self.assertIn("participant", schemas)
            
            # Проверяем работу с обоими датасетами
            waste_dataset = self.client.dataset("waste_site")
            participant_dataset = self.client.dataset("participant")
            
            self.assertIsNotNone(waste_dataset.get_schema())
            self.assertIsNotNone(participant_dataset.get_schema())
    
    def test_schema_caching_behavior(self):
        """Тест поведения кеширования схем."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            self.create_waste_site_schema()
            DatasetRegistry.clear_cache()
            
            # Первое обращение загружает схему
            dataset1 = self.client.dataset("waste_site")
            schema1 = dataset1.get_schema()
            
            # Второе обращение должно использовать кеш
            dataset2 = self.client.dataset("waste_site")
            schema2 = dataset2.get_schema()
            
            # Должны быть одинаковые объекты (из кеша)
            self.assertIs(dataset1, dataset2)
            self.assertIs(schema1, schema2)
    
    def test_repository_requires_schema(self):
        """Тест что DatasetRepository требует схему."""
        # Попытка создать репозиторий без схемы
        with self.assertRaises(ValueError) as ctx:
            DatasetRepository(
                dataset_code="no_schema",
                transport=self.client._transport,
                schema=None
            )
        
        self.assertIn("Schema is required", str(ctx.exception))
    
    def test_real_demo_schema_loading(self):
        """Тест загрузки реальной схемы из demo/data."""
        # Копируем реальную схему из demo/data
        demo_schema_path = Path(__file__).parent.parent.parent / "demo" / "data" / "waste_site_dataset.json"
        
        if demo_schema_path.exists():
            # Читаем реальную схему
            with open(demo_schema_path, 'r', encoding='utf-8') as f:
                real_schema = json.load(f)
            
            # Сохраняем в тестовую директорию
            with open(self.datasets_dir / "waste_site_dataset.json", 'w', encoding='utf-8') as f:
                json.dump(real_schema, f)
            
            with patch.object(
                DatasetRegistry, '_get_search_paths',
                return_value=[self.datasets_dir]
            ):
                DatasetRegistry.clear_cache()
                
                # Загружаем схему
                schemas = self.client.discover_datasets()
                self.assertIn("waste_site", schemas)
                
                # Проверяем структуру
                schema = schemas["waste_site"]
                fields = schema.get_fields()
                
                # Проверяем что есть основные поля
                field_codes = {f.code for f in fields}
                expected_fields = {"id", "address", "category", "lat", "lon"}
                self.assertTrue(expected_fields.issubset(field_codes))
        else:
            self.skipTest("Real demo schema not found")


class TestDatasetDiscoveryErrorScenarios(unittest.TestCase):
    """Тесты ошибочных сценариев Dataset Discovery."""
    
    def setUp(self):
        """Подготовка."""
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        DatasetRegistry.clear_cache()
        
        self.client = B3Client.from_token(
            base_url="https://app.test.big3.ru",
            token="test_token"
        )
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
        DatasetRegistry.clear_cache()
    
    def test_schema_not_found_error_message(self):
        """Проверка информативности сообщения об ошибке."""
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir, Path.home() / "datasets"]
        ):
            with self.assertRaises(SchemaNotFoundError) as ctx:
                self.client.dataset("nonexistent")
            
            error = ctx.exception
            self.assertEqual(error.dataset_code, "nonexistent")
            error_msg = str(error)
            self.assertIn("nonexistent", error_msg)
            self.assertIn("Please create a schema file", error_msg)
    
    def test_discover_empty_result_handling(self):
        """Обработка пустого результата discover_datasets."""
        with patch.object(
            DatasetRegistry, 'discover_datasets',
            side_effect=SchemaDiscoveryError.no_schemas(["/path1", "/path2"])
        ):
            # client.discover_datasets() должен вернуть пустой dict вместо ошибки
            schemas = self.client.discover_datasets()
            self.assertEqual(schemas, {})
    
    def test_invalid_dataset_code_characters(self):
        """Тест обработки невалидных символов в dataset_code."""
        # Схема с пробелами в коде
        schema = {
            "model": "test model",  # Невалидный код с пробелом
            "datasets": [{
                "code": "test model",
                "name": "Test",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "invalid_code_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        ):
            # Должна загрузиться несмотря на странный код
            schemas = DatasetRegistry.discover_datasets()
            self.assertIn("test model", schemas)


if __name__ == '__main__':
    unittest.main(verbosity=2)