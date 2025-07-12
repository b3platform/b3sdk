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
        "b3sdk.exceptions.NotFoundError"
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
        purpose="Проверка что deprecated метод simple_filter() удален из API",
        covers=["DatasetRepository"],
        patterns=["deprecated_removal"]
    )
    def test_simple_filter_method_removed(self):
        """Метод simple_filter() должен быть удален из DatasetRepository."""
        # Assert - метод не должен существовать
        self.assertFalse(hasattr(self.dataset_repo, 'simple_filter'))
        
        # Дополнительная проверка - попытка вызова должна вызвать AttributeError
        with self.assertRaises(AttributeError):
            self.dataset_repo.simple_filter(type="city")
    
    @test_context(
        purpose="Проверка что filter().execute() работает как замена simple_filter()",
        covers=["DatasetRepository.filter", "QuerySet.execute"],
        patterns=["replacement_functionality"]
    )
    def test_filter_execute_replacement_works(self):
        """Метод filter().execute() должен работать как замена simple_filter()."""
        # Mock для transport response
        self.mock_transport.request.return_value = {
            'success': True,
            'json': {
                'results': [{'id': 1, 'type': 'city'}],
                'count': 1
            }
        }
        
        # Act - используем новый метод filter().execute()
        query_set = self.dataset_repo.filter(type="city")
        
        # Assert - убеждаемся что filter() возвращает QuerySet
        from b3sdk._core.query_builder import QuerySet
        self.assertIsInstance(query_set, QuerySet)
        
        # Assert - убеждаемся что у QuerySet есть метод execute
        self.assertTrue(hasattr(query_set, 'execute'))
        
        # Act - выполняем запрос
        result = query_set.execute()
        
        # Assert - проверяем результат
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['type'], 'city')


if __name__ == "__main__":
    unittest.main()