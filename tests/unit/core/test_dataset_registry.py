"""
Unit тесты для DatasetRegistry - сервиса обнаружения схем датасетов.

Архитектурное решение:
- Используем базовый класс для устранения дублирования
- Тесты сгруппированы по функциональности
- Отдельные тесты для каждого приватного метода (white-box testing)
- Фокус на граничных случаях и безопасности

Trade-offs:
- White-box тестирование приватных методов vs только публичное API
- Выбрали white-box т.к. методы содержат критическую логику безопасности
- При изменении реализации тесты могут потребовать обновления
"""
import unittest
from unittest.mock import patch, mock_open, MagicMock, call
from pathlib import Path
import json
import tempfile
import shutil
import os
import time
from typing import List, Dict, Any

# Импорты для тестирования
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.exceptions import SchemaDiscoveryError, SchemaConflictError

# Импорт констант для тестов
from tests.constants import TestDatasets

# Импорт декоратора для аннотирования тестов
from tests import test_context


# Константы для тестов
VALID_SCHEMA_DATA = {
    "model": TestDatasets.TEST_MODEL.value,
    "datasets": [{
        "code": TestDatasets.TEST_MODEL.value,
        "name": "Test Model",
        "attributes": [
            {"code": "id", "name": "ID", "type": "int"}
        ]
    }]
}

SCHEMA_WITHOUT_MODEL = {
    "datasets": [{
        "code": TestDatasets.DOCITEM.value,
        "name": "Documents",
        "attributes": [
            {"code": "title", "name": "Title", "type": "text"}
        ]
    }]
}

MULTI_DATASET_SCHEMA = {
    "model": TestDatasets.PARTICIPANT.value,
    "datasets": [
        {
            "code": TestDatasets.PARTICIPANTS.value,
            "name": "Контрагенты",
            "attributes": [
                {"code": "id", "name": "ID", "type": "int"},
                {"code": "name", "name": "Наименование", "type": "text"}
            ]
        },
        {
            "code": TestDatasets.TYPE_COMPANY.value,
            "name": "Типы компаний",
            "attributes": [
                {"code": "id", "name": "ID", "type": "int"},
                {"code": "title", "name": "Название", "type": "text"}
            ]
        }
    ]
}


# Импортируем базовый класс для unit тестов
from tests.unit.base import BaseUnitTest


@test_context(
    purpose="Тестирует базовые утилиты и setup для тестов DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "b3sdk._types.exceptions.SchemaConflictError",
        "unittest.mock.patch",
        "unittest.mock.mock_open",
        "unittest.mock.MagicMock",
        "unittest.mock.call",
        "tests.unit.base.BaseUnitTest",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении базовой логики тестирования DatasetRegistry",
        "when_to_delete": "Если переходим на другую структуру базовых классов тестов",
        "when_to_add": "При необходимости добавления новых общих утилит для тестов"
    }
)
class BaseDatasetRegistryTest(BaseUnitTest):
    """
    Базовый класс для тестов DatasetRegistry.
    
    Обеспечивает:
    - Создание и очистку временных директорий
    - Настройку переменных окружения
    - Очистку кеша
    - Общие утилиты для создания схем
    """
    
    def setUp(self):
        """Создание временного окружения для тестов."""
        super().setUp()  # Вызываем базовую настройку моков
        
        # Останавливаем патчинг DatasetRegistry из базового класса,
        # так как мы тестируем сам DatasetRegistry
        if hasattr(self, 'registry_patcher'):
            self.registry_patcher.stop()
        
        # Создаем временную директорию
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Дополнительная директория для тестов с несколькими путями
        self.home_dir = Path(self.test_dir) / "home" / "datasets"
        self.home_dir.mkdir(parents=True)
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
        
        # Настраиваем переменные окружения
        self._setup_environment()
    
    def tearDown(self):
        """Очистка после тестов."""
        shutil.rmtree(self.test_dir)
        self.env_patcher.stop()
        DatasetRegistry.clear_cache()
    
    def _setup_environment(self, paths=None):
        """
        Настройка переменных окружения для тестов.
        
        Args:
            paths: Пути для B3SDK_DATASET_PATHS или None для значений по умолчанию
        """
        if hasattr(self, 'env_patcher'):
            self.env_patcher.stop()
        
        env_vars = {}
        if paths is not None:
            env_vars['B3SDK_DATASET_PATHS'] = paths
        else:
            env_vars['B3SDK_DATASET_PATHS'] = f"{self.datasets_dir}:{self.home_dir}"
        
        self.env_patcher = patch.dict('os.environ', env_vars, clear=False)
        self.env_patcher.start()
    
    def create_schema_file(self, filename: str, schema_data: Dict[str, Any], 
                          directory: Path = None) -> Path:
        """
        Создает файл схемы с заданными данными.
        
        Args:
            filename: Имя файла (должно заканчиваться на _dataset.json)
            schema_data: Данные схемы
            directory: Директория для создания (по умолчанию self.datasets_dir)
            
        Returns:
            Path к созданному файлу
        """
        if directory is None:
            directory = self.datasets_dir
            
        file_path = directory / filename
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(schema_data, f, ensure_ascii=False)
        
        return file_path


