"""
Unit тесты для PortalBuilderAdapter.

Проверяем:
- ВСЕ методы приватные
- Преобразование форматов
- Санитизация ошибок
- HTTP запросы через mock
- Обработка различных ответов Portal Builder
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from requests import HTTPError, ConnectionError, Timeout

from b3sdk.core.platform.adapter import PortalBuilderAdapter
from b3sdk.core.platform.types import (
    PlatformOperationResult,
    ValidationResult,
    ValidationError
)
from b3sdk.core.dataset_schema import DatasetSchema


class TestPortalBuilderAdapter(unittest.TestCase):
    """Тесты для PortalBuilderAdapter."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.mock_transport = Mock()
        self.api_prefix = "/api/portal-builder"
        self.adapter = PortalBuilderAdapter(self.mock_transport, self.api_prefix)
        
        # Mock схема датасета
        self.mock_schema = Mock(spec=DatasetSchema)
        self.mock_schema.dataset_code = "test_dataset"
        self.mock_schema.dataset_name = "Test Dataset"
        self.mock_schema.to_dict.return_value = {
            "code": "test_dataset",
            "name": "Test Dataset",
            "attributes": [
                {"code": "name", "name": "Name", "type": "text", "required": True},
                {"code": "age", "name": "Age", "type": "int"}
            ]
        }
        
    def test_all_methods_are_private(self):
        """Проверка что ВСЕ методы адаптера приватные."""
        # Получаем все атрибуты класса
        for attr_name in dir(self.adapter):
            attr = getattr(self.adapter, attr_name)
            # Если это метод (не специальный и не атрибут)
            if callable(attr) and not attr_name.startswith('__'):
                self.assertTrue(
                    attr_name.startswith('_'),
                    f"Метод {attr_name} должен быть приватным (начинаться с _)"
                )
                
    # ========== Тесты _check_exists ==========
    
    def test_check_exists_returns_true_on_200(self):
        """_check_exists возвращает True при 200 ответе."""
        # Arrange
        self.mock_transport.request.return_value = {"exists": True}
        
        # Act
        result = self.adapter._check_exists("test_dataset")
        
        # Assert
        self.assertTrue(result)
        self.mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/portal-builder/dataset/test_dataset/",
            json=None
        )
        
    def test_check_exists_returns_false_on_404(self):
        """_check_exists возвращает False при 404 ошибке."""
        # Arrange
        error_response = Mock()
        error_response.status_code = 404
        http_error = HTTPError(response=error_response)
        self.mock_transport.request.side_effect = http_error
        
        # Act
        result = self.adapter._check_exists("nonexistent")
        
        # Assert
        self.assertFalse(result)
        
    def test_check_exists_raises_on_other_errors(self):
        """_check_exists пробрасывает другие ошибки как RuntimeError."""
        # Arrange
        self.mock_transport.request.side_effect = ConnectionError("Network error")
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.adapter._check_exists("test_dataset")
            
        self.assertIn("Unable to connect to platform", str(context.exception))
        
    # ========== Тесты _validate_schema ==========
    
    def test_validate_schema_success(self):
        """_validate_schema возвращает успешный результат."""
        # Arrange
        self.mock_transport.request.return_value = {
            "valid": True,
            "warnings": ["Consider adding description"]
        }
        
        # Act
        result = self.adapter._validate_schema(self.mock_schema)
        
        # Assert
        self.assertIsInstance(result, ValidationResult)
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 0)
        self.assertEqual(result.warnings, ["Consider adding description"])
        
    def test_validate_schema_with_errors(self):
        """_validate_schema возвращает ошибки валидации."""
        # Arrange
        self.mock_transport.request.return_value = {
            "valid": False,
            "errors": [
                {"field": "name", "message": "Field required", "code": "required"},
                {"field": "type", "message": "Invalid type", "code": "invalid_type"}
            ]
        }
        
        # Act
        result = self.adapter._validate_schema(self.mock_schema)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 2)
        self.assertEqual(result.errors[0].field, "name")
        self.assertEqual(result.errors[0].code, "required")
        
    def test_validate_schema_handles_exceptions(self):
        """_validate_schema обрабатывает исключения."""
        # Arrange
        self.mock_transport.request.side_effect = ConnectionError("Network error")
        
        # Act
        result = self.adapter._validate_schema(self.mock_schema)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertIn("Unable to connect", result.errors[0].message)
        
    # ========== Тесты _register_schema ==========
    
    def test_register_schema_success(self):
        """_register_schema успешно регистрирует схему."""
        # Arrange
        # Mock успешной валидации
        with patch.object(self.adapter, '_validate_schema') as mock_validate:
            mock_validate.return_value = ValidationResult(is_valid=True)
            
            # Mock успешной регистрации
            self.mock_transport.request.return_value = {
                "created": {"views": 3, "forms": 2},
                "updated": {}
            }
            
            # Act
            result = self.adapter._register_schema(self.mock_schema)
            
            # Assert
            self.assertIsInstance(result, PlatformOperationResult)
            self.assertTrue(result.success)
            self.assertIn("created successfully", result.message)
            self.assertIn("3 views, 2 forms", result.message)
            
    def test_register_schema_validation_failed(self):
        """_register_schema возвращает ошибку при неудачной валидации."""
        # Arrange
        validation_errors = [
            ValidationError("name", "Field required", "required")
        ]
        
        with patch.object(self.adapter, '_validate_schema') as mock_validate:
            mock_validate.return_value = ValidationResult(
                is_valid=False,
                errors=validation_errors
            )
            
            # Act
            result = self.adapter._register_schema(self.mock_schema)
            
            # Assert
            self.assertFalse(result.success)
            self.assertIn("validation failed", result.message)
            self.assertIn("name: Field required", result.message)
            
    def test_register_schema_handles_exceptions(self):
        """_register_schema обрабатывает исключения."""
        # Arrange
        with patch.object(self.adapter, '_validate_schema') as mock_validate:
            mock_validate.return_value = ValidationResult(is_valid=True)
            self.mock_transport.request.side_effect = Timeout("Request timeout")
            
            # Act
            result = self.adapter._register_schema(self.mock_schema)
            
            # Assert
            self.assertFalse(result.success)
            self.assertIn("timed out", result.message)
            
    # ========== Тесты вспомогательных методов ==========
    
    def test_transform_to_portal_format(self):
        """_transform_to_portal_format правильно преобразует формат."""
        # Act
        result = self.adapter._transform_to_portal_format(self.mock_schema)
        
        # Assert
        self.assertIn("schema", result)
        self.assertIn("datasets", result["schema"])
        self.assertEqual(len(result["schema"]["datasets"]), 1)
        self.assertEqual(result["schema"]["datasets"][0]["code"], "test_dataset")
        
    def test_sanitize_error_connection(self):
        """_sanitize_error правильно санитизирует ConnectionError."""
        error = ConnectionError("Failed to establish connection")
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Unable to connect to platform")
        
    def test_sanitize_error_timeout(self):
        """_sanitize_error правильно санитизирует Timeout."""
        error = Timeout("Request timed out after 30s")
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Platform request timed out")
        
    def test_sanitize_error_http_401(self):
        """_sanitize_error правильно санитизирует 401 ошибку."""
        response = Mock()
        response.status_code = 401
        error = HTTPError(response=response)
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Authentication failed")
        
    def test_sanitize_error_http_500(self):
        """_sanitize_error правильно санитизирует 500 ошибку."""
        response = Mock()
        response.status_code = 500
        error = HTTPError(response=response)
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Platform internal error")
        
    def test_sanitize_error_generic(self):
        """_sanitize_error обрабатывает неизвестные ошибки."""
        error = ValueError("Something went wrong")
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Platform operation failed")
        
    def test_format_validation_errors_empty(self):
        """_format_validation_errors возвращает пустую строку для пустого списка."""
        result = self.adapter._format_validation_errors([])
        self.assertEqual(result, "")
        
    def test_format_validation_errors_single(self):
        """_format_validation_errors форматирует одну ошибку."""
        errors = [
            {"field": "name", "message": "Field is required"}
        ]
        result = self.adapter._format_validation_errors(errors)
        self.assertEqual(result, "name: Field is required")
        
    def test_format_validation_errors_multiple(self):
        """_format_validation_errors форматирует несколько ошибок."""
        errors = [
            {"field": "name", "message": "Required"},
            {"field": "type", "message": "Invalid"},
            {"field": "code", "message": "Duplicate"}
        ]
        result = self.adapter._format_validation_errors(errors)
        self.assertIn("name: Required", result)
        self.assertIn("type: Invalid", result)
        self.assertIn("code: Duplicate", result)
        
    def test_format_validation_errors_more_than_three(self):
        """_format_validation_errors ограничивает вывод тремя ошибками."""
        errors = [
            {"field": f"field{i}", "message": f"Error {i}"}
            for i in range(5)
        ]
        result = self.adapter._format_validation_errors(errors)
        self.assertIn("field0: Error 0", result)
        self.assertIn("field1: Error 1", result)
        self.assertIn("field2: Error 2", result)
        self.assertIn("and 2 more errors", result)
        
    def test_extract_entities_info_with_data(self):
        """_extract_entities_info извлекает информацию о созданных сущностях."""
        response_data = {
            "created": {"views": 3, "forms": 2},
            "updated": {"permissions": 5}
        }
        result = self.adapter._extract_entities_info(response_data)
        self.assertIn("3 views", result)
        self.assertIn("2 forms", result)
        self.assertIn("5 permissions updated", result)
        
    def test_extract_entities_info_empty(self):
        """_extract_entities_info обрабатывает пустой ответ."""
        result = self.adapter._extract_entities_info({})
        self.assertEqual(result, "dataset registered")
        
    def test_extract_entities_info_invalid_format(self):
        """_extract_entities_info обрабатывает неверный формат."""
        result = self.adapter._extract_entities_info("not a dict")
        self.assertEqual(result, "entities created")
        
    # ========== Тесты _make_request ==========
    
    def test_make_request_success(self):
        """_make_request успешно выполняет запрос."""
        # Arrange
        expected_response = {"status": "ok"}
        self.mock_transport.request.return_value = expected_response
        
        # Act
        result = self.adapter._make_request("GET", "test/endpoint")
        
        # Assert
        self.assertEqual(result, expected_response)
        self.mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/portal-builder/test/endpoint",
            json=None
        )
        
    def test_make_request_with_json_data(self):
        """_make_request передает JSON данные."""
        # Arrange
        json_data = {"key": "value"}
        self.mock_transport.request.return_value = {"ok": True}
        
        # Act
        self.adapter._make_request("POST", "create", json_data)
        
        # Assert
        self.mock_transport.request.assert_called_once_with(
            method="POST",
            path="/api/portal-builder/create",
            json=json_data
        )
        
    def test_make_request_sanitizes_exceptions(self):
        """_make_request санитизирует исключения."""
        # Arrange
        self.mock_transport.request.side_effect = ConnectionError("Network error")
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as context:
            self.adapter._make_request("GET", "test")
            
        self.assertEqual(str(context.exception), "Unable to connect to platform")


if __name__ == '__main__':
    unittest.main()