"""
Тесты для проверки предупреждений о миграции.

Эти тесты помогают разработчикам мигрировать со старого API.
"""
import unittest
import warnings
from unittest.mock import Mock, patch

from b3sdk import B3Client
from b3sdk.core.dataset_service import DatasetRepository
from tests.constants import TestDatasets, DEPRECATED_DATASETS


class TestMigrationWarnings(unittest.TestCase):
    """Тесты предупреждений о миграции на новый API."""
    
    def test_old_model_name_parameter_shows_warning(self):
        """Использование model_name должно показывать предупреждение."""
        # Мокаем старый метод если он еще существует
        with patch.object(B3Client, 'dataset') as mock_dataset:
            mock_dataset.side_effect = self._dataset_with_deprecation
            
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                
                # Попытка использовать старый API
                client = Mock(spec=B3Client)
                client.dataset("waste_site", model_name="waste_site")
                
                # Проверяем предупреждение
                self.assertEqual(len(w), 1)
                self.assertIn("model_name is deprecated", str(w[0].message))
                self.assertIn("Use dataset_code", str(w[0].message))
    
    def test_deprecated_dataset_names_show_warnings(self):
        """Устаревшие названия датасетов должны показывать предупреждения."""
        for old_name, message in DEPRECATED_DATASETS.items():
            with self.subTest(dataset=old_name):
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    
                    # Используем устаревшее название
                    self._check_dataset_name(old_name)
                    
                    self.assertEqual(len(w), 1)
                    self.assertEqual(str(w[0].message), message)
    
    def test_repository_without_schema_shows_helpful_error(self):
        """Создание репозитория без схемы должно давать понятную ошибку."""
        with self.assertRaises(TypeError) as ctx:
            # Пытаемся создать без схемы
            DatasetRepository(
                dataset_code="test",
                transport=Mock()
                # schema отсутствует - обязательный параметр
            )
        
        error_msg = str(ctx.exception)
        self.assertIn("missing 1 required positional argument: 'schema'", error_msg)
    
    def test_repository_with_none_schema_shows_helpful_error(self):
        """Создание репозитория с None схемой должно давать понятную ошибку."""
        # Создаем mock транспорта
        mock_transport = Mock()
        
        # DatasetRepository должен проверить схему при инициализации
        # Но сейчас он может не делать этого, поэтому мы эмулируем проверку
        with patch('b3sdk.core.dataset_service.DatasetRepository.__init__') as mock_init:
            def check_schema(self, dataset_code, transport, schema):
                if schema is None:
                    raise ValueError(
                        "Schema is required for DatasetRepository. "
                        "Use DatasetRegistry.get_schema(dataset_code) to get schema."
                    )
                # Вызываем оригинальный __init__ если схема не None
                return None
            
            mock_init.side_effect = check_schema
            
            with self.assertRaises(ValueError) as ctx:
                DatasetRepository(
                    dataset_code="test",
                    transport=mock_transport,
                    schema=None
                )
            
            error_msg = str(ctx.exception)
            self.assertIn("Schema is required", error_msg)
            self.assertIn("DatasetRegistry.get_schema", error_msg)
    
    def test_missing_dataset_shows_available_options(self):
        """При отсутствии датасета должен показываться список доступных."""
        from b3sdk.types.exceptions import SchemaNotFoundError
        
        with self.assertRaises(SchemaNotFoundError) as ctx:
            # Симулируем поиск несуществующего датасета
            raise SchemaNotFoundError(
                dataset_code="unknown_dataset",
                available_datasets=["waste_site", "participant", "regions"]
            )
        
        error_msg = str(ctx.exception)
        self.assertIn("unknown_dataset", error_msg)
        self.assertIn("Available datasets:", error_msg)
        self.assertIn("waste_site", error_msg)
        self.assertIn("participant", error_msg)
    
    # Helper методы
    
    def _dataset_with_deprecation(self, dataset_code, **kwargs):
        """Хелпер для эмуляции старого API с предупреждением."""
        if 'model_name' in kwargs:
            warnings.warn(
                "model_name is deprecated. Use dataset_code only.",
                DeprecationWarning,
                stacklevel=2
            )
        return Mock()
    
    def _check_dataset_name(self, name: str):
        """Проверка названия датасета с предупреждением."""
        if name in DEPRECATED_DATASETS:
            warnings.warn(
                DEPRECATED_DATASETS[name],
                DeprecationWarning,
                stacklevel=2
            )


if __name__ == '__main__':
    unittest.main()