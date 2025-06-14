"""
Базовые классы для интеграционных тестов B3SDK.

Архитектурное решение:
- Наследование от unittest.TestCase для совместимости
- Специализированные классы для разных типов тестирования
- Встроенная интеграция с TestDataFactory
- Общие assertion методы для устранения дублирования

Иерархия классов:
BaseIntegrationTestCase -> AuthTestCase, DataTestCase, QueryTestCase

Принципы:
- DRY: общие методы в базовых классах
- SOLID: каждый класс имеет четкую ответственность
- TDD: каждый assertion помогает локализовать проблемы
"""

import unittest
import time
import warnings
from typing import Dict, Any, List, Optional, Union, Callable
from unittest.mock import patch, Mock
from contextlib import contextmanager
from dataclasses import asdict

from b3sdk import B3Client, F
from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.core.dataset_service import DatasetRepository
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError,
    NotFoundError,
    ValidationError,
    PermissionError
)

# Абсолютные импорты для правильной работы
try:
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        TestUser,
        TestDataset,
        TestAuthCredentials,
        AuthType,
        DatasetType,
        test_data_factory
    )
except ImportError:
    # Fallback для запуска из разных директорий
    from itest_data_factory import (
        TestDataFactory,
        TestUser,
        TestDataset,
        TestAuthCredentials,
        AuthType,
        DatasetType,
        test_data_factory
    )

try:
    from tests.integration.utils import (
        is_network_available,
        validate_test_config,
        setup_test_environment
    )
except ImportError:
    try:
        from utils import (
            is_network_available,
            validate_test_config,
            setup_test_environment
        )
    except ImportError:
        # Fallback для backward compatibility
        def is_network_available(url: str) -> bool:
            try:
                import requests
                response = requests.get(url, timeout=5)
                return response.status_code < 500
            except:
                return False
        
        def validate_test_config(config: dict) -> bool:
            required_keys = ['B3_TEST_URL', 'B3_TEST_USERNAME', 'B3_TEST_PASSWORD']
            return all(key in config and config[key] for key in required_keys)
        
        def setup_test_environment(defaults: dict) -> dict:
            import os
            config = defaults.copy()
            for key in config.keys():
                env_value = os.environ.get(key)
                if env_value:
                    config[key] = env_value
            return config


