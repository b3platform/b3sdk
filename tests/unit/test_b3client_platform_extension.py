"""
Тесты для расширения B3Client с поддержкой b3platform property.

Test-Driven Development для функциональности client.b3platform.
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from b3sdk import B3Client
from b3sdk._types.exceptions import ValidationError


class TestB3ClientPlatformExtension(unittest.TestCase):
    """Тесты для расширения B3Client с b3platform property."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем клиент с mock транспортом
        self.mock_transport = Mock()
        self.client = B3Client(
            base_url="https://test.api.com",
            token="test_token",
            transport=self.mock_transport
        )
    
    def test_b3platform_property_exists(self):
        """Проверка наличия свойства b3platform у B3Client."""
        # Act & Assert
        self.assertTrue(hasattr(self.client, 'b3platform'))
    
    def test_b3platform_lazy_initialization(self):
        """Проверка ленивой инициализации b3platform."""
        # Arrange
        # Проверяем что изначально _b3platform_client не создан
        self.assertIsNone(getattr(self.client, '_b3platform_client', None))
        
        # Act - первое обращение к property
        platform_client = self.client.b3platform
        
        # Assert - объект создан
        self.assertIsNotNone(platform_client)
        self.assertIsNotNone(self.client._b3platform_client)
        
        # Act - повторное обращение
        platform_client2 = self.client.b3platform
        
        # Assert - возвращается тот же объект (lazy initialization)
        self.assertIs(platform_client, platform_client2)
    
    @patch('b3sdk._core.platform.client.B3PlatformClient')
    @patch('b3sdk._core.platform.adapter.PortalBuilderAdapter')
    def test_b3platform_creates_correct_instances(self, mock_adapter_class, mock_platform_client_class):
        """Проверка создания правильных экземпляров при обращении к b3platform."""
        # Arrange
        mock_adapter_instance = Mock()
        mock_platform_instance = Mock()
        mock_adapter_class.return_value = mock_adapter_instance
        mock_platform_client_class.return_value = mock_platform_instance
        
        # Act
        platform_client = self.client.b3platform
        
        # Assert - PortalBuilderAdapter создан с правильными параметрами
        mock_adapter_class.assert_called_once_with(
            transport=self.client._transport,
            api_prefix="/api/portal-builder"
        )
        
        # Assert - B3PlatformClient создан с адаптером
        mock_platform_client_class.assert_called_once_with(mock_adapter_instance)
        
        # Assert - возвращается правильный экземпляр
        self.assertEqual(platform_client, mock_platform_instance)
    
    def test_b3platform_property_has_docstring(self):
        """Проверка наличия документации у property b3platform."""
        # Act
        prop = getattr(type(self.client), 'b3platform')
        
        # Assert
        self.assertIsNotNone(prop.__doc__)
        self.assertIn("Клиент для операций с удалённым проектом", prop.__doc__)
    
    def test_create_platform_client_method_exists(self):
        """Проверка наличия приватного метода _create_platform_client."""
        # Assert
        self.assertTrue(hasattr(self.client, '_create_platform_client'))
        self.assertTrue(callable(self.client._create_platform_client))
    
    @patch('b3sdk._core.platform.client.B3PlatformClient')
    def test_b3platform_client_has_required_methods(self, mock_platform_client_class):
        """Проверка что B3PlatformClient имеет необходимые методы."""
        # Arrange
        mock_platform_instance = Mock()
        # Добавляем требуемые методы
        mock_platform_instance.get_dataset = Mock()
        mock_platform_instance.list_datasets = Mock()
        mock_platform_instance.sync_dataset = Mock()
        mock_platform_instance.delete_dataset = Mock()
        
        mock_platform_client_class.return_value = mock_platform_instance
        
        # Act
        platform_client = self.client.b3platform
        
        # Assert - проверяем наличие всех методов
        self.assertTrue(hasattr(platform_client, 'get_dataset'))
        self.assertTrue(hasattr(platform_client, 'list_datasets'))
        self.assertTrue(hasattr(platform_client, 'sync_dataset'))
        self.assertTrue(hasattr(platform_client, 'delete_dataset'))
    
    def test_b3client_init_sets_platform_client_to_none(self):
        """Проверка что __init__ устанавливает _b3platform_client в None."""
        # Arrange & Act
        client = B3Client(
            base_url="https://test.api.com",
            token="test_token"
        )
        
        # Assert
        self.assertTrue(hasattr(client, '_b3platform_client'))
        self.assertIsNone(client._b3platform_client)


class TestB3PlatformClientUsage(unittest.TestCase):
    """Тесты использования B3PlatformClient через B3Client."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.client = B3Client(
            base_url="https://test.api.com",
            token="test_token"
        )
    
    @patch('b3sdk._core.platform.client.B3PlatformClient')
    def test_get_dataset_basic_usage(self, mock_platform_client_class):
        """Тест базового использования get_dataset."""
        # Arrange
        mock_platform_instance = Mock()
        mock_result = Mock()
        mock_result.success = True
        mock_result.saved_path = "./datasets/orders.json"
        mock_result.message = "Dataset 'orders' successfully saved"
        
        mock_platform_instance.get_dataset.return_value = mock_result
        mock_platform_client_class.return_value = mock_platform_instance
        
        # Act
        result = self.client.b3platform.get_dataset("orders")
        
        # Assert
        mock_platform_instance.get_dataset.assert_called_once_with("orders")
        self.assertTrue(result.success)
        self.assertEqual(result.saved_path, "./datasets/orders.json")
    
    @patch('b3sdk._core.platform.client.B3PlatformClient')
    def test_get_dataset_with_custom_path(self, mock_platform_client_class):
        """Тест get_dataset с пользовательским путем."""
        # Arrange
        mock_platform_instance = Mock()
        mock_result = Mock()
        mock_result.success = True
        mock_result.saved_path = "./my_schemas/orders.json"
        
        mock_platform_instance.get_dataset.return_value = mock_result
        mock_platform_client_class.return_value = mock_platform_instance
        
        # Act
        result = self.client.b3platform.get_dataset("orders", save_path="./my_schemas/")
        
        # Assert
        mock_platform_instance.get_dataset.assert_called_once_with("orders", save_path="./my_schemas/")
        self.assertEqual(result.saved_path, "./my_schemas/orders.json")
    
    @patch('b3sdk._core.platform.client.B3PlatformClient')
    def test_list_datasets(self, mock_platform_client_class):
        """Тест получения списка датасетов."""
        # Arrange
        mock_platform_instance = Mock()
        mock_datasets = [
            Mock(code="orders", name="Заказы", description="Список заказов", available=True),
            Mock(code="products", name="Товары", description="Каталог товаров", available=True)
        ]
        
        mock_platform_instance.list_datasets.return_value = mock_datasets
        mock_platform_client_class.return_value = mock_platform_instance
        
        # Act
        datasets = self.client.b3platform.list_datasets()
        
        # Assert
        mock_platform_instance.list_datasets.assert_called_once()
        self.assertEqual(len(datasets), 2)
        self.assertEqual(datasets[0].code, "orders")
        self.assertEqual(datasets[1].code, "products")


if __name__ == '__main__':
    unittest.main()