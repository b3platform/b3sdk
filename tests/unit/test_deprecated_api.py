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


if __name__ == "__main__":
    unittest.main()