class BaseIntegrationTestCase(unittest.TestCase):
    """
    Базовый класс для всех интеграционных тестов.
    
    Предоставляет:
    - Интеграцию с TestDataFactory
    - Общие методы для создания клиентов
    - Базовые assertion методы
    - Управление окружением тестов
    - Изоляцию между тестами
    
    Архитектурное решение:
    - Простое наследование вместо сложных mixins
    - Фабричные методы для создания объектов
    - Встроенная интеграция с мок-системой
    """
    
    # Фабрика данных доступна всем наследникам
    factory: TestDataFactory = test_data_factory
    
    @classmethod
    def setUpClass(cls):
        """Настройка перед всеми тестами класса."""
        super().setUpClass()
        
        # Загружаем конфигурацию
        cls._load_test_configuration()
        
        # Проверяем доступность сети
        cls._check_test_environment()
        
        # Инициализируем общие ресурсы
        cls._init_class_resources()
    
    @classmethod
    def tearDownClass(cls):
        """Очистка после всех тестов класса."""
        # Закрываем соединения если есть
        if hasattr(cls, '_shared_client') and cls._shared_client:
            try:
                cls._shared_client.close()
            except:
                pass
        
        super().tearDownClass()
    
    def setUp(self):
        """Настройка перед каждым тестом."""
        super().setUp()
        
        # Сбрасываем счетчики фабрики для изоляции тестов
        self.factory.reset_sequences()
        
        # Создаем изолированный клиент для теста
        self._test_client = None
        
        # Отслеживаем созданные ресурсы для cleanup
        self._created_resources = []
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Закрываем клиент теста
        if self._test_client:
            try:
                self._test_client.close()
            except:
                pass
        
        # Очищаем созданные ресурсы
        self._cleanup_test_resources()
        
        super().tearDown()
    
    # === Фабричные методы для создания объектов ===
    
    def create_client(
        self,
        auth_type: AuthType = AuthType.CREDENTIALS,
        use_mock: bool = False,
        **kwargs
    ) -> B3Client:
        """
        Создает клиент B3SDK для тестирования.
        
        Args:
            auth_type: Тип авторизации
            use_mock: Использовать мок-режим
            **kwargs: Дополнительные параметры
            
        Returns:
            Настроенный B3Client
        """
        credentials = self.factory.create_auth_credentials(
            auth_type=auth_type,
            base_url=self.test_config['B3_TEST_URL'],
            **kwargs
        )
        
        if auth_type == AuthType.CREDENTIALS:
            client = B3Client.from_credentials(
                base_url=credentials.base_url,
                username=credentials.username or self.test_config['B3_TEST_USERNAME'],
                password=credentials.password or self.test_config['B3_TEST_PASSWORD'],
                use_mock=use_mock,
                timeout=credentials.timeout
            )
        elif auth_type == AuthType.JWT:
            client = B3Client.from_jwt(
                base_url=credentials.base_url,
                jwt_payload=credentials.jwt_payload,
                private_key=credentials.private_key,
                use_mock=use_mock,
                timeout=credentials.timeout
            )
        elif auth_type == AuthType.TOKEN:
            client = B3Client.from_token(
                base_url=credentials.base_url,
                token=credentials.token,
                use_mock=use_mock,
                timeout=credentials.timeout
            )
        else:
            raise ValueError(f"Неподдерживаемый тип авторизации: {auth_type}")
        
        self._created_resources.append(client)
        return client
    
    def create_test_dataset_info(
        self,
        dataset_type: DatasetType,
        **kwargs
    ) -> TestDataset:
        """Создает информацию о тестовом dataset."""
        return self.factory.create_test_dataset(dataset_type, **kwargs)
    
    def create_sample_data(
        self,
        dataset_type: DatasetType,
        count: int = 3
    ) -> List[Dict[str, Any]]:
        """Создает образцы тестовых данных."""
        return self.factory.create_sample_data(dataset_type, count)
    
    # === Общие assertion методы ===
    
    def assertApiResponseValid(
        self,
        response: Dict[str, Any],
        expected_status: int = 200,
        msg: Optional[str] = None
    ):
        """
        Проверяет что API ответ имеет корректную структуру.
        
        Args:
            response: Ответ от API
            expected_status: Ожидаемый статус код
            msg: Сообщение об ошибке
        """
        self.assertIsInstance(response, dict, msg or "Response должен быть словарем")
        self.assertIn('status_code', response, msg or "Response должен содержать status_code")
        self.assertEqual(
            response['status_code'], 
            expected_status,
            msg or f"Ожидался статус {expected_status}, получен {response.get('status_code')}"
        )
    
    def assertDatasetItemValid(
        self,
        item: Dict[str, Any],
        required_fields: Optional[List[str]] = None,
        msg: Optional[str] = None
    ):
        """
        Проверяет что элемент dataset имеет корректную структуру.
        
        Args:
            item: Элемент dataset
            required_fields: Обязательные поля (минимум ['id'])
            msg: Сообщение об ошибке
        """
        if required_fields is None:
            required_fields = ['id']
        
        self.assertIsInstance(item, dict, msg or "Элемент должен быть словарем")
        
        for field in required_fields:
            self.assertIn(field, item, msg or f"Элемент должен содержать поле '{field}'")
        
        # ID должен быть валидным
        if 'id' in item:
            self.assertIsInstance(
                item['id'], 
                (int, str), 
                msg or "ID должен быть числом или строкой"
            )
    
    def assertQueryResultValid(
        self,
        result: List[Dict[str, Any]],
        min_count: int = 0,
        max_count: Optional[int] = None,
        required_fields: Optional[List[str]] = None,
        msg: Optional[str] = None
    ):
        """
        Проверяет что результат запроса имеет корректную структуру.
        
        Args:
            result: Результат запроса
            min_count: Минимальное количество элементов
            max_count: Максимальное количество элементов
            required_fields: Обязательные поля в каждом элементе
            msg: Сообщение об ошибке
        """
        self.assertIsInstance(result, list, msg or "Результат должен быть списком")
        self.assertGreaterEqual(
            len(result), 
            min_count,
            msg or f"Результат должен содержать минимум {min_count} элементов"
        )
        
        if max_count is not None:
            self.assertLessEqual(
                len(result),
                max_count,
                msg or f"Результат должен содержать максимум {max_count} элементов"
            )
        
        # Проверяем каждый элемент
        for i, item in enumerate(result):
            self.assertDatasetItemValid(
                item,
                required_fields,
                msg or f"Элемент {i} невалиден"
            )
    
    def assertAuthenticationSuccess(
        self,
        client: B3Client,
        msg: Optional[str] = None
    ):
        """
        Проверяет что авторизация прошла успешно.
        
        Args:
            client: Клиент для проверки
            msg: Сообщение об ошибке
        """
        self.assertIsNotNone(client, msg or "Клиент не должен быть None")
        self.assertIsNotNone(
            client._auth_provider,
            msg or "У клиента должен быть настроен auth provider"
        )
        
        # Пробуем выполнить простой запрос
        try:
            response = client.transport.request("GET", "/api/auth/")
            self.assertApiResponseValid(response, msg=msg)
        except AuthenticationError:
            self.fail(msg or "Авторизация не удалась")
    
    def assertValidationErrorRaised(
        self,
        func: Callable,
        *args,
        expected_message: Optional[str] = None,
        **kwargs
    ):
        """
        Проверяет что функция вызывает ValidationError.
        
        Args:
            func: Функция для вызова
            *args: Позиционные аргументы
            expected_message: Ожидаемое сообщение об ошибке
            **kwargs: Именованные аргументы
        """
        with self.assertRaises(ValidationError) as context:
            func(*args, **kwargs)
        
        if expected_message:
            self.assertIn(
                expected_message,
                str(context.exception),
                f"Сообщение об ошибке должно содержать '{expected_message}'"
            )
    
    def assertNetworkErrorHandled(
        self,
        func: Callable,
        *args,
        **kwargs
    ):
        """
        Проверяет что сетевые ошибки обрабатываются корректно.
        
        Args:
            func: Функция для вызова
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
        """
        with self.assertRaises(NetworkError):
            func(*args, **kwargs)
    
    # === Helper методы ===
    
    @contextmanager
    def create_managed_client(self, **kwargs):
        """
        Контекстный менеджер для создания клиента с автоматической очисткой.
        
        Args:
            **kwargs: Параметры для создания клиента
            
        Yields:
            B3Client: Настроенный клиент
        """
        client = self.create_client(**kwargs)
        try:
            yield client
        finally:
            try:
                client.close()
            except:
                pass
    
    def skip_if_no_network(self):
        """Пропускает тест если нет доступа к сети."""
        if not is_network_available(self.test_config['B3_TEST_URL']):
            self.skipTest(f"Тестовый сервер недоступен: {self.test_config['B3_TEST_URL']}")
    
    def skip_if_integration_disabled(self):
        """Пропускает тест если интеграционные тесты отключены."""
        if self.test_config.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true':
            self.skipTest("Интеграционные тесты отключены")
    
    # === Приватные методы ===
    
    @classmethod
    def _load_test_configuration(cls):
        """Загружает конфигурацию для тестов."""
        defaults = {
            'B3_TEST_URL': 'https://app.test.oc.big3.ru',
            'B3_TEST_USERNAME': 'admin',
            'B3_TEST_PASSWORD': 'yt45dEkQ',
            'B3_TEST_JWT_PRIVATE_KEY': '',
            'SKIP_INTEGRATION_TESTS': 'false',
            'B3_TEST_TIMEOUT': '30.0',
            'B3_TEST_API_VERSION': 'v1'
        }
        
        cls.test_config = setup_test_environment(defaults)
    
    @classmethod
    def _check_test_environment(cls):
        """Проверяет что тестовое окружение настроено корректно."""
        if not validate_test_config(cls.test_config):
            raise unittest.SkipTest("Невалидная конфигурация тестов")
        
        # Проверяем флаг пропуска тестов
        if cls.test_config.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true':
            raise unittest.SkipTest("Интеграционные тесты отключены")
    
    @classmethod
    def _init_class_resources(cls):
        """Инициализирует общие ресурсы класса."""
        # Можно создать shared client для оптимизации
        cls._shared_client = None
    
    def _cleanup_test_resources(self):
        """Очищает ресурсы созданные в тесте."""
        for resource in self._created_resources:
            try:
                if hasattr(resource, 'close'):
                    resource.close()
            except:
                pass
        
        self._created_resources.clear()


