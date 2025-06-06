"""
Комплексные интеграционные тесты для всех сценариев авторизации B3SDK.

Покрывает различные стратегии авторизации, edge cases и error handling
с применением принципов черного ящика и contract-first testing.
"""
import unittest
import time
import warnings
from unittest import skipIf
from datetime import datetime, timedelta
from typing import Dict, Any, List

# Проверка доступности зависимостей
try:
    import httpx
    import jwt as jwt_lib
    DEPS_AVAILABLE = True
except ImportError:
    DEPS_AVAILABLE = False

from b3sdk import B3Client
from b3sdk.types.exceptions import (
    AuthenticationError,
    InvalidCredentialsError, 
    NetworkError,
    TokenExpiredError
)
from b3sdk.utils.testing import expected_not_implemented

from .test_infrastructure import (
    TestEnvironmentConfig,
    AuthenticationTestHarness,
    AuthStrategy,
    NetworkCondition,
    DataValidationHelper,
    NetworkResiliencePatterns
)


# Конфигурация тестов
TEST_CONFIG = TestEnvironmentConfig.from_environment()

# Флаги для управления тестами
SKIP_INTEGRATION = TEST_CONFIG.base_url == 'skip'
SKIP_NETWORK_TESTS = not DEPS_AVAILABLE


def require_network_connectivity(test_func):
    """Декоратор для тестов, требующих сетевое подключение."""
    return skipIf(
        SKIP_NETWORK_TESTS, 
        "Пропущен: нет сетевого подключения или зависимостей"
    )(test_func)


def require_real_server(test_func):
    """Декоратор для тестов, требующих реальный сервер."""
    return skipIf(
        SKIP_INTEGRATION,
        "Пропущен: интеграционные тесты отключены"
    )(test_func)


