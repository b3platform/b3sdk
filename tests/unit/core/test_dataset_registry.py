"""
Unit тесты для DatasetRegistry - сервиса обнаружения схем датасетов.

Тестируем:
- Сканирование директорий и поиск *_dataset.json файлов  
- Парсинг и валидацию схем
- Обработку конфликтов (дубликатов)
- Игнорирование невалидных файлов
- Кеширование результатов
- ADR-012: model="docitem" по умолчанию
- Edge cases и граничные условия
"""
import unittest
from unittest.mock import patch, mock_open, MagicMock
from pathlib import Path
import json
import tempfile
import shutil
import os

# Импорты для тестирования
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
        DatasetRegistry.clear_cache()
        
        # Отключаем автоматическую загрузку tests/datasets в тестах
        self.env_patcher = patch.dict('os.environ', {}, clear=False)
        self.env_patcher.start()
        # Убираем B3SDK_USE_MOCK_TRANSPORT чтобы не загружались tests/datasets
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
    
    def tearDown(self):
        """Очистка временных директорий."""
        shutil.rmtree(self.test_dir)
        self.env_patcher.stop()
    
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
        
        DatasetRegistry.clear_cache()
        
        # Отключаем автоматическую загрузку tests/datasets в тестах
        self.env_patcher = patch.dict('os.environ', {}, clear=False)
        self.env_patcher.start()
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
        self.env_patcher.stop()
    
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
        
        DatasetRegistry.clear_cache()
        
        # Отключаем автоматическую загрузку tests/datasets в тестах
        self.env_patcher = patch.dict('os.environ', {}, clear=False)
        self.env_patcher.start()
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
        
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
        self.env_patcher.stop()
    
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
        
        DatasetRegistry.clear_cache()
        
        # Отключаем автоматическую загрузку tests/datasets в тестах
        self.env_patcher = patch.dict('os.environ', {}, clear=False)
        self.env_patcher.start()
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
        self.env_patcher.stop()
    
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
    
    def test_schema_file_encoding(self):
        """Схемы с UTF-8 символами должны корректно загружаться."""
        schema = {
            "model": "участники",
            "datasets": [{
                "code": "участники",
                "name": "Участники мероприятий",
                "attributes": [{
                    "code": "имя",
                    "name": "Имя участника",
                    "type": "text"
                }]
            }]
        }
        
        with open(self.datasets_dir / "unicode_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertIn("участники", schemas)
                schema = schemas["участники"]
                self.assertEqual(schema.dataset_name, "Участники мероприятий")


class TestDatasetRegistryEdgeCases(unittest.TestCase):
    """Тесты граничных случаев и особых сценариев."""
    
    def setUp(self):
        """Подготовка."""
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        DatasetRegistry.clear_cache()
        
        # Отключаем автоматическую загрузку tests/datasets в тестах
        self.env_patcher = patch.dict('os.environ', {}, clear=False)
        self.env_patcher.start()
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ:
            del os.environ['B3SDK_USE_MOCK_TRANSPORT']
    
    def tearDown(self):
        """Очистка."""
        shutil.rmtree(self.test_dir)
        DatasetRegistry.clear_cache()
        self.env_patcher.stop()
    
    def test_adr_012_default_model_docitem(self):
        """ADR-012: Схема без model должна использовать docitem по умолчанию."""
        # Схема без поля model, датасет должен быть docitem для совместимости
        schema_data = {
            "datasets": [{
                "code": "docitem",  # Должен совпадать с model по умолчанию
                "name": "Документы",
                "attributes": [
                    {"code": "title", "name": "Заголовок", "type": "text"}
                ]
            }]
        }
        
        with open(self.datasets_dir / "docitem_dataset.json", 'w') as f:
            json.dump(schema_data, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertEqual(len(schemas), 1)
                self.assertIn("docitem", schemas)
                
                # Проверяем что model установлен в docitem
                doc_schema = schemas["docitem"]
                self.assertEqual(doc_schema.model_code, "docitem")
    
    def test_glob_pattern_matching(self):
        """Только файлы *_dataset.json должны обрабатываться."""
        # Создаем разные файлы
        valid_schema = {
            "model": "test",
            "datasets": [{"code": "test", "name": "Test", "attributes": []}]
        }
        
        # Валидный файл
        with open(self.datasets_dir / "test_dataset.json", 'w') as f:
            json.dump(valid_schema, f)
            
        # Файлы которые должны игнорироваться
        with open(self.datasets_dir / "schema.json", 'w') as f:
            json.dump(valid_schema, f)
            
        with open(self.datasets_dir / "test_data.json", 'w') as f:
            json.dump(valid_schema, f)
            
        with open(self.datasets_dir / "dataset.json", 'w') as f:
            json.dump(valid_schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                # Должна загрузиться только одна схема
                self.assertEqual(len(schemas), 1)
                self.assertIn("test", schemas)
    
    def test_duplicate_files_across_paths(self):
        """Один и тот же файл в разных путях должен обрабатываться только один раз."""
        # Создаем вторую директорию datasets
        second_datasets_dir = Path(self.test_dir) / "home" / "datasets"
        second_datasets_dir.mkdir(parents=True)
        
        # Создаем одинаковую схему в обеих директориях
        schema = {
            "model": "test",
            "datasets": [{"code": "test", "name": "Test", "attributes": []}]
        }
        
        file1 = self.datasets_dir / "test_dataset.json"
        file2 = second_datasets_dir / "test_dataset.json"
        
        with open(file1, 'w') as f:
            json.dump(schema, f)
        with open(file2, 'w') as f:
            json.dump(schema, f)
        
        # Подменяем пути поиска
        with patch.object(DatasetRegistry, '_get_search_paths',
                         return_value=[self.datasets_dir, second_datasets_dir]):
            # Должна быть ошибка конфликта
            with self.assertRaises(SchemaConflictError) as ctx:
                DatasetRegistry.discover_datasets()
            
            self.assertEqual(ctx.exception.dataset_code, "test")
    
    def test_symlinks_handling(self):
        """Символические ссылки на файлы должны обрабатываться корректно."""
        # Пропускаем тест на Windows
        if os.name == 'nt':
            self.skipTest("Symlinks require admin privileges on Windows")
        
        # Создаем схему
        schema = {
            "model": "test",
            "datasets": [{"code": "test", "name": "Test", "attributes": []}]
        }
        
        original_file = self.datasets_dir / "test_dataset.json"
        with open(original_file, 'w') as f:
            json.dump(schema, f)
        
        # Создаем symlink
        symlink_file = self.datasets_dir / "link_dataset.json"
        symlink_file.symlink_to(original_file)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                # DatasetRegistry использует resolve() и обрабатывает файл только один раз
                schemas = DatasetRegistry.discover_datasets()
                # Должна загрузиться только одна схема
                self.assertEqual(len(schemas), 1)
                self.assertIn("test", schemas)
    
    def test_very_large_schema(self):
        """Большие схемы должны корректно обрабатываться."""
        # Создаем схему с множеством атрибутов
        attributes = []
        for i in range(100):
            attributes.append({
                "code": f"field_{i}",
                "name": f"Field {i}",
                "type": "text"
            })
        
        schema = {
            "model": "large",
            "datasets": [{
                "code": "large",
                "name": "Large Dataset",
                "attributes": attributes
            }]
        }
        
        with open(self.datasets_dir / "large_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                self.assertIn("large", schemas)
                large_schema = schemas["large"]
                fields = large_schema.get_fields()
                self.assertEqual(len(fields), 100)
    
    def test_dataset_with_multiple_datasets_array(self):
        """Схема с несколькими датасетами регистрирует все датасеты."""
        schema = {
            "model": "main",
            "datasets": [
                {
                    "code": "secondary",
                    "name": "Secondary Dataset",
                    "attributes": []
                },
                {
                    "code": "main",
                    "name": "Main Dataset",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"}
                    ]
                },
                {
                    "code": "tertiary",
                    "name": "Tertiary Dataset",
                    "attributes": []
                }
            ]
        }
        
        with open(self.datasets_dir / "multi_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                # Теперь регистрируются ВСЕ датасеты
                self.assertEqual(len(schemas), 3)
                self.assertIn("main", schemas)
                self.assertIn("secondary", schemas)
                self.assertIn("tertiary", schemas)
                
                # Проверяем что у всех правильный model
                for code in ["main", "secondary", "tertiary"]:
                    self.assertEqual(schemas[code].model_code, "main")
                
                # Проверяем конкретный датасет
                main_schema = schemas["main"]
                self.assertEqual(main_schema.dataset_name, "Main Dataset")
                fields = main_schema.get_fields()
                self.assertEqual(len(fields), 1)
    
    def test_multiple_datasets_all_registered(self):
        """Все датасеты из файла должны регистрироваться, не только совпадающий с model."""
        # Тестируем participant_dataset.json сценарий
        schema = {
            "model": "participant",
            "datasets": [
                {
                    "code": "participants",  # Не совпадает с model!
                    "name": "Контрагенты",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "name", "name": "Наименование", "type": "text"}
                    ]
                },
                {
                    "code": "type_company",
                    "name": "Типы компаний",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "title", "name": "Название", "type": "text"}
                    ]
                },
                {
                    "code": "employees",
                    "name": "Сотрудники",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "fio", "name": "ФИО", "type": "text"}
                    ]
                },
                {
                    "code": "regions",
                    "name": "Регионы",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "name", "name": "Название региона", "type": "text"}
                    ]
                }
            ]
        }
        
        with open(self.datasets_dir / "participant_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                # Должны быть зарегистрированы ВСЕ 4 датасета
                self.assertEqual(len(schemas), 4)
                self.assertIn("participants", schemas)
                self.assertIn("type_company", schemas)
                self.assertIn("employees", schemas)
                self.assertIn("regions", schemas)
                
                # Проверяем что у всех правильный model
                for code in ["participants", "type_company", "employees", "regions"]:
                    self.assertEqual(schemas[code].model_code, "participant")
                
                # Проверяем что данные корректны
                self.assertEqual(schemas["participants"].dataset_name, "Контрагенты")
                self.assertEqual(schemas["type_company"].dataset_name, "Типы компаний")
                self.assertEqual(schemas["employees"].dataset_name, "Сотрудники")
                self.assertEqual(schemas["regions"].dataset_name, "Регионы")
                
                # Проверяем поля
                self.assertEqual(len(schemas["participants"].get_fields()), 2)
                self.assertEqual(len(schemas["type_company"].get_fields()), 2)
                self.assertEqual(len(schemas["employees"].get_fields()), 2)
                self.assertEqual(len(schemas["regions"].get_fields()), 2)
    
    def test_no_model_default_docitem_multiple_datasets(self):
        """Если model не указан, используется docitem и все датасеты регистрируются."""
        schema = {
            # model не указан, будет docitem
            "datasets": [
                {
                    "code": "documents",
                    "name": "Документы",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "title", "name": "Заголовок", "type": "text"}
                    ]
                },
                {
                    "code": "templates",
                    "name": "Шаблоны",
                    "attributes": [
                        {"code": "id", "name": "ID", "type": "int"},
                        {"code": "content", "name": "Содержимое", "type": "text"}
                    ]
                }
            ]
        }
        
        with open(self.datasets_dir / "documents_dataset.json", 'w') as f:
            json.dump(schema, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                schemas = DatasetRegistry.discover_datasets()
                
                # Оба датасета должны быть зарегистрированы
                self.assertEqual(len(schemas), 2)
                self.assertIn("documents", schemas)
                self.assertIn("templates", schemas)
                
                # У обоих model должен быть docitem
                self.assertEqual(schemas["documents"].model_code, "docitem")
                self.assertEqual(schemas["templates"].model_code, "docitem")
    
    def test_conflicting_codes_across_files(self):
        """Конфликт кодов датасетов из разных файлов должен вызывать ошибку."""
        # Первый файл
        schema1 = {
            "model": "model1",
            "datasets": [
                {"code": "shared_code", "name": "Dataset 1", "attributes": []},
                {"code": "unique1", "name": "Unique 1", "attributes": []}
            ]
        }
        
        # Второй файл с конфликтующим кодом
        schema2 = {
            "model": "model2",
            "datasets": [
                {"code": "shared_code", "name": "Dataset 2", "attributes": []},  # Конфликт!
                {"code": "unique2", "name": "Unique 2", "attributes": []}
            ]
        }
        
        with open(self.datasets_dir / "schema1_dataset.json", 'w') as f:
            json.dump(schema1, f)
        
        with open(self.datasets_dir / "schema2_dataset.json", 'w') as f:
            json.dump(schema2, f)
        
        with patch('b3sdk.core.dataset_registry.Path.cwd', return_value=Path(self.test_dir)):
            with patch('b3sdk.core.dataset_registry.Path.home', return_value=Path(self.test_dir)):
                with self.assertRaises(SchemaConflictError) as ctx:
                    DatasetRegistry.discover_datasets()
                
                self.assertEqual(ctx.exception.dataset_code, "shared_code")


class TestDatasetRegistryValidation(unittest.TestCase):
    """Тесты валидации структуры схем."""
    
    def test_validate_schema_structure_valid_cases(self):
        """_validate_schema_structure должен принимать валидные схемы."""
        valid_schemas = [
            # Минимальная валидная схема
            {"datasets": [{"code": "test"}]},
            # Полная схема
            {
                "model": "test",
                "datasets": [{
                    "code": "test",
                    "name": "Test",
                    "attributes": []
                }]
            },
            # Несколько датасетов
            {"datasets": [{"code": "test1"}, {"code": "test2"}]}
        ]
        
        for schema in valid_schemas:
            with self.subTest(schema=schema):
                self.assertTrue(DatasetRegistry._validate_schema_structure(schema))
    
    def test_validate_schema_structure_invalid_cases(self):
        """_validate_schema_structure должен отклонять невалидные схемы."""
        invalid_schemas = [
            # Нет datasets
            {"model": "test"},
            # datasets не список
            {"datasets": "not a list"},
            # Пустой datasets
            {"datasets": []},
            # Элемент без code
            {"datasets": [{"name": "Test"}]},
            # Элемент не dict
            {"datasets": ["not a dict"]},
            # datasets содержит None
            {"datasets": [None]},
            # datasets содержит число
            {"datasets": [123]}
        ]
        
        for schema in invalid_schemas:
            with self.subTest(schema=schema):
                self.assertFalse(DatasetRegistry._validate_schema_structure(schema))


if __name__ == '__main__':
    unittest.main(verbosity=2)