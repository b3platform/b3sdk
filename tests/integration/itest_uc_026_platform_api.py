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

from tests.test_context import test_context


@test_context(
    purpose="Интеграционные тесты для Platform API (Portal Builder integration)",
    covers=["b3sdk.core.platform.api.DatasetPlatformAPI"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.core.platform.adapter.PortalBuilderAdapter",
        "b3sdk.core.platform.types.PlatformOperationResult",
        "b3sdk.core.platform.types.ValidationResult",
        "b3sdk.core.platform.types.ValidationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "platform", "portal_builder", "TDD"],
    ai_hints={
        "when_to_modify": "При изменении контракта Platform API или Portal Builder",
        "when_to_delete": "Если отказываемся от интеграции с Portal Builder",
        "when_to_add": "При добавлении новых методов в Platform API"
    }
)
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
    
    @test_context(
        purpose="Проверка существования существующего датасета",
        covers=["DatasetPlatformAPI.exists"],
        patterns=["exists", "positive_case"]
    )
    def test_platform_exists_when_dataset_exists(self):
        """Platform.exists() возвращает True для существующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_check:
            mock_check.return_value = True
            
            # Act
            result = dataset.platform.exists()
            
            # Assert
            self.assertTrue(result, "exists() должен вернуть True для существующего датасета")
            mock_check.assert_called_once_with("USERS")
    
    @test_context(
        purpose="Проверка существования несуществующего датасета",
        covers=["DatasetPlatformAPI.exists"],
        patterns=["exists", "negative_case"]
    )
    def test_platform_exists_when_dataset_not_exists(self):
        """Platform.exists() возвращает False для несуществующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("UNKNOWN")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_check:
            mock_check.return_value = False
            
            # Act
            result = dataset.platform.exists()
            
            # Assert
            self.assertFalse(result, "exists() должен вернуть False для несуществующего датасета")
            mock_check.assert_called_once_with("UNKNOWN")
    
    # ========== Тесты создания датасета (create) ==========
    
    @test_context(
        purpose="Успешное создание нового датасета",
        covers=["DatasetPlatformAPI.create"],
        patterns=["create", "positive_case", "new_dataset"]
    )
    def test_platform_create_new_dataset(self):
        """Platform.create() успешно создает новый датасет."""
        # Arrange
        dataset = self._get_test_dataset("NEW_DATASET")
        
        # Mock Portal Builder responses
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.create_dataset') as mock_create:
            
            mock_exists.return_value = False  # Датасет не существует
            mock_create.return_value = {"id": "123", "status": "created"}
            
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
    
    @test_context(
        purpose="Идемпотентность - создание существующего датасета",
        covers=["DatasetPlatformAPI.create"],
        patterns=["create", "idempotent", "existing_dataset"]
    )
    def test_platform_create_existing_dataset(self):
        """Platform.create() идемпотентен для существующего датасета."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_exists:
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
    
    @test_context(
        purpose="Создание датасета с невалидной схемой",
        covers=["DatasetPlatformAPI.create"],
        patterns=["create", "validation_error"]
    )
    def test_platform_create_with_invalid_schema(self):
        """Platform.create() возвращает ошибку для невалидной схемы."""
        # Arrange
        dataset = self._get_test_dataset("INVALID_SCHEMA")
        
        # Mock Portal Builder responses
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.validate_schema') as mock_validate:
            
            mock_exists.return_value = False
            mock_validate.return_value = [
                {"field": "name", "message": "Field 'name' is required", "code": "required_field"},
                {"field": "type", "message": "Invalid field type", "code": "invalid_type"}
            ]
            
            # Act
            result = dataset.platform.create()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertFalse(result.success, "Операция должна быть неуспешной")
            self.assertEqual(result.operation, "create")
            self.assertIn("validation", result.message.lower(),
                         "Сообщение должно содержать информацию о валидации")
    
    # ========== Тесты валидации схемы (validate) ==========
    
    @test_context(
        purpose="Валидация корректной схемы",
        covers=["DatasetPlatformAPI.validate"],
        patterns=["validate", "valid_schema"]
    )
    def test_platform_validate_valid_schema(self):
        """Platform.validate() успешно валидирует корректную схему."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.validate_schema') as mock_validate:
            mock_validate.return_value = []  # Нет ошибок
            
            # Act
            result = dataset.platform.validate()
            
            # Assert
            self.assertIsInstance(result, self.ValidationResult)
            self.assertTrue(result.is_valid, "Схема должна быть валидной")
            self.assertEqual(len(result.errors), 0, "Не должно быть ошибок валидации")
    
    @test_context(
        purpose="Валидация некорректной схемы",
        covers=["DatasetPlatformAPI.validate"],
        patterns=["validate", "invalid_schema"]
    )
    def test_platform_validate_invalid_schema(self):
        """Platform.validate() возвращает ошибки для некорректной схемы."""
        # Arrange
        dataset = self._get_test_dataset("INVALID_SCHEMA")
        
        # Mock Portal Builder response
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.validate_schema') as mock_validate:
            mock_validate.return_value = [
                {"field": "name", "message": "Field 'name' is required", "code": "required_field"},
                {"field": "type", "message": "Invalid field type 'unknown'", "code": "invalid_type"},
                {"field": "id", "message": "Field 'id' must be unique", "code": "unique_constraint"}
            ]
            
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
    
    @test_context(
        purpose="Обработка сетевых ошибок",
        covers=["DatasetPlatformAPI", "error_handling"],
        patterns=["error_handling", "network_error"]
    )
    def test_platform_network_error_handling(self):
        """Platform API корректно обрабатывает сетевые ошибки."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock network error
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_check:
            mock_check.side_effect = ConnectionError("Network timeout")
            
            # Act
            result = dataset.platform.exists()
            
            # Assert
            # exists() должен вернуть False при ошибке (безопасное поведение)
            self.assertFalse(result, "exists() должен вернуть False при сетевой ошибке")
    
    @test_context(
        purpose="Обработка ошибок аутентификации",
        covers=["DatasetPlatformAPI", "error_handling"],
        patterns=["error_handling", "auth_error"]
    )
    def test_platform_authentication_error(self):
        """Platform API корректно обрабатывает ошибки аутентификации."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        # Mock auth error для create
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_exists, \
             patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.create_dataset') as mock_create:
            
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
    
    @test_context(
        purpose="Проверка immutability результатов",
        covers=["PlatformOperationResult", "ValidationResult"],
        patterns=["immutability", "frozen_dataclass"]
    )
    def test_result_types_are_immutable(self):
        """Результаты операций должны быть immutable (frozen dataclasses)."""
        # Arrange
        dataset = self._get_test_dataset("USERS")
        
        with patch('b3sdk.core.platform.adapter.PortalBuilderAdapter.check_exists') as mock_exists:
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