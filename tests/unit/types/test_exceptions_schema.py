"""
Тесты для исключений работы со схемами датасетов.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from typing import List

from tests import test_context

# Импорт исключений, которые еще не существуют (TDD RED phase)
from b3sdk._types.exceptions import (
    B3SDKException,
    SchemaDiscoveryError, 
    SchemaConflictError,
    DatasetFieldValidationError
)

# Импортируем константы и базовый класс
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest


@test_context(
    purpose="Тестирует исключения для работы со схемами датасетов",
    covers=[
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "b3sdk._types.exceptions.SchemaConflictError",
        "b3sdk._types.exceptions.DatasetFieldValidationError"
    ],
    depends_on=[
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "b3sdk._types.exceptions.SchemaConflictError",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении структуры исключений или добавлении новых полей",
        "when_to_delete": "Если исключения схем будут удалены или кардинально изменены",
        "when_to_add": "При добавлении новых типов исключений для работы со схемами"
    }
)
class TestSchemaExceptions(BaseUnitTest):
    """Тесты исключений для работы со схемами."""
    
    def test_schema_discovery_error_basic(self):
        """SchemaDiscoveryError должен хранить базовую информацию об ошибке."""
        error = SchemaDiscoveryError("Test error", dataset_code=TestDatasets.TEST_DATASET.value)
        self.assertEqual(str(error), "Test error")
        self.assertEqual(error.dataset_code, TestDatasets.TEST_DATASET.value)
        self.assertIsInstance(error, B3SDKException)
    
    def test_schema_not_found_with_paths(self):
        """SchemaDiscoveryError должен форматировать сообщение с путями поиска."""
        paths = ["/path1", "/path2"]
        error = SchemaDiscoveryError.not_found(TestDatasets.TEST_DATASET.value, paths)
        
        error_message = str(error)
        self.assertIn(TestDatasets.TEST_DATASET.value, error_message)
        self.assertIn("/path1", error_message)
        self.assertIn("/path2", error_message)
        self.assertIn("not found", error_message.lower())
        
        # Проверяем сохранение данных
        self.assertEqual(error.dataset_code, TestDatasets.TEST_DATASET.value)
        self.assertEqual(error.searched_paths, paths)
    
    def test_no_schemas_found(self):
        """SchemaDiscoveryError должен обрабатывать случай отсутствия схем."""
        paths = ["/schemas", "/data/schemas"]
        error = SchemaDiscoveryError.no_schemas(paths)
        
        error_message = str(error)
        self.assertIn("No dataset schemas found", error_message)
        self.assertIn("/schemas", error_message)
        self.assertIn("/data/schemas", error_message)
        
        # dataset_code должен быть None для этого случая
        self.assertIsNone(error.dataset_code)
        self.assertEqual(error.searched_paths, paths)
    
    def test_schema_conflict_error(self):
        """SchemaConflictError должен показывать конфликтующие пути."""
        paths = ["/schema1.json", "/schema2.json"]
        error = SchemaConflictError(TestDatasets.TEST_DATASET.value, paths)
        
        error_message = str(error)
        self.assertIn("Multiple schemas", error_message)
        self.assertIn(TestDatasets.TEST_DATASET.value, error_message)
        self.assertIn("/schema1.json", error_message)
        self.assertIn("/schema2.json", error_message)
        
        # Проверяем атрибуты
        self.assertEqual(error.dataset_code, TestDatasets.TEST_DATASET.value)
        self.assertEqual(error.conflicting_paths, paths)
        self.assertIsInstance(error, SchemaDiscoveryError)
    
    def test_dataset_field_validation_error(self):
        """DatasetFieldValidationError должен хранить детали валидации."""
        error = DatasetFieldValidationError(
            field_name="email",
            message="Invalid email format",
            value="not-an-email"
        )
        
        error_message = str(error)
        self.assertIn("email", error_message)
        self.assertIn("Invalid email format", error_message)
        
        # Проверяем атрибуты
        self.assertEqual(error.field_name, "email")
        self.assertEqual(error.message, "Invalid email format")
        self.assertEqual(error.value, "not-an-email")
        self.assertIsInstance(error, B3SDKException)
    
    def test_dataset_field_validation_error_without_value(self):
        """DatasetFieldValidationError должен работать без значения."""
        error = DatasetFieldValidationError(
            field_name="age",
            message="Must be positive"
        )
        
        self.assertEqual(error.field_name, "age")
        self.assertEqual(error.message, "Must be positive")
        self.assertIsNone(error.value)


if __name__ == '__main__':
    unittest.main()