"""
Интеграционные тесты для UC-026: Platform API для работы с Portal Builder.

Тестирует взаимодействие с Portal Builder через DatasetPlatformAPI.
Проверяет все публичные методы: exists(), create(), validate().

Архитектурное решение:
- TDD подход - тесты как спецификация API
- Реальные запросы к тестовому серверу Portal Builder
- Полная инкапсуляция деталей Portal Builder
- Проверка user-friendly сообщений об ошибках
"""
import unittest
import os
import time
import requests
import dataclasses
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
        # Получаем параметры из переменных окружения
        self.base_url = os.getenv("B3_TEST_URL", "https://app.test.oc.big3.ru")
        self.username = os.getenv("B3_TEST_USERNAME", "admin")
        self.password = os.getenv("B3_TEST_PASSWORD", "yt45dEkQ")
        
        # Импортируем классы
        try:
            from b3sdk import B3Client
            from b3sdk.core.platform.api import DatasetPlatformAPI
            from b3sdk.core.platform.types import (
                PlatformOperationResult, 
                ValidationResult,
                ValidationError
            )
            
            # Создаем клиент с реальным подключением
            self.client = B3Client.from_credentials(
                self.base_url, 
                self.username, 
                self.password, 
                use_mock=False  # Отключаем мокирование
            )
            
            # Сохраняем классы для использования в тестах
            self.DatasetPlatformAPI = DatasetPlatformAPI
            self.PlatformOperationResult = PlatformOperationResult
            self.ValidationResult = ValidationResult
            self.ValidationError = ValidationError
            
            # Генерируем уникальные имена датасетов для тестов
            self.test_dataset_code = f"test_b3sdk_{int(time.time())}"
            self.test_dataset_name = f"Test B3SDK Dataset {int(time.time())}"
            
        except ImportError as e:
            self.skipTest(f"Platform API еще не реализован: {e}")
    
    def _get_test_dataset(self, name="USERS"):
        """Получить тестовый датасет."""
        return self.client.dataset(name)
    
    # ========== Тесты проверки существования (exists) ==========
    
    def test_platform_exists_when_dataset_exists(self):
        """Platform.exists() возвращает True для существующего датасета."""
        # Arrange - сначала создаем датасет чтобы он точно существовал
        dataset = self._get_test_dataset("test_b3sdk_simple")
        create_result = dataset.platform.create()
        self.assertTrue(create_result.success, f"Не удалось создать датасет: {create_result.message}")
        
        # Act - проверяем существование
        result = dataset.platform.exists()
        
        # Assert
        self.assertTrue(result, "exists() должен вернуть True для созданного датасета test_b3sdk_simple")
    
    def test_platform_exists_when_dataset_not_exists(self):
        """Platform.exists() возвращает False для несуществующего датасета."""
        # Этот тест сложно реализовать т.к. нужна схема для проверки
        # Используем существующий тестовый датасет, но с измененным кодом
        
        # Создаем временную схему для несуществующего датасета
        import json
        import tempfile
        
        non_existent_code = f"non_existent_{int(time.time())}"
        schema_data = {
            "code": non_existent_code,
            "name": "Несуществующий датасет",
            "default_status": "active",
            "statuses": [
                {"code": "active", "name": "Активный", "color": "success", "icon": "fas fa-check"}
            ],
            "attributes": [
                {"code": "name", "name": "Название", "type": "text", "required": True, "is_multiple": False}
            ]
        }
        
        # Создаем временный файл схемы
        with tempfile.NamedTemporaryFile(mode='w', suffix='_dataset.json', dir='tests/datasets', delete=False) as f:
            json.dump(schema_data, f)
            temp_file = f.name
        
        try:
            # Arrange
            dataset = self._get_test_dataset(non_existent_code)
            
            # Act - реальный запрос к платформе
            result = dataset.platform.exists()
            
            # Assert
            self.assertFalse(result, f"exists() должен вернуть False для несуществующего датасета {non_existent_code}")
            
        finally:
            # Удаляем временный файл
            import os
            if os.path.exists(temp_file):
                os.unlink(temp_file)
    
    # ========== Тесты создания датасета (create) ==========
    
    def test_platform_create_new_dataset(self):
        """Platform.create() успешно создает новый датасет."""
        # Arrange - используем тестовый датасет
        dataset = self._get_test_dataset("test_b3sdk_simple")
        
        # Act - реальное создание датасета
        result = dataset.platform.create()
        
        # Assert
        self.assertIsInstance(result, self.PlatformOperationResult)
        self.assertTrue(result.success, f"Операция должна быть успешной. Сообщение: {result.message}")
        self.assertEqual(result.operation, "create")
        
        # Проверяем что датасет действительно создан
        exists = dataset.platform.exists()
        self.assertTrue(exists, "Датасет должен существовать после создания")
    
    def test_platform_create_existing_dataset(self):
        """Platform.create() идемпотентен для существующего датасета."""
        # Arrange - сначала создаем датасет
        dataset = self._get_test_dataset("test_b3sdk_simple")
        first_result = dataset.platform.create()
        self.assertTrue(first_result.success, "Первое создание должно быть успешным")
        
        # Act - повторное создание того же датасета  
        result = dataset.platform.create()
        
        # Assert
        self.assertIsInstance(result, self.PlatformOperationResult)
        self.assertTrue(result.success, "Операция должна быть успешной (идемпотентность)")
        self.assertEqual(result.operation, "create")
        self.assertIn("already exists", result.message.lower(),
                     f"Сообщение должно содержать 'already exists'. Получено: {result.message}")
    
    @unittest.skip("Требуется специальная схема с ошибками для тестирования")
    def test_platform_create_with_invalid_schema(self):
        """Platform.create() возвращает ошибку для невалидной схемы."""
        # TODO: Реализовать после добавления тестовой схемы с ошибками
        pass
    
    # ========== Тесты валидации схемы (validate) ==========
    
    def test_platform_validate_valid_schema(self):
        """Platform.validate() успешно валидирует корректную схему."""
        # Arrange
        dataset = self._get_test_dataset("test_b3sdk_simple")
        
        # Act - реальная валидация
        result = dataset.platform.validate()
        
        # Assert
        self.assertIsInstance(result, self.ValidationResult)
        self.assertTrue(result.is_valid, f"Схема должна быть валидной. Ошибки: {[e.message for e in result.errors]}")
        self.assertEqual(len(result.errors), 0, "Не должно быть ошибок валидации")
    
    @unittest.skip("Требуется специальная схема с ошибками для тестирования")
    def test_platform_validate_invalid_schema(self):
        """Platform.validate() возвращает ошибки для некорректной схемы."""
        # TODO: Реализовать после добавления тестовой схемы с ошибками
        pass
    
    # ========== Тесты обработки ошибок ==========
    
    @unittest.skip("Сложно эмулировать сетевые ошибки в интеграционных тестах")
    def test_platform_network_error_handling(self):
        """Platform API корректно обрабатывает сетевые ошибки."""
        # TODO: Можно реализовать с использованием специального прокси или моков
        pass
    
    def test_platform_authentication_error(self):
        """Platform API корректно обрабатывает ошибки аутентификации."""
        # Arrange - создаем клиент с неверными учетными данными
        try:
            from b3sdk import B3Client
            
            bad_client = B3Client.from_credentials(
                self.base_url,
                "invalid_user",
                "wrong_password",
                use_mock=False
            )
            
            # Act
            dataset = bad_client.dataset("test_b3sdk")
            result = dataset.platform.exists()
            
            # Assert - должна быть ошибка
            self.fail("Должна была быть ошибка аутентификации")
            
        except Exception as e:
            # Проверяем что ошибка связана с аутентификацией
            error_msg = str(e).lower()
            self.assertTrue(
                any(word in error_msg for word in ["auth", "401", "unauthorized", "forbidden"]),
                f"Ошибка должна быть связана с аутентификацией. Получено: {e}"
            )
    
    # ========== Тесты immutability ==========
    
    def test_result_types_are_immutable(self):
        """Результаты операций должны быть immutable (frozen dataclasses)."""
        # Arrange
        dataset = self._get_test_dataset("test_b3sdk_simple")
        
        # Act - используем реальный API
        result = dataset.platform.create()
        
        # Assert - попытка изменить должна вызвать ошибку
        with self.assertRaises((AttributeError, TypeError, dataclasses.FrozenInstanceError), 
                             msg="Result должен быть immutable"):
            result.success = False
        
        with self.assertRaises((AttributeError, TypeError, dataclasses.FrozenInstanceError),
                             msg="Result должен быть immutable"):
            result.message = "Modified"
    
    # ========== Тест проверки через универсальный endpoint ==========
    
    def test_verify_created_datasets_via_universal_endpoint(self):
        """Проверка созданных датасетов через универсальный endpoint платформы."""
        # Arrange - создаем тестовый датасет
        dataset = self._get_test_dataset("test_b3sdk_simple")
        create_result = dataset.platform.create()
        self.assertTrue(create_result.success, f"Не удалось создать датасет: {create_result.message}")
        
        # Act - делаем запрос к универсальному endpoint
        # Формируем URL с параметрами
        import urllib.parse
        
        params = {
            "query": "{id,name,code}",
            "code__icontains": "test",
            "limit": "100",
            "offset": "0"
        }
        
        # Получаем токен из транспорта
        auth_header = self.client.transport._auth_provider.get_auth_header()
        
        # Делаем прямой запрос через requests
        raw_response = requests.get(
            f"{self.base_url}/api/wf__doctype/",
            params=params,
            headers={'Authorization': auth_header}
        )
        
        # Парсим ответ
        self.assertEqual(raw_response.status_code, 200, f"Запрос должен быть успешным: {raw_response.text}")
        response = raw_response.json()
        
        # Assert
        self.assertIsInstance(response, list, f"Ответ должен быть списком, получено: {type(response)}")
        
        # Ищем наш созданный датасет
        created_dataset = None
        for item in response:
            if item.get("code") == "test_b3sdk_simple":
                created_dataset = item
                break
        
        self.assertIsNotNone(created_dataset, 
                           f"Датасет test_b3sdk_simple не найден в ответе. Найдены: {[d.get('code') for d in response]}")
        
        # Проверяем структуру
        self.assertIn("id", created_dataset, "Должно быть поле id")
        self.assertIn("name", created_dataset, "Должно быть поле name")
        self.assertIn("code", created_dataset, "Должно быть поле code")
        
        # Проверяем значения
        self.assertEqual(created_dataset["code"], "test_b3sdk_simple")
        self.assertIsInstance(created_dataset["id"], int)
        
        # Дополнительная проверка - существование через platform API
        exists = dataset.platform.exists()
        self.assertTrue(exists, "Датасет должен существовать")


if __name__ == "__main__":
    unittest.main()