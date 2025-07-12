"""
Unit тесты для platform property в DatasetRepository.

Проверяет:
- Доступность platform property
- Lazy loading механизм
- Правильную инициализацию компонентов
- Сохранение instance при повторных обращениях
"""
import unittest
from unittest.mock import Mock, patch

from tests.test_context import test_context


@test_context(
    purpose="Unit тесты для platform property в DatasetRepository",
    covers=["b3sdk._core.dataset_service.DatasetRepository.platform"],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.platform.api.DatasetPlatformAPI",
        "b3sdk._core.platform.adapter.PortalBuilderAdapter",
        "unittest.TestCase"
    ],
    patterns=["property", "lazy_loading", "integration"],
    ai_hints={
        "when_to_modify": "При изменении механизма интеграции platform API",
        "when_to_delete": "Если platform property удаляется из DatasetRepository",
        "when_to_add": "При добавлении новых lazy-loaded свойств"
    }
)
class TestDatasetRepositoryPlatform(unittest.TestCase):
    """Тестирование platform property в DatasetRepository."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk._core.dataset_service import DatasetRepository
        from b3sdk._core.dataset_schema import DatasetSchema
        
        # Создаем mock для transport
        self.mock_transport = Mock()
        
        # Создаем mock для schema с необходимыми атрибутами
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
        purpose="Проверка доступности platform property",
        covers=["DatasetRepository.b3platform"],
        patterns=["property_exists"]
    )
    def test_platform_property_exists(self):
        """Platform property доступно в DatasetRepository."""
        # Assert
        self.assertTrue(
            hasattr(self.dataset_repo, 'platform'),
            "DatasetRepository должен иметь property platform"
        )
    
    @test_context(
        purpose="Проверка типа возвращаемого значения",
        covers=["DatasetRepository.b3platform"],
        patterns=["return_type"]
    )
    def test_platform_property_returns_correct_type(self):
        """Platform property возвращает экземпляр DatasetPlatformAPI."""
        from b3sdk._core.platform.api import DatasetPlatformAPI
        
        # Act
        platform = self.dataset_repo.b3platform
        
        # Assert
        self.assertIsInstance(
            platform, 
            DatasetPlatformAPI,
            "platform property должен возвращать экземпляр DatasetPlatformAPI"
        )
    
    @test_context(
        purpose="Проверка lazy loading механизма",
        covers=["DatasetRepository.b3platform"],
        patterns=["lazy_loading"]
    )
    def test_platform_property_is_lazy_loaded(self):
        """Platform API создается только при первом обращении."""
        # Assert - до обращения _platform_api равен None
        self.assertIsNone(
            self.dataset_repo._platform_api,
            "_platform_api должен быть None до первого обращения"
        )
        
        # Act - первое обращение
        platform = self.dataset_repo.b3platform
        
        # Assert - после обращения _platform_api создан
        self.assertIsNotNone(
            self.dataset_repo._platform_api,
            "_platform_api не должен быть None после обращения"
        )
    
    @test_context(
        purpose="Проверка кеширования экземпляра",
        covers=["DatasetRepository.b3platform"],
        patterns=["caching", "singleton"]
    )
    def test_platform_property_returns_same_instance(self):
        """Повторные обращения возвращают тот же экземпляр."""
        # Act
        platform1 = self.dataset_repo.b3platform
        platform2 = self.dataset_repo.b3platform
        
        # Assert
        self.assertIs(
            platform1, 
            platform2,
            "Повторные обращения должны возвращать тот же экземпляр"
        )
    


if __name__ == "__main__":
    unittest.main()