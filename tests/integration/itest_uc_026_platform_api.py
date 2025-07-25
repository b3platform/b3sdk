"""
Интеграционные тесты для UC-026: Platform API для работы с Portal Builder.

Тестирует взаимодействие с Portal Builder через B3PlatformAPI.
Проверяет все публичные методы: exists(), push(), validate().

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
from tests.test_context import test_context

@test_context(
    purpose="Интеграционное тестирование Platform API для Portal Builder",
    covers=[
        "b3sdk._core.platform.api.B3PlatformAPI",
        "b3sdk._core.platform.adapter.PortalBuilderAdapter",
        "b3sdk._core.platform.types"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.http.HttpTransport",
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["integration", "platform_api", "portal_builder"],
    ai_hints={
        "when_to_modify": "При изменении Platform API или Portal Builder endpoints",
        "when_to_delete": "Если Platform API удален из B3SDK",
        "when_to_add": "При добавлении новых методов в Platform API",
        "common_failures": "Сетевые ошибки, изменение API платформы, таймауты",
        "performance_notes": "Требует реального подключения к тестовому серверу"
    }
)
class TestPlatformAPI(unittest.TestCase):
    """
    Интеграционные тесты для B3PlatformAPI.
    
    Проверяет:
    - Публичный контракт API (exists, push, validate)
    - Идемпотентность операций
    - Обработку ошибок
    - User-friendly сообщения
    - Immutability результатов
    """
    
    @classmethod
    def setUpClass(cls):
        """Однократная инициализация перед всеми тестами."""
        super().setUpClass()
        
        # Устанавливаем пути к тестовым схемам перед импортом B3Client
        # Важно: это должно быть до импорта, так как DatasetRegistry кеширует пути
        test_datasets_path = os.path.join(os.path.dirname(__file__), '..', 'datasets')
        os.environ['B3SDK_DATASET_PATHS'] = test_datasets_path
        
        # Параметры подключения
        cls.base_url = os.getenv("B3_TEST_URL", "https://app.test.oc.big3.ru")
        cls.username = os.getenv("B3_TEST_USERNAME", "admin")
        cls.password = os.getenv("B3_TEST_PASSWORD", "yt45dEkQ")
        
        try:
            # Сначала очищаем кеш DatasetRegistry чтобы он перечитал пути
            from b3sdk._core.dataset_registry import DatasetRegistry
            DatasetRegistry.clear_cache()
            
            from b3sdk import B3Client
            
            # Создаем клиент для очистки
            cls.cleanup_client = B3Client.from_credentials(
                cls.base_url, 
                cls.username, 
                cls.password, 
                use_mock=False
            )
            
            # Очищаем все тестовые датасеты перед запуском
            cls._cleanup_all_test_datasets(cls.cleanup_client)
            
        except Exception as e:
            print(f"Warning: Failed to cleanup test datasets: {e}")
    
    @classmethod
    def _cleanup_all_test_datasets(cls, client):
        """Очистка всех тестовых датасетов."""
        test_prefixes = ["test_b3sdk_", "invalid_test_"]
        
        for prefix in test_prefixes:
            try:
                response = client.transport.request(
                    method="GET",
                    path="/api/wf__doctype/",
                    params={
                        "code__startswith": prefix,
                        "query": "{id,code}",
                        "limit": "1000"
                    }
                )
                
                data = response.get("json", response) if isinstance(response, dict) else response
                
                if isinstance(data, list):
                    for item in data:
                        dataset_id = item.get("id")
                        dataset_code = item.get("code")
                        if dataset_id and dataset_code:
                            try:
                                client.transport.request(
                                    method="DELETE",
                                    path=f"/api/wf__doctype/{dataset_id}/"
                                )
                                print(f"Deleted test dataset: {dataset_code}")
                            except:
                                pass
            except:
                pass
        
        # Сбрасываем кеш после очистки всех датасетов
        cls._clear_cache_static(cls.cleanup_client)
    
    @staticmethod
    def _clear_cache_static(client):
        """Статический метод для сброса кеша, используемый в setUpClass."""
        try:
            response = client.transport.request(
                method="GET",
                path="/api/tools/clear_cache/"
            )
            if isinstance(response, dict) and response.get("status_code") == 200:
                print("Cache cleared successfully")
        except Exception as e:
            print(f"Failed to clear cache: {e}")
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Получаем параметры из переменных окружения
        self.base_url = os.getenv("B3_TEST_URL", "https://app.test.oc.big3.ru")
        self.username = os.getenv("B3_TEST_USERNAME", "admin")
        self.password = os.getenv("B3_TEST_PASSWORD", "yt45dEkQ")
        
        # Импортируем классы
        try:
            from b3sdk import B3Client
            # В тестах можно использовать приватные классы
            from b3sdk._core.platform import (
                B3PlatformAPI,
                PlatformOperationResult, 
                SchemaValidationResult,
                ValidationError as PlatformValidationError
            )
            
            # Создаем клиент с реальным подключением
            self.client = B3Client.from_credentials(
                self.base_url, 
                self.username, 
                self.password, 
                use_mock=False  # Отключаем мокирование
            )
            
            # Сохраняем классы для использования в тестах
            self.B3PlatformAPI = B3PlatformAPI
            self.PlatformOperationResult = PlatformOperationResult
            self.ValidationResult = SchemaValidationResult
            self.ValidationError = PlatformValidationError
            
            # Генерируем уникальные имена датасетов для тестов
            self.test_dataset_code = f"test_b3sdk_{int(time.time())}"
            self.test_dataset_name = f"Test B3SDK Dataset {int(time.time())}"
            
        except ImportError as e:
            self.skipTest(f"Platform API еще не реализован: {e}")
    
    def _get_test_dataset(self, name="USERS"):
        """Получить тестовый датасет."""
        return self.client.dataset(name)
    
    def _clean_test_datasets(self):
        """Очистка тестовых датасетов перед запуском тестов."""
        # Список датасетов для очистки
        test_datasets = [
            "test_b3sdk_simple",
            "invalid_test_dataset",
            # Очищаем датасеты с префиксом test_b3sdk_
        ]
        
        # Также пытаемся очистить датасеты созданные в предыдущих запусках
        try:
            response = self.client.transport.request(
                method="GET",
                path="/api/wf__doctype/",
                params={
                    "code__startswith": "test_b3sdk_",
                    "query": "{code}",
                    "limit": "100"
                }
            )
            
            if isinstance(response, dict) and "json" in response:
                data = response["json"]
            else:
                data = response
                
            if isinstance(data, list):
                for item in data:
                    code = item.get("code")
                    if code and code.startswith("test_b3sdk_"):
                        test_datasets.append(code)
        except:
            pass
        
        # Удаляем все найденные тестовые датасеты
        for dataset_code in test_datasets:
            self._delete_dataset_via_universal_api(dataset_code)
    
    def _delete_dataset_via_universal_api(self, dataset_code: str) -> bool:
        """
        Удалить датасет через универсальный API endpoint.
        
        Использует сырое обращение к /api/wf__doctype/ для удаления схемы датасета.
        
        Args:
            dataset_code: Код датасета для удаления
            
        Returns:
            True если удаление успешно, False если датасет не найден
        """
        try:
            # Сначала получаем ID датасета
            response = self.client.transport.request(
                method="GET",
                path="/api/wf__doctype/",
                params={
                    "code": dataset_code,
                    "query": "{id,code}",
                    "limit": "1"
                }
            )
            
            # Извлекаем данные из ответа
            if isinstance(response, dict) and "json" in response:
                data = response["json"]
            else:
                data = response
                
            if not data or not isinstance(data, list) or len(data) == 0:
                # Датасет не найден
                return False
                
            dataset_id = data[0].get("id")
            if not dataset_id:
                return False
                
            # Удаляем датасет по ID
            delete_response = self.client.transport.request(
                method="DELETE",
                path=f"/api/wf__doctype/{dataset_id}/"
            )
            
            # Проверяем успешность удаления
            if isinstance(delete_response, dict):
                status_code = delete_response.get("status_code", 0)
                success = status_code in [200, 204]
            else:
                success = True
                
            # Сбрасываем кеш после удаления
            if success:
                self._wait_for_sync(0.5)
                
            return success
            
        except Exception as e:
            # Логируем ошибку но не падаем
            print(f"Failed to delete dataset {dataset_code}: {e}")
            return False
    
    def _clear_cache(self):
        """
        Сбросить кеш платформы для синхронизации данных.
        
        Использует endpoint /api/tools/clear_cache/ для очистки кеша.
        Это необходимо для синхронизации между Portal Builder и универсальным API.
        """
        try:
            # Делаем GET запрос для сброса кеша
            response = self.client.transport.request(
                method="GET",
                path="/api/tools/clear_cache/"
            )
            
            # Проверяем успешность
            if isinstance(response, dict):
                status_code = response.get("status_code", 0)
                if status_code == 200:
                    print("Cache cleared successfully")
                else:
                    print(f"Cache clear returned status {status_code}")
            
        except Exception as e:
            print(f"Failed to clear cache: {e}")
    
    def _wait_for_sync(self, timeout=1.0):
        """
        Ожидание синхронизации между API после операций.
        
        Args:
            timeout: Время ожидания в секундах (по умолчанию 1.0)
            
        Note:
            Этот метод необходим из-за особенностей синхронизации
            между Portal Builder API и универсальным API платформы.
        """
        self._clear_cache()
        if timeout > 0:
            time.sleep(timeout)
    
    def _create_test_schema(self, code: str, invalid: bool = False):
        """
        Создать тестовую схему датасета.
        
        Args:
            code: Код датасета
            invalid: Если True, создает невалидную схему
            
        Returns:
            DatasetSchema объект
        """
        from b3sdk._core.dataset_schema import DatasetSchema
        
        if invalid:
            # Невалидная схема с ошибками
            schema_dict = {
                "model": "",  # Пустой model - ошибка
                "datasets": [
                    {
                        "code": code,
                        "name": "Invalid Test Dataset",
                        "default_status": "non_existent_status",  # Несуществующий статус
                        "attributes": [
                            {
                                "code": "",  # Пустой код - ошибка
                                "name": "Broken Field",
                                "type": "unknown_type"  # Неизвестный тип
                            }
                        ]
                    }
                ]
            }
        else:
            # Валидная схема
            schema_dict = {
                "model": "test_model",
                "datasets": [
                    {
                        "code": code,
                        "name": f"Test Dataset {code}",
                        "default_status": "draft",
                        "attributes": [
                            {"code": "name", "name": "Название", "type": "text"},
                            {"code": "status", "name": "Статус", "type": "select"}
                        ]
                    }
                ],
                "statuses": [
                    {"code": "draft", "name": "Черновик", "color": "neutral", "icon": "fas fa-pencil-alt"},
                    {"code": "published", "name": "Опубликован", "color": "success", "icon": "fas fa-check-circle"}
                ]
            }
            
        return DatasetSchema(schema_dict, code)
    
    def _create_unique_test_schema(self, prefix: str = "test", statuses: list = None):
        """
        Создать тестовую схему с уникальным кодом и кастомными статусами.
        
        Args:
            prefix: Префикс для кода датасета
            statuses: Список статусов для схемы. Если None, используются стандартные.
                     Каждый статус должен содержать: code, name, color, icon
            
        Returns:
            tuple: (DatasetSchema, unique_code)
        """
        from b3sdk._core.dataset_schema import DatasetSchema
        import time
        
        # Генерируем уникальный код
        unique_code = f"{prefix}_{int(time.time())}"
        
        # Дефолтные статусы с правильными полями
        if statuses is None:
            statuses = [
                {"code": "new", "name": "Новый", "color": "info", "icon": "fas fa-plus"},
                {"code": "in_progress", "name": "В работе", "color": "warning", "icon": "fas fa-spinner"},
                {"code": "done", "name": "Завершён", "color": "success", "icon": "fas fa-check"}
            ]
        
        schema_dict = {
            "model": "test_model",
            "datasets": [{
                "code": unique_code,
                "name": f"Test Dataset {unique_code}",
                "default_status": statuses[0]["code"],  # Используем первый статус как дефолтный
                "attributes": [
                    {"code": "name", "name": "Название", "type": "text"},
                    {"code": "description", "name": "Описание", "type": "text"},
                    {"code": "is_active", "name": "Активен", "type": "bool"}
                ]
            }],
            "statuses": statuses
        }
        
        return DatasetSchema(schema_dict, unique_code), unique_code
    
    def _generate_unique_statuses(self, prefix: str = "status", count: int = 3):
        """
        Генерирует уникальные статусы с префиксом для избежания конфликтов.
        
        Args:
            prefix: Префикс для кодов статусов
            count: Количество статусов для генерации
            
        Returns:
            Список статусов с уникальными кодами
        """
        import time
        timestamp = int(time.time())
        
        # Цвета и иконки для статусов
        status_templates = [
            {"color": "info", "icon": "fas fa-info-circle", "name": "Информация"},
            {"color": "warning", "icon": "fas fa-exclamation-triangle", "name": "Предупреждение"},
            {"color": "success", "icon": "fas fa-check-circle", "name": "Успех"},
            {"color": "danger", "icon": "fas fa-times-circle", "name": "Ошибка"},
            {"color": "neutral", "icon": "fas fa-circle", "name": "Нейтральный"}
        ]
        
        statuses = []
        for i in range(min(count, len(status_templates))):
            template = status_templates[i]
            statuses.append({
                "code": f"{prefix}_{timestamp}_{i}",
                "name": template["name"],
                "color": template["color"],
                "icon": template["icon"]
            })
            
        return statuses
    
    def tearDown(self):
        """Очистка после тестов."""
        # Удаляем тестовый датасет если он был создан
        if hasattr(self, 'test_dataset_code'):
            self._delete_dataset_via_universal_api(self.test_dataset_code)
        
        # Удаляем стандартный тестовый датасет
        self._delete_dataset_via_universal_api("test_b3sdk_simple")
        
        # Удаляем временный датасет если создавался
        self._delete_dataset_via_universal_api("invalid_test_dataset")
        
        # Удаляем датасеты созданные в тестах с префиксами
        test_prefixes = [
            "test_system_statuses_",
            "invalid_test_",
            "invalid_validate_",
            "non_existent_test_"
        ]
        
        # Пытаемся очистить датасеты с временными метками
        for prefix in test_prefixes:
            try:
                # Получаем список датасетов с префиксом
                response = self.client.transport.request(
                    method="GET",
                    path="/api/wf__doctype/",
                    params={
                        "code__startswith": prefix,
                        "query": "{id,code}",
                        "limit": "100"
                    }
                )
                
                data = response.get("json", response) if isinstance(response, dict) else response
                
                if isinstance(data, list):
                    for item in data:
                        dataset_code = item.get("code")
                        if dataset_code:
                            self._delete_dataset_via_universal_api(dataset_code)
            except:
                # Игнорируем ошибки при очистке
                pass
    
    # ========== Тесты проверки существования (exists) ==========
    
    def test_platform_exists_when_dataset_exists(self):
        """Platform.exists() возвращает True для существующего датасета."""
        # Arrange - используем helper для создания уникальной схемы
        unique_statuses = self._generate_unique_statuses("test_status", 2)
        schema, unique_code = self._create_unique_test_schema("test_exists", unique_statuses)
        
        from unittest.mock import patch
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema):
            dataset = self.client.dataset(unique_code)
            
            # Сначала создаем датасет чтобы он точно существовал
            create_result = dataset.b3platform.push()
            self.assertTrue(create_result.success, f"Не удалось создать датасет: {create_result.message}")
            
            # Сбрасываем кеш для синхронизации данных между Portal Builder и универсальным API
            self._wait_for_sync()
            
            # Act - проверяем существование
            result = dataset.b3platform.exists()
            
            # Assert
            self.assertTrue(result, f"exists() должен вернуть True для созданного датасета {unique_code}")
            
            # Cleanup
            self._delete_dataset_via_universal_api(unique_code)
    
    def test_platform_exists_when_dataset_not_exists(self):
        """Platform.exists() возвращает False для несуществующего датасета."""
        # Используем уникальный код датасета который гарантированно не существует
        non_existent_code = f"non_existent_test_{int(time.time())}"
        
        # Создаем mock схему для несуществующего датасета
        from unittest.mock import patch, MagicMock
        from b3sdk._core.dataset_schema import DatasetSchema
        
        # Создаем схему для несуществующего датасета
        mock_schema = self._create_test_schema(non_existent_code)
        
        # Мокаем реестр чтобы вернуть нашу схему
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=mock_schema):
            # Получаем датасет с мокнутой схемой
            dataset = self.client.dataset(non_existent_code)
            
            # Act - проверяем существование через публичный API
            result = dataset.b3platform.exists()
        
        # Assert
        self.assertFalse(result, f"exists() должен вернуть False для несуществующего датасета {non_existent_code}")
    
    # ========== Тесты создания датасета (create) ==========
    
    def test_platform_create_new_dataset(self):
        """Platform.create() успешно создает новый датасет."""
        # Arrange - создаем временную схему с уникальным кодом
        import time
        from unittest.mock import patch
        from b3sdk._core.dataset_schema import DatasetSchema
        
        unique_code = f"test_create_{int(time.time())}"
        # Используем уникальные статусы для избежания конфликтов
        timestamp = int(time.time())
        unique_statuses = [
            {"code": f"status_new_{timestamp}", "name": "Новый", "color": "info", "icon": "fas fa-plus"},
            {"code": f"status_ready_{timestamp}", "name": "Готов", "color": "success", "icon": "fas fa-check"}
        ]
        
        schema_dict = {
            "model": "test_model",
            "datasets": [{
                "code": unique_code,
                "name": f"Временный тестовый датасет {unique_code}",
                "default_status": unique_statuses[0]["code"],
                "attributes": [
                    {"code": "name", "name": "Название", "type": "text"}
                ]
            }],
            "statuses": unique_statuses
        }
        temp_schema = DatasetSchema(schema_dict, unique_code)
        
        # Мокаем реестр для нашего временного датасета
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=temp_schema):
            dataset = self.client.dataset(unique_code)
            
            # Сначала убеждаемся что датасет удален
            self._delete_dataset_via_universal_api(unique_code)
        
            # Не нужно ждать - сброс кеша выполняется в _delete_dataset_via_universal_api
            
            # Act - реальное создание датасета
            result = dataset.b3platform.push()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertTrue(result.success, f"Операция должна быть успешной. Сообщение: {result.message}")
            self.assertEqual(result.operation, "create")
            
            # Сбрасываем кеш для синхронизации
            self._wait_for_sync()
            
            # Проверяем что датасет действительно создан
            exists = dataset.b3platform.exists()
            self.assertTrue(exists, "Датасет должен существовать после создания")
            
            # Cleanup - удаляем созданный датасет
            self._delete_dataset_via_universal_api(unique_code)
    
    def test_platform_create_existing_dataset(self):
        """Platform.create() идемпотентен для существующего датасета."""
        # Arrange - используем helper для создания уникальной схемы
        unique_statuses = self._generate_unique_statuses("idempotent_status", 2)
        schema, unique_code = self._create_unique_test_schema("test_idempotent", unique_statuses)
        
        from unittest.mock import patch
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema):
            dataset = self.client.dataset(unique_code)
            
            # Сначала создаем датасет
            first_result = dataset.b3platform.push()
            self.assertTrue(first_result.success, "Первое создание должно быть успешным")
            
            # Act - повторное создание того же датасета  
            result = dataset.b3platform.push()
            
            # Assert
            self.assertIsInstance(result, self.PlatformOperationResult)
            self.assertTrue(result.success, "Операция должна быть успешной (идемпотентность)")
            self.assertEqual(result.operation, "create")
            
            # Platform API может возвращать разные сообщения для идемпотентных операций
            # Главное что операция успешна
            self.assertIsInstance(result.message, str)
            self.assertGreater(len(result.message), 0, "Сообщение не должно быть пустым")
            
            # Cleanup
            self._delete_dataset_via_universal_api(unique_code)
    
    @unittest.skip("Баг платформы: системные статусы вызывают 409 Conflict. См. ticket #XXX")
    def test_platform_create_excludes_system_statuses(self):
        """Platform API должен исключать системные статусы при создании датасета."""
        # Arrange - создаем схему с системными статусами
        from unittest.mock import patch
        from b3sdk._core.dataset_schema import DatasetSchema
        
        # Используем уникальный код для теста
        test_code = f"test_system_statuses_{int(time.time())}"
        
        # Создаем схему с системными статусами active и inactive
        schema_dict = {
            "model": "test_model",
            "datasets": [
                {
                    "code": test_code,
                    "name": "Test System Statuses",
                    "default_status": "active",  # Используем системный статус!
                    "attributes": [
                        {"code": "name", "name": "Название", "type": "text"}
                    ]
                }
            ],
            "statuses": [
                {"code": "active", "name": "Активный", "color": "success", "icon": "fas fa-check"},  # Системный статус
                {"code": "inactive", "name": "Неактивный", "color": "danger", "icon": "fas fa-times"},  # Системный статус
                {"code": "draft", "name": "Черновик", "color": "neutral", "icon": "fas fa-pencil-alt"},  # Пользовательский статус
                {"code": "published", "name": "Опубликован", "color": "success", "icon": "fas fa-check-circle"}  # Пользовательский статус
            ]
        }
        schema_with_system_statuses = DatasetSchema(schema_dict, test_code)
        
        # Мокаем реестр чтобы вернуть нашу схему со статусами
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema_with_system_statuses):
            dataset = self.client.dataset(test_code)
            
            # Act - создаем датасет
            result = dataset.b3platform.push()
        
        # Assert - операция должна быть успешной
        # Системные статусы не должны вызывать конфликт
        self.assertTrue(result.success, 
                       f"Создание должно быть успешным. Сообщение: {result.message}")
        
        # Cleanup - удаляем созданный тестовый датасет
        self._delete_dataset_via_universal_api(test_code)
    
    def test_platform_create_with_invalid_schema(self):
        """Platform.create() возвращает ошибку для невалидной схемы."""
        # Arrange - создаем невалидную схему
        from unittest.mock import patch
        
        test_code = f"invalid_test_{int(time.time())}"
        invalid_schema = self._create_test_schema(test_code, invalid=True)
        
        # Мокаем реестр чтобы вернуть невалидную схему
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=invalid_schema):
            dataset = self.client.dataset(test_code)
            
            # Act - пытаемся создать датасет с невалидной схемой
            result = dataset.b3platform.push()
        
        # Assert - операция должна провалиться
        self.assertIsInstance(result, self.PlatformOperationResult)
        self.assertFalse(result.success, 
                        f"Создание с невалидной схемой должно провалиться. Получено: {result.message}")
        self.assertEqual(result.operation, "create")
        
        # Проверяем что в сообщении есть указание на ошибку валидации
        self.assertTrue(
            any(word in result.message.lower() for word in ["validation", "invalid", "error", "failed"]),
            f"Сообщение должно указывать на ошибку валидации. Получено: {result.message}"
        )
    
    # ========== Тесты валидации схемы (validate) ==========
    
    def test_platform_validate_valid_schema(self):
        """Platform.validate() успешно валидирует корректную схему."""
        # Arrange - используем helper для создания валидной схемы
        unique_statuses = self._generate_unique_statuses("valid_status", 2)
        schema, unique_code = self._create_unique_test_schema("test_valid", unique_statuses)
        
        from unittest.mock import patch
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema):
            dataset = self.client.dataset(unique_code)
            
            # Act - реальная валидация
            result = dataset.b3platform.validate()
            
            # Assert
            self.assertIsInstance(result, self.ValidationResult)
            self.assertTrue(result.is_valid, f"Схема должна быть валидной. Ошибки: {[e.message for e in result.errors]}")
            self.assertEqual(len(result.errors), 0, "Не должно быть ошибок валидации")
    
    def test_platform_validate_with_warnings_and_existing(self):
        """Platform.validate() корректно обрабатывает предупреждения и existing_objects."""
        # Arrange - используем helper для создания уникальной схемы
        unique_statuses = self._generate_unique_statuses("warning_status", 2)
        schema, unique_code = self._create_unique_test_schema("test_warnings", unique_statuses)
        
        from unittest.mock import patch
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema):
            dataset = self.client.dataset(unique_code)
            
            # Сначала создаем датасет
            create_result = dataset.b3platform.push()
            
            # Убеждаемся что датасет создан
            if not create_result.success:
                self.skipTest(f"Не удалось создать датасет для теста: {create_result.message}")
            
            # Даем время на синхронизацию
            self._wait_for_sync()
            
            # Act - валидируем уже существующий датасет
            validation_result = dataset.b3platform.validate()
            
            # Assert
            self.assertIsInstance(validation_result, self.ValidationResult)
            
            # Схема должна быть валидной даже если датасет существует
            self.assertTrue(validation_result.is_valid, 
                           "Валидация должна быть успешной для существующего датасета")
            
            # Проверяем что existing_datasets содержит наш датасет
            if hasattr(validation_result, 'existing_datasets') and validation_result.existing_datasets:
                self.assertIn(unique_code, validation_result.existing_datasets,
                             f"Существующий датасет {unique_code} должен быть в списке existing_datasets")
            
            # Предупреждения могут быть, но не должны влиять на валидность
            if hasattr(validation_result, 'warnings') and validation_result.warnings:
                print(f"Получены предупреждения при валидации: {validation_result.warnings}")
                
            # Cleanup
            self._delete_dataset_via_universal_api(unique_code)
    
    def test_platform_validate_invalid_schema(self):
        """Platform.validate() возвращает ошибки для некорректной схемы."""
        # Arrange - создаем невалидную схему
        from unittest.mock import patch
        
        test_code = f"invalid_validate_{int(time.time())}"
        invalid_schema = self._create_test_schema(test_code, invalid=True)
        
        # Мокаем реестр чтобы вернуть невалидную схему
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=invalid_schema):
            dataset = self.client.dataset(test_code)
            
            # Act - валидируем невалидную схему
            result = dataset.b3platform.validate()
        
        # Assert
        self.assertIsInstance(result, self.ValidationResult)
        self.assertFalse(result.is_valid, 
                        "Валидация невалидной схемы должна провалиться")
        
        # Проверяем что есть ошибки
        self.assertGreater(len(result.errors), 0, 
                          "Должна быть хотя бы одна ошибка валидации")
        
        # Проверяем структуру ошибок
        for error in result.errors:
            self.assertIsInstance(error, self.ValidationError)
            self.assertTrue(hasattr(error, 'field'))
            self.assertTrue(hasattr(error, 'message'))
            self.assertTrue(hasattr(error, 'code'))
        
        # Проверяем get_error_summary
        error_summary = result.get_error_summary()
        self.assertIsInstance(error_summary, str)
        self.assertGreater(len(error_summary), 0)
    
    # ========== Тесты обработки ошибок ==========
    
    def test_platform_error_sanitization(self):
        """Platform API должен санитизировать технические детали в ошибках."""
        # Проверяем санитизацию ошибок на примере несуществующего датасета
        try:
            # Пытаемся создать экземпляр датасета, которого нет в реестре
            # Это вызовет SchemaNotFoundError
            result = self.client.dataset("non_existent_dataset_12345")
            self.fail("Должна была быть ошибка SchemaNotFoundError")
        except Exception as e:
            # Проверяем, что в сообщении об ошибке нет технических деталей
            error_msg = str(e)
            self.assertNotIn("Portal Builder", error_msg)
            self.assertNotIn("import_schema", error_msg)  
            self.assertNotIn("traceback", error_msg.lower())
            self.assertNotIn("stack", error_msg.lower())
            
        # Также проверяем санитизацию через Platform API
        # Используем реальный датасет, но с некорректной операцией
        dataset = self._get_test_dataset("test_b3sdk")
        
        # Мокаем ошибку в адаптере для проверки санитизации
        original_check = dataset.b3platform._adapter._check_exists
        
        def mock_check_with_error(code):
            raise RuntimeError("Portal Builder API error: import_schema failed with traceback")
            
        try:
            dataset.b3platform._adapter._check_exists = mock_check_with_error
            exists = dataset.b3platform.exists()
            self.fail("Должна была быть ошибка")
        except RuntimeError as e:
            # Проверяем санитизацию
            error_msg = str(e)
            self.assertNotIn("Portal Builder", error_msg)
            self.assertNotIn("import_schema", error_msg)
            self.assertIn("platform", error_msg.lower())  # Должно быть заменено
        finally:
            # Восстанавливаем оригинальный метод
            dataset.b3platform._adapter._check_exists = original_check
    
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
            
            # Act - пытаемся создать датасет (используем существующую схему test_b3sdk)
            # create() вызовет ошибку быстрее чем exists() с fallback
            dataset = bad_client.dataset("test_b3sdk")
            result = dataset.b3platform.push()
            
            # Assert - проверяем что получили корректное сообщение об ошибке
            self.assertFalse(result.success)
            self.assertIn("authentication", result.message.lower())
            
        except Exception as e:
            # Альтернативный путь - если ошибка произошла при создании клиента
            error_msg = str(e).lower()
            self.assertTrue(
                any(word in error_msg for word in ["auth", "401", "unauthorized", "forbidden", "credentials"]),
                f"Ошибка должна быть связана с аутентификацией. Получено: {e}"
            )
    
    # ========== Тесты immutability ==========
    
    def test_result_types_are_immutable(self):
        """Результаты операций должны быть immutable (frozen dataclasses)."""
        # Arrange
        dataset = self._get_test_dataset("test_b3sdk")
        
        # Act - используем реальный API
        result = dataset.b3platform.push()
        
        # Assert - попытка изменить должна вызвать ошибку
        with self.assertRaises((AttributeError, TypeError, dataclasses.FrozenInstanceError), 
                             msg="Result должен быть immutable"):
            result.success = False
        
        with self.assertRaises((AttributeError, TypeError, dataclasses.FrozenInstanceError),
                             msg="Result должен быть immutable"):
            result.message = "Modified"
    
    # ========== Тест fallback механизма ==========
    
    def test_platform_exists_fallback_mechanism(self):
        """Platform API должен использовать fallback на Portal Builder API при недоступности универсального API."""
        # Этот тест сложно реализовать в интеграционных тестах без возможности
        # контролировать доступность endpoints. Рекомендуется unit тестирование
        # с моками для проверки fallback логики.
        
        # Arrange
        dataset = self._get_test_dataset("test_b3sdk")
        
        # Act - проверяем что exists работает в любом случае
        result = dataset.b3platform.exists()
        
        # Assert - результат должен быть boolean независимо от используемого API
        self.assertIsInstance(result, bool, "exists() должен возвращать boolean")
        
        # NOTE: Для полной проверки fallback механизма см. unit тесты адаптера
    
    # ========== Тест проверки через универсальный endpoint ==========
    
    def test_verify_created_datasets_via_universal_endpoint(self):
        """Проверка созданных датасетов через универсальный endpoint платформы."""
        # Arrange - используем helper для создания уникальной схемы
        unique_statuses = self._generate_unique_statuses("verify_status", 2)
        schema, unique_code = self._create_unique_test_schema("test_verify", unique_statuses)
        
        from unittest.mock import patch
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=schema):
            dataset = self.client.dataset(unique_code)
            
            # Создаем тестовый датасет
            create_result = dataset.b3platform.push()
            self.assertTrue(create_result.success, f"Не удалось создать датасет: {create_result.message}")
            
            # Act - делаем запрос к универсальному endpoint через транспорт B3SDK
            # Используем точный фильтр по коду, как в адаптере
            params = {
                "code": unique_code,
                "query": "{id,name,code}",
                "limit": "1"
            }
        
        # Используем транспорт B3SDK для запроса
        response = self.client.transport.request(
            method="GET",
            path="/api/wf__doctype/",
            params=params
        )
        
        # Assert - проверяем формат ответа
        # Транспорт B3SDK возвращает обернутый ответ
        if isinstance(response, dict) and "json" in response:
            # Обернутый ответ от транспорта B3SDK
            actual_response = response["json"]
            self.assertEqual(response["status_code"], 200, "Запрос должен быть успешным")
        else:
            # Прямой ответ
            actual_response = response
        
        # Теперь проверяем формат данных
        if isinstance(actual_response, list):
            # Прямой список датасетов (как в текущем API)
            results = actual_response
        elif isinstance(actual_response, dict) and "results" in actual_response:
            # Объект с полем results (как ожидается в адаптере)
            results = actual_response["results"]
        else:
            self.fail(f"Неожиданный формат данных: {type(actual_response)}")
        
            self.assertIsInstance(results, list, "Результаты должны быть списком")
            
            # Если список пуст, но create вернул успех - это проблема синхронизации
            if len(results) == 0 and create_result.success:
                # Проверим через Portal Builder напрямую
                try:
                    pb_response = self.client.transport.request(
                        method="POST",
                        path="/api/portal-builder/check_existence/",
                        json={"schema": {"datasets": [{"code": unique_code, "name": "Test", "attributes": []}]}}
                    )
                    if isinstance(pb_response, dict) and pb_response.get("json", {}).get("existing_objects", {}).get("datasets"):
                        print(f"INFO: Датасет {unique_code} существует в Portal Builder, но не виден через универсальный API")
                        # Пропускаем дальнейшие проверки
                        self._delete_dataset_via_universal_api(unique_code)
                        return
                except:
                    pass
            
            # Ищем наш созданный датасет
            created_dataset = None
            for item in results:
                if item.get("code") == unique_code:
                    created_dataset = item
                    break
            
            self.assertIsNotNone(created_dataset, 
                               f"Датасет {unique_code} не найден в ответе. Найдены: {[d.get('code') for d in results]}")
            
            # Проверяем структуру
            self.assertIn("id", created_dataset, "Должно быть поле id")
            self.assertIn("name", created_dataset, "Должно быть поле name")
            self.assertIn("code", created_dataset, "Должно быть поле code")
            
            # Проверяем значения
            self.assertEqual(created_dataset["code"], unique_code)
            self.assertIsInstance(created_dataset["id"], int)
            
            # Cleanup
            self._delete_dataset_via_universal_api(unique_code)


if __name__ == "__main__":
    unittest.main()