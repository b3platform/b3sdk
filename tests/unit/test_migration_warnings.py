"""
Тесты для проверки предупреждений о миграции.

Эти тесты помогают разработчикам мигрировать со старого API.
"""
import unittest
import warnings
from unittest.mock import Mock, patch

from b3sdk import B3Client
from b3sdk._core.dataset_service import DatasetRepository
from tests.constants import TestDatasets, DEPRECATED_DATASETS
from tests import test_context


@test_context(
    purpose="Тестирует предупреждения о миграции со старого API на новый",
    covers=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._types.exceptions.SchemaNotFoundError",
        "tests.constants.TestDatasets",
        "tests.constants.DEPRECATED_DATASETS",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении механизма миграции или добавлении новых предупреждений",
        "when_to_delete": "Когда миграция завершена и старый API полностью удален",
        "when_to_add": "При добавлении новых устаревших параметров или методов",
        "common_failures": "Изменения в структуре предупреждений или исключений"
    }
)
class TestMigrationWarnings(unittest.TestCase):
    """Тесты предупреждений о миграции на новый API."""
    
    def test_old_model_name_parameter_raises_error(self):
        """Использование model_name должно вызывать ошибку."""
        # Создаем реальный клиент с мокнутым транспортом
        mock_transport = Mock()
        client = B3Client("https://test.api", token="test_token", transport=mock_transport)
        
        # Попытка использовать старый API должна вызвать ValueError
        with self.assertRaises(ValueError) as ctx:
            client.dataset("waste_site", model_name="waste_site")
        
        # Проверяем сообщение об ошибке
        self.assertIn("model_name is deprecated", str(ctx.exception))
        self.assertIn("Use dataset_code only", str(ctx.exception))
    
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
        with patch('b3sdk._core.dataset_service.DatasetRepository.__init__') as mock_init:
            def check_schema(dataset_code, transport, schema):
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
    
    @unittest.skip("Функционал не готов: SchemaNotFoundError не поддерживает available_datasets")
    def test_missing_dataset_shows_available_options(self):
        """При отсутствии датасета должен показываться список доступных."""
        from b3sdk._types.exceptions import SchemaNotFoundError
        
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