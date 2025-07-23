"""
Тесты для DatasetStorageService.

Test-Driven Development для сервиса работы с файловой системой.
"""
import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import Mock, patch, mock_open
from b3sdk._types.exceptions import DatasetExistsError, ValidationError


class TestDatasetStorageService(unittest.TestCase):
    """Тесты для DatasetStorageService."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем временную директорию для тестов
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir)
    
    def tearDown(self):
        """Очистка после тестов."""
        # Удаляем временную директорию
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_service_creation(self):
        """Проверка создания сервиса."""
        # Act
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Assert
        self.assertIsNotNone(service)
        self.assertEqual(service.DEFAULT_DATASETS_DIR, "./datasets")
    
    def test_resolve_path_default(self):
        """Проверка определения пути по умолчанию."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Act
        resolved = service.resolve_path("orders", None)
        
        # Assert
        self.assertEqual(resolved, Path("./datasets/orders_dataset.json").resolve())
    
    def test_resolve_path_custom_directory(self):
        """Проверка определения пути с пользовательской директорией."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Act
        resolved = service.resolve_path("orders", "./schemas/")
        
        # Assert
        self.assertEqual(resolved, Path("./schemas/orders_dataset.json").resolve())
    
    def test_resolve_path_custom_file(self):
        """Проверка определения пути с полным путём к файлу."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Act
        resolved = service.resolve_path("orders", "./data/my_orders.json")
        
        # Assert
        self.assertEqual(resolved, Path("./data/my_orders.json").resolve())
    
    def test_save_dataset_creates_directory(self):
        """Проверка создания директории при сохранении."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        test_data = {"name": "Test Dataset", "fields": {}}
        
        # Путь в несуществующую директорию
        save_path = self.temp_path / "new_dir" / "test.json"
        
        # Act
        result = service.save_dataset(
            dataset_code="test",
            data=test_data,
            save_path=str(save_path),
            overwrite=False
        )
        
        # Assert
        self.assertTrue(save_path.exists())
        self.assertEqual(result, save_path)
        
        # Проверяем содержимое файла
        with open(save_path, 'r') as f:
            saved_data = json.load(f)
        self.assertEqual(saved_data, test_data)
    
    def test_save_dataset_raises_on_existing_file(self):
        """Проверка исключения при попытке перезаписи без флага."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        existing_file = self.temp_path / "existing.json"
        existing_file.write_text('{"existing": true}')
        
        # Act & Assert
        with self.assertRaises(DatasetExistsError) as cm:
            service.save_dataset(
                dataset_code="test",
                data={"new": "data"},
                save_path=str(existing_file),
                overwrite=False
            )
        
        self.assertIn("already exists", str(cm.exception))
        self.assertIn("overwrite=True", str(cm.exception))
    
    def test_save_dataset_overwrites_with_flag(self):
        """Проверка перезаписи существующего файла с флагом."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        existing_file = self.temp_path / "existing.json"
        existing_file.write_text('{"old": "data"}')
        new_data = {"new": "data"}
        
        # Act
        result = service.save_dataset(
            dataset_code="test",
            data=new_data,
            save_path=str(existing_file),
            overwrite=True
        )
        
        # Assert
        self.assertEqual(result, existing_file)
        with open(existing_file, 'r') as f:
            saved_data = json.load(f)
        self.assertEqual(saved_data, new_data)
    
    @patch('tempfile.mkstemp')
    @patch('pathlib.Path.replace')
    def test_atomic_write(self, mock_replace, mock_mkstemp):
        """Проверка атомарной записи через временный файл."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Настраиваем mock для временного файла
        temp_fd = 123
        temp_path = "/tmp/.test_12345.tmp"
        mock_mkstemp.return_value = (temp_fd, temp_path)
        
        target_path = Path("/test/target.json")
        test_data = {"test": "data"}
        
        # Act
        with patch('builtins.open', mock_open()) as m:
            service._atomic_write(target_path, test_data)
        
        # Assert
        # Проверяем создание временного файла в правильной директории
        mock_mkstemp.assert_called_once_with(
            dir=target_path.parent,
            prefix=".target_",
            suffix=".tmp"
        )
        
        # Проверяем запись данных
        m.assert_called_once_with(temp_fd, 'w', encoding='utf-8')
        handle = m()
        
        # Проверяем что json.dump был вызван с правильными параметрами
        written_content = ''.join(call.args[0] for call in handle.write.call_args_list)
        self.assertIn('"test":', written_content)
        self.assertIn('"data"', written_content)
        
        # Проверяем атомарный rename
        mock_replace.assert_called_once()
    
    def test_validate_path_prevents_directory_traversal(self):
        """Проверка защиты от directory traversal атак."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Act & Assert - путь выходит за пределы текущей директории
        with self.assertRaises(ValidationError) as cm:
            service._validate_path("../../etc/passwd")
        
        self.assertIn("Path must be within project directory", str(cm.exception))
    
    def test_ensure_directory_creates_nested_paths(self):
        """Проверка создания вложенных директорий."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        nested_path = self.temp_path / "level1" / "level2" / "level3"
        
        # Act
        service._ensure_directory(nested_path)
        
        # Assert
        self.assertTrue(nested_path.exists())
        self.assertTrue(nested_path.is_dir())


class TestDatasetStorageServiceErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок в DatasetStorageService."""
    
    def test_atomic_write_cleans_up_on_error(self):
        """Проверка удаления временного файла при ошибке."""
        # Arrange
        from b3sdk._core.platform.storage_service import DatasetStorageService
        
        service = DatasetStorageService()
        
        # Создаем временный файл для теста
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            temp_file_path = Path(tf.name)
        
        # Используем фиктивный file descriptor
        fake_fd = 999
        
        # Настраиваем mock чтобы вызвать ошибку при записи
        with patch('tempfile.mkstemp', return_value=(fake_fd, str(temp_file_path))):
            with patch('builtins.open', mock_open()):
                with patch('json.dump', side_effect=Exception("Write error")):
                    
                    # Act & Assert
                    with self.assertRaises(Exception):
                        service._atomic_write(Path("/test/target.json"), {"data": "test"})
                    
                    # Проверяем что временный файл был удален
                    self.assertFalse(temp_file_path.exists())


if __name__ == '__main__':
    unittest.main()