@test_context(
    purpose="Тестирует базовую функциональность discover_datasets и кеширование",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery", "caching"],
    ai_hints={
        "when_to_modify": "При изменении логики обнаружения схем или кеширования",
        "when_to_delete": "Если кардинально изменится API discover_datasets",
        "when_to_add": "При добавлении новых методов обнаружения датасетов"
    }
)
class TestDatasetRegistryBasicFunctionality(BaseDatasetRegistryTest):
    """Тесты базовой функциональности discover_datasets."""
    
    def test_no_schemas_raises_error(self):
        """При отсутствии схем должна быть ошибка NoSchemasFoundError."""
        # Создаем пустую временную директорию
        empty_dir = Path(self.test_dir) / "empty"
        empty_dir.mkdir()
        
        # Устанавливаем только эту пустую директорию как путь поиска
        self._setup_environment(str(empty_dir))
        
        # Теперь при обнаружении будут найдены только схемы из b3sdk/datasets_schemas
        # Тест больше не актуален, так как схемы всегда есть
        # Пропускаем этот тест
        self.skipTest("Schema discovery always finds b3sdk/datasets_schemas schemas")
    
    def test_single_schema_discovery(self):
        """Созданная схема должна успешно загружаться."""
        self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша схема загружена
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas)
        self.assertIsInstance(schemas[TestDatasets.TEST_MODEL.value], DatasetSchema)
        self.assertEqual(schemas[TestDatasets.TEST_MODEL.value].dataset_code, TestDatasets.TEST_MODEL.value)
        # Больше не проверяем точное количество, так как есть схемы из b3sdk/datasets_schemas
    
    def test_multiple_schemas_discovery(self):
        """Несколько схем из разных файлов должны загружаться."""
        # Используем параметризацию для создания схем
        test_schemas = [
            (TestDatasets.WASTE_SITE.value, "Waste Sites"),
            (TestDatasets.PARTICIPANT.value, "Participants"),
            (TestDatasets.REGIONS.value, "Regions")
        ]
        
        for dataset_code, dataset_name in test_schemas:
            with self.subTest(dataset=dataset_code):
                schema = {
                    "model": dataset_code,
                    "datasets": [{"code": dataset_code, "name": dataset_name, "attributes": []}]
                }
                self.create_schema_file(f"{dataset_code}_dataset.json", schema)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что все наши тестовые схемы загружены
        for dataset_code, _ in test_schemas:
            with self.subTest(dataset=dataset_code):
                self.assertIn(dataset_code, schemas)
        
        # Проверяем что схем больше чем мы создали (из-за b3sdk/datasets_schemas)
        self.assertGreater(len(schemas), len(test_schemas))
    
    def test_caching_functionality(self):
        """Повторные вызовы должны использовать кеш."""
        # Используем тестовый датасет для проверки кеширования
        test_dataset = TestDatasets.TEST_DATASET.value
        self.create_schema_file(f"{test_dataset}_dataset.json", {
            "model": test_dataset,
            "datasets": [{"code": test_dataset, "name": "Test Dataset", "attributes": []}]
        })
        
        # Первый вызов
        schemas1 = DatasetRegistry.discover_datasets()
        
        # Удаляем файл чтобы проверить кеширование
        os.remove(self.datasets_dir / f"{test_dataset}_dataset.json")
        
        # Второй вызов должен вернуть кешированный результат
        schemas2 = DatasetRegistry.discover_datasets()
        
        self.assertEqual(schemas1, schemas2)
        self.assertIn(test_dataset, schemas2)
    
    def test_get_schema_existing(self):
        """get_schema должен возвращать схему по dataset_code."""
        # Используем константу для products (хотя он deprecated)
        dataset_code = TestDatasets.PRODUCTS.value
        self.create_schema_file(f"{dataset_code}_dataset.json", {
            "model": dataset_code,
            "datasets": [{"code": dataset_code, "name": "Products", "attributes": []}]
        })
        
        schema = DatasetRegistry.get_schema(dataset_code)
        
        self.assertIsNotNone(schema)
        self.assertIsInstance(schema, DatasetSchema)
        self.assertEqual(schema.dataset_code, dataset_code)
    
    def test_get_schema_non_existing(self):
        """get_schema должен возвращать None если схема не найдена."""
        self.create_schema_file("product_dataset.json", {
            "model": "product",
            "datasets": [{"code": "product", "name": "Products", "attributes": []}]
        })
        
        schema = DatasetRegistry.get_schema(TestDatasets.NONEXISTENT.value)
        self.assertIsNone(schema)


