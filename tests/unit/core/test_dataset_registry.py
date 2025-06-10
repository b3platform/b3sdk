"""
Тесты для класса DatasetRegistry - сервис обнаружения схем датасетов.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from unittest.mock import patch, mock_open, MagicMock
from pathlib import Path
import json
import tempfile
import shutil
import os

# Импорт классов, которые еще не существуют (TDD RED phase)
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.types.exceptions import SchemaDiscoveryError, SchemaConflictError


class TestDatasetRegistryBasics(unittest.TestCase):
    """Тесты базовой функциональности discover_datasets."""
    
    def setUp(self):
        """Создание временных директорий для тестов."""
        # Создаем временную директорию для тестов
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Очищаем кеш перед каждым тестом
        if hasattr(DatasetRegistry.discover_datasets, 'cache_clear'):
            DatasetRegistry.discover_datasets.cache_clear()
    
    def tearDown(self):
        """Очистка временных директорий."""
        shutil.rmtree(self.test_dir)
    
    def test_discover_datasets_empty_directories(self):
        """При отсутствии схем должна быть ошибка NoSchemasFoundError."""
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                with self.assertRaises(SchemaDiscoveryError) as ctx:
                    DatasetRegistry.discover_datasets()
                
                # Проверяем что это именно no_schemas ошибка
                self.assertIn("No dataset schemas found", str(ctx.exception))
    
    def test_discover_datasets_single_schema(self):
        """Одна схема должна успешно загружаться."""
        # Создаем тестовую схему
        schema_data = {
            "model": "test_model",
            "datasets": [{
                "code": "test_model",
                "name": "Test Model",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "int"}
                ]
            }]
        }
        
        schema_path = self.datasets_dir / "test_dataset.json"
        with open(schema_path, 'w') as f:
            json.dump(schema_data, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 1)
                self.assertIn("test_model", schemas)
                self.assertIsInstance(schemas["test_model"], DatasetSchema)
    
    def test_discover_datasets_multiple_schemas(self):
        """Несколько схем должны загружаться."""
        # Первая схема
        schema1 = {
            "model": "model1",
            "datasets": [{
                "code": "model1",
                "name": "Model 1",
                "attributes": []
            }]
        }
        
        # Вторая схема
        schema2 = {
            "model": "model2",
            "datasets": [{
                "code": "model2",
                "name": "Model 2",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "schema1_dataset.json", 'w') as f:
            json.dump(schema1, f)
        
        with open(self.datasets_dir / "schema2_dataset.json", 'w') as f:
            json.dump(schema2, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 2)
                self.assertIn("model1", schemas)
                self.assertIn("model2", schemas)
    
    def test_discover_datasets_caching(self):
        """Повторные вызовы должны использовать кеш."""
        schema_data = {
            "model": "cached",
            "datasets": [{
                "code": "cached",
                "name": "Cached",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "cached_dataset.json", 'w') as f:
            json.dump(schema_data, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                # Первый вызов
                schemas1 = DatasetRegistry.discover_datasets()
                
                # Удаляем файл чтобы проверить кеширование
                os.remove(self.datasets_dir / "cached_dataset.json")
                
                # Второй вызов должен вернуть кешированный результат
                schemas2 = DatasetRegistry.discover_datasets()
                
                self.assertEqual(schemas1, schemas2)
                self.assertIn("cached", schemas2)
    
    def test_search_paths_order(self):
        """Проверка правильного порядка директорий поиска."""
        paths = DatasetRegistry._get_search_paths()
        
        # Должно быть 2 пути
        self.assertEqual(len(paths), 2)
        
        # Первый путь - текущая директория
        self.assertEqual(paths[0], Path.cwd() / "datasets")
        
        # Второй путь - домашняя директория
        self.assertEqual(paths[1], Path.home() / "datasets")


class TestDatasetRegistryErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок."""
    
    def setUp(self):
        """Подготовка для тестов."""
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        if hasattr(DatasetRegistry.discover_datasets, 'cache_clear'):
            DatasetRegistry.discover_datasets.cache_clear()
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
    
    def test_schema_conflict_error(self):
        """Дубликаты dataset_code должны вызывать SchemaConflictError."""
        # Две схемы с одинаковым model/dataset_code
        schema = {
            "model": "duplicate",
            "datasets": [{
                "code": "duplicate",
                "name": "Duplicate",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "dup1_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with open(self.datasets_dir / "dup2_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                with self.assertRaises(SchemaConflictError) as ctx:
                    DatasetRegistry.discover_datasets()
                
                error = ctx.exception
                self.assertEqual(error.dataset_code, "duplicate")
                self.assertEqual(len(error.conflicting_paths), 2)
    
    def test_invalid_json_skipped(self):
        """Невалидный JSON должен логироваться и пропускаться."""
        # Создаем валидную схему
        valid_schema = {
            "model": "valid",
            "datasets": [{
                "code": "valid",
                "name": "Valid",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "valid_dataset.json", 'w') as f:
            json.dump(valid_schema, f)
        
        # Создаем невалидный JSON
        with open(self.datasets_dir / "invalid_dataset.json", 'w') as f:
            f.write("{ invalid json }")
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                # Должен загрузить только валидную схему
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 1)
                self.assertIn("valid", schemas)
    
    def test_invalid_structure_skipped(self):
        """Схема без поля datasets должна пропускаться."""
        # Валидная схема
        valid_schema = {
            "model": "valid",
            "datasets": [{
                "code": "valid",
                "name": "Valid",
                "attributes": []
            }]
        }
        
        # Невалидная схема (нет datasets)
        invalid_schema = {
            "model": "invalid",
            "other_field": "value"
        }
        
        with open(self.datasets_dir / "valid_dataset.json", 'w') as f:
            json.dump(valid_schema, f)
        
        with open(self.datasets_dir / "invalid_dataset.json", 'w') as f:
            json.dump(invalid_schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 1)
                self.assertIn("valid", schemas)
    
    def test_missing_directories_ignored(self):
        """Несуществующие директории должны игнорироваться."""
        # Создаем схему только в одной директории
        schema = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Test",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "test_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        # cwd существует, home - нет
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path("/nonexistent")):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 1)
                self.assertIn("test", schemas)


class TestDatasetRegistryGetSchema(unittest.TestCase):
    """Тесты метода get_schema и вспомогательных методов."""
    
    def setUp(self):
        """Подготовка."""
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        if hasattr(DatasetRegistry.discover_datasets, 'cache_clear'):
            DatasetRegistry.discover_datasets.cache_clear()
        
        # Создаем тестовые схемы
        schema1 = {
            "model": "product",
            "datasets": [{
                "code": "product",
                "name": "Products",
                "attributes": []
            }]
        }
        
        schema2 = {
            "model": "user",
            "datasets": [{
                "code": "user",
                "name": "Users",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "product_dataset.json", 'w') as f:
            json.dump(schema1, f)
        
        with open(self.datasets_dir / "user_dataset.json", 'w') as f:
            json.dump(schema2, f)
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
    
    def test_get_schema_found(self):
        """get_schema должен возвращать схему по dataset_code."""
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schema = DatasetRegistry.get_schema("product")
                
                self.assertIsNotNone(schema)
                self.assertIsInstance(schema, DatasetSchema)
                self.assertEqual(schema.dataset_code, "product")
    
    def test_get_schema_not_found(self):
        """get_schema должен возвращать None если схема не найдена."""
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schema = DatasetRegistry.get_schema("nonexistent")
                
                self.assertIsNone(schema)
    
    def test_load_schema_file_adds_default_model(self):
        """_load_schema_file должен добавлять model='docitem' если отсутствует."""
        # Схема без поля model
        schema_without_model = {
            "datasets": [{
                "code": "docitem",
                "name": "Document",
                "attributes": []
            }]
        }
        
        schema_path = self.datasets_dir / "no_model_dataset.json"
        with open(schema_path, 'w') as f:
            json.dump(schema_without_model, f)
        
        # Загружаем схему
        loaded = DatasetRegistry._load_schema_file(schema_path)
        
        # Должен добавить model="docitem"
        self.assertIn("model", loaded)
        self.assertEqual(loaded["model"], "docitem")
    
    def test_clear_cache(self):
        """clear_cache должен очищать кеш."""
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                # Первый вызов загружает схемы
                schemas1 = DatasetRegistry.discover_datasets()
                self.assertEqual(len(schemas1), 2)
                
                # Удаляем файлы
                for f in self.datasets_dir.glob("*.json"):
                    f.unlink()
                
                # Без очистки кеша все еще возвращает старые данные
                schemas2 = DatasetRegistry.discover_datasets()
                self.assertEqual(len(schemas2), 2)
                
                # После очистки кеша должна быть ошибка
                DatasetRegistry.clear_cache()
                
                with self.assertRaises(SchemaDiscoveryError):
                    DatasetRegistry.discover_datasets()


class TestDatasetRegistryIntegration(unittest.TestCase):
    """Тесты интеграции с DatasetSchema."""
    
    def setUp(self):
        """Подготовка."""
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        if hasattr(DatasetRegistry.discover_datasets, 'cache_clear'):
            DatasetRegistry.discover_datasets.cache_clear()
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
    
    def test_loaded_schemas_are_dataset_schema_instances(self):
        """Загруженные схемы должны быть экземплярами DatasetSchema."""
        schema = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Test",
                "attributes": [
                    {"code": "field1", "name": "Field 1", "type": "text"}
                ]
            }]
        }
        
        with open(self.datasets_dir / "test_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                test_schema = schemas["test"]
                self.assertIsInstance(test_schema, DatasetSchema)
                
                # Проверяем что можно получить поля
                fields = test_schema.get_fields()
                self.assertEqual(len(fields), 1)
                self.assertEqual(fields[0].code, "field1")
    
    def test_dataset_code_matches_model(self):
        """Ключ в словаре должен совпадать с dataset_code из схемы."""
        # Схема где model == dataset.code
        schema = {
            "model": "product",
            "datasets": [{
                "code": "product",
                "name": "Products",
                "attributes": []
            }]
        }
        
        with open(self.datasets_dir / "product_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                # Ключ должен быть "product"
                self.assertIn("product", schemas)
                
                # И dataset_code тоже "product"
                self.assertEqual(schemas["product"].dataset_code, "product")


if __name__ == '__main__':
    unittest.main()