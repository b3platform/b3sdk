"""
Базовый класс для unit тестов B3SDK.

Предоставляет общую функциональность для работы со схемами и моками.
"""
import unittest
from unittest.mock import Mock, patch
from typing import Optional, Dict, Any, List
import json

from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._transport.base import Transport
from tests.constants import TestDatasets, DEPRECATED_DATASETS


class BaseUnitTest(unittest.TestCase):
    """
    Базовый класс для unit тестов.
    
    Архитектурное решение:
    - Автоматическая настройка mock объектов
    - Централизованное создание тестовых схем
    - Проверка на захардкоженные строки
    - Интеграция с константами TestDatasets
    
    Migration note:
        Все unit тесты должны наследоваться от этого класса
        вместо прямого наследования от unittest.TestCase.
    """
    
    def setUp(self):
        """Базовая настройка для всех unit тестов."""
        # Mock transport по умолчанию
        self.mock_transport = Mock(spec=Transport)
        self.mock_transport.request.return_value = {
            'status_code': 200,
            'json': {'success': True}
        }
        
        # Патчим DatasetRegistry чтобы не искать реальные файлы
        self.registry_patcher = patch('b3sdk._core.dataset_registry.DatasetRegistry')
        self.mock_registry = self.registry_patcher.start()
        
        # Настройка mock методов registry
        self.mock_registry.get_schema = Mock(side_effect=self._mock_get_schema)
        self.mock_registry.list_datasets = Mock(return_value=[
            TestDatasets.WASTE_SITE.value,
            TestDatasets.PARTICIPANT.value,
            TestDatasets.REGIONS.value
        ])
        
    def tearDown(self):
        """Очистка после тестов."""
        self.registry_patcher.stop()
        
    def create_test_schema_mock(
        self,
        dataset_code: TestDatasets,
        attributes: Optional[List[Dict[str, Any]]] = None
    ) -> DatasetSchema:
        """
        Создать mock тестовой схемы.
        
        Args:
            dataset_code: Код датасета из констант
            attributes: Список атрибутов (опционально)
            
        Returns:
            Mock объект DatasetSchema
            
        Example:
            schema = self.create_test_schema_mock(
                TestDatasets.WASTE_SITE,
                attributes=[
                    {'code': 'name', 'type': 'text', 'required': True},
                    {'code': 'location', 'type': 'geo', 'required': False}
                ]
            )
        """
        if attributes is None:
            attributes = [
                {
                    'code': 'id',
                    'name': 'ID',
                    'type': 'int',
                    'required': True
                },
                {
                    'code': 'name',
                    'name': 'Name',
                    'type': 'text',
                    'required': True
                }
            ]
        
        schema_data = {
            'model': dataset_code.value,
            'datasets': [{
                'code': dataset_code.value,
                'name': f'Test {dataset_code.value}',
                'attributes': attributes
            }]
        }
        
        # Создаем mock схемы
        mock_schema = Mock(spec=DatasetSchema)
        mock_schema.model_code = dataset_code.value
        mock_schema.dataset_code = dataset_code.value
        mock_schema.dataset_name = f'Test {dataset_code.value}'
        mock_schema.attributes = attributes
        mock_schema.to_dict.return_value = schema_data
        
        return mock_schema
        
    def _mock_get_schema(self, dataset_code: str) -> Optional[DatasetSchema]:
        """Mock метод для DatasetRegistry.get_schema."""
        # Возвращаем схему только для известных датасетов
        valid_datasets = [ds.value for ds in TestDatasets]
        if dataset_code in valid_datasets:
            return self.create_test_schema_mock(TestDatasets(dataset_code))
        return None
        
    def assert_no_hardcoded_datasets(self, source_code: str):
        """
        Проверить что в коде нет захардкоженных названий датасетов.
        
        Args:
            source_code: Исходный код для проверки
            
        Raises:
            AssertionError: Если найдены захардкоженные строки
            
        Example:
            with open('my_test.py') as f:
                self.assert_no_hardcoded_datasets(f.read())
        """
        # Список запрещенных паттернов
        forbidden_patterns = [
            ('"waste_site"', 'Используйте TestDatasets.WASTE_SITE'),
            ('"participant"', 'Используйте TestDatasets.PARTICIPANT'),
            ('"territories"', 'Используйте TestDatasets.TERRITORIES'),
            ('"products"', 'Используйте TestDatasets.PRODUCTS'),
            ('"test_model"', 'Используйте TestDatasets.TEST_MODEL'),
            ('"test_dataset"', 'Используйте TestDatasets.TEST_DATASET'),
            ('dataset("', 'Используйте dataset(TestDatasets.XXX.value)'),
            ("dataset('", "Используйте dataset(TestDatasets.XXX.value)"),
        ]
        
        for pattern, suggestion in forbidden_patterns:
            if pattern in source_code:
                # Находим номер строки для лучшей диагностики
                lines = source_code.split('\n')
                for i, line in enumerate(lines, 1):
                    if pattern in line:
                        self.fail(
                            f"Найдена захардкоженная строка на строке {i}: {pattern}\n"
                            f"Строка: {line.strip()}\n"
                            f"Рекомендация: {suggestion}"
                        )
    
    def create_mock_client(self, **kwargs) -> Mock:
        """
        Создать mock клиента B3SDK.
        
        Args:
            **kwargs: Дополнительные параметры для настройки
            
        Returns:
            Mock объект B3Client
        """
        mock_client = Mock()
        mock_client.transport = self.mock_transport
        mock_client.dataset = Mock(side_effect=self._mock_client_dataset)
        
        # Применяем дополнительные настройки
        for key, value in kwargs.items():
            setattr(mock_client, key, value)
            
        return mock_client
    
    def _mock_client_dataset(self, dataset_code: str, **kwargs):
        """Mock метод для client.dataset()."""
        # Проверяем на deprecated датасеты
        if dataset_code in DEPRECATED_DATASETS:
            import warnings
            warnings.warn(
                DEPRECATED_DATASETS[dataset_code],
                DeprecationWarning,
                stacklevel=2
            )
        
        # Создаем mock репозитория
        from b3sdk._core.dataset_service import DatasetRepository
        mock_repo = Mock(spec=DatasetRepository)
        mock_repo.dataset_code = dataset_code
        
        return mock_repo
    
    def assert_uses_test_datasets_constant(self, test_method):
        """
        Декоратор для проверки использования констант TestDatasets.
        
        Example:
            @self.assert_uses_test_datasets_constant
            def test_something(self):
                dataset = self.client.dataset(TestDatasets.WASTE_SITE.value)
        """
        import inspect
        source = inspect.getsource(test_method)
        self.assert_no_hardcoded_datasets(source)
        return test_method
    
    def create_test_schema(self, fields_dict: Dict[str, Dict[str, Any]]) -> 'DatasetSchema':
        """
        Создать тестовую схему из словаря полей.
        
        Args:
            fields_dict: Словарь с описанием полей
            
        Returns:
            DatasetSchema объект
            
        Example:
            schema = self.create_test_schema({
                "id": {"type": "number", "required": True},
                "name": {"type": "string", "required": True}
            })
        """
        from b3sdk._core import DatasetSchema
        
        schema_dict = {
            "model": TestDatasets.TEST_DATASET.value,
            "datasets": [{
                "code": TestDatasets.TEST_DATASET.value,
                "name": "Test Dataset",
                "attributes": [
                    {"code": field_name, "name": field_name.replace("_", " ").title(), **field_config}
                    for field_name, field_config in fields_dict.items()
                ]
            }]
        }
        
        return DatasetSchema(schema_dict, TestDatasets.TEST_DATASET.value)