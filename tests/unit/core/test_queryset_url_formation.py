"""
Тесты для проверки формирования URL в QuerySet с полным кодом датасета.

Согласно ADR-014, QuerySet должен получать full_dataset_code и использовать его 
для формирования URL вместо добавления префикса wf__.
"""
import unittest
from unittest.mock import Mock
from b3sdk.core.query_builder import QuerySet


class TestQuerySetUrlFormation(unittest.TestCase):
    """Тесты для правильного формирования URL с full_dataset_code."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
    
    def test_queryset_uses_full_dataset_code_in_execute_url(self):
        """QuerySet.execute() должен использовать полный код датасета в URL."""
        # Arrange
        # full_dataset_code включает model_name
        qs = QuerySet("wf__waste_site__waste_site", self.transport)
        
        # Act
        qs.execute()
        
        # Assert - проверяем что URL содержит полный код
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__waste_site__waste_site/',
            params={}
        )
    
    def test_queryset_uses_full_dataset_code_in_exists_url(self):
        """QuerySet.exists() должен использовать полный код датасета в URL."""
        # Arrange
        qs = QuerySet("wf__waste_site__waste_site", self.transport)
        
        # Act
        qs.exists()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__waste_site__waste_site/',
            params={'limit': '1'}
        )
    
    def test_queryset_uses_full_dataset_code_in_count_url(self):
        """QuerySet.count() должен использовать полный код датасета в URL."""
        # Arrange
        qs = QuerySet("wf__waste_site__waste_site", self.transport)
        
        # Act
        qs.count()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__waste_site__waste_site/',
            params={'pagination': '1', 'limit': '0'}
        )
    
    def test_queryset_with_filters_uses_full_dataset_code(self):
        """QuerySet с фильтрами должен использовать полный код датасета."""
        # Arrange
        qs = QuerySet("wf__territory__territory", self.transport)
        
        # Act
        filtered_qs = qs.filter(type="city", status="active")
        filtered_qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__territory__territory/',
            params={'type': 'city', 'status': 'active'}
        )
    
    def test_chained_methods_preserve_full_dataset_code(self):
        """Цепочка методов должна сохранять full_dataset_code."""
        # Arrange
        qs = QuerySet("wf__participant__participant", self.transport)
        
        # Act
        result_qs = (qs
            .filter(is_active=True)
            .exclude(type="deleted")
            .only("id", "name")
            .order_by("-created")
            .limit(10)
        )
        result_qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={
                'is_active': 'true',
                'type__not': 'deleted',
                'query': '{id,name}',
                'ordering': '-created',
                'limit': '10'
            }
        )


class TestDatasetRepositoryQuerySetIntegration(unittest.TestCase):
    """Интеграционные тесты DatasetRepository и QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
        
        # Mock схемы
        self.schema = Mock()
        self.schema.model_code = "waste_site"
        self.schema.validate_data = Mock()
    
    def test_dataset_repository_filter_passes_full_dataset_code(self):
        """DatasetRepository.filter() должен передавать full_dataset_code в QuerySet."""
        # Arrange
        from b3sdk.core.dataset_service import DatasetRepository
        repo = DatasetRepository("waste_site", self.transport, self.schema)
        
        # Act
        qs = repo.filter(status="active")
        qs.execute()
        
        # Assert - проверяем что URL правильный
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__waste_site__waste_site/',
            params={'status': 'active'}
        )
    
    def test_dataset_repository_all_passes_full_dataset_code(self):
        """DatasetRepository.all() должен передавать full_dataset_code в QuerySet."""
        # Arrange
        from b3sdk.core.dataset_service import DatasetRepository
        self.schema.model_code = "participant"
        repo = DatasetRepository("participant", self.transport, self.schema)
        
        # Act
        qs = repo.all()
        qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={}
        )
    
    def test_dataset_repository_search_passes_full_dataset_code(self):
        """DatasetRepository.search() должен передавать full_dataset_code в QuerySet."""
        # Arrange
        from b3sdk.core.dataset_service import DatasetRepository
        self.schema.model_code = "territory"
        repo = DatasetRepository("territory", self.transport, self.schema)
        
        # Act
        qs = repo.search("Москва")
        qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__territory__territory/',
            params={'search': 'Москва'}
        )
    
    def test_dataset_repository_exclude_passes_full_dataset_code(self):
        """DatasetRepository.exclude() должен передавать full_dataset_code в QuerySet."""
        # Arrange
        from b3sdk.core.dataset_service import DatasetRepository
        repo = DatasetRepository("waste_site", self.transport, self.schema)
        
        # Act
        qs = repo.exclude(status="deleted")
        qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__waste_site__waste_site/',
            params={'status__not': 'deleted'}
        )


if __name__ == '__main__':
    unittest.main()