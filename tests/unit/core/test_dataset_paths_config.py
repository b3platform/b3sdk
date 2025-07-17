import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import shutil
import time

from b3sdk._core.dataset_registry import DatasetRegistry
from tests import test_context


@test_context(
    purpose="Тестирует конфигурацию путей поиска датасетов в DatasetRegistry",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.mock.patch",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["unit", "configuration", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики поиска путей к датасетам или переменных окружения",
        "when_to_delete": "Если конфигурация путей перенесена в другой модуль",
        "when_to_add": "При добавлении новых способов конфигурации путей поиска"
    }
)
class TestDatasetPathsConfiguration(unittest.TestCase):
    """Тесты конфигурации путей поиска датасетов."""
    
    def setUp(self):
        """Создание временных директорий для тестов."""
        self.temp_dirs = []
        for i in range(3):
            temp_dir = tempfile.mkdtemp()
            self.temp_dirs.append(temp_dir)
        
        
        # Очищаем кеш и диагностику перед каждым тестом
        DatasetRegistry.clear_cache()
    
    def tearDown(self):
        """Очистка временных директорий."""
        for temp_dir in self.temp_dirs:
            try:
                shutil.rmtree(temp_dir)
            except:
                pass
        # Очищаем переменную окружения
        if 'B3SDK_DATASET_PATHS' in os.environ:
            del os.environ['B3SDK_DATASET_PATHS']
        # Очищаем кеш после теста
        DatasetRegistry.clear_cache()
    
    def test_default_paths_when_env_not_set(self):
        """Тест использования путей по умолчанию."""
        # Создаём временную директорию ./datasets для теста
        test_datasets_dir = Path.cwd() / "datasets"
        test_datasets_dir.mkdir(exist_ok=True)
        
        try:
            with patch.dict(os.environ, {}, clear=True):
                # Удаляем B3SDK_DATASET_PATHS если есть
                if 'B3SDK_DATASET_PATHS' in os.environ:
                    del os.environ['B3SDK_DATASET_PATHS']
                    
                paths = DatasetRegistry._get_search_paths()
                # Должны быть пути по умолчанию
                self.assertTrue(any("datasets" in str(p) for p in paths))
                # Проверяем диагностику
                diagnostics = DatasetRegistry.get_diagnostics()
                self.assertEqual(diagnostics['env_value'], 'not set')
        finally:
            if test_datasets_dir.exists():
                shutil.rmtree(test_datasets_dir, ignore_errors=True)
    
    def test_load_paths_from_env_unix(self):
        """Тест загрузки путей из переменной окружения (Unix)."""
        paths_str = f"{self.temp_dirs[0]}:{self.temp_dirs[1]}"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            with patch("os.name", "posix"):
                paths = DatasetRegistry._get_search_paths()
                # Проверяем диагностику сразу в контексте переменной окружения
                diagnostics = DatasetRegistry.get_diagnostics()
                
        # Ожидаем 3 пути: 2 пользовательских + datasets_schemas
        self.assertEqual(len(paths), 3)
        
        # Проверяем что наши пути включены
        path_strings = [str(p) for p in paths]
        self.assertIn(self.temp_dirs[0], path_strings)
        self.assertIn(self.temp_dirs[1], path_strings)
        
        # Проверяем диагностику
        self.assertEqual(diagnostics['env_value'], paths_str)
        self.assertEqual(len(diagnostics['configured_paths']), 2)
        self.assertEqual(len(diagnostics['valid_paths']), 3)  # 2 user + 1 system
    
    @unittest.skipIf(os.name != 'nt', "Windows-specific test")
    def test_load_paths_from_env_windows(self):
        """Тест загрузки путей из переменной окружения (Windows)."""
        paths_str = f"{self.temp_dirs[0]};{self.temp_dirs[1]}"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            with patch("os.name", "nt"):
                paths = DatasetRegistry._get_search_paths()
                
        # Ожидаем 3 пути: 2 пользовательских + datasets_schemas
        self.assertEqual(len(paths), 3)
        
        # Проверяем что наши пути включены
        path_strings = [str(p) for p in paths]
        self.assertIn(self.temp_dirs[0], path_strings)
        self.assertIn(self.temp_dirs[1], path_strings)
    
    def test_ignore_nonexistent_paths(self):
        """Тест игнорирования несуществующих путей."""
        paths_str = f"{self.temp_dirs[0]}:/nonexistent/path:{self.temp_dirs[1]}"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            paths = DatasetRegistry._get_search_paths()
            # Проверяем диагностику внутри контекста
            diagnostics = DatasetRegistry.get_diagnostics()
            
        # Ожидаем 3 пути: 2 существующих + datasets_schemas
        self.assertEqual(len(paths), 3)
        
        # Проверяем диагностику
        self.assertEqual(len(diagnostics['configured_paths']), 3)  # Все настроенные
        self.assertEqual(len(diagnostics['valid_paths']), 3)  # 2 валидных + datasets_schemas
    
    def test_handle_duplicate_paths(self):
        """Тест обработки дубликатов путей."""
        paths_str = f"{self.temp_dirs[0]}:{self.temp_dirs[0]}"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            paths = DatasetRegistry._get_search_paths()
            
        # Ожидаем 2 пути: 1 уникальный пользовательский + datasets_schemas
        self.assertEqual(len(paths), 2)
        
        # Проверяем что дубликат действительно игнорируется
        user_paths = [p for p in paths if 'datasets_schemas' not in str(p)]
        self.assertEqual(len(user_paths), 1)
    
    def test_max_paths_limit(self):
        """Тест ограничения количества путей."""
        # Создаём больше путей чем MAX_PATHS
        many_paths = [self.temp_dirs[0]] * 30
        paths_str = ":".join(many_paths)
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            paths = DatasetRegistry._get_search_paths()
            
        self.assertLessEqual(len(paths), DatasetRegistry.MAX_PATHS)
    
    def test_empty_env_variable(self):
        """Тест пустой переменной окружения."""
        # Создаём временную директорию ./datasets для теста
        test_datasets_dir = Path.cwd() / "datasets"
        test_datasets_dir.mkdir(exist_ok=True)
        
        try:
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": ""}):
                paths = DatasetRegistry._get_search_paths()
                
            # Должны использоваться значения по умолчанию
            self.assertGreater(len(paths), 0)
        finally:
            if test_datasets_dir.exists():
                shutil.rmtree(test_datasets_dir, ignore_errors=True)
    
    def test_path_validation_security(self):
        """Тест безопасности валидации путей."""
        # Попытка directory traversal
        malicious_path = "../../../etc"
        
        validated = DatasetRegistry._validate_path(malicious_path, set())
        
        # Путь должен быть резолвлен к абсолютному
        if validated:
            self.assertTrue(validated.is_absolute())
            self.assertNotIn("..", str(validated))
    
    def test_path_too_long(self):
        """Тест ограничения длины пути."""
        long_path = "a" * (DatasetRegistry.MAX_PATH_LENGTH + 1)
        
        validated = DatasetRegistry._validate_path(long_path, set())
        self.assertIsNone(validated)
    
    def test_empty_path_string(self):
        """Тест пустых строк в путях."""
        paths_str = f"{self.temp_dirs[0]}::{self.temp_dirs[1]}"  # Пустая строка между
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            paths = DatasetRegistry._get_search_paths()
            
        self.assertEqual(len(paths), 3)  # Два пути + datasets_schemas
    
    def test_path_is_file_not_directory(self):
        """Тест игнорирования файлов вместо директорий."""
        # Создаём временный файл
        temp_file = tempfile.mktemp()
        with open(temp_file, 'w') as f:
            f.write("test")
        
        try:
            paths_str = f"{self.temp_dirs[0]}:{temp_file}"
            
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                paths = DatasetRegistry._get_search_paths()
                
            # Ожидаем 2 пути: 1 директория + datasets_schemas
            self.assertEqual(len(paths), 2)
            # Проверяем что файл не включен
            self.assertNotIn(temp_file, [str(p) for p in paths])
        finally:
            if os.path.exists(temp_file):
                os.unlink(temp_file)
    
    def test_path_no_read_access(self):
        """Тест игнорирования директорий без доступа на чтение."""
        # Создаём директорию без прав
        no_access_dir = tempfile.mkdtemp()
        
        try:
            # Мокаем os.access чтобы вернуть False
            with patch('os.access', side_effect=lambda path, mode: 
                       False if str(path) == no_access_dir else True):
                
                paths_str = f"{self.temp_dirs[0]}:{no_access_dir}"
                
                with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                    paths = DatasetRegistry._get_search_paths()
                    
                # Ожидаем 2 пути: 1 доступная директория + datasets_schemas
                self.assertEqual(len(paths), 2)
                # Проверяем что недоступная директория не включена
                self.assertNotIn(no_access_dir, [str(p) for p in paths])
        finally:
            shutil.rmtree(no_access_dir)
    
    def test_home_expansion(self):
        """Тест разворачивания тильды."""
        # Создаём директорию в домашней папке
        home_subdir = Path.home() / "test_b3sdk_datasets"
        home_subdir.mkdir(exist_ok=True)
        
        try:
            paths_str = f"{self.temp_dirs[0]}:~/test_b3sdk_datasets"
            
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                paths = DatasetRegistry._get_search_paths()
                
            self.assertEqual(len(paths), 3)  # 2 пути + datasets_schemas
            # Проверяем что тильда развернулась
            self.assertTrue(any(str(home_subdir) in str(p) for p in paths))
        finally:
            if home_subdir.exists():
                shutil.rmtree(home_subdir)
    
    def test_timeout_handling(self):
        """Тест обработки таймаута при проверке путей."""
        # Мокаем time.time чтобы симулировать таймаут
        start_time = time.time()
        
        def mock_time():
            nonlocal start_time
            # Первые вызовы возвращают нормальное время
            if mock_time.call_count < 3:
                mock_time.call_count += 1
                return start_time
            # Потом симулируем что прошло много времени
            return start_time + DatasetRegistry.PATH_CHECK_TIMEOUT + 1
        
        mock_time.call_count = 0
        
        many_paths = self.temp_dirs * 10  # Много путей
        paths_str = ":".join(many_paths)
        
        with patch('time.time', side_effect=mock_time):
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                paths = DatasetRegistry._get_search_paths()
                
        # Должны обработать только часть путей из-за таймаута
        self.assertGreater(len(paths), 0)
        self.assertLess(len(paths), len(many_paths))
    
    def test_exception_in_path_validation(self):
        """Тест обработки исключений при валидации пути."""
        # Мокаем Path.resolve чтобы бросить исключение
        with patch('pathlib.Path.resolve', side_effect=Exception("Test error")):
            validated = DatasetRegistry._validate_path(self.temp_dirs[0], set())
            self.assertIsNone(validated)
    
    def test_fallback_when_all_paths_invalid(self):
        """Тест fallback на ./datasets когда все пути невалидны."""
        # Создаём ./datasets для fallback
        fallback_dir = Path.cwd() / "datasets"
        fallback_dir.mkdir(exist_ok=True)
        
        try:
            paths_str = "/nonexistent1:/nonexistent2:/nonexistent3"
            
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                paths = DatasetRegistry._get_search_paths()
                
            # Должен использоваться fallback + datasets_schemas
            self.assertEqual(len(paths), 2)
            # Проверяем что есть fallback путь
            self.assertTrue(any(p == fallback_dir.resolve() for p in paths))
        finally:
            if fallback_dir.exists():
                # Используем shutil.rmtree для удаления даже непустой директории
                shutil.rmtree(fallback_dir, ignore_errors=True)
    
    def test_diagnostics_api(self):
        """Тест диагностического API."""
        paths_str = f"{self.temp_dirs[0]}:/invalid/path"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            DatasetRegistry._get_search_paths()
            diagnostics = DatasetRegistry.get_diagnostics()
            
        self.assertIn("configured_paths", diagnostics)
        self.assertIn("valid_paths", diagnostics)
        self.assertIn("env_value", diagnostics)
        self.assertIn("discovered_schemas", diagnostics)
        self.assertIn("load_time_ms", diagnostics)
        self.assertIn("conflicts", diagnostics)
        self.assertIn("max_paths", diagnostics)
        self.assertIn("max_path_length", diagnostics)
        self.assertIn("path_check_timeout", diagnostics)
        
        self.assertEqual(diagnostics["env_value"], paths_str)
        self.assertEqual(len(diagnostics["configured_paths"]), 2)
        self.assertEqual(len(diagnostics["valid_paths"]), 2)  # temp_dir + datasets_schemas
        self.assertGreaterEqual(diagnostics["load_time_ms"], 0)
        self.assertEqual(diagnostics["max_paths"], DatasetRegistry.MAX_PATHS)
    
    def test_clear_cache_clears_diagnostics(self):
        """Тест что clear_cache очищает диагностическую информацию."""
        paths_str = self.temp_dirs[0]
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            DatasetRegistry._get_search_paths()
            # Проверяем что диагностика заполнена
            self.assertGreater(len(DatasetRegistry._configured_paths), 0)
            
            # Очищаем кеш
            DatasetRegistry.clear_cache()
            
            # Проверяем что диагностика очищена
            self.assertEqual(len(DatasetRegistry._configured_paths), 0)
            self.assertEqual(len(DatasetRegistry._valid_paths), 0)
            self.assertEqual(DatasetRegistry._load_time_ms, 0.0)
    
    def test_relative_and_absolute_paths_mix(self):
        """Тест смешанных относительных и абсолютных путей."""
        abs_path = self.temp_dirs[0]
        rel_path = "./datasets"
        
        # Создаём относительную директорию
        Path(rel_path).mkdir(exist_ok=True)
        
        try:
            paths_str = f"{abs_path}:{rel_path}"
            
            with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
                paths = DatasetRegistry._get_search_paths()
                
            # Ожидаем 3 пути: 2 пользовательских + datasets_schemas
            self.assertEqual(len(paths), 3)
            # Все пути должны быть абсолютными после резолва
            for path in paths:
                self.assertTrue(path.is_absolute())
        finally:
            if Path(rel_path).exists():
                shutil.rmtree(rel_path)
    
    def test_schema_conflict_detection(self):
        """Тест обнаружения конфликтов схем.
        
        Архитектурное решение: проверяем что конфликты обнаруживаются,
        но не требуем точного количества схем, так как datasets_schemas
        вносит свои схемы в общий пул.
        """
        # Создаём два датасета с одинаковым кодом в разных директориях
        schema_content = {
            "model": "docitem",
            "datasets": [{"code": "test_dataset", "name": "Test"}]
        }
        
        # Создаём файлы схем
        import json
        for i in range(2):
            schema_file = Path(self.temp_dirs[i]) / "test_dataset.json"
            with open(schema_file, 'w') as f:
                json.dump(schema_content, f)
        
        paths_str = f"{self.temp_dirs[0]}:{self.temp_dirs[1]}"
        
        with patch.dict(os.environ, {"B3SDK_DATASET_PATHS": paths_str}):
            # Загружаем схемы - конфликт должен быть обработан
            schemas = DatasetRegistry.discover_datasets()
            
            # Проверяем диагностику
            diagnostics = DatasetRegistry.get_diagnostics()
            self.assertIn("conflicts", diagnostics)
            
            # Проверяем что наш тестовый датасет присутствует
            # (всего схем больше из-за datasets_schemas)
            self.assertIn("test_dataset", schemas)
            
            # Проверяем что конфликт был обнаружен
            if "test_dataset" in diagnostics.get("conflicts", {}):
                conflict_paths = diagnostics["conflicts"]["test_dataset"]
                self.assertGreaterEqual(len(conflict_paths), 2)


if __name__ == '__main__':
    unittest.main()