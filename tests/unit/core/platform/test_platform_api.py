"""
Unit тесты для DatasetPlatformAPI.

Тестируем бизнес-логику API изолированно от внешних зависимостей.
Проверяем все ветки кода и обработку ошибок.
"""
import unittest
from unittest.mock import Mock, patch, MagicMock

from b3sdk.core.platform.api import DatasetPlatformAPI
from b3sdk.core.platform.types import (
    PlatformOperationResult,
    ValidationResult,
    ValidationError
)


class TestDatasetPlatformAPI(unittest.TestCase):
    """Unit тесты для DatasetPlatformAPI."""
    
    def setUp(self):
        """Подготовка моков для каждого теста."""
        # Mock адаптера
        self.mock_adapter = Mock()
        
        # Mock реестра датасетов
        self.mock_registry = Mock()
        
        # Mock схемы
        self.mock_schema = Mock()
        self.mock_schema.model_code = "test_model"
        self.mock_registry.get_schema.return_value = self.mock_schema
        
        # Создаем API
        self.api = DatasetPlatformAPI(
            adapter=self.mock_adapter,
            dataset_registry=self.mock_registry,
            dataset_code="TEST_DATASET"
        )
    
    # ========== Тесты метода exists() ==========
    
    def test_exists_returns_true_when_dataset_exists(self):
        """exists() возвращает True когда датасет существует."""
        # Arrange
        self.mock_adapter._check_exists.return_value = True
        
        # Act
        result = self.api.exists()
        
        # Assert
        self.assertTrue(result)
        self.mock_adapter._check_exists.assert_called_once_with("TEST_DATASET")
    
    def test_exists_returns_false_when_dataset_not_exists(self):
        """exists() возвращает False когда датасет не существует."""
        # Arrange
        self.mock_adapter._check_exists.return_value = False
        
        # Act
        result = self.api.exists()
        
        # Assert
        self.assertFalse(result)
        self.mock_adapter._check_exists.assert_called_once_with("TEST_DATASET")
    
    def test_exists_raises_runtime_error_on_exception(self):
        """exists() пробрасывает RuntimeError при ошибке адаптера."""
        # Arrange
        self.mock_adapter._check_exists.side_effect = Exception("Connection failed")
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.api.exists()
        
        self.assertIn("Failed to check dataset existence", str(context.exception))
        self.assertIn("Connection failed", str(context.exception))
    
    # ========== Тесты метода create() ==========
    
    def test_create_returns_success_for_existing_dataset(self):
        """create() возвращает успех для существующего датасета (идемпотентность)."""
        # Arrange
        self.mock_adapter._check_exists.return_value = True
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertTrue(result.success)
        self.assertEqual(result.operation, "create")
        self.assertEqual(result.dataset_code, "TEST_DATASET")
        self.assertIn("already exists", result.message)
        
        # Проверяем что создание не вызывалось
        self.mock_adapter._register_schema.assert_not_called()
    
    def test_create_validates_and_creates_new_dataset(self):
        """create() валидирует схему и создает новый датасет."""
        # Arrange
        self.mock_adapter._check_exists.return_value = False
        
        # Mock успешной валидации
        validation_result = ValidationResult(is_valid=True)
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Mock успешного создания
        register_result = {
            "created": ["entity1", "entity2"],
            "updated": ["entity3"]
        }
        self.mock_adapter._register_schema.return_value = register_result
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertTrue(result.success)
        self.assertEqual(result.operation, "create")
        self.assertIn("created successfully", result.message)
        self.assertIn("2 entities created", result.message)
        self.assertIn("1 entities updated", result.message)
        
        # Проверяем вызовы
        self.mock_adapter._check_exists.assert_called_once_with("TEST_DATASET")
        self.mock_adapter._validate_schema.assert_called_once_with(self.mock_schema)
        self.mock_adapter._register_schema.assert_called_once_with(self.mock_schema)
    
    def test_create_returns_error_for_invalid_schema(self):
        """create() возвращает ошибку для невалидной схемы."""
        # Arrange
        self.mock_adapter._check_exists.return_value = False
        
        # Mock невалидной схемы
        errors = [
            ValidationError(field="name", message="Field is required", code="required"),
            ValidationError(field="type", message="Invalid type", code="invalid_type"),
            ValidationError(field="status", message="Unknown status", code="unknown_value"),
            ValidationError(field="id", message="Must be unique", code="unique_constraint")
        ]
        validation_result = ValidationResult(is_valid=False, errors=errors)
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertIsInstance(result, PlatformOperationResult)
        self.assertFalse(result.success)
        self.assertEqual(result.operation, "create")
        self.assertIn("Schema validation failed", result.message)
        self.assertIn("name: Field is required", result.message)
        self.assertIn("type: Invalid type", result.message)
        self.assertIn("status: Unknown status", result.message)
        self.assertIn("and 1 more error", result.message)
        
        # Проверяем что создание не вызывалось
        self.mock_adapter._register_schema.assert_not_called()
    
    def test_create_gracefully_handles_existence_check_failure(self):
        """create() продолжает создание если проверка существования не удалась."""
        # Arrange
        # Проверка существования падает
        self.mock_adapter._check_exists.side_effect = Exception("Network timeout")
        
        # Но валидация и создание успешны
        validation_result = ValidationResult(is_valid=True)
        self.mock_adapter._validate_schema.return_value = validation_result
        self.mock_adapter._register_schema.return_value = {"created": ["entity1"]}
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertTrue(result.success)
        self.assertIn("created successfully", result.message)
        
        # Проверяем что создание все равно вызвалось
        self.mock_adapter._register_schema.assert_called_once()
    
    def test_create_handles_authentication_error(self):
        """create() возвращает user-friendly сообщение для ошибок аутентификации."""
        # Arrange
        self.mock_adapter._check_exists.return_value = False
        validation_result = ValidationResult(is_valid=True)
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Mock ошибки аутентификации
        self.mock_adapter._register_schema.side_effect = Exception("401 Unauthorized: Invalid token")
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertFalse(result.success)
        self.assertIn("Authentication failed", result.message)
        self.assertNotIn("401", result.message)  # Технические детали скрыты
        self.assertNotIn("token", result.message.lower())
    
    def test_create_handles_network_error(self):
        """create() возвращает user-friendly сообщение для сетевых ошибок."""
        # Arrange
        self.mock_adapter._check_exists.return_value = False
        validation_result = ValidationResult(is_valid=True)
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Mock сетевой ошибки
        self.mock_adapter._register_schema.side_effect = Exception("Network connection timeout")
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertFalse(result.success)
        self.assertIn("Network error", result.message)
    
    def test_create_handles_missing_schema(self):
        """create() обрабатывает отсутствие схемы в реестре."""
        # Arrange
        self.mock_registry.get_schema.return_value = None
        
        # Act
        result = self.api.create()
        
        # Assert
        self.assertFalse(result.success)
        self.assertIn("Failed to create dataset", result.message)
        self.assertIn("not found in registry", result.message)
    
    # ========== Тесты метода validate() ==========
    
    def test_validate_returns_valid_result(self):
        """validate() возвращает валидный результат для корректной схемы."""
        # Arrange
        validation_result = ValidationResult(
            is_valid=True,
            warnings=["Consider adding description"]
        )
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 0)
        self.assertEqual(result.warnings, ["Consider adding description"])
        
        self.mock_adapter._validate_schema.assert_called_once_with(self.mock_schema)
    
    def test_validate_returns_errors_for_invalid_schema(self):
        """validate() возвращает ошибки для невалидной схемы."""
        # Arrange
        errors = [
            ValidationError(field="name", message="Required field", code="required"),
            ValidationError(field="type", message="Unknown type", code="invalid")
        ]
        validation_result = ValidationResult(is_valid=False, errors=errors)
        self.mock_adapter._validate_schema.return_value = validation_result
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 2)
        self.assertEqual(result.errors[0].field, "name")
        self.assertEqual(result.errors[1].field, "type")
    
    def test_validate_handles_missing_schema(self):
        """validate() обрабатывает отсутствие схемы в реестре."""
        # Arrange
        self.mock_registry.get_schema.return_value = None
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0].field, "schema")
        self.assertIn("not found in registry", result.errors[0].message)
    
    def test_validate_handles_adapter_exception(self):
        """validate() обрабатывает исключения от адаптера."""
        # Arrange
        self.mock_adapter._validate_schema.side_effect = Exception("Connection error")
        
        # Act
        result = self.api.validate()
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0].field, "schema")
        self.assertIn("Failed to validate", result.errors[0].message)
        self.assertIn("Connection error", result.errors[0].message)
    
    # ========== Тесты вспомогательных методов ==========
    
    def test_sanitize_error_message_removes_stack_trace(self):
        """_sanitize_error_message удаляет stack trace."""
        # Arrange
        error = "ValueError: Invalid input\nTraceback (most recent call last):\n  File..."
        
        # Act
        result = self.api._sanitize_error_message(error)
        
        # Assert
        self.assertEqual(result, "Invalid input")
    
    def test_sanitize_error_message_removes_exception_names(self):
        """_sanitize_error_message удаляет имена исключений."""
        # Arrange
        test_cases = [
            ("RuntimeError: Connection failed", "Connection failed"),
            ("error: Invalid data", "Invalid data"),
            ("Exception: Network timeout", "Network timeout"),
            ("Something went wrong", "Something went wrong")  # Без изменений
        ]
        
        for error, expected in test_cases:
            with self.subTest(error=error):
                # Act
                result = self.api._sanitize_error_message(error)
                
                # Assert
                self.assertEqual(result, expected)
    
    def test_sanitize_error_message_limits_length(self):
        """_sanitize_error_message ограничивает длину сообщения."""
        # Arrange
        long_error = "A" * 300
        
        # Act
        result = self.api._sanitize_error_message(long_error)
        
        # Assert
        self.assertEqual(len(result), 200)
        self.assertTrue(result.endswith("..."))
    
    def test_extract_entities_info_formats_correctly(self):
        """_extract_entities_info правильно форматирует информацию."""
        # Arrange
        test_cases = [
            ({"created": ["a", "b"], "updated": ["c"]}, "2 entities created, 1 entities updated"),
            ({"created": ["a"]}, "1 entities created"),
            ({"updated": ["a", "b"]}, "2 entities updated"),
            ({}, ""),
            ({"created": [], "updated": []}, "")
        ]
        
        for result_dict, expected in test_cases:
            with self.subTest(result=result_dict):
                # Act
                info = self.api._extract_entities_info(result_dict)
                
                # Assert
                self.assertEqual(info, expected)


if __name__ == "__main__":
    unittest.main()