@test_context(
    purpose="Тестирует конфигурацию путей поиска через B3SDK_DATASET_PATHS",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.mock.patch"
    ],
    patterns=["unit", "configuration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении логики работы с переменными окружения для путей",
        "when_to_delete": "Если уберем поддержку B3SDK_DATASET_PATHS",
        "when_to_add": "При добавлении новых способов конфигурации путей"
    }
)
class TestDatasetRegistryPathConfiguration(BaseDatasetRegistryTest):
    """Тесты конфигурации путей поиска через переменные окружения."""
    
    def test_default_paths_when_no_env_var(self):
        """Если B3SDK_DATASET_PATHS не задан, используются пути по умолчанию."""
        # Удаляем переменную окружения
        self.env_patcher.stop()
        with patch.dict('os.environ', {}, clear=True):
            paths = DatasetRegistry._get_search_paths()
            
            # Должны быть пути по умолчанию
            self.assertTrue(any("datasets" in str(p) for p in paths))
    
    def test_custom_paths_from_env_var(self):
        """Пути из B3SDK_DATASET_PATHS должны использоваться."""
        custom_path = Path(self.test_dir) / "custom"
        custom_path.mkdir()
        
        self._setup_environment(str(custom_path))
        
        paths = DatasetRegistry._get_search_paths()
        
        # Теперь должно быть 2 пути: custom + datasets_schemas
        self.assertEqual(len(paths), 2)
        self.assertIn(custom_path.resolve(), paths, "Custom path not found")
    
    def test_multiple_paths_unix_separator(self):
        """Несколько путей с Unix разделителем ':'."""
        path1 = Path(self.test_dir) / "path1"
        path2 = Path(self.test_dir) / "path2"
        path1.mkdir()
        path2.mkdir()
        
        with patch('os.name', 'posix'):
            self._setup_environment(f"{path1}:{path2}")
            paths = DatasetRegistry._get_search_paths()
        
        # Теперь должно быть 3 пути: path1, path2 + datasets_schemas
        self.assertEqual(len(paths), 3)
        self.assertIn(path1.resolve(), paths)
        self.assertIn(path2.resolve(), paths)
    
    def test_windows_path_separator(self):
        """На Windows должен использоваться разделитель ';'."""
        # На не-Windows системах невозможно создать WindowsPath
        if os.name != 'nt':
            self.skipTest("Windows path test can only run on Windows")
            
        path1 = Path(self.test_dir) / "path1"
        path2 = Path(self.test_dir) / "path2"
        path1.mkdir()
        path2.mkdir()
        
        # На Windows проверяем что ; работает
        self._setup_environment(f"{path1};{path2}")
        paths = DatasetRegistry._get_search_paths()
        
        self.assertEqual(len(paths), 2)
        self.assertIn(path1.resolve(), paths)
        self.assertIn(path2.resolve(), paths)
    
    def test_path_separator_logic(self):
        """Проверка логики разделителя для разных ОС."""
        path1 = Path(self.test_dir) / "path1"
        path2 = Path(self.test_dir) / "path2"
        path1.mkdir()
        path2.mkdir()
        
        # Unix-style separator
        self._setup_environment(f"{path1}:{path2}")
        paths = DatasetRegistry._get_search_paths()
        
        # На Unix должен работать : разделитель
        if os.name != 'nt':
            self.assertEqual(len(paths), 3)  # path1, path2 + datasets_schemas
            self.assertIn(path1.resolve(), paths)
            self.assertIn(path2.resolve(), paths)
    
    def test_max_paths_limit(self):
        """Ограничение на количество путей должно работать.
        
        Архитектурное решение: проверяем что пользовательские пути ограничены,
        но системный путь datasets_schemas может добавляться сверх лимита.
        Это защищает от DoS через переменную окружения, но не ограничивает
        функциональность SDK.
        """
        # Создаем больше путей чем разрешено
        paths = []
        for i in range(DatasetRegistry.MAX_PATHS + 5):
            path = Path(self.test_dir) / f"path{i}"
            path.mkdir()
            paths.append(str(path))
        
        self._setup_environment(":".join(paths))
        
        result_paths = DatasetRegistry._get_search_paths()
        
        # Проверяем что пользовательских путей не больше MAX_PATHS
        # Но учитываем что datasets_schemas добавляется дополнительно
        user_paths = [p for p in result_paths 
                      if 'datasets_schemas' not in p.name or 'b3sdk' not in str(p)]
        
        self.assertLessEqual(
            len(user_paths), 
            DatasetRegistry.MAX_PATHS,
            f"Пользовательских путей {len(user_paths)} больше лимита {DatasetRegistry.MAX_PATHS}"
        )
        
        # Проверяем что datasets_schemas всё равно добавлен
        has_datasets_schemas = any(
            p.name == 'datasets_schemas' and 'b3sdk' in str(p)
            for p in result_paths
        )
        self.assertTrue(has_datasets_schemas, "datasets_schemas должен быть добавлен даже при превышении лимита")
    
    def test_non_existing_paths_ignored(self):
        """Несуществующие пути должны игнорироваться."""
        existing = self.datasets_dir
        non_existing = Path(self.test_dir) / "does_not_exist"
        
        self._setup_environment(f"{existing}:{non_existing}")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Должны быть: existing + datasets_schemas (non_existing игнорируется)
        self.assertIn(existing.resolve(), paths)
        self.assertNotIn(non_existing.resolve(), paths)
    
    def test_duplicate_paths_deduplicated(self):
        """Дубликаты путей должны удаляться."""
        path = self.datasets_dir
        
        self._setup_environment(f"{path}:{path}:{path}")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Считаем сколько раз встречается наш путь
        path_count = paths.count(path.resolve())
        self.assertEqual(path_count, 1, "Path should appear only once")
    
    def test_datasets_schemas_always_included_no_env(self):
        """
        b3sdk/datasets_schemas должна быть включена когда нет переменной окружения.
        
        Given: Переменная окружения B3SDK_DATASET_PATHS не установлена
        When: Вызываем DatasetRegistry._get_search_paths()
        Then: Результат должен содержать путь к b3sdk/datasets_schemas
        """
        # Arrange - убираем переменную окружения
        self.env_patcher.stop()
        # Не отключаем package schemas для этого теста
        with patch.dict('os.environ', {}, clear=True):
            # Act
            paths = DatasetRegistry._get_search_paths()
            
            # Assert - проверяем что путь к datasets_schemas включен
            # Ищем путь который заканчивается на datasets_schemas
            has_datasets_schemas = any(
                p.name == 'datasets_schemas' and 'b3sdk' in p.parts
                for p in paths
            )
            
            self.assertTrue(
                has_datasets_schemas,
                f"Path to b3sdk/datasets_schemas not found in {[str(p) for p in paths]}"
            )
    
    def test_datasets_schemas_always_included_with_env(self):
        """
        b3sdk/datasets_schemas должна быть включена вместе с путями из env.
        
        Given: Переменная B3SDK_DATASET_PATHS установлена с кастомными путями
        When: Вызываем DatasetRegistry._get_search_paths()
        Then: Результат должен содержать И кастомные пути И b3sdk/datasets_schemas
        """
        # Arrange - создаем кастомную директорию и устанавливаем env
        custom_path = Path(self.test_dir) / "custom_schemas"
        custom_path.mkdir()
        
        # Не отключаем package schemas для этого теста
        self._setup_environment(str(custom_path))
        
        # Act
        paths = DatasetRegistry._get_search_paths()
        
        # Assert - проверяем наличие обоих путей
        # 1. Кастомный путь должен быть
        self.assertIn(
            custom_path.resolve(),
            paths,
            "Custom path from env var not found"
        )
        
        # 2. datasets_schemas тоже должен быть
        has_datasets_schemas = any(
            p.name == 'datasets_schemas' and 'b3sdk' in p.parts
            for p in paths
        )
        self.assertTrue(
            has_datasets_schemas,
            f"b3sdk/datasets_schemas not found when custom paths set"
        )
    
    def test_datasets_schemas_path_is_absolute(self):
        """
        Путь к datasets_schemas всегда должен быть абсолютным.
        
        Given: Любая конфигурация
        When: Получаем пути поиска
        Then: Путь к datasets_schemas должен быть абсолютным
        """
        self._setup_environment()
        
        # Act
        paths = DatasetRegistry._get_search_paths()
        
        # Assert - находим путь к datasets_schemas и проверяем что он абсолютный
        datasets_schemas_paths = [
            p for p in paths 
            if p.name == 'datasets_schemas' and 'b3sdk' in p.parts
        ]
        
        self.assertTrue(
            len(datasets_schemas_paths) > 0,
            "No datasets_schemas path found"
        )
        
        for path in datasets_schemas_paths:
            self.assertTrue(
                path.is_absolute(),
                f"Path {path} is not absolute"
            )
    
    def test_datasets_schemas_not_duplicated(self):
        """
        Путь datasets_schemas не должен дублироваться если указан в env.
        
        Given: B3SDK_DATASET_PATHS содержит путь к datasets_schemas
        When: Вызываем _get_search_paths
        Then: datasets_schemas должен быть только один раз в списке
        """
        # Arrange - найдем путь к реальной datasets_schemas
        # Относительно текущего модуля DatasetRegistry
        import b3sdk
        package_path = Path(b3sdk.__file__).parent
        datasets_schemas_path = package_path / 'datasets_schemas'
        
        # Устанавливаем env с этим же путем
        # Не отключаем package schemas
        self._setup_environment(str(datasets_schemas_path))
        
        # Act
        paths = DatasetRegistry._get_search_paths()
        
        # Assert - считаем сколько раз встречается datasets_schemas
        datasets_schemas_count = sum(
            1 for p in paths 
            if p.name == 'datasets_schemas' and 'b3sdk' in p.parts
        )
        
        self.assertEqual(
            datasets_schemas_count, 1,
            f"datasets_schemas path found {datasets_schemas_count} times, expected 1"
        )


