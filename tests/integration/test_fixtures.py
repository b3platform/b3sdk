"""
Фикстуры и утилиты для интеграционных тестов B3SDK.

Заменяет pytest fixtures на unittest setUp/tearDown методы.
"""
import os
import unittest
from typing import Dict, Any, Optional
from functools import wraps

from .utils import (
    setup_test_environment,
    validate_test_config,
    is_network_available,
    check_required_dependencies,
    find_available_dataset
)


# Значения по умолчанию для тестового окружения
DEFAULT_TEST_CONFIG = {
    'B3_TEST_URL': 'https://app.test.oc.big3.ru',
    'B3_TEST_USERNAME': 'admin',
    'B3_TEST_PASSWORD': 'yt45dEkQ',
    'B3_TEST_JWT_PRIVATE_KEY': '',
    'SKIP_INTEGRATION_TESTS': 'false',
    'B3_TEST_TIMEOUT': '30.0',
    'B3_TEST_API_VERSION': 'v1'
}


class IntegrationTestCase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов.
    
    Обеспечивает настройку окружения и создание клиентов B3.
    """
    
    @classmethod
    def setUpClass(cls):
        """Настройка перед всеми тестами класса."""
        # Настройка конфигурации
        cls.test_config = setup_test_environment(DEFAULT_TEST_CONFIG)
        
        # Валидация конфигурации
        if not validate_test_config(cls.test_config):
            raise unittest.SkipTest("Невалидная конфигурация для интеграционных тестов")
        
        # Проверка зависимостей
        required_packages = ['httpx', 'PyJWT']
        if not check_required_dependencies(*required_packages):
            raise unittest.SkipTest("Отсутствуют необходимые зависимости для интеграционных тестов")
        
        # Проверка доступности сети
        test_url = cls.test_config['B3_TEST_URL']
        if not is_network_available(test_url):
            raise unittest.SkipTest(f"Тестовый сервер {test_url} недоступен")
        
        # Проверка флага пропуска тестов
        if cls.test_config.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true':
            raise unittest.SkipTest("Интеграционные тесты отключены флагом SKIP_INTEGRATION_TESTS")
        
        # Инициализация клиентов
        cls._init_clients()
    
    @classmethod
    def _init_clients(cls):
        """Инициализация клиентов B3."""
        from b3sdk import B3Client
        
        # Клиент с авторизацией через credentials
        cls.b3_client_credentials = B3Client.from_credentials(
            base_url=cls.test_config['B3_TEST_URL'],
            username=cls.test_config['B3_TEST_USERNAME'],
            password=cls.test_config['B3_TEST_PASSWORD'],
            timeout=float(cls.test_config['B3_TEST_TIMEOUT']),
            api_version=cls.test_config['B3_TEST_API_VERSION']
        )
        
        # Клиент с JWT авторизацией (если доступен ключ)
        cls.b3_client_jwt = None
        jwt_key = cls.test_config.get('B3_TEST_JWT_PRIVATE_KEY', '')
        if jwt_key:
            # Тестовый JWT payload
            jwt_payload = {
                "user": {
                    "email": f"{cls.test_config['B3_TEST_USERNAME']}@example.com",
                    "esiaId": "test-esia-id-123"
                },
                "roles": ["admin", "test_role"],
                "org": {
                    "inn": "1234567890",
                    "name": "Test Organization"
                }
            }
            
            cls.b3_client_jwt = B3Client.from_jwt(
                base_url=cls.test_config['B3_TEST_URL'],
                jwt_payload=jwt_payload,
                private_key=jwt_key,
                timeout=float(cls.test_config['B3_TEST_TIMEOUT']),
                api_version=cls.test_config['B3_TEST_API_VERSION']
            )
    
    @classmethod
    def tearDownClass(cls):
        """Очистка после всех тестов класса."""
        # Закрываем соединения
        if hasattr(cls, 'b3_client_credentials') and hasattr(cls.b3_client_credentials.transport, 'close'):
            cls.b3_client_credentials.transport.close()
        
        if hasattr(cls, 'b3_client_jwt') and cls.b3_client_jwt and hasattr(cls.b3_client_jwt.transport, 'close'):
            cls.b3_client_jwt.transport.close()
    
    def setUp(self):
        """Настройка перед каждым тестом."""
        # Небольшая задержка между тестами
        import time
        # time.sleep(0.1)
    
    def get_sample_dataset_name(self):
        """Получить имя доступного dataset для тестирования."""
        dataset_name = find_available_dataset(self.b3_client_credentials)
        if not dataset_name:
            self.skipTest("Не найден доступный dataset для тестирования")
        return dataset_name


# Декораторы для пометки тестов
def integration_test(func):
    """Декоратор для интеграционных тестов."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Можно добавить дополнительную логику если нужно
        return func(*args, **kwargs)
    wrapper.__integration_test__ = True
    return wrapper


def auth_test(func):
    """Декоратор для тестов авторизации."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    wrapper.__auth_test__ = True
    return wrapper


def performance_test(func):
    """Декоратор для тестов производительности."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    wrapper.__performance_test__ = True
    return wrapper


def slow_test(func):
    """Декоратор для медленных тестов."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    wrapper.__slow_test__ = True
    return wrapper


def skip_without_jwt(func):
    """Декоратор для пропуска тестов без JWT ключа."""
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        if not self.b3_client_jwt:
            self.skipTest("JWT приватный ключ не предоставлен")
        return func(self, *args, **kwargs)
    return wrapper


# Вспомогательные функции для совместимости с pytest
def get_test_config() -> Dict[str, str]:
    """Получить конфигурацию тестов."""
    return setup_test_environment(DEFAULT_TEST_CONFIG)


def skip_if_no_network(test_url: Optional[str] = None):
    """Декоратор для пропуска тестов при недоступности сети."""
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            url = test_url or self.test_config['B3_TEST_URL']
            if not is_network_available(url):
                self.skipTest(f"Тестовый сервер {url} недоступен")
            return func(self, *args, **kwargs)
        return wrapper
    return decorator