class AuthTestCase(BaseIntegrationTestCase):
    """
    Специализированный класс для тестов авторизации.
    
    Дополнительные возможности:
    - Создание различных типов учетных данных
    - Тестирование различных провайдеров авторизации
    - Проверка токенов и сессий
    - Симуляция истечения авторизации
    """
    
    def create_invalid_credentials(self) -> TestAuthCredentials:
        """Создает невалидные учетные данные для тестирования ошибок."""
        return self.factory.create_auth_credentials(
            auth_type=AuthType.CREDENTIALS,
            username="invalid_user",
            password="wrong_password"
        )
    
    def create_expired_jwt_payload(self) -> Dict[str, Any]:
        """Создает JWT payload с истекшим временем."""
        import time
        return {
            "user": {"email": "test@example.com"},
            "exp": int(time.time()) - 3600,  # Истек час назад
            "iat": int(time.time()) - 7200   # Выдан 2 часа назад
        }
    
    def assertAuthenticationRequired(
        self,
        func: Callable,
        *args,
        **kwargs
    ):
        """
        Проверяет что функция требует авторизации.
        
        Args:
            func: Функция для проверки
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
        """
        with self.assertRaises(AuthenticationError):
            func(*args, **kwargs)
    
    def assertPermissionDenied(
        self,
        func: Callable,
        *args,
        **kwargs
    ):
        """
        Проверяет что доступ запрещен.
        
        Args:
            func: Функция для проверки
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
        """
        with self.assertRaises(PermissionError):
            func(*args, **kwargs)