class TestCredentialsAuthentication(unittest.TestCase):
    """Тесты авторизации через логин/пароль."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
    
    @require_network_connectivity
    @require_real_server
    def test_successful_credentials_auth(self):
        """Тест успешной авторизации через credentials."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            # Проверяем что клиент работает через публичный интерфейс
            self.assertIsNotNone(client)
            
            # Выполняем тестовый запрос для валидации авторизации
            result = client.transport.request("GET", "/api/auth/")
            self.assertTrue(self.validator.validate_api_response_structure(result))
            self.assertIn(result.get('status_code'), [200, 201])
    
    @require_network_connectivity  
    @require_real_server
    def test_credentials_auth_with_invalid_password(self):
        """Тест авторизации с неверным паролем."""
        # Создаем конфигурацию с неверным паролем
        invalid_config = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials.__class__(
                username=TEST_CONFIG.credentials.username,
                password="invalid_password_123",
                jwt_private_key=TEST_CONFIG.credentials.jwt_private_key,
                bearer_token=TEST_CONFIG.credentials.bearer_token
            ),
            timeout=10.0,  # Быстрый timeout для негативного теста
            retry_attempts=1  # Без retry для чистоты теста
        )
        
        invalid_harness = AuthenticationTestHarness(invalid_config)
        
        with self.assertRaises(AuthenticationError):
            with invalid_harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                pass
    
    @require_network_connectivity
    @require_real_server  
    def test_credentials_auth_with_invalid_username(self):
        """Тест авторизации с несуществующим пользователем."""
        invalid_config = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials.__class__(
                username="nonexistent_user_12345",
                password=TEST_CONFIG.credentials.password,
                jwt_private_key=TEST_CONFIG.credentials.jwt_private_key,
                bearer_token=TEST_CONFIG.credentials.bearer_token
            ),
            timeout=10.0,
            retry_attempts=1
        )
        
        invalid_harness = AuthenticationTestHarness(invalid_config)
        
        with self.assertRaises(AuthenticationError):
            with invalid_harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                pass
    
    def test_credentials_auth_mock_mode(self):
        """Тест авторизации в mock режиме."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=True
        ) as client:
            # В mock режиме авторизация должна работать
            result = client.transport.request("GET", "/api/auth/")
            self.assertEqual(result.get('status_code'), 200)
            self.assertIn('json', result)
    
    @require_network_connectivity
    @require_real_server
    def test_credentials_auth_performance(self):
        """Тест производительности авторизации через credentials."""
        start_time = time.time()
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            auth_duration = time.time() - start_time
            
            # Авторизация должна происходить быстро (< 10 секунд)
            self.assertLess(auth_duration, 10.0, 
                           f"Авторизация заняла {auth_duration:.2f}с, ожидалось < 10с")
            
            # Проверяем что клиент готов к работе
            result = client.transport.request("GET", "/api/auth/")
            self.assertIn(result.get('status_code'), [200, 201])


class TestJWTAuthentication(unittest.TestCase):
    """Тесты JWT авторизации."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
    
    @skipIf(not TEST_CONFIG.credentials.jwt_private_key, "JWT ключ не предоставлен")
    @require_network_connectivity
    @require_real_server
    def test_successful_jwt_auth(self):
        """Тест успешной JWT авторизации."""
        try:
            with self.harness.create_authenticated_client(
                strategy=AuthStrategy.JWT,
                use_mock=False
            ) as client:
                # Проверяем что JWT авторизация работает
                result = client.transport.request("GET", "/api/auth/")
                self.assertTrue(self.validator.validate_api_response_structure(result))
                self.assertIn(result.get('status_code'), [200, 201])
                
        except AuthenticationError as e:
            # JWT может не поддерживаться сервером
            if "не поддерживается" in str(e).lower():
                self.skipTest("JWT авторизация не поддерживается сервером")
            else:
                raise
    
    def test_jwt_auth_mock_mode(self):
        """Тест JWT авторизации в mock режиме."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.JWT,
            use_mock=True,
            jwt_payload={"user": {"email": "test@example.com"}},
            private_key="test_key"
        ) as client:
            result = client.transport.request("GET", "/api/auth/")
            self.assertEqual(result.get('status_code'), 200)
    
    def test_jwt_auth_missing_private_key(self):
        """Тест JWT авторизации без приватного ключа."""
        # Создаем конфигурацию без JWT ключа
        config_no_jwt = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials.__class__(
                username=TEST_CONFIG.credentials.username,
                password=TEST_CONFIG.credentials.password,
                jwt_private_key=None,  # Нет ключа
                bearer_token=TEST_CONFIG.credentials.bearer_token
            )
        )
        
        harness = AuthenticationTestHarness(config_no_jwt)
        
        with self.assertRaises(ValueError) as ctx:
            with harness.create_authenticated_client(
                strategy=AuthStrategy.JWT,
                use_mock=False
            ) as client:
                pass
        
        self.assertIn("JWT private key not provided", str(ctx.exception))


class TestTokenAuthentication(unittest.TestCase):
    """Тесты авторизации через готовый токен."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
    
    @skipIf(not TEST_CONFIG.credentials.bearer_token, "Bearer токен не предоставлен")
    @require_network_connectivity
    @require_real_server
    def test_successful_token_auth(self):
        """Тест успешной авторизации через токен."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.TOKEN,
            use_mock=False
        ) as client:
            result = client.transport.request("GET", "/api/auth/")
            self.assertTrue(self.validator.validate_api_response_structure(result))
            self.assertIn(result.get('status_code'), [200, 201])
    
    def test_token_auth_mock_mode(self):
        """Тест авторизации через токен в mock режиме."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.TOKEN,
            use_mock=True,
            bearer_token="test_token_123"
        ) as client:
            result = client.transport.request("GET", "/api/auth/")
            self.assertEqual(result.get('status_code'), 200)
    
    def test_token_auth_missing_token(self):
        """Тест авторизации без токена."""
        config_no_token = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials.__class__(
                username=TEST_CONFIG.credentials.username,
                password=TEST_CONFIG.credentials.password,
                jwt_private_key=TEST_CONFIG.credentials.jwt_private_key,
                bearer_token=None  # Нет токена
            )
        )
        
        harness = AuthenticationTestHarness(config_no_token)
        
        with self.assertRaises(ValueError) as ctx:
            with harness.create_authenticated_client(
                strategy=AuthStrategy.TOKEN,
                use_mock=False
            ) as client:
                pass
        
        self.assertIn("Bearer token not provided", str(ctx.exception))