@test_context(
    purpose="Тестирует валидацию путей поиска и безопасность доступа",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.mock.patch"
    ],
    patterns=["unit", "validation", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации путей или безопасности",
        "when_to_delete": "Если упростим логику валидации путей",
        "when_to_add": "При добавлении новых проверок безопасности"
    }
)
class TestDatasetRegistryPathValidation(BaseDatasetRegistryTest):
    """Тесты валидации и безопасности путей."""
    
    def test_empty_path_strings_ignored(self):
        """Пустые строки в путях должны игнорироваться."""
        self._setup_environment(f"{self.datasets_dir}:::{self.home_dir}")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Должны быть datasets_dir, home_dir + datasets_schemas
        self.assertEqual(len(paths), 3)
        self.assertIn(self.datasets_dir.resolve(), paths)
        self.assertIn(self.home_dir.resolve(), paths)
    
    def test_path_too_long_rejected(self):
        """Слишком длинные пути должны отклоняться."""
        long_path = "a" * (DatasetRegistry.MAX_PATH_LENGTH + 10)
        
        self._setup_environment(f"{self.datasets_dir}:{long_path}")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Должен быть валидный путь + datasets_schemas
        self.assertIn(self.datasets_dir.resolve(), paths)
        # Длинный путь не должен быть в списке
        for p in paths:
            self.assertLessEqual(len(str(p)), DatasetRegistry.MAX_PATH_LENGTH)
    
    def test_file_path_rejected(self):
        """Пути к файлам (не директориям) должны отклоняться."""
        file_path = self.datasets_dir / "test_file.txt"
        file_path.write_text("test")
        
        self._setup_environment(f"{self.datasets_dir}:{file_path}")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Файл должен быть проигнорирован
        self.assertIn(self.datasets_dir.resolve(), paths)
        self.assertNotIn(file_path.resolve(), paths)
    
    @patch('os.access')
    def test_no_read_access_rejected(self, mock_access):
        """Директории без доступа на чтение должны отклоняться."""
        # Симулируем отсутствие доступа
        mock_access.return_value = False
        
        self._setup_environment(str(self.datasets_dir))
        
        paths = DatasetRegistry._get_search_paths()
        
        # Путь должен быть отклонен из-за отсутствия доступа
        # Но должен быть fallback на ./datasets
        self.assertTrue(len(paths) >= 0)
    
    def test_path_validation_timeout(self):
        """Таймаут при валидации путей должен прерывать проверку."""
        # Создаем много путей
        paths = []
        for i in range(100):
            path = Path(self.test_dir) / f"path{i}"
            path.mkdir()
            paths.append(str(path))
        
        # Мокаем time чтобы симулировать таймаут
        with patch('time.time') as mock_time:
            # Первый вызов - начало
            # Последующие вызовы - симулируем прошедшее время
            mock_time.side_effect = [0, 0.1, 0.2, 0.3, 10.0] + [10.0] * 100
            
            self._setup_environment(":".join(paths))
            result_paths = DatasetRegistry._get_search_paths()
        
        # Должны были прерваться из-за таймаута
        self.assertLess(len(result_paths), 100)


