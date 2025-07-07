"""Unit тесты для интеграции platform API в DatasetRepository."""

import unittest
from unittest.mock import Mock, MagicMock, patch, mock_open


class TestDatasetRepositoryPlatform(unittest.TestCase):
    """Тесты для property platform в DatasetRepository."""
    
    def setUp(self):
        """Подготовка к тестам."""
        from b3sdk.core.dataset_service import DatasetRepository
        
        self.dataset_code = "test_dataset"
        self.transport = Mock()
        self.schema = MagicMock()
        self.schema.model_code = "test_model"
        
        self.repository = DatasetRepository(
            self.dataset_code,
            self.transport,
            self.schema
        )
    
    def test_platform_property_exists(self):
        """Тест что property platform существует."""
        self.assertTrue(hasattr(self.repository, 'platform'))
    
    def test_platform_lazy_initialization(self):
        """Тест ленивой инициализации platform API."""
        # Проверяем что _platform_api изначально None
        self.assertIsNone(self.repository._platform_api)
        
        # Первое обращение создает API
        platform_api = self.repository.platform
        self.assertIsNotNone(platform_api)
        self.assertIsNotNone(self.repository._platform_api)
        
        # Повторное обращение возвращает тот же объект
        platform_api2 = self.repository.platform
        self.assertIs(platform_api, platform_api2)
    
    def test_platform_api_initialization(self):
        """Тест правильной инициализации DatasetPlatformAPI."""
        from b3sdk.core.platform import DatasetPlatformAPI
        
        platform_api = self.repository.platform
        
        # Проверяем тип
        self.assertIsInstance(platform_api, DatasetPlatformAPI)
        
        # Проверяем параметры инициализации
        self.assertEqual(platform_api._dataset_code, self.dataset_code)
        self.assertEqual(platform_api._schema, self.schema)
        # transport передается через adapter
        self.assertEqual(platform_api._adapter._transport, self.transport)
    
    def test_platform_methods_available(self):
        """Тест доступности методов platform API."""
        platform_api = self.repository.platform
        
        # Проверяем наличие методов
        self.assertTrue(hasattr(platform_api, 'create'))
        self.assertTrue(hasattr(platform_api, 'exists'))
        self.assertTrue(hasattr(platform_api, 'validate'))
        
        # Проверяем что методы вызываемые
        self.assertTrue(callable(platform_api.create))
        self.assertTrue(callable(platform_api.exists))
        self.assertTrue(callable(platform_api.validate))
    
    @patch('b3sdk.core.dataset_registry.DatasetRegistry._find_schema_file')
    @patch('builtins.open', mock_open(read_data='{"code": "test_dataset", "attributes": []}'))
    def test_platform_usage_example(self, mock_find_schema):
        """Тест примера использования из документации."""
        # Имитируем использование как в документации
        dataset = self.repository
        
        # Мокаем файл схемы
        mock_find_schema.return_value = "/path/to/test_dataset.json"
        
        # Мокаем методы platform API
        dataset.platform._adapter.check_exists = Mock(return_value=False)
        dataset.platform._adapter.register_dataset_from_dict = Mock(return_value={
            'success': True,
            'created': ['test_dataset']
        })
        
        # Проверка и создание
        if not dataset.platform.exists():
            result = dataset.platform.create()
            self.assertTrue(result)
            self.assertIn("успешно создан", result.message)


if __name__ == '__main__':
    unittest.main()