class TestNetworkResilienceAndErrorHandling(unittest.TestCase):
    """Тесты устойчивости к сетевым проблемам и обработки ошибок."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.resilience = NetworkResiliencePatterns()
    
    @require_network_connectivity
    @require_real_server  
    def test_auth_with_network_timeout(self):
        """Тест авторизации с сетевым таймаутом."""
        # Создаем конфигурацию с очень маленьким таймаутом
        timeout_config = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials,
            timeout=0.001,  # 1мс - гарантированный таймаут
            retry_attempts=1
        )
        
        timeout_harness = AuthenticationTestHarness(timeout_config)
        
        with self.assertRaises(AuthenticationError) as ctx:
            with timeout_harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                pass
        
        # Ошибка должна содержать информацию о таймауте
        error_msg = str(ctx.exception).lower()
        self.assertTrue(
            any(keyword in error_msg for keyword in ['timeout', 'time', 'connection']),
            f"Ошибка не содержит информации о таймауте: {ctx.exception}"
        )
    
    @require_network_connectivity
    @require_real_server
    def test_auth_retry_mechanism(self):
        """Тест механизма retry при авторизации."""
        # Конфигурация с retry
        retry_config = TestEnvironmentConfig(
            base_url=TEST_CONFIG.base_url,
            credentials=TEST_CONFIG.credentials,
            retry_attempts=3,
            retry_delay=0.1,  # Быстрый retry для теста
            timeout=5.0
        )
        
        retry_harness = AuthenticationTestHarness(retry_config)
        
        # Успешная авторизация должна работать с retry
        with retry_harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            result = client.transport.request("GET", "/api/auth/")
            self.assertIn(result.get('status_code'), [200, 201])
        
        # Проверяем статистику retry
        stats = retry_harness.get_authentication_statistics()
        self.assertGreater(stats['total_attempts'], 0)
        self.assertGreater(stats['success_rate'], 0)
    
    def test_circuit_breaker_pattern(self):
        """Тест паттерна Circuit Breaker."""
        # Симулируем несколько неудачных попыток
        for _ in range(3):
            with self.assertRaises(Exception):
                with self.resilience.circuit_breaker():
                    raise NetworkError(500, "Test failure")
        
        # Circuit breaker должен быть открыт
        self.assertTrue(self.resilience.is_open)
        
        # Следующий запрос должен быть заблокирован
        with self.assertRaises(NetworkError) as ctx:
            with self.resilience.circuit_breaker():
                pass
        
        self.assertIn("Circuit breaker is open", str(ctx.exception))
    
    @require_network_connectivity
    @require_real_server
    def test_concurrent_authentication_attempts(self):
        """Тест параллельных попыток авторизации."""
        import threading
        import queue
        
        results = queue.Queue()
        errors = queue.Queue()
        
        def auth_worker():
            try:
                with self.harness.create_authenticated_client(
                    strategy=AuthStrategy.CREDENTIALS,
                    use_mock=False
                ) as client:
                    result = client.transport.request("GET", "/api/auth/")
                    results.put(result.get('status_code'))
            except Exception as e:
                errors.put(str(e))
        
        # Запускаем 3 параллельных авторизации
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=auth_worker)
            threads.append(thread)
            thread.start()
        
        # Ждем завершения
        for thread in threads:
            thread.join(timeout=30)
        
        # Проверяем результаты
        successful_results = []
        while not results.empty():
            successful_results.append(results.get())
        
        collected_errors = []
        while not errors.empty():
            collected_errors.append(errors.get())
        
        # Хотя бы одна авторизация должна быть успешной
        self.assertGreater(
            len(successful_results), 
            0, 
            f"Ни одна параллельная авторизация не удалась. Ошибки: {collected_errors}"
        )


class TestAuthenticationStatisticsAndDiagnostics(unittest.TestCase):
    """Тесты статистики и диагностики авторизации."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
    
    def test_authentication_statistics_collection(self):
        """Тест сбора статистики авторизации."""
        # Выполняем несколько авторизаций
        for strategy in [AuthStrategy.CREDENTIALS]:
            try:
                with self.harness.create_authenticated_client(
                    strategy=strategy,
                    use_mock=True  # Используем mock для быстроты
                ) as client:
                    # Простая проверка что клиент работает
                    self.assertIsNotNone(client)
            except Exception:
                pass  # Игнорируем ошибки для теста статистики
        
        # Проверяем что статистика собирается
        stats = self.harness.get_authentication_statistics()
        
        self.assertIn('total_attempts', stats)
        self.assertIn('successful', stats)
        self.assertIn('failed', stats)
        self.assertIn('success_rate', stats)
        self.assertIn('strategies_used', stats)
        
        self.assertGreater(stats['total_attempts'], 0)
    
    def test_statistics_reset(self):
        """Тест сброса статистики."""
        # Выполняем авторизацию
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=True
        ) as client:
            pass
        
        # Проверяем что есть статистика
        stats_before = self.harness.get_authentication_statistics()
        self.assertGreater(stats_before['total_attempts'], 0)
        
        # Сбрасываем статистику
        self.harness.reset_statistics()
        
        # Проверяем что статистика сброшена
        stats_after = self.harness.get_authentication_statistics()
        self.assertEqual(stats_after['message'], "No authentication attempts recorded")
    
    def test_error_details_extraction(self):
        """Тест извлечения деталей ошибок."""
        validator = DataValidationHelper()
        
        # Тестируем различные типы ошибок
        error_response_400 = {
            'status_code': 400,
            'json': {'error': 'Invalid request format'},
            'headers': {}
        }
        
        error_details = validator.extract_error_details(error_response_400)
        self.assertEqual(error_details, 'Invalid request format')
        
        # Тест ошибки без детального сообщения
        error_response_500 = {
            'status_code': 500,
            'json': {},
            'headers': {}
        }
        
        error_details = validator.extract_error_details(error_response_500)
        self.assertEqual(error_details, 'HTTP 500 error')
        
        # Тест успешного ответа
        success_response = {
            'status_code': 200,
            'json': {'data': 'success'},
            'headers': {}
        }
        
        error_details = validator.extract_error_details(success_response)
        self.assertIsNone(error_details)


if __name__ == '__main__':
    # Настройка детального логгирования для отладки
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("=" * 80)
    print("B3SDK Comprehensive Authentication Integration Tests")
    print("=" * 80)
    print(f"Test Environment: {TEST_CONFIG.base_url}")
    print(f"Username: {TEST_CONFIG.credentials.username}")
    print(f"Timeout: {TEST_CONFIG.timeout}s")
    print(f"Retry Attempts: {TEST_CONFIG.retry_attempts}")
    print("=" * 80)
    
    unittest.main(verbosity=2)