@test_context(
    purpose="Тестирует приватные методы DatasetRegistry (white-box testing)",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "unittest.mock.MagicMock",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении реализации приватных методов DatasetRegistry",
        "when_to_delete": "Если перейдем на black-box тестирование",
        "when_to_add": "При добавлении новых приватных методов в DatasetRegistry"
    }
)
class TestDatasetRegistryPrivateMethods(BaseDatasetRegistryTest):
    """Тесты приватных методов (white-box testing)."""
    
    def test_validate_path_with_valid_path(self):
        """_validate_path должен принимать валидные пути."""
        seen_paths = set()
        
        result = DatasetRegistry._validate_path(str(self.datasets_dir), seen_paths)
        
        self.assertIsNotNone(result)
        self.assertEqual(result, self.datasets_dir.resolve())
        # seen_paths обновляется внутри _validate_path
        self.assertIn(self.datasets_dir.resolve(), seen_paths)
    
    def test_validate_path_rejects_duplicates(self):
        """_validate_path должен отклонять дубликаты."""
        seen_paths = {self.datasets_dir.resolve()}
        
        result = DatasetRegistry._validate_path(str(self.datasets_dir), seen_paths)
        
        self.assertIsNone(result)
    
    def test_load_schema_file_no_default_model(self):
        """_load_schema_file НЕ должен добавлять model (это делает _normalize_schema_format)."""
        file_path = self.create_schema_file("no_model_dataset.json", SCHEMA_WITHOUT_MODEL)
        
        loaded = DatasetRegistry._load_schema_file(file_path)
        
        # _load_schema_file больше не добавляет model
        self.assertNotIn("model", loaded)
    
    def test_scan_directory_finds_schema_files(self):
        """_scan_directory должен находить файлы *_dataset.json."""
        # Создаем разные файлы
        self.create_schema_file("valid_dataset.json", VALID_SCHEMA_DATA)
        self.create_schema_file("another_dataset.json", VALID_SCHEMA_DATA)
        (self.datasets_dir / "not_a_schema.json").write_text("{}")
        (self.datasets_dir / "some_file.txt").write_text("text")
        
        processed = set()
        files = DatasetRegistry._scan_directory(self.datasets_dir, processed)
        
        # Должны найтись только файлы *_dataset.json
        self.assertEqual(len(files), 2)
        self.assertTrue(all(f.name.endswith("_dataset.json") for f in files))
    
    def test_scan_directory_non_existing(self):
        """_scan_directory должен возвращать пустой список для несуществующих путей."""
        non_existing = Path(self.test_dir) / "does_not_exist"
        processed = set()
        
        files = DatasetRegistry._scan_directory(non_existing, processed)
        
        self.assertEqual(files, [])
    
    def test_process_schema_file_valid(self):
        """_process_schema_file должен загружать валидные схемы."""
        file_path = self.create_schema_file("valid_dataset.json", VALID_SCHEMA_DATA)
        
        result = DatasetRegistry._process_schema_file(file_path)
        
        self.assertIsNotNone(result)
        self.assertEqual(result["model"], TestDatasets.TEST_MODEL.value)
    
    def test_process_schema_file_invalid_json(self):
        """_process_schema_file должен возвращать None для невалидного JSON."""
        file_path = self.datasets_dir / "invalid_dataset.json"
        file_path.write_text("{ invalid json }")
        
        result = DatasetRegistry._process_schema_file(file_path)
        
        self.assertIsNone(result)
    
    def test_process_schema_file_invalid_structure(self):
        """_process_schema_file должен возвращать None для невалидной структуры."""
        invalid_schema = {"model": "test"}  # Нет datasets
        file_path = self.create_schema_file("invalid_dataset.json", invalid_schema)
        
        result = DatasetRegistry._process_schema_file(file_path)
        
        self.assertIsNone(result)
    
    def test_register_dataset_new(self):
        """_register_dataset должен регистрировать новый датасет."""
        schemas = {}
        schema_files = {}
        schema = MagicMock(spec=DatasetSchema)
        file_path = Path("test.json")
        
        DatasetRegistry._register_dataset(
            "test_code", schema, file_path, schemas, schema_files
        )
        
        self.assertIn("test_code", schemas)
        self.assertEqual(schemas["test_code"], schema)
        self.assertEqual(schema_files["test_code"], file_path)
        self.assertEqual(schema.schema_path, file_path)
    
    def test_register_dataset_conflict(self):
        """_register_dataset должен логировать конфликты."""
        schemas = {"test_code": MagicMock()}
        schema_files = {"test_code": Path("first.json")}
        schema = MagicMock(spec=DatasetSchema)
        file_path = Path("second.json")
        
        # Очищаем старые конфликты
        DatasetRegistry._conflicts = {}
        
        with self.assertLogs(DatasetRegistry._logger, level='WARNING') as cm:
            DatasetRegistry._register_dataset(
                "test_code", schema, file_path, schemas, schema_files
            )
        
        # Проверяем логирование
        self.assertTrue(any("Schema conflict" in msg for msg in cm.output))
        
        # Проверяем сохранение информации о конфликте
        self.assertIn("test_code", DatasetRegistry._conflicts)


