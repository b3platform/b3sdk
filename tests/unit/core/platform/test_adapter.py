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

from b3sdk._core.platform.adapter import PortalBuilderAdapter
from b3sdk._core.platform.types import (
    PlatformOperationResult,
    SchemaValidationResult,
    ValidationError
)
from b3sdk._core.dataset_schema import DatasetSchema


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
        # Добавляем метод get_full_schema для поддержки статусов
        self.mock_schema.get_full_schema.return_value = {
            "datasets": [{"code": "test_dataset"}],
            "statuses": [{"code": "active", "name": "Active"}]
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
    
    def test_check_exists_uses_universal_api(self):
        """_check_exists использует универсальный API /api/wf__doctype/."""
        # Arrange
        self.mock_transport.request.return_value = {
            "results": [{"code": "test_dataset"}],
            "count": 1
        }
        
        # Act
        result = self.adapter._check_exists("test_dataset")
        
        # Assert
        self.assertTrue(result)
        self.mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/wf__doctype/",
            params={
                "code": "test_dataset",
                "query": "{code}",
                "limit": 1
            }
        )
        
    def test_check_exists_returns_false_when_not_found(self):
        """_check_exists возвращает False когда датасет не найден."""
        # Arrange
        self.mock_transport.request.return_value = {
            "results": [],
            "count": 0
        }
        
        # Act
        result = self.adapter._check_exists("nonexistent")
        
        # Assert
        self.assertFalse(result)
        
    def test_check_exists_falls_back_to_portal_builder(self):
        """_check_exists использует fallback на Portal Builder API при ошибке."""
        # Arrange
        # Первый вызов (универсальный API) - ошибка
        # Второй вызов (Portal Builder) - успех
        self.mock_transport.request.side_effect = [
            ConnectionError("Network error"),
            {"existing_objects": {"datasets": ["test_dataset"]}}
        ]
        
        # Act
        result = self.adapter._check_exists("test_dataset")
        
        # Assert
        self.assertTrue(result)
        self.assertEqual(self.mock_transport.request.call_count, 2)
        
    def test_check_exists_returns_false_on_404_error(self):
        """_check_exists возвращает False при 404 ошибке."""
        # Arrange
        self.mock_transport.request.side_effect = Exception("404 Not Found")
        
        # Act
        result = self.adapter._check_exists("nonexistent")
        
        # Assert
        self.assertFalse(result)
        
    # ========== Тесты _check_exists_via_portal_builder ==========
    
    def test_check_exists_via_portal_builder_success(self):
        """_check_exists_via_portal_builder проверяет через Portal Builder API."""
        # Arrange
        self.mock_transport.request.return_value = {
            "existing_objects": {
                "datasets": ["test_dataset", "other_dataset"]
            }
        }
        
        # Act
        result = self.adapter._check_exists_via_portal_builder("test_dataset")
        
        # Assert
        self.assertTrue(result)
        self.mock_transport.request.assert_called_once_with(
            method="POST",
            path="/api/portal-builder/check_existence/",
            json={
                "schema": {
                    "datasets": [{
                        "code": "test_dataset",
                        "name": "Check",
                        "attributes": []
                    }]
                }
            }
        )
        
    def test_check_exists_via_portal_builder_not_found(self):
        """_check_exists_via_portal_builder возвращает False если не найдено."""
        # Arrange
        self.mock_transport.request.return_value = {
            "existing_objects": {
                "datasets": ["other_dataset"]
            }
        }
        
        # Act
        result = self.adapter._check_exists_via_portal_builder("test_dataset")
        
        # Assert
        self.assertFalse(result)
        
    def test_check_exists_via_portal_builder_returns_false_on_error(self):
        """_check_exists_via_portal_builder возвращает False при ошибке."""
        # Arrange
        self.mock_transport.request.side_effect = Exception("Any error")
        
        # Act
        result = self.adapter._check_exists_via_portal_builder("test_dataset")
        
        # Assert
        self.assertFalse(result)
        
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
        self.assertIsInstance(result, SchemaValidationResult)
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
        self.assertIn("Network error", result.errors[0].message)
        
    # ========== Тесты _register_schema ==========
    
    def test_register_schema_success(self):
        """_register_schema успешно регистрирует схему."""
        # Arrange
        # Mock успешной валидации
        with patch.object(self.adapter, '_validate_schema') as mock_validate:
            mock_validate.return_value = SchemaValidationResult(is_valid=True)
            
            # Mock успешной регистрации
            self.mock_transport.request.return_value = {
                "action": "import",
                "imported": {"datasets": 1, "attributes": 2, "views": 3, "forms": 2}
            }
            
            # Act
            result = self.adapter._register_schema(self.mock_schema)
            
            # Assert
            self.assertIsInstance(result, PlatformOperationResult)
            self.assertTrue(result.success)
            self.assertIn("imported successfully", result.message)
            self.assertIn("Test Dataset", result.message)
            
    def test_register_schema_validation_failed(self):
        """_register_schema возвращает ошибку при неудачной валидации."""
        # Arrange
        validation_errors = [
            ValidationError("name", "Field required", "required")
        ]
        
        with patch.object(self.adapter, '_validate_schema') as mock_validate:
            mock_validate.return_value = SchemaValidationResult(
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
            mock_validate.return_value = SchemaValidationResult(is_valid=True)
            self.mock_transport.request.side_effect = Timeout("Request timeout")
            
            # Act
            result = self.adapter._register_schema(self.mock_schema)
            
            # Assert
            self.assertFalse(result.success)
            self.assertIn("Request timeout", result.message)
            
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
        
    def test_sanitize_error_replaces_portal_builder(self):
        """_sanitize_error заменяет упоминания Portal Builder на platform."""
        error = Exception("Portal Builder API error in import_schema")
        result = self.adapter._sanitize_error(error)
        self.assertIn("platform", result)
        self.assertNotIn("Portal Builder", result)
        self.assertIn("dataset creation", result)
        self.assertNotIn("import_schema", result)
        
    def test_sanitize_error_replaces_technical_terms(self):
        """_sanitize_error заменяет технические термины."""
        error = Exception("Failed to validate_schema for doctype in typecompany")
        result = self.adapter._sanitize_error(error)
        self.assertIn("validation", result)
        self.assertIn("dataset", result)
        self.assertIn("workspace", result)
        self.assertNotIn("validate_schema", result)
        self.assertNotIn("doctype", result)
        self.assertNotIn("typecompany", result)
        
    def test_sanitize_error_removes_traceback(self):
        """_sanitize_error удаляет traceback из сообщения."""
        error = Exception("Error occurred\nTraceback (most recent call last):\n  File...")
        result = self.adapter._sanitize_error(error)
        self.assertEqual(result, "Error occurred")
        self.assertNotIn("Traceback", result)
        
    def test_sanitize_error_returns_default_for_empty(self):
        """_sanitize_error возвращает дефолтное сообщение для пустой ошибки."""
        error = Exception("")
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
            "action": "import",
            "imported": {"datasets": 3, "attributes": 15, "statuses": 2}
        }
        result = self.adapter._extract_entities_info(response_data)
        self.assertIn("3 datasets", result)
        self.assertIn("15 attributes", result)
        self.assertIn("2 statuses", result)
        
    def test_extract_entities_info_empty(self):
        """_extract_entities_info обрабатывает пустой ответ."""
        result = self.adapter._extract_entities_info({})
        self.assertEqual(result, "operation completed")
        
    def test_extract_entities_info_invalid_format(self):
        """_extract_entities_info обрабатывает неверный формат."""
        result = self.adapter._extract_entities_info("not a dict")
        self.assertEqual(result, "entities processed")
        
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
            
        self.assertEqual(str(context.exception), "Network error")
    
    # ========== Тесты _export_dataset_schema ==========
    
    def test_export_dataset_schema_success(self):
        """_export_dataset_schema успешно экспортирует схему датасета."""
        # Arrange
        mock_response = {
            "code": "orders",
            "name": "Заказы",
            "attributes": [
                {"code": "id", "name": "ID", "type": "int"},
                {"code": "status", "name": "Статус", "type": "string"}
            ],
            "forms": [],
            "views": []
        }
        self.mock_transport.request.return_value = mock_response
        
        # Act
        result = self.adapter._export_dataset_schema("orders")
        
        # Assert
        self.assertEqual(result, mock_response)
        self.mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/portal-builder/export_dataset_schema/",
            params={"dataset_code": "orders"}
        )
    
    def test_export_dataset_schema_not_found(self):
        """_export_dataset_schema выбрасывает DatasetNotFoundError когда датасет не найден."""
        # Arrange
        from b3sdk._types.exceptions import DatasetNotFoundError
        
        self.mock_transport.request.return_value = {
            "status_code": 404,
            "json": {"message": "Dataset 'nonexistent' not found"}
        }
        
        # Act & Assert
        with self.assertRaises(DatasetNotFoundError) as cm:
            self.adapter._export_dataset_schema("nonexistent")
        
        self.assertIn("nonexistent", str(cm.exception))
    
    def test_export_dataset_schema_handles_errors(self):
        """_export_dataset_schema обрабатывает общие ошибки."""
        # Arrange
        self.mock_transport.request.side_effect = ConnectionError("Network error")
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as cm:
            self.adapter._export_dataset_schema("orders")
        
        self.assertIn("Network error", str(cm.exception))
    
    # ========== Тесты _list_datasets ==========
    
    def test_list_datasets_success(self):
        """_list_datasets возвращает список датасетов."""
        # Arrange
        # Мокируем ответ в формате wf__doctype API
        mock_response = [
            {"code": "orders", "name": "orders", "title": "Заказы"},
            {"code": "products", "name": "products", "title": "Товары"},
            {"code": "customers", "name": "customers", "title": "Клиенты"}
        ]
        self.mock_transport.request.return_value = mock_response
        
        # Act
        result = self.adapter._list_datasets()
        
        # Assert
        # Адаптер преобразует формат ответа от wf__doctype
        expected_result = [
            {"name": "orders", "label": "Заказы", "description": None},
            {"name": "products", "label": "Товары", "description": None},
            {"name": "customers", "label": "Клиенты", "description": None}
        ]
        self.assertEqual(result, expected_result)
        self.mock_transport.request.assert_called_once_with(
            method="GET",
            path="/api/wf__doctype/",
            params={
                "query": "{code,name,title}",
                "limit": 2000,
                "is_active": True
            }
        )
    
    def test_list_datasets_empty(self):
        """_list_datasets возвращает пустой список когда нет датасетов."""
        # Arrange
        self.mock_transport.request.return_value = []
        
        # Act
        result = self.adapter._list_datasets()
        
        # Assert
        self.assertEqual(result, [])
    
    def test_list_datasets_handles_errors(self):
        """_list_datasets обрабатывает ошибки."""
        # Arrange
        self.mock_transport.request.side_effect = Timeout("Request timeout")
        
        # Act & Assert
        with self.assertRaises(RuntimeError) as cm:
            self.adapter._list_datasets()
        
        self.assertIn("Request timeout", str(cm.exception))


if __name__ == '__main__':
    unittest.main()