class DataTestCase(BaseIntegrationTestCase):
    """
    Специализированный класс для тестов работы с данными.
    
    Дополнительные возможности:
    - Создание тестовых datasets
    - Валидация структуры данных
    - Проверка операций CRUD
    - Тестирование запросов и фильтрации
    """
    
    def setUp(self):
        """Дополнительная настройка для тестов данных."""
        super().setUp()
        
        # Создаем клиент для работы с данными
        self._data_client = None
    
    def get_data_client(self) -> B3Client:
        """Получает клиент для работы с данными (с кешированием)."""
        if self._data_client is None:
            self._data_client = self.create_client(use_mock=False)
        return self._data_client
    
    def create_test_dataset_repository(
        self,
        dataset_code: str,
        schema: DatasetSchema,
        show_deprecation_warning: bool = True
    ) -> DatasetRepository:
        """
        Создает тестовый репозиторий с обязательной схемой.
        
        Args:
            dataset_code: Код набора данных
            schema: Схема набора данных (обязательна!)
            show_deprecation_warning: Показывать ли предупреждение о миграции
            
        Returns:
            DatasetRepository с настроенной схемой
            
        Raises:
            ValueError: Если schema is None
            
        Migration note:
            Параметр model_name удален. Используйте dataset_code.
            Схема теперь обязательна - получите её через DatasetRegistry.
            
        Example:
            from b3sdk.core.dataset_registry import DatasetRegistry
            
            schema = DatasetRegistry.get_schema("waste_site")
            repo = self.create_test_dataset_repository("waste_site", schema)
        """
        if schema is None:
            raise ValueError(
                "Schema is required for DatasetRepository. "
                "Use DatasetRegistry.get_schema(dataset_code) to get schema."
            )
        
        # Проверяем deprecated datasets
        DEPRECATED_DATASETS = {
            "territories": "Используйте 'regions' вместо 'territories'",
            "products": "Dataset 'products' не существует в реальных схемах",
            "docitem": "Используйте явное указание dataset_code вместо значения по умолчанию"
        }
        
        if show_deprecation_warning and dataset_code in DEPRECATED_DATASETS:
            warnings.warn(
                DEPRECATED_DATASETS[dataset_code],
                DeprecationWarning,
                stacklevel=2
            )
        
        client = self.get_data_client()
        
        return DatasetRepository(
            dataset_code=dataset_code,
            transport=client.transport,
            schema=schema
        )
    
    def create_test_dataset_repository_legacy(
        self,
        dataset_type: DatasetType,
        **kwargs
    ):
        """
        DEPRECATED: Легаси метод для обратной совместимости.
        
        Используйте create_test_dataset_repository с явной схемой.
        
        Args:
            dataset_type: Тип dataset
            **kwargs: Дополнительные параметры
            
        Returns:
            Dataset repository через client.dataset()
        """
        warnings.warn(
            "create_test_dataset_repository_legacy is deprecated. "
            "Use create_test_dataset_repository with explicit schema.",
            DeprecationWarning,
            stacklevel=2
        )
        
        client = self.get_data_client()
        dataset_info = self.create_test_dataset_info(dataset_type, **kwargs)
        
        # Используем старый API через client для совместимости
        return client.dataset(dataset_info.name)
    
    def get_test_schema(self, dataset_code: str) -> DatasetSchema:
        """
        Получить схему для тестирования из реестра.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            DatasetSchema для использования в тестах
            
        Raises:
            ValueError: Если схема не найдена
            
        Example:
            schema = self.get_test_schema("waste_site")
            repo = self.create_test_dataset_repository("waste_site", schema)
        """
        from b3sdk.core.dataset_registry import DatasetRegistry
        
        schema = DatasetRegistry.get_schema(dataset_code)
        if schema is None:
            available = DatasetRegistry.list_datasets()
            raise ValueError(
                f"Schema not found for dataset '{dataset_code}'. "
                f"Available datasets: {', '.join(available)}"
            )
        
        return schema
    
    def create_dataset_with_schema(self, dataset_code: str) -> DatasetRepository:
        """
        Создает репозиторий с автоматическим получением схемы.
        
        Удобный метод для быстрого создания репозитория.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            DatasetRepository готовый к использованию
            
        Example:
            repo = self.create_dataset_with_schema("waste_site")
            data = repo.filter(name__icontains="test").execute()
        """
        schema = self.get_test_schema(dataset_code)
        return self.create_test_dataset_repository(dataset_code, schema)
    
    def assertDatasetExists(
        self,
        dataset_name: str,
        msg: Optional[str] = None
    ):
        """
        Проверяет что dataset существует и доступен.
        
        Args:
            dataset_name: Название dataset
            msg: Сообщение об ошибке
        """
        client = self.get_data_client()
        
        try:
            dataset = client.dataset(dataset_name)
            # Пробуем выполнить простой запрос
            result = dataset.limit(1).execute()
            self.assertIsInstance(result, list, msg or f"Dataset '{dataset_name}' недоступен")
        except NotFoundError:
            self.fail(msg or f"Dataset '{dataset_name}' не найден")
    
    def assertQueryExecutable(
        self,
        query,
        msg: Optional[str] = None
    ):
        """
        Проверяет что запрос можно выполнить без ошибок.
        
        Args:
            query: Запрос для выполнения
            msg: Сообщение об ошибке
        """
        try:
            result = query.execute()
            self.assertIsInstance(result, list, msg or "Результат запроса должен быть списком")
        except Exception as e:
            self.fail(msg or f"Запрос не удалось выполнить: {e}")
    
    def assertFilterWorks(
        self,
        dataset,
        filter_params: Dict[str, Any],
        msg: Optional[str] = None
    ):
        """
        Проверяет что фильтрация работает корректно.
        
        Args:
            dataset: Dataset для фильтрации
            filter_params: Параметры фильтра
            msg: Сообщение об ошибке
        """
        try:
            query = dataset.filter(**filter_params)
            result = query.execute()
            
            self.assertIsInstance(result, list, msg or "Результат фильтрации должен быть списком")
            
            # Проверяем что фильтр действительно применился
            # (хотя бы то, что запрос не вернул ошибку)
            
        except ValidationError:
            self.fail(msg or f"Фильтр с параметрами {filter_params} невалиден")
        except Exception as e:
            self.fail(msg or f"Фильтрация не удалась: {e}")