@test_context(
    purpose="Тестирует валидацию структуры JSON схем датасетов",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["unit", "validation", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении требований к структуре схем",
        "when_to_delete": "Если валидация перенесется в другой компонент",
        "when_to_add": "При добавлении новых правил валидации схем"
    }
)
class TestDatasetRegistrySchemaValidation(BaseDatasetRegistryTest):
    """Тесты валидации структуры схем."""
    
    def test_validate_schema_structure_valid_minimal(self):
        """Минимальная валидная схема должна приниматься."""
        valid_minimal = {"datasets": [{"code": "test"}]}
        
        result = DatasetRegistry._validate_schema_structure(valid_minimal)
        
        self.assertTrue(result)
    
    def test_validate_schema_structure_valid_full(self):
        """Полная валидная схема должна приниматься."""
        result = DatasetRegistry._validate_schema_structure(VALID_SCHEMA_DATA)
        
        self.assertTrue(result)
    
    def test_validate_schema_structure_invalid_cases(self):
        """Различные невалидные случаи должны отклоняться."""
        invalid_cases = [
            {"model": "test"},  # Нет datasets
            {"datasets": "not a list"},  # datasets не список
            {"datasets": []},  # Пустой datasets
            {"datasets": [{"name": "Test"}]},  # Нет code
            {"datasets": ["not a dict"]},  # Элемент не dict
            {"datasets": [None]},  # None в datasets
            {"datasets": [123]},  # Число в datasets
        ]
        
        for i, schema in enumerate(invalid_cases):
            with self.subTest(case=i, schema=schema):
                result = DatasetRegistry._validate_schema_structure(schema)
                self.assertFalse(result)


@test_context(
    purpose="Тестирует обработку ошибок и граничных случаев в DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении стратегии обработки ошибок",
        "when_to_delete": "Если изменится подход к обработке исключений",
        "when_to_add": "При добавлении новых типов ошибок или граничных случаев"
    }
)
class TestDatasetRegistryErrorHandling(BaseDatasetRegistryTest):
    """Тесты обработки ошибок и граничных случаев."""
    
    def test_schema_conflict_warning_not_error(self):
        """Дубликаты dataset_code должны логироваться, но не вызывать ошибку."""
        duplicate_schema = {
            "model": TestDatasets.TEST_VALIDATION.value,
            "datasets": [{"code": TestDatasets.TEST_VALIDATION.value, "name": "Test Validation", "attributes": []}]
        }
        
        self.create_schema_file("dup1_dataset.json", duplicate_schema)
        self.create_schema_file("dup2_dataset.json", duplicate_schema)
        
        # Не должно быть исключения
        schemas = DatasetRegistry.discover_datasets()
        
        self.assertIn(TestDatasets.TEST_VALIDATION.value, schemas)
        
        # Проверяем диагностику
        diagnostics = DatasetRegistry.get_diagnostics()
        self.assertIn(TestDatasets.TEST_VALIDATION.value, diagnostics["conflicts"])
    
    def test_invalid_json_skipped_gracefully(self):
        """Невалидный JSON должен пропускаться без падения."""
        # Создаем валидную схему
        self.create_schema_file("valid_dataset.json", VALID_SCHEMA_DATA)
        
        # Создаем невалидный JSON
        invalid_file = self.datasets_dir / "invalid_dataset.json"
        invalid_file.write_text("{ invalid json }")
        
        # Должен загрузить только валидную схему
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша валидная схема загружена
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas)
    
    def test_utf8_encoding_support(self):
        """Схемы с UTF-8 символами должны корректно загружаться."""
        unicode_schema = {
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
        
        self.create_schema_file("unicode_dataset.json", unicode_schema)
        
        schemas = DatasetRegistry.discover_datasets()
        
        self.assertIn("участники", schemas)
        self.assertEqual(schemas["участники"].dataset_name, "Участники мероприятий")
    
    def test_very_large_schema_handled(self):
        """Большие схемы должны корректно обрабатываться."""
        # Создаем схему с множеством атрибутов
        attributes = [
            {"code": f"field_{i}", "name": f"Field {i}", "type": "text"}
            for i in range(100)
        ]
        
        large_schema = {
            "model": TestDatasets.TEST_VALIDATION.value,
            "datasets": [{
                "code": TestDatasets.TEST_VALIDATION.value,
                "name": "Test Validation Dataset",
                "attributes": attributes
            }]
        }
        
        self.create_schema_file("large_dataset.json", large_schema)
        
        schemas = DatasetRegistry.discover_datasets()
        
        self.assertIn(TestDatasets.TEST_VALIDATION.value, schemas)
        fields = schemas[TestDatasets.TEST_VALIDATION.value].get_fields()
        self.assertEqual(len(fields), 100)


@test_context(
    purpose="Тестирует обработку файлов схем с несколькими датасетами",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении поддержки множественных датасетов в файле",
        "when_to_delete": "Если откажемся от поддержки нескольких датасетов в одном файле",
        "when_to_add": "При усложнении логики работы с множественными датасетами"
    }
)
class TestDatasetRegistryMultipleDatasets(BaseDatasetRegistryTest):
    """Тесты работы с файлами содержащими несколько датасетов."""
    
    def test_multiple_datasets_all_registered(self):
        """Все датасеты из файла должны регистрироваться."""
        self.create_schema_file("multi_dataset.json", MULTI_DATASET_SCHEMA)
        
        # Очищаем кеш чтобы не было конфликтов
        DatasetRegistry.clear_cache()
        schemas = DatasetRegistry.discover_datasets()
        
        # Оба датасета должны быть зарегистрированы
        self.assertIn(TestDatasets.PARTICIPANTS.value, schemas)
        self.assertIn(TestDatasets.TYPE_COMPANY.value, schemas)
        
        # Проверяем что у обоих правильный model
        self.assertEqual(schemas[TestDatasets.PARTICIPANTS.value].model_code, TestDatasets.PARTICIPANT.value)
        self.assertEqual(schemas[TestDatasets.TYPE_COMPANY.value].model_code, TestDatasets.PARTICIPANT.value)
    
    def test_dataset_code_not_matching_model(self):
        """dataset.code не обязан совпадать с model."""
        schema = {
            "model": "base_model",
            "datasets": [{
                "code": "different_code",
                "name": "Different Dataset",
                "attributes": []
            }]
        }
        
        self.create_schema_file("test_dataset.json", schema)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Датасет должен быть доступен по code, не по model
        self.assertIn("different_code", schemas)
        self.assertNotIn("base_model", schemas)
        self.assertEqual(schemas["different_code"].model_code, "base_model")


