"""
Unit тесты для проверки deprecated API.

Проверяет:
- Что deprecated методы продолжают работать
- Что выдаются корректные DeprecationWarning предупреждения
- Что новые методы работают без предупреждений
"""
import unittest
import warnings
from unittest.mock import Mock, patch

from tests.test_context import test_context


@test_context(
    purpose="Проверка deprecated методов и свойств в рефакторинге API",
    covers=[
        "b3sdk._core.dataset_service.DatasetRepository.platform",
        "b3sdk._core.platform.api.B3PlatformAPI.create"
    ],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.platform.api.B3PlatformAPI"
    ],
    patterns=["deprecation", "backward_compatibility"],
    ai_hints={
        "when_to_modify": "При изменении deprecated методов",
        "when_to_delete": "Когда deprecated методы будут удалены в версии 0.2",
        "when_to_add": "При добавлении новых deprecated методов"
    }
)
class TestDeprecatedAPI(unittest.TestCase):
    """Тестирование deprecated API для обратной совместимости."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk._core.dataset_service import DatasetRepository
        from b3sdk._core.dataset_schema import DatasetSchema
        
        # Создаем mock для transport
        self.mock_transport = Mock()
        
        # Создаем mock для schema
        self.mock_schema = Mock(spec=DatasetSchema)
        self.mock_schema.model_code = "test_model"
        self.mock_schema.validate_data = Mock()
        
        # Создаем экземпляр DatasetRepository
        self.dataset_repo = DatasetRepository(
            dataset_code="test_dataset",
            transport=self.mock_transport,
            schema=self.mock_schema
        )
    
    @test_context(
        purpose="Проверка что deprecated platform property выдает предупреждение",
        covers=["DatasetRepository.platform"],
        patterns=["deprecation_warning"]
    )
    def test_platform_property_shows_deprecation_warning(self):
        """Использование platform property должно выдавать DeprecationWarning."""
        with warnings.catch_warnings(record=True) as w:
            # Включаем все предупреждения
            warnings.simplefilter("always")
            
            # Act - обращаемся к deprecated property
            _ = self.dataset_repo.platform
            
            # Assert - проверяем что есть предупреждение
            self.assertEqual(len(w), 1)
            self.assertTrue(issubclass(w[0].category, DeprecationWarning))
            self.assertIn("dataset.platform deprecated", str(w[0].message))
            self.assertIn("используйте dataset.b3platform", str(w[0].message))
    
    @test_context(
        purpose="Проверка что новый b3platform property не выдает предупреждений",
        covers=["DatasetRepository.b3platform"],
        patterns=["no_warnings"]
    )
    def test_b3platform_property_no_warnings(self):
        """Использование b3platform property не должно выдавать предупреждений."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - обращаемся к новому property
            _ = self.dataset_repo.b3platform
            
            # Assert - нет предупреждений
            self.assertEqual(len(w), 0)
    
    @test_context(
        purpose="Проверка что platform и b3platform возвращают один объект",
        covers=["DatasetRepository.platform", "DatasetRepository.b3platform"],
        patterns=["same_instance"]
    )
    def test_platform_and_b3platform_return_same_instance(self):
        """Deprecated platform и новый b3platform должны возвращать один экземпляр."""
        with warnings.catch_warnings():
            # Игнорируем предупреждения для этого теста
            warnings.simplefilter("ignore")
            
            # Act
            platform_old = self.dataset_repo.platform
            platform_new = self.dataset_repo.b3platform
            
            # Assert - это один и тот же объект
            self.assertIs(platform_old, platform_new)
    
    @test_context(
        purpose="Проверка что deprecated create() выдает предупреждение",
        covers=["B3PlatformAPI.create"],
        patterns=["deprecation_warning", "method_delegation"]
    )
    @patch('b3sdk._core.platform.adapter.PortalBuilderAdapter')
    def test_create_method_shows_deprecation_warning(self, mock_adapter_class):
        """Использование create() метода должно выдавать DeprecationWarning."""
        from b3sdk._core.platform.api import B3PlatformAPI
        from b3sdk._core.platform.types import PlatformOperationResult
        
        # Настраиваем mock
        mock_adapter = Mock()
        mock_adapter._register_schema.return_value = PlatformOperationResult(
            success=True,
            message="Test success",
            operation="create",
            dataset_code="test"
        )
        
        # Создаем API с mock адаптером
        api = B3PlatformAPI(
            adapter=mock_adapter,
            dataset_registry=Mock(),
            dataset_code="test"
        )
        
        # Mock для _get_schema
        api._get_schema = Mock(return_value=Mock())
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - вызываем deprecated метод
            result = api.create()
            
            # Assert - проверяем предупреждение
            self.assertEqual(len(w), 1)
            self.assertTrue(issubclass(w[0].category, DeprecationWarning))
            self.assertIn("b3platform.create() deprecated", str(w[0].message))
            self.assertIn("используйте b3platform.push()", str(w[0].message))
            
            # Проверяем что метод все еще работает
            self.assertTrue(result.success)
    
    @test_context(
        purpose="Проверка что новый push() не выдает предупреждений",
        covers=["B3PlatformAPI.push"],
        patterns=["no_warnings"]
    )
    @patch('b3sdk._core.platform.adapter.PortalBuilderAdapter')
    def test_push_method_no_warnings(self, mock_adapter_class):
        """Использование push() метода не должно выдавать предупреждений."""
        from b3sdk._core.platform.api import B3PlatformAPI
        from b3sdk._core.platform.types import PlatformOperationResult
        
        # Настраиваем mock
        mock_adapter = Mock()
        mock_adapter._register_schema.return_value = PlatformOperationResult(
            success=True,
            message="Test success",
            operation="create",
            dataset_code="test"
        )
        
        # Создаем API
        api = B3PlatformAPI(
            adapter=mock_adapter,
            dataset_registry=Mock(),
            dataset_code="test"
        )
        
        # Mock для _get_schema
        api._get_schema = Mock(return_value=Mock())
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - вызываем новый метод
            result = api.push()
            
            # Assert - нет предупреждений
            self.assertEqual(len(w), 0)
            self.assertTrue(result.success)
    
    @test_context(
        purpose="Проверка что NotFoundError работает как alias для ResourceNotFoundError",
        covers=["NotFoundError", "ResourceNotFoundError"],
        patterns=["alias", "backward_compatibility"]
    )
    def test_not_found_error_alias(self):
        """NotFoundError должен быть алиасом для ResourceNotFoundError."""
        from b3sdk.exceptions import NotFoundError, ResourceNotFoundError
        
        # Assert - это один и тот же класс
        self.assertIs(NotFoundError, ResourceNotFoundError)
        
        # Проверяем что можно создать исключение через старое имя
        error = NotFoundError("User", 123)
        self.assertIsInstance(error, ResourceNotFoundError)
        self.assertEqual(str(error), "User with id 123 not found")
    
    @test_context(
        purpose="Проверка что discover_datasets() выдает предупреждение",
        covers=["B3Client.discover_datasets"],
        patterns=["deprecation_warning", "method_delegation"]
    )
    @patch('b3sdk.client.DatasetRegistry')
    def test_discover_datasets_shows_deprecation_warning(self, mock_registry):
        """Использование discover_datasets() должно выдавать DeprecationWarning."""
        from b3sdk import B3Client
        
        # Настраиваем mock
        mock_registry.discover_datasets.return_value = {"test": "schema"}
        
        # Создаем клиента с mock auth_provider
        mock_auth_provider = Mock()
        client = B3Client("http://test.api", auth_provider=mock_auth_provider)
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - вызываем deprecated метод
            result = client.discover_datasets()
            
            # Assert - проверяем предупреждение
            self.assertEqual(len(w), 1)
            self.assertTrue(issubclass(w[0].category, DeprecationWarning))
            self.assertIn("discover_datasets() deprecated", str(w[0].message))
            self.assertIn("используйте get_available_schemas()", str(w[0].message))
            
            # Проверяем что метод все еще работает
            self.assertEqual(result, {"test": "schema"})
    
    @test_context(
        purpose="Проверка что get_available_schemas() не выдает предупреждений",
        covers=["B3Client.get_available_schemas"],
        patterns=["no_warnings"]
    )
    @patch('b3sdk.client.DatasetRegistry')
    def test_get_available_schemas_no_warnings(self, mock_registry):
        """Использование get_available_schemas() не должно выдавать предупреждений."""
        from b3sdk import B3Client
        
        # Настраиваем mock
        mock_registry.discover_datasets.return_value = {"test": "schema"}
        
        # Создаем клиента с mock auth_provider
        mock_auth_provider = Mock()
        client = B3Client("http://test.api", auth_provider=mock_auth_provider)
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - вызываем новый метод
            result = client.get_available_schemas()
            
            # Assert - нет предупреждений
            self.assertEqual(len(w), 0)
            self.assertEqual(result, {"test": "schema"})
    
    @test_context(
        purpose="Проверка что bulk_create() выдает предупреждение",
        covers=["B3Client.bulk_create"],
        patterns=["deprecation_warning"]
    )
    def test_bulk_create_shows_deprecation_warning(self):
        """Использование client.bulk_create() должно выдавать DeprecationWarning."""
        from b3sdk import B3Client
        
        # Создаем клиента с mock auth_provider и transport
        mock_auth_provider = Mock()
        mock_transport = Mock()
        mock_transport.request.return_value = {'id': 1}
        
        client = B3Client("http://test.api", auth_provider=mock_auth_provider, transport=mock_transport)
        
        # Mock для dataset
        mock_dataset = Mock()
        mock_dataset.create.return_value = {'id': 1}
        client.dataset = Mock(return_value=mock_dataset)
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Act - вызываем deprecated метод
            result = client.bulk_create("territories", [{"name": "Test"}])
            
            # Assert - проверяем предупреждение
            self.assertEqual(len(w), 1)
            self.assertTrue(issubclass(w[0].category, DeprecationWarning))
            self.assertIn("client.bulk_create() deprecated", str(w[0].message))
            self.assertIn("используйте dataset.bulk_create()", str(w[0].message))
            
            # Проверяем что метод все еще работает
            self.assertIsInstance(result, dict)
            self.assertIn('total', result)
    
    @test_context(
        purpose="Проверка что simple_filter() выдает предупреждение",
        covers=["DatasetRepository.simple_filter"],
        patterns=["deprecation_warning"]
    )
    def test_simple_filter_shows_deprecation_warning(self):
        """Использование simple_filter() должно выдавать DeprecationWarning."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Mock для transport response
            self.mock_transport.request.return_value = {
                'json': {
                    'objects': [{'id': 1, 'type': 'city'}],
                    'count': 1
                }
            }
            
            # Act - вызываем deprecated метод
            result = self.dataset_repo.simple_filter(type="city")
            
            # Assert - проверяем предупреждение
            self.assertEqual(len(w), 1)
            self.assertTrue(issubclass(w[0].category, DeprecationWarning))
            self.assertIn("simple_filter() deprecated", str(w[0].message))
            self.assertIn("используйте filter().execute()", str(w[0].message))
            
            # Проверяем что метод все еще работает
            self.assertIsInstance(result, dict)
            self.assertIn('objects', result)
            self.assertEqual(result['count'], 1)


if __name__ == "__main__":
    unittest.main()