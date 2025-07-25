"""
Тесты для B3PlatformClient.

Test-Driven Development для клиента платформы.
"""
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from b3sdk._types.exceptions import DatasetNotFoundError, DatasetExistsError, ValidationError


class TestB3PlatformClient(unittest.TestCase):
    """Тесты для B3PlatformClient.
    
    Архитектурное решение:
    - Unit тесты полностью изолированы от файловой системы
    - DatasetStorageService всегда мокается в unit тестах
    - Реальная работа с FS только в интеграционных тестах
    - Это обеспечивает быстроту, надежность и отсутствие побочных эффектов
    """
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем mock адаптера
        self.mock_adapter = Mock()
    
    def test_no_files_created_in_unit_tests(self):
        """Проверка что unit тесты НЕ создают файлы в файловой системе.
        
        Это контрактный тест - unit тесты должны быть полностью изолированы.
        """
        # Arrange
        import os
        from b3sdk._core.platform.client import B3PlatformClient
        
        # Запоминаем текущее состояние директорий
        initial_datasets_exists = os.path.exists("./datasets")
        initial_schemas_exists = os.path.exists("./schemas")
        
        with patch('b3sdk._core.platform.client.DatasetStorageService') as mock_storage_class:
            # Настраиваем mock
            mock_storage = Mock()
            mock_storage_class.return_value = mock_storage
            mock_storage.save_dataset.return_value = Path("./datasets/test.json")
            
            client = B3PlatformClient(adapter=self.mock_adapter)
            self.mock_adapter._export_dataset_schema.return_value = {"test": "data"}
            
            # Act
            result = client.get_dataset("test")
            
            # Assert
            # Проверяем что директории НЕ были созданы
            self.assertEqual(os.path.exists("./datasets"), initial_datasets_exists)
            self.assertEqual(os.path.exists("./schemas"), initial_schemas_exists)
            
            # Проверяем что файл НЕ был создан
            self.assertFalse(os.path.exists("./datasets/test.json"))
            
            # Но результат корректный
            self.assertTrue(result.success)
        
    def test_client_creation(self):
        """Проверка создания клиента платформы."""
        # Act
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Assert
        self.assertIsNotNone(client)
        self.assertEqual(client._adapter, self.mock_adapter)
    
    @patch('b3sdk._core.platform.client.DatasetStorageService')
    def test_get_dataset_success(self, mock_storage_service_class):
        """Проверка успешной загрузки датасета."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        from b3sdk._core.platform.types import GetDatasetResult
        
        # Настраиваем mock storage service
        mock_storage = Mock()
        mock_storage_service_class.return_value = mock_storage
        mock_storage.save_dataset.return_value = Path("./datasets/orders.json")
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock адаптера
        mock_schema = {
            "name": "Заказы",
            "fields": {
                "id": {"type": "int"},
                "status": {"type": "string"}
            }
        }
        self.mock_adapter._export_dataset_schema.return_value = mock_schema
        
        # Act
        result = client.get_dataset("orders")
        
        # Assert
        self.assertIsInstance(result, GetDatasetResult)
        self.assertTrue(result.success)
        self.assertEqual(result.dataset_code, "orders")
        self.assertEqual(result.saved_path.name, "orders.json")
        self.assertIn("datasets", str(result.saved_path))
        self.assertIn("successfully", result.message.lower())
        self.assertIsInstance(result.timestamp, datetime)
        
        # Проверяем что адаптер был вызван
        self.mock_adapter._export_dataset_schema.assert_called_once_with("orders")
        
        # Проверяем что storage service был использован корректно
        mock_storage.save_dataset.assert_called_once_with(
            dataset_code="orders",
            data=mock_schema,
            save_path=None,
            overwrite=False
        )
    
    @patch('b3sdk._core.platform.client.DatasetStorageService')
    def test_get_dataset_with_custom_path(self, mock_storage_service_class):
        """Проверка загрузки с указанием пути сохранения."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        # Настраиваем mock storage service
        mock_storage = Mock()
        mock_storage_service_class.return_value = mock_storage
        mock_storage.save_dataset.return_value = Path("./schemas/orders.json")
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock
        self.mock_adapter._export_dataset_schema.return_value = {"name": "Test"}
        
        # Act
        result = client.get_dataset("orders", save_path="./schemas/")
        
        # Assert
        self.assertEqual(result.saved_path.name, "orders.json")
        self.assertIn("schemas", str(result.saved_path))
        self.assertTrue(result.success)
        
        # Проверяем правильность вызова storage service
        mock_storage.save_dataset.assert_called_once_with(
            dataset_code="orders",
            data={"name": "Test"},
            save_path="./schemas/",
            overwrite=False
        )
    
    @patch('b3sdk._core.platform.client.DatasetStorageService')
    def test_get_dataset_with_file_path(self, mock_storage_service_class):
        """Проверка загрузки с полным путём к файлу."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        # Настраиваем mock storage service
        mock_storage = Mock()
        mock_storage_service_class.return_value = mock_storage
        mock_storage.save_dataset.return_value = Path("./data/my_orders.json")
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock
        self.mock_adapter._export_dataset_schema.return_value = {"name": "Test"}
        
        # Act
        result = client.get_dataset("orders", save_path="./data/my_orders.json")
        
        # Assert
        self.assertEqual(result.saved_path.name, "my_orders.json")
        self.assertIn("data", str(result.saved_path))
        
        # Проверяем правильность вызова storage service
        mock_storage.save_dataset.assert_called_once_with(
            dataset_code="orders",
            data={"name": "Test"},
            save_path="./data/my_orders.json",
            overwrite=False
        )
    
    @patch('b3sdk._core.platform.client.DatasetStorageService')
    def test_get_dataset_overwrites_existing(self, mock_storage_service_class):
        """Проверка перезаписи существующего файла."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        # Настраиваем mock storage service
        mock_storage = Mock()
        mock_storage_service_class.return_value = mock_storage
        mock_storage.save_dataset.return_value = Path("./datasets/orders.json")
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock
        self.mock_adapter._export_dataset_schema.return_value = {"name": "Test"}
        
        # Act
        result = client.get_dataset("orders", overwrite=True)
        
        # Assert
        self.assertTrue(result.success)
        self.assertIn("overwrit", result.message.lower())
        
        # Проверяем что overwrite передан в storage service
        mock_storage.save_dataset.assert_called_once_with(
            dataset_code="orders",
            data={"name": "Test"},
            save_path=None,
            overwrite=True
        )
    
    @patch('b3sdk._core.platform.client.DatasetStorageService')
    def test_get_dataset_raises_on_existing_without_overwrite(self, mock_storage_service_class):
        """Проверка исключения при попытке перезаписи без флага."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        # Настраиваем mock storage service чтобы выбросить исключение
        mock_storage = Mock()
        mock_storage_service_class.return_value = mock_storage
        mock_storage.save_dataset.side_effect = DatasetExistsError(
            "Dataset 'orders' already exists at path ./datasets/orders.json"
        )
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock адаптера
        self.mock_adapter._export_dataset_schema.return_value = {"name": "Test"}
        
        # Act & Assert
        with self.assertRaises(DatasetExistsError) as cm:
            client.get_dataset("orders", overwrite=False)
        
        self.assertIn("already exists", str(cm.exception))
    
    def test_get_dataset_handles_not_found(self):
        """Проверка обработки случая когда датасет не найден."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock чтобы выбросить исключение
        self.mock_adapter._export_dataset_schema.side_effect = \
            DatasetNotFoundError("Dataset 'orders' not found on platform")
        
        # Act & Assert
        with self.assertRaises(DatasetNotFoundError) as cm:
            client.get_dataset("orders")
        
        self.assertIn("orders", str(cm.exception))
    
    def test_get_dataset_validates_code(self):
        """Проверка валидации кода датасета."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Act & Assert
        with self.assertRaises(ValidationError) as cm:
            client.get_dataset("")  # Пустой код
        
        self.assertIn("empty", str(cm.exception).lower())
        
        with self.assertRaises(ValidationError) as cm2:
            client.get_dataset("invalid code!")  # Невалидные символы
        
        self.assertIn("invalid characters", str(cm2.exception))
    
    def test_list_datasets_success(self):
        """Проверка получения списка датасетов."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        from b3sdk._core.platform.types import DatasetInfo
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock адаптера
        mock_datasets = [
            {"name": "orders", "label": "Заказы", "description": "Информация о заказах"},
            {"name": "products", "label": "Товары", "description": None}
        ]
        self.mock_adapter._list_datasets.return_value = mock_datasets
        
        # Act
        datasets = client.list_datasets()
        
        # Assert
        self.assertEqual(len(datasets), 2)
        self.assertIsInstance(datasets[0], DatasetInfo)
        self.assertEqual(datasets[0].code, "orders")
        self.assertEqual(datasets[0].name, "Заказы")
        self.assertEqual(datasets[0].description, "Информация о заказах")
        self.assertTrue(datasets[0].available)
        
        self.assertEqual(datasets[1].code, "products")
        self.assertEqual(datasets[1].name, "Товары")
        self.assertIsNone(datasets[1].description)
    
    def test_list_datasets_empty(self):
        """Проверка получения пустого списка датасетов."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Настраиваем mock
        self.mock_adapter._list_datasets.return_value = []
        
        # Act
        datasets = client.list_datasets()
        
        # Assert
        self.assertEqual(datasets, [])
        self.assertIsInstance(datasets, list)
    
    def test_sync_dataset_not_implemented(self):
        """Проверка что sync_dataset выбрасывает NotImplementedError."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Act & Assert
        with self.assertRaises(NotImplementedError) as cm:
            client.sync_dataset("orders")
        
        self.assertIn("v1.1", str(cm.exception))
    
    def test_delete_dataset_not_implemented(self):
        """Проверка что delete_dataset выбрасывает NotImplementedError."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        
        client = B3PlatformClient(adapter=self.mock_adapter)
        
        # Act & Assert
        with self.assertRaises(NotImplementedError) as cm:
            client.delete_dataset("orders")
        
        self.assertIn("v1.2", str(cm.exception))


class TestB3PlatformClientIntegration(unittest.TestCase):
    """Интеграционные тесты B3PlatformClient с DatasetStorageService."""
    
    def test_get_dataset_uses_storage_service(self):
        """Проверка что get_dataset использует DatasetStorageService."""
        # Arrange
        from b3sdk._core.platform.client import B3PlatformClient
        import tempfile
        import shutil
        
        mock_adapter = Mock()
        mock_adapter._export_dataset_schema.return_value = {"name": "Test", "type": "dataset"}
        
        # Создаем временную директорию для теста
        temp_dir = tempfile.mkdtemp()
        
        try:
            client = B3PlatformClient(adapter=mock_adapter)
            
            # Act
            result = client.get_dataset("orders", save_path=temp_dir)
            
            # Assert
            # Проверяем что файл действительно создан
            # Согласно DatasetStorageService, имя файла будет orders_dataset.json
            expected_path = Path(temp_dir) / "orders_dataset.json"
            self.assertTrue(expected_path.exists())
            
            # Проверяем содержимое файла
            import json
            with open(expected_path, 'r') as f:
                saved_data = json.load(f)
            
            self.assertEqual(saved_data, {"name": "Test", "type": "dataset"})
            self.assertTrue(result.success)
            self.assertEqual(result.saved_path, expected_path)
            
        finally:
            # Очистка
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()