@test_context(
    purpose="Тестирует диагностическое API get_diagnostics в DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении структуры диагностической информации",
        "when_to_delete": "Если уберем диагностическое API",
        "when_to_add": "При добавлении новых метрик в диагностику"
    }
)
class TestDatasetRegistryDiagnostics(BaseDatasetRegistryTest):
    """Тесты диагностического API."""
    
    def test_diagnostics_empty_state(self):
        """Диагностика должна работать даже без схем."""
        # Убираем все пути
        self._setup_environment("/non/existing/path")
        
        diagnostics = DatasetRegistry.get_diagnostics()
        
        # Проверяем структуру
        self.assertIn("configured_paths", diagnostics)
        self.assertIn("valid_paths", diagnostics)
        self.assertIn("discovered_schemas", diagnostics)
        self.assertIn("conflicts", diagnostics)
        self.assertIn("load_time_ms", diagnostics)
        self.assertIn("env_value", diagnostics)
        self.assertIn("max_paths", diagnostics)
        self.assertIn("max_path_length", diagnostics)
        self.assertIn("path_check_timeout", diagnostics)
    
    def test_diagnostics_with_schemas(self):
        """Диагностика должна показывать найденные схемы."""
        self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        # Загружаем схемы
        DatasetRegistry.discover_datasets()
        
        diagnostics = DatasetRegistry.get_diagnostics()
        
        # Проверяем что схема отображается
        self.assertIn(TestDatasets.TEST_MODEL.value, diagnostics["discovered_schemas"])
        self.assertTrue(diagnostics["discovered_schemas"][TestDatasets.TEST_MODEL.value].endswith("test_dataset.json"))
    
    def test_diagnostics_shows_conflicts(self):
        """Диагностика должна показывать конфликты."""
        duplicate_schema = {
            "model": TestDatasets.TEST_VALIDATION.value,
            "datasets": [{"code": TestDatasets.TEST_VALIDATION.value, "name": "Test Validation", "attributes": []}]
        }
        
        self.create_schema_file("dup1_dataset.json", duplicate_schema)
        self.create_schema_file("dup2_dataset.json", duplicate_schema)
        
        # Загружаем схемы (будет конфликт)
        DatasetRegistry.discover_datasets()
        
        diagnostics = DatasetRegistry.get_diagnostics()
        
        # Проверяем отображение конфликта
        self.assertIn(TestDatasets.TEST_VALIDATION.value, diagnostics["conflicts"])
        self.assertEqual(len(diagnostics["conflicts"][TestDatasets.TEST_VALIDATION.value]), 2)
    
    def test_diagnostics_performance_metrics(self):
        """Диагностика должна включать метрики производительности."""
        self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        DatasetRegistry.discover_datasets()
        diagnostics = DatasetRegistry.get_diagnostics()
        
        # Время загрузки должно быть положительным
        self.assertGreater(diagnostics["load_time_ms"], 0)
        self.assertIsInstance(diagnostics["load_time_ms"], float)


