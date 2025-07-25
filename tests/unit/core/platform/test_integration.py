"""
Интеграционные тесты для полного workflow B3Platform.

Проверяем взаимодействие всех компонентов:
- B3Client.b3platform property
- B3PlatformClient
- PortalBuilderAdapter  
- DatasetStorageService

Упрощенная версия без глубокого моккинга транспорта.
"""
import unittest
from unittest.mock import Mock, patch

from b3sdk import B3Client
from b3sdk._core.platform.client import B3PlatformClient
from b3sdk._core.platform.adapter import PortalBuilderAdapter


class TestB3PlatformIntegration(unittest.TestCase):
    """Интеграционные тесты полного workflow."""
    
    def test_b3platform_property_creates_client(self):
        """Проверка что b3platform property создает B3PlatformClient."""
        # Arrange
        client = B3Client(
            base_url="https://example.com",
            token="test_token"
        )
        
        # Act
        platform = client.b3platform
        
        # Assert
        self.assertIsInstance(platform, B3PlatformClient)
    
    def test_b3platform_property_is_singleton(self):
        """Проверка что b3platform property возвращает один и тот же экземпляр."""
        # Arrange
        client = B3Client(
            base_url="https://example.com",
            token="test_token"
        )
        
        # Act
        platform1 = client.b3platform
        platform2 = client.b3platform
        
        # Assert
        self.assertIs(platform1, platform2)
    
    def test_platform_client_uses_adapter(self):
        """Проверка что B3PlatformClient использует PortalBuilderAdapter."""
        # Arrange
        mock_transport = Mock()
        adapter = PortalBuilderAdapter(mock_transport, "/api/portal-builder")
        platform_client = B3PlatformClient(adapter)
        
        # Act - проверяем что adapter используется
        self.assertEqual(platform_client._adapter, adapter)
    
    def test_components_integration(self):
        """Проверка интеграции компонентов при вызове get_dataset."""
        # Arrange
        mock_transport = Mock()
        mock_transport.request.return_value = {
            "code": "orders",
            "name": "Заказы"
        }
        
        adapter = PortalBuilderAdapter(mock_transport, "/api/portal-builder")
        platform_client = B3PlatformClient(adapter)
        
        # Мокаем DatasetStorageService чтобы не создавать реальные файлы
        with patch.object(platform_client._storage_service, 'save_dataset') as mock_save:
            from pathlib import Path
            mock_save.return_value = Path("./datasets/orders.json")
            
            # Act
            result = platform_client.get_dataset("orders")
            
            # Assert
            self.assertTrue(result.success)
            self.assertEqual(result.dataset_code, "orders")
            
            # Проверяем что адаптер был использован
            mock_transport.request.assert_called_once_with(
                method="GET",
                path="/api/portal-builder/export_dataset_schema/",
                params={"dataset_code": "orders"}
            )
            
            # Проверяем что storage service был использован
            mock_save.assert_called_once()
    
    def test_list_datasets_integration(self):
        """Проверка интеграции при получении списка датасетов."""
        # Arrange
        mock_transport = Mock()
        # Мокируем ответ в формате wf__doctype API
        mock_transport.request.return_value = [
            {"code": "orders", "name": "orders", "title": "Заказы"}
        ]
        
        adapter = PortalBuilderAdapter(mock_transport, "/api/portal-builder")
        platform_client = B3PlatformClient(adapter)
        
        # Act
        datasets = platform_client.list_datasets()
        
        # Assert
        self.assertEqual(len(datasets), 1)
        self.assertEqual(datasets[0].code, "orders")
        self.assertEqual(datasets[0].name, "Заказы")
        
        # Проверяем вызов адаптера с правильным путем
        mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/wf__doctype/",
            params={
                "query": "{code,name,title}",
                "limit": 2000,
                "is_active": True
            }
        )


if __name__ == '__main__':
    unittest.main()