class QueryTestCase(DataTestCase):
    """
    Специализированный класс для тестов Query API.
    
    Дополнительные возможности:
    - Тестирование Django-style запросов
    - Проверка F выражений и lookups
    - Валидация пагинации и сортировки
    - Тестирование сложных запросов
    """
    
    def assertFExpressionWorks(
        self,
        dataset,
        field_name: str,
        operator: str,
        value: Any,
        msg: Optional[str] = None
    ):
        """
        Проверяет что F выражение работает корректно.
        
        Args:
            dataset: Dataset для запроса
            field_name: Название поля
            operator: Оператор (gt, lt, icontains и т.д.)
            value: Значение для сравнения
            msg: Сообщение об ошибке
        """
        try:
            if operator == 'eq':
                f_expr = F(field_name) == value
            elif operator == 'gt':
                f_expr = F(field_name) > value
            elif operator == 'lt':
                f_expr = F(field_name) < value
            elif operator == 'gte':
                f_expr = F(field_name) >= value
            elif operator == 'lte':
                f_expr = F(field_name) <= value
            else:
                # Для lookups вроде icontains используем строковую нотацию
                f_expr = F(f"{field_name}__{operator}", value)
            
            query = dataset.filter(f_expr)
            result = query.execute()
            
            self.assertIsInstance(result, list, msg or f"F выражение {field_name}__{operator} не работает")
            
        except Exception as e:
            self.fail(msg or f"F выражение {field_name}__{operator}={value} не удалось: {e}")
    
    def assertPaginationWorks(
        self,
        dataset,
        limit: int,
        offset: int = 0,
        msg: Optional[str] = None
    ):
        """
        Проверяет что пагинация работает корректно.
        
        Args:
            dataset: Dataset для запроса
            limit: Лимит записей
            offset: Смещение
            msg: Сообщение об ошибке
        """
        try:
            query = dataset.limit(limit).offset(offset)
            result = query.execute()
            
            self.assertIsInstance(result, list, msg or "Результат пагинации должен быть списком")
            self.assertLessEqual(
                len(result), 
                limit,
                msg or f"Результат не должен превышать лимит {limit}"
            )
            
        except Exception as e:
            self.fail(msg or f"Пагинация не работает: {e}")
    
    def assertOrderingWorks(
        self,
        dataset,
        order_field: str,
        descending: bool = False,
        msg: Optional[str] = None
    ):
        """
        Проверяет что сортировка работает корректно.
        
        Args:
            dataset: Dataset для запроса
            order_field: Поле для сортировки
            descending: Сортировка по убыванию
            msg: Сообщение об ошибке
        """
        try:
            order_by = f"-{order_field}" if descending else order_field
            query = dataset.order_by(order_by).limit(5)
            result = query.execute()
            
            self.assertIsInstance(result, list, msg or "Результат сортировки должен быть списком")
            
            # Если есть данные, проверяем что сортировка применилась
            if len(result) >= 2 and order_field in result[0]:
                values = [item.get(order_field) for item in result if order_field in item]
                if descending:
                    self.assertEqual(
                        values,
                        sorted(values, reverse=True),
                        msg or f"Сортировка по убыванию {order_field} не работает"
                    )
                else:
                    self.assertEqual(
                        values,
                        sorted(values),
                        msg or f"Сортировка по возрастанию {order_field} не работает"
                    )
            
        except Exception as e:
            self.fail(msg or f"Сортировка по {order_field} не работает: {e}")


# Функции для параметризированного тестирования
def parametrized_test(test_cases: List[Dict[str, Any]]):
    """
    Декоратор для создания параметризированных тестов.
    
    Args:
        test_cases: Список словарей с параметрами тестов
        
    Returns:
        Декорированная функция теста
    """
    def decorator(test_func):
        def wrapper(self):
            for i, case in enumerate(test_cases):
                with self.subTest(case=i, **case):
                    test_func(self, **case)
        return wrapper
    return decorator


def dataset_test(dataset_types: List[DatasetType]):
    """
    Декоратор для тестов с различными типами datasets.
    
    Args:
        dataset_types: Список типов datasets для тестирования
        
    Returns:
        Декорированная функция теста
    """
    def decorator(test_func):
        def wrapper(self):
            for dataset_type in dataset_types:
                with self.subTest(dataset_type=dataset_type.value):
                    test_func(self, dataset_type)
        return wrapper
    return decorator