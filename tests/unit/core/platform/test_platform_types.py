"""
Тесты для типов данных platform module.

Test-Driven Development для типов GetDatasetResult и DatasetInfo.
"""
import unittest
from datetime import datetime
from pathlib import Path


class TestGetDatasetResult(unittest.TestCase):
    """Тесты для типа GetDatasetResult."""
    
    def test_create_success_result(self):
        """Проверка создания успешного результата."""
        # Arrange & Act
        from b3sdk._core.platform.types import GetDatasetResult
        
        result = GetDatasetResult(
            success=True,
            dataset_code="orders",
            saved_path=Path("./datasets/orders.json"),
            message="Dataset 'orders' successfully saved",
            timestamp=datetime.now()
        )
        
        # Assert
        self.assertTrue(result.success)
        self.assertEqual(result.dataset_code, "orders")
        self.assertEqual(result.saved_path, Path("./datasets/orders.json"))
        self.assertEqual(result.message, "Dataset 'orders' successfully saved")
        self.assertIsInstance(result.timestamp, datetime)
    
    def test_result_is_immutable(self):
        """Проверка что результат immutable (frozen dataclass)."""
        # Arrange
        from b3sdk._core.platform.types import GetDatasetResult
        
        result = GetDatasetResult(
            success=True,
            dataset_code="orders",
            saved_path=Path("./datasets/orders.json"),
            message="Success",
            timestamp=datetime.now()
        )
        
        # Act & Assert
        with self.assertRaises(AttributeError):
            result.success = False
    
    def test_result_with_failure(self):
        """Проверка создания результата с ошибкой."""
        # Arrange & Act
        from b3sdk._core.platform.types import GetDatasetResult
        
        result = GetDatasetResult(
            success=False,
            dataset_code="orders",
            saved_path=Path(""),  # Пустой путь при ошибке
            message="Network error occurred",
            timestamp=datetime.now()
        )
        
        # Assert
        self.assertFalse(result.success)
        self.assertEqual(result.message, "Network error occurred")
        self.assertEqual(result.saved_path, Path(""))


class TestDatasetInfo(unittest.TestCase):
    """Тесты для типа DatasetInfo."""
    
    def test_create_dataset_info(self):
        """Проверка создания информации о датасете."""
        # Arrange & Act
        from b3sdk._core.platform.types import DatasetInfo
        
        info = DatasetInfo(
            code="orders",
            name="Заказы",
            description="Информация о заказах",
            available=True
        )
        
        # Assert
        self.assertEqual(info.code, "orders")
        self.assertEqual(info.name, "Заказы")
        self.assertEqual(info.description, "Информация о заказах")
        self.assertTrue(info.available)
    
    def test_dataset_info_optional_description(self):
        """Проверка что описание опционально."""
        # Arrange & Act
        from b3sdk._core.platform.types import DatasetInfo
        
        info = DatasetInfo(
            code="products",
            name="Товары",
            description=None,
            available=True
        )
        
        # Assert
        self.assertIsNone(info.description)
    
    def test_dataset_info_is_immutable(self):
        """Проверка что DatasetInfo immutable."""
        # Arrange
        from b3sdk._core.platform.types import DatasetInfo
        
        info = DatasetInfo(
            code="orders",
            name="Заказы",
            description="Описание",
            available=True
        )
        
        # Act & Assert
        with self.assertRaises(AttributeError):
            info.code = "products"
    
    def test_dataset_info_repr(self):
        """Проверка строкового представления."""
        # Arrange & Act
        from b3sdk._core.platform.types import DatasetInfo
        
        info = DatasetInfo(
            code="orders",
            name="Заказы",
            description="Описание заказов",
            available=True
        )
        
        # Assert
        repr_str = repr(info)
        self.assertIn("orders", repr_str)
        self.assertIn("Заказы", repr_str)


class TestPlaceholderTypes(unittest.TestCase):
    """Тесты для placeholder типов для будущих методов."""
    
    def test_sync_result_exists(self):
        """Проверка существования SyncResult."""
        # Act & Assert
        from b3sdk._core.platform.types import SyncResult
        
        result = SyncResult(
            success=True,
            message="Synchronization completed"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Synchronization completed")
    
    def test_delete_result_exists(self):
        """Проверка существования DeleteResult."""
        # Act & Assert
        from b3sdk._core.platform.types import DeleteResult
        
        result = DeleteResult(
            success=True,
            message="Dataset deleted"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Dataset deleted")


if __name__ == '__main__':
    unittest.main()