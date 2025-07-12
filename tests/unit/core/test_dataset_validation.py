"""
Тесты для функциональности валидации данных в DatasetRepository.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from unittest.mock import Mock, patch
from typing import Dict, Any, List

from b3sdk._core.dataset_service import DatasetRepository  # DataValidationResult будет здесь
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.field import Field
from b3sdk._transport.base import Transport
from b3sdk._types.exceptions import DatasetFieldValidationError

from tests.test_context import test_context


class TestDataValidationResult(unittest.TestCase):
    """Тесты для класса DataValidationResult."""
    
    @test_context(
        purpose="Проверка структуры DataValidationResult",
        covers=["b3sdk._core.dataset_service.DataValidationResult"],
        patterns=["data-structure", "validation"]
    )
    def test_validation_result_structure(self):
        """DataValidationResult должен содержать is_valid, missing_fields и invalid_fields."""
        # Импортируем после того, как он будет создан
        from b3sdk._core.dataset_service import DataValidationResult
        
        # Arrange
        missing_fields = ["field1", "field2"]
        invalid_fields = {"field3": "Неверный тип", "field4": "Слишком длинное значение"}
        
        # Act
        result = DataValidationResult(
            is_valid=False,
            missing_fields=missing_fields,
            invalid_fields=invalid_fields
        )
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertEqual(result.missing_fields, missing_fields)
        self.assertEqual(result.invalid_fields, invalid_fields)
    
    @test_context(
        purpose="Проверка успешной валидации",
        covers=["b3sdk._core.dataset_service.DataValidationResult"],
        patterns=["validation", "success-path"]
    )
    def test_validation_result_success(self):
        """DataValidationResult для успешной валидации должен иметь is_valid=True."""
        from b3sdk._core.dataset_service import DataValidationResult
        
        # Act
        result = DataValidationResult(
            is_valid=True,
            missing_fields=[],
            invalid_fields={}
        )
        
        # Assert
        self.assertTrue(result.is_valid)
        self.assertEqual(result.missing_fields, [])
        self.assertEqual(result.invalid_fields, {})


class TestDatasetRepositoryValidation(unittest.TestCase):
    """Тесты метода validate_data в DatasetRepository."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        # Mock транспорта
        self.mock_transport = Mock(spec=Transport)
        
        # Тестовая схема с обязательными и необязательными полями
        self.schema_dict = {
            "model": "camera",
            "datasets": [{
                "code": "camera",
                "name": "Camera",
                "attributes": [
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "type",
                        "name": "Тип",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "population",
                        "name": "Население",
                        "type": "int",
                        "required": False
                    },
                    {
                        "code": "area",
                        "name": "Площадь",
                        "type": "float",
                        "required": False
                    },
                    {
                        "code": "is_capital",
                        "name": "Столица",
                        "type": "bool",
                        "required": False
                    }
                ]
            }]
        }
        
        self.schema = DatasetSchema(self.schema_dict, "camera")
        self.repository = DatasetRepository(
            dataset_code="camera",
            transport=self.mock_transport,
            schema=self.schema
        )
    
    @test_context(
        purpose="Валидация корректных данных",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "success-path"]
    )
    def test_validate_data_success(self):
        """validate_data должен возвращать успешный результат для валидных данных."""
        # Arrange
        valid_data = {
            "name": "Москва",
            "type": "city",
            "population": 12000000,
            "area": 2511.0,
            "is_capital": True
        }
        
        # Act
        result = self.repository.validate_data(valid_data)
        
        # Assert
        self.assertTrue(result.is_valid)
        self.assertEqual(result.missing_fields, [])
        self.assertEqual(result.invalid_fields, {})
    
    @test_context(
        purpose="Обнаружение отсутствующих обязательных полей",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "error-handling", "required-fields"]
    )
    def test_validate_data_missing_required_fields(self):
        """validate_data должен обнаруживать отсутствующие обязательные поля."""
        # Arrange
        incomplete_data = {
            "population": 1000000  # Отсутствуют name и type
        }
        
        # Act
        result = self.repository.validate_data(incomplete_data)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertIn("name", result.missing_fields)
        self.assertIn("type", result.missing_fields)
        self.assertEqual(len(result.missing_fields), 2)
        self.assertEqual(result.invalid_fields, {})
    
    @test_context(
        purpose="Проверка типов данных полей",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "type-checking", "error-handling"]
    )
    def test_validate_data_invalid_types(self):
        """validate_data должен обнаруживать некорректные типы данных."""
        # Arrange
        invalid_data = {
            "name": "Санкт-Петербург",
            "type": "city",
            "population": "много",  # Должно быть int
            "area": "большая",      # Должно быть float
            "is_capital": "да"      # Должно быть bool
        }
        
        # Act
        result = self.repository.validate_data(invalid_data)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertEqual(result.missing_fields, [])
        self.assertIn("population", result.invalid_fields)
        self.assertIn("area", result.invalid_fields)
        self.assertIn("is_capital", result.invalid_fields)
        # Проверяем, что сообщения об ошибках содержательны
        self.assertIn("int", result.invalid_fields["population"])
        self.assertIn("float", result.invalid_fields["area"])
        self.assertIn("bool", result.invalid_fields["is_capital"])
    
    @test_context(
        purpose="Частичная валидация данных",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "partial-update"]
    )
    def test_validate_data_partial(self):
        """validate_data с partial=True должен проверять только переданные поля."""
        # Arrange
        partial_data = {
            "population": 500000,
            "area": 100.5
        }
        
        # Act
        result = self.repository.validate_data(partial_data, partial=True)
        
        # Assert
        self.assertTrue(result.is_valid)
        self.assertEqual(result.missing_fields, [])
        self.assertEqual(result.invalid_fields, {})
    
    @test_context(
        purpose="Обработка множественных ошибок валидации",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "error-handling", "multiple-errors"]
    )
    def test_validate_data_combined_errors(self):
        """validate_data должен обнаруживать все типы ошибок одновременно."""
        # Arrange
        problematic_data = {
            "name": "Екатеринбург",
            # type отсутствует
            "population": "1.5 миллиона",  # Неверный тип
            "is_capital": 0  # Неверный тип (должен быть bool, не int)
        }
        
        # Act
        result = self.repository.validate_data(problematic_data)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertIn("type", result.missing_fields)
        self.assertIn("population", result.invalid_fields)
        self.assertIn("is_capital", result.invalid_fields)
    
    @test_context(
        purpose="Обнаружение неизвестных полей",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "schema-validation", "unknown-fields"]
    )
    def test_validate_data_unknown_fields(self):
        """validate_data должен обнаруживать неизвестные поля."""
        # Arrange
        data_with_unknown = {
            "name": "Новосибирск",
            "type": "city",
            "unknown_field": "some value",
            "another_unknown": 123
        }
        
        # Act
        result = self.repository.validate_data(data_with_unknown)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertEqual(result.missing_fields, [])
        self.assertIn("unknown_field", result.invalid_fields)
        self.assertIn("another_unknown", result.invalid_fields)
        self.assertIn("Unknown field", result.invalid_fields["unknown_field"])
    
    @test_context(
        purpose="Валидация пустых данных",
        covers=["b3sdk._core.dataset_service.DatasetRepository.validate_data"],
        patterns=["validation", "edge-case", "empty-data"]
    )
    def test_validate_data_empty_data(self):
        """validate_data должен корректно обрабатывать пустые данные."""
        # Arrange
        empty_data = {}
        
        # Act - полная валидация
        result = self.repository.validate_data(empty_data)
        
        # Assert
        self.assertFalse(result.is_valid)
        self.assertIn("name", result.missing_fields)
        self.assertIn("type", result.missing_fields)
        
        # Act - частичная валидация
        result_partial = self.repository.validate_data(empty_data, partial=True)
        
        # Assert
        self.assertTrue(result_partial.is_valid)
        self.assertEqual(result_partial.missing_fields, [])
        self.assertEqual(result_partial.invalid_fields, {})


if __name__ == '__main__':
    unittest.main()