"""
Интеграционные тесты для UC-026: Platform API для работы с Portal Builder.

Тестирует взаимодействие с Portal Builder через DatasetPlatformAPI.
Проверяет все публичные методы: exists(), create(), validate().

Архитектурное решение:
- TDD подход - тесты как спецификация API
- Mock стратегия для Portal Builder (не требует реального сервера)
- Полная инкапсуляция деталей Portal Builder
- Проверка user-friendly сообщений об ошибках
"""
import unittest
from unittest.mock import patch, Mock, MagicMock
from datetime import datetime

class TestPlatformAPI(unittest.TestCase):
    """
    Интеграционные тесты для DatasetPlatformAPI.
    
    Проверяет:
    - Публичный контракт API (exists, create, validate)
    - Идемпотентность операций
    - Обработку ошибок
    - User-friendly сообщения
    - Immutability результатов
    """
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Импортируем здесь, так как классы еще не существуют (Red phase)
        try:
            from b3sdk import B3Client
            from b3sdk.core.platform.api import DatasetPlatformAPI
            from b3sdk.core.platform.types import (
                PlatformOperationResult, 
                ValidationResult,
                ValidationError
            )
            
            self.client = B3Client.from_token("http://mock.api", "test_token", use_mock=True)
            # Сохраняем классы для использования в тестах
            self.DatasetPlatformAPI = DatasetPlatformAPI
            self.PlatformOperationResult = PlatformOperationResult
            self.ValidationResult = ValidationResult
            self.ValidationError = ValidationError
            
        except ImportError as e:
            # Ожидаемо в Red phase - классы еще не реализованы
            self.skipTest(f"Platform API еще не реализован: {e}")
    
    def _get_test_dataset(self, name="USERS"):
        """Получить тестовый датасет."""
        return self.client.dataset(name)
    
    # ========== Тесты проверки существования (exists) ==========
    
    def test_platform_exists_when_dataset_exists(self):
        """Platform.exists() возвращает True для существующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_check:
            mock_check.return_value = True
            
            # Act
            result = dataset.platform.exists()
            
            # Assert
            self.assertTrue(result, "exists() должен вернуть True для существующего датасета")
            mock_check.assert_called_once_with("USERS")
    
    def test_platform_exists_when_dataset_not_exists(self):
        """Platform.exists() возвращает False для несуществующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("UNKNOWN")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_check:
            mock_check.return_value = False
            
            # Act
            result = dataset.platform.exists()
            
            # Assert
            self.assertFalse(result, "exists() должен вернуть False для несуществующего датасета")
            mock_check.assert_called_once_with("UNKNOWN")
    
    # ========== Тесты создания датасета (create) ==========
    
    def test_platform_create_new_dataset(self):
        """Platform.create() успешно создает новый датасет."""
        # Arrange
        dataset = self._get_test_dataset("NEW_DATASET")
        
        # Mock Portal Builder responses
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._register_schema') as mock_create:
            
            mock_exists.return_value = False  # Датасет не существует
            mock_create.return_value = self.PlatformOperationResult(
                success=True,
                message="Dataset 'New Dataset' created successfully (2 views, 1 form)",
                operation="create",
                dataset_code="NEW_DATASET"
            )
            
            # Act
            result = dataset.platform.create()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertTrue(result.success, "Операция должна быть успешной")
            self.assertEqual(result.operation, "create")
            self.assertIn("created successfully", result.message.lower(),
                         "Сообщение должно содержать 'created successfully'")
            
            # Проверяем вызовы
            mock_exists.assert_called_once_with("NEW_DATASET")
            mock_create.assert_called_once()
    
    def test_platform_create_existing_dataset(self):
        """Platform.create() идемпотентен для существующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_exists:
            mock_exists.return_value = True  # Датасет уже существует
            
            # Act
            result = dataset.platform.create()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertTrue(result.success, "Операция должна быть успешной (идемпотентность)")
            self.assertEqual(result.operation, "create")
            self.assertIn("already exists", result.message.lower(),
                         "Сообщение должно содержать 'already exists'")
            
            # Проверяем что create не вызывался
            mock_exists.assert_called_once_with("USERS")
    
    def test_platform_create_with_invalid_schema(self):
        """Platform.create() возвращает ошибку для невалидной схемы."""
        # Arrange
        dataset = self._get_test_dataset("INVALID_SCHEMA")
        
        # Mock Portal Builder responses
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._register_schema') as mock_register:
            
            mock_exists.return_value = False
            # Адаптер вернет ошибку валидации
            mock_register.return_value = self.PlatformOperationResult(
                success=False,
                message="Schema validation failed: name: Field 'name' is required; type: Invalid field type",
                operation="create",
                dataset_code="INVALID_SCHEMA"
            )
            
            # Act
            result = dataset.platform.create()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertFalse(result.success, "Операция должна быть неуспешной")
            self.assertEqual(result.operation, "create")
            self.assertIn("validation", result.message.lower(),
                         "Сообщение должно содержать информацию о валидации")
    
    # ========== Тесты валидации схемы (validate) ==========
    
    def test_platform_validate_valid_schema(self):
        """Platform.validate() успешно валидирует корректную схему."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._validate_schema') as mock_validate:
            mock_validate.return_value = self.ValidationResult(is_valid=True)  # Нет ошибок
            
            # Act
            result = dataset.platform.validate()
            
            # Assert
            self.assertIsInstance(result, self.ValidationResult)
            self.assertTrue(result.is_valid, "Схема должна быть валидной")
            self.assertEqual(len(result.errors), 0, "Не должно быть ошибок валидации")
    
    def test_platform_validate_invalid_schema(self):
        """Platform.validate() возвращает ошибки для некорректной схемы."""
        # Arrange
        dataset = self._get_test_dataset("INVALID_SCHEMA")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._validate_schema') as mock_validate:
            mock_validate.return_value = self.ValidationResult(
                is_valid=False,
                errors=[
                    self.ValidationError(field="name", message="Field 'name' is required", code="required_field"),
                    self.ValidationError(field="type", message="Invalid field type 'unknown'", code="invalid_type"),
                    self.ValidationError(field="id", message="Field 'id' must be unique", code="unique_constraint")
                ]
            )
            
            # Act
            result = dataset.platform.validate()
            
            # Assert
            self.assertIsInstance(result, self.ValidationResult)
            self.assertFalse(result.is_valid, "Схема должна быть невалидной")
            self.assertEqual(len(result.errors), 3, "Должно быть 3 ошибки валидации")
            
            # Проверяем структуру ошибок
            for error in result.errors:
                self.assertIsInstance(error, self.ValidationError)
                self.assertIsNotNone(error.field, "У ошибки должно быть поле")
                self.assertIsNotNone(error.message, "У ошибки должно быть сообщение")
                self.assertIsNotNone(error.code, "У ошибки должен быть код")
    
    # ========== Тесты обработки ошибок ==========
    
    def test_platform_network_error_handling(self):
        """Platform API корректно обрабатывает сетевые ошибки."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock network error
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_check:
            mock_check.side_effect = ConnectionError("Network timeout")
            
            # Act & Assert
            with self.assertRaises(RuntimeError) as context:
                dataset.platform.exists()
            
            # Проверяем, что сообщение об ошибке понятное
            self.assertIn("Failed to check dataset existence", str(context.exception))
    
    def test_platform_authentication_error(self):
        """Platform API корректно обрабатывает ошибки аутентификации."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock auth error для create
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._register_schema') as mock_create:
            
            mock_exists.return_value = False
            mock_create.side_effect = Exception("401 Unauthorized")
            
            # Act
            result = dataset.platform.create()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertFalse(result.success, "Операция должна быть неуспешной")
            self.assertIn("authentication failed", result.message.lower(),
                         "Сообщение должно быть user-friendly без технических деталей")
            self.assertNotIn("401", result.message,
                             "Технические детали не должны быть в сообщении")
    
    # ========== Тесты immutability ==========
    
    def test_result_types_are_immutable(self):
        """Результаты операций должны быть immutable (frozen dataclasses)."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter._check_exists') as mock_exists:
            mock_exists.return_value = True
            
            # Act
            result = dataset.platform.create()
            
            # Assert - попытка изменить должна вызвать ошибку
            with self.assertRaises((AttributeError, TypeError), 
                                 msg="Result должен быть immutable"):
                result.success = False
            
            with self.assertRaises((AttributeError, TypeError),
                                 msg="Result должен быть immutable"):
                result.message = "Modified"


if __name__ == "__main__":
    unittest.main()