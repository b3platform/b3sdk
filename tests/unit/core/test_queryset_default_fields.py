"""
Тесты для проверки автоматического использования всех полей датасета в query={...}.

DatasetRepository.all() должен запрашивать все поля из схемы датасета и перечислять их
в параметре query={field1,field2,...}.
"""
import unittest
from unittest.mock import Mock
from tests import test_context
from b3sdk._core.query_builder import QuerySet
from b3sdk._types.field import Field


@test_context(
    purpose="Тестирует интеграцию DatasetRepository и QuerySet с автоматическими полями",
    covers=["b3sdk._core.dataset_service.DatasetRepository"],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении передачи схемы между DatasetRepository и QuerySet",
        "when_to_delete": "Если логика выбора полей перенесена в другое место",
        "when_to_add": "При добавлении новых способов работы со схемой"
    }
)
class TestDatasetRepositoryQuerySetFieldsIntegration(unittest.TestCase):
    """Интеграционные тесты для автоматического выбора полей."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.transport.request.return_value = {"success": True, "json": {"results": []}}
        
        # Mock схемы с полями
        self.schema = Mock()
        self.schema.model_code = "participant"
        self.schema.validate_data = Mock()
        self.schema.get_fields.return_value = [
            Field(code="id", name="ID", field_type=int, type_string="int", required=True),
            Field(code="name", name="Name", field_type=str, type_string="text", required=True),
            Field(code="status_id", name="Status", field_type=int, type_string="int", required=False),
        ]
        # Добавляем mock для get_fields_names
        self.schema.get_fields_names.return_value = ["id", "name", "status_id"]
    
    def test_dataset_repository_filter_without_fields(self):
        """DatasetRepository.filter() не добавляет поля автоматически."""
        # Arrange
        from b3sdk._core.dataset_service import DatasetRepository
        repo = DatasetRepository("participant", self.transport, self.schema)
        
        # Act
        qs = repo.filter(name="Test")
        qs.execute()
        
        # Assert - filter не добавляет поля автоматически
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={
                'name': 'Test'
            }
        )
    
    def test_dataset_repository_all_includes_schema_fields(self):
        """DatasetRepository.all() должен включать все поля из схемы."""
        # Arrange
        from b3sdk._core.dataset_service import DatasetRepository
        repo = DatasetRepository("participant", self.transport, self.schema)
        
        # Act
        qs = repo.all()
        qs.execute()
        
        # Assert
        self.transport.request.assert_called_with(
            'GET',
            '/api/wf__participant__participant/',
            params={'query': '{id,name,status_id}'}
        )


if __name__ == '__main__':
    unittest.main()