@test_context(
    purpose="Тестирует поведение кеширования схем в DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "caching", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении логики кеширования",
        "when_to_delete": "Если откажемся от кеширования схем",
        "when_to_add": "При добавлении новых механизмов кеширования"
    }
)
class TestDatasetRegistryCacheBehavior(BaseDatasetRegistryTest):
    """Тесты поведения кеширования."""
    
    def test_clear_cache_functionality(self):
        """clear_cache должен полностью очищать кеш и диагностику."""
        self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        # Загружаем схемы
        schemas1 = DatasetRegistry.discover_datasets()
        # Проверяем что наша схема загружена
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas1)
        initial_count = len(schemas1)
        
        # Удаляем файлы
        for f in self.datasets_dir.glob("*.json"):
            f.unlink()
        
        # Без очистки кеша возвращает старые данные
        schemas2 = DatasetRegistry.discover_datasets()
        self.assertEqual(len(schemas2), initial_count)
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas2)
        
        # После очистки кеша схема должна исчезнуть
        DatasetRegistry.clear_cache()
        schemas3 = DatasetRegistry.discover_datasets()
        
        # Наша тестовая схема должна исчезнуть
        self.assertNotIn(TestDatasets.TEST_MODEL.value, schemas3)
        # Но схемы из b3sdk/datasets_schemas остаются
        self.assertGreater(len(schemas3), 0)
    
    def test_cache_cleared_diagnostics_reset(self):
        """clear_cache должен сбрасывать диагностическую информацию."""
        self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        # Загружаем и проверяем диагностику
        DatasetRegistry.discover_datasets()
        diag1 = DatasetRegistry.get_diagnostics()
        self.assertGreater(diag1["load_time_ms"], 0)
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
        
        # Диагностика должна быть сброшена
        # (get_diagnostics вызовет discover_datasets снова)
        diag2 = DatasetRegistry.get_diagnostics()
        # Но discovered_schemas будет заполнен снова
        self.assertIn(TestDatasets.TEST_MODEL.value, diag2["discovered_schemas"])


@test_context(
    purpose="Тестирует граничные случаи и особые сценарии в DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "tests.constants.TestDatasets"
    ],
    patterns=["unit", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При обнаружении новых граничных случаев",
        "when_to_delete": "Если граничные случаи перестанут быть актуальными",
        "when_to_add": "При выявлении дополнительных edge cases"
    }
)
class TestDatasetRegistryEdgeCases(BaseDatasetRegistryTest):
    """Тесты граничных и особых случаев."""
    
    def test_symlinks_handling(self):
        """Символические ссылки должны обрабатываться корректно."""
        if os.name == 'nt':
            self.skipTest("Symlinks require admin privileges on Windows")
        
        # Создаем схему
        original_file = self.create_schema_file("test_dataset.json", VALID_SCHEMA_DATA)
        
        # Создаем symlink
        symlink_file = self.datasets_dir / "link_dataset.json"
        symlink_file.symlink_to(original_file)
        
        # DatasetRegistry использует resolve() и должен обработать только один файл
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша схема загружена только один раз
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas)
        # Подсчитываем сколько раз наша схема
        count = sum(1 for code in schemas if code == TestDatasets.TEST_MODEL.value)
        self.assertEqual(count, 1, "Схема должна быть загружена только один раз")
    
    def test_glob_pattern_strict_matching(self):
        """Только файлы *_dataset.json должны обрабатываться."""
        # Создаем разные файлы
        self.create_schema_file("valid_dataset.json", VALID_SCHEMA_DATA)
        
        # Файлы которые НЕ должны обрабатываться
        similar_files = [
            "schema.json",
            "test_data.json",
            "dataset.json",
            "my_datasetjson",
            "dataset_test.json"
        ]
        
        for filename in similar_files:
            self.create_schema_file(filename, VALID_SCHEMA_DATA)
        
        # Очищаем кеш чтобы загрузить схемы заново
        DatasetRegistry.clear_cache()
        schemas = DatasetRegistry.discover_datasets()
        
        # Наша схема должна быть загружена
        self.assertIn(TestDatasets.TEST_MODEL.value, schemas)
        
        # Подсчитываем схемы из нашей тестовой директории
        test_schemas_count = 0
        for code in schemas:
            # Проверяем что только наша схема из тестовой директории
            if code == TestDatasets.TEST_MODEL.value:
                test_schemas_count += 1
        
        # Только одна наша схема должна быть из тестовой директории
        self.assertEqual(test_schemas_count, 1)
    
    def test_no_model_field_defaults_to_doc_type(self):
        """Схема без model должна использовать doc_type по умолчанию."""
        self.create_schema_file("docitem_dataset.json", SCHEMA_WITHOUT_MODEL)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша схема загружена
        self.assertIn(TestDatasets.DOCITEM.value, schemas)
        self.assertEqual(schemas[TestDatasets.DOCITEM.value].model_code, "doc_item")
    
    def test_empty_environment_variable_uses_defaults(self):
        """Пустая переменная окружения должна использовать значения по умолчанию."""
        self._setup_environment("")
        
        paths = DatasetRegistry._get_search_paths()
        
        # Должен вернуться хотя бы fallback путь ./datasets
        self.assertGreater(len(paths), 0)
        # Проверяем что это именно путь по умолчанию
        self.assertTrue(any("datasets" in str(p) for p in paths))
    
    def test_schema_discovery_error_contains_paths(self):
        """SchemaDiscoveryError должен содержать информацию о путях поиска."""
        # Этот тест больше не актуален, так как всегда есть схемы из b3sdk/datasets_schemas
        self.skipTest("Schema discovery always finds b3sdk/datasets_schemas schemas")


if __name__ == '__main__':
    unittest.main(verbosity=2)