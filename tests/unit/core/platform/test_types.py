"""
Unit тесты для типов Platform API.

Проверяем:
- Immutability (frozen dataclasses)
- Валидацию в __post_init__
- Вспомогательные методы
- Корректность создания объектов
"""
import unittest
from dataclasses import FrozenInstanceError

from b3sdk._core.platform.types import (
    PlatformOperationResult,
    ValidationError,
    SchemaValidationResult
)


class TestPlatformOperationResult(unittest.TestCase):
    """Тесты для PlatformOperationResult."""
    
    def test_create_successful_result(self):
        """Успешное создание результата операции."""
        result = PlatformOperationResult(
            success=True,
            message="Dataset created successfully",
            operation="create",
            dataset_code="test_dataset"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Dataset created successfully")
        self.assertEqual(result.operation, "create")
        self.assertEqual(result.dataset_code, "test_dataset")
    
    def test_create_failed_result(self):
        """Создание результата неуспешной операции."""
        result = PlatformOperationResult(
            success=False,
            message="Failed to create dataset: validation error",
            operation="create",
            dataset_code="test_dataset"
        )
        
        self.assertFalse(result.success)
        self.assertIn("validation error", result.message)
    
    def test_immutability(self):
        """Проверка immutability - объект должен быть frozen."""
        result = PlatformOperationResult(
            success=True,
            message="Test",
            operation="create",
            dataset_code="test"
        )
        
        # Попытка изменить поле должна вызвать ошибку
        with self.assertRaises(FrozenInstanceError):
            result.success = False
        
        with self.assertRaises(FrozenInstanceError):
            result.message = "Modified"
    
    def test_validation_empty_dataset_code(self):
        """Валидация: dataset_code не может быть пустым."""
        with self.assertRaises(ValueError) as context:
            PlatformOperationResult(
                success=True,
                message="Test",
                operation="create",
                dataset_code=""
            )
        
        self.assertIn("dataset_code cannot be empty", str(context.exception))
    
    def test_validation_empty_message(self):
        """Валидация: message не может быть пустым."""
        with self.assertRaises(ValueError) as context:
            PlatformOperationResult(
                success=True,
                message="",
                operation="create",
                dataset_code="test"
            )
        
        self.assertIn("message cannot be empty", str(context.exception))


class TestValidationError(unittest.TestCase):
    """Тесты для ValidationError."""
    
    def test_create_validation_error(self):
        """Создание ошибки валидации."""
        error = ValidationError(
            field="fields.name.type",
            message="Field type must be 'string', got 'number'",
            code="invalid_field_type"
        )
        
        self.assertEqual(error.field, "fields.name.type")
        self.assertEqual(error.message, "Field type must be 'string', got 'number'")
        self.assertEqual(error.code, "invalid_field_type")
    
    def test_immutability(self):
        """Проверка immutability ValidationError."""
        error = ValidationError(
            field="test_field",
            message="Test error",
            code="test_code"
        )
        
        with self.assertRaises(FrozenInstanceError):
            error.field = "modified"
        
        with self.assertRaises(FrozenInstanceError):
            error.message = "Modified message"


class TestSchemaValidationResult(unittest.TestCase):
    """Тесты для SchemaValidationResult."""
    
    def test_create_valid_result(self):
        """Создание результата успешной валидации."""
        result = SchemaValidationResult(is_valid=True)
        
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 0)
        self.assertEqual(len(result.warnings), 0)
    
    def test_create_invalid_result_with_errors(self):
        """Создание результата с ошибками валидации."""
        errors = [
            ValidationError("field1", "Error 1", "code1"),
            ValidationError("field2", "Error 2", "code2")
        ]
        warnings = ["Consider adding description"]
        
        result = SchemaValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings
        )
        
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 2)
        self.assertEqual(len(result.warnings), 1)
        self.assertEqual(result.warnings[0], "Consider adding description")
    
    def test_default_factory_for_lists(self):
        """Проверка что списки создаются через default_factory."""
        # Создаем два объекта без указания errors/warnings
        result1 = SchemaValidationResult(is_valid=True)
        result2 = SchemaValidationResult(is_valid=True)
        
        # Добавляем элемент в errors первого объекта
        # Это не должно работать из-за frozen, но проверим что списки разные
        self.assertIsNot(result1.errors, result2.errors)
        self.assertIsNot(result1.warnings, result2.warnings)
    
    def test_get_error_summary_no_errors(self):
        """get_error_summary возвращает пустую строку без ошибок."""
        result = SchemaValidationResult(is_valid=True)
        self.assertEqual(result.get_error_summary(), "")
    
    def test_get_error_summary_single_error(self):
        """get_error_summary с одной ошибкой."""
        errors = [
            ValidationError("name", "Field is required", "required")
        ]
        result = SchemaValidationResult(is_valid=False, errors=errors)
        
        summary = result.get_error_summary()
        self.assertEqual(summary, "name: Field is required")
    
    def test_get_error_summary_multiple_errors(self):
        """get_error_summary с несколькими ошибками."""
        errors = [
            ValidationError("name", "Field is required", "required"),
            ValidationError("type", "Invalid type", "invalid_type"),
            ValidationError("id", "Must be unique", "unique")
        ]
        result = SchemaValidationResult(is_valid=False, errors=errors)
        
        # По умолчанию показывает 3 ошибки
        summary = result.get_error_summary()
        self.assertIn("name: Field is required", summary)
        self.assertIn("type: Invalid type", summary)
        self.assertIn("id: Must be unique", summary)
        self.assertNotIn("more error", summary)
    
    def test_get_error_summary_limited(self):
        """get_error_summary с ограничением количества."""
        errors = [
            ValidationError(f"field{i}", f"Error {i}", f"code{i}")
            for i in range(5)
        ]
        result = SchemaValidationResult(is_valid=False, errors=errors)
        
        # Ограничиваем 2 ошибками
        summary = result.get_error_summary(max_errors=2)
        self.assertIn("field0: Error 0", summary)
        self.assertIn("field1: Error 1", summary)
        self.assertIn("and 3 more errors", summary)
        
        # Проверяем правильное склонение
        summary_one_more = result.get_error_summary(max_errors=4)
        self.assertIn("and 1 more error", summary_one_more)
    
    def test_immutability(self):
        """Проверка immutability SchemaValidationResult."""
        result = SchemaValidationResult(is_valid=True)
        
        with self.assertRaises(FrozenInstanceError):
            result.is_valid = False
        
        # Списки тоже должны быть защищены
        # Проверяем что нельзя заменить список
        with self.assertRaises(FrozenInstanceError):
            result.errors = []


if __name__ == '__main__':
    unittest.main()