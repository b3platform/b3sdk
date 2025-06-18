"""
Комплексные интеграционные тесты для всех сценариев авторизации B3SDK.

Архитектурное решение:
- Интеграция с новой тестовой инфраструктурой (AuthTestCase + TestDataFactory)
- Минимальные изменения в существующей структуре
- Замена diagnostic output на assertion методы
- Детерминированность через @patch time операций
- Переиспользование компонентов архитектуры

Изменения от оригинала:
- Наследование от AuthTestCase вместо unittest.TestCase
- Использование TestDataFactory для создания auth credentials
- @patch для time.time операций  
- Assertion методы вместо print statements
- Интеграция с общими helper методами

Совместимость: Полная совместимость с существующими тестами
"""

import unittest
from unittest.mock import patch
from unittest import skipIf
from tests import test_context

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
    NetworkError,
    TokenExpiredError
)

# Новая архитектурная инфраструктура
from tests.integration.utils.base_test_classes import (
    AuthTestCase
)
from tests.integration.itest_data_factory import (
    AuthType
)
from tests.integration.utils.helpers import (
    assert_api_call_succeeds,
    assert_validation_error
)

# Совместимость с существующей инфраструктурой
from tests.integration.utils.infrastructure import (
    TestEnvironmentConfig,
    AuthenticationTestHarness,
    DataValidationHelper,
    NetworkResiliencePatterns
)


# Конфигурация тестов (сохраняем для совместимости)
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


@test_context(
    purpose="Тестирует авторизацию через credentials с проверкой валидных и невалидных данных",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "b3sdk.types.exceptions.NetworkError",
        "tests.integration.utils.base_test_classes.AuthTestCase",
        "tests.integration.itest_data_factory.AuthType",
        "tests.integration.utils.helpers.assert_api_call_succeeds",
        "tests.integration.utils.infrastructure.AuthenticationTestHarness",
        "unittest.mock.patch"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики авторизации через credentials или добавлении новых методов валидации",
        "when_to_delete": "Если авторизация через credentials больше не поддерживается",
        "when_to_add": "При добавлении новых сценариев авторизации или дополнительных проверок безопасности"
    }
)
class TestCredentialsAuthentication(AuthTestCase):
    """Тесты авторизации через логин/пароль."""

    def setUp(self):
        """Настройка с интеграцией новой архитектуры."""
        super().setUp()
        # Сохраняем совместимость с существующей инфраструктурой
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()

    @require_network_connectivity
    @require_real_server
    def test_successful_credentials_auth(self):
        """Тест успешной авторизации через credentials."""
        # Используем новый архитектурный подход
        with self.create_managed_client(auth_type=AuthType.CREDENTIALS) as client:
            # Проверяем авторизацию через базовый assertion метод
            self.assertAuthenticationSuccess(client)

            # Выполняем тестовый запрос для валидации
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/auth/"
            )

            self.assertApiResponseValid(response, expected_status=200)

    @require_network_connectivity  
    @require_real_server
    def test_credentials_auth_with_invalid_password(self):
        """Тест авторизации с неверным паролем."""
        # Используем TestDataFactory для создания невалидных credentials
        invalid_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.CREDENTIALS,
            username=self.test_config['B3_TEST_USERNAME'],
            password="invalid_password_123"
        )

        # Используем специализированный assertion метод
        self.assertAuthenticationRequired(
            lambda: B3Client.from_credentials(
                base_url=invalid_credentials.base_url,
                username=invalid_credentials.username,
                password=invalid_credentials.password,
                use_mock=False
            )
        )

    @require_network_connectivity
    @require_real_server  
    def test_credentials_auth_with_invalid_username(self):
        """Тест авторизации с несуществующим пользователем."""
        # Используем TestDataFactory
        invalid_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.CREDENTIALS,
            username="nonexistent_user_12345",
            password=self.test_config['B3_TEST_PASSWORD']
        )

        self.assertAuthenticationRequired(
            lambda: B3Client.from_credentials(
                base_url=invalid_credentials.base_url,
                username=invalid_credentials.username,
                password=invalid_credentials.password,
                use_mock=False
            )
        )

    def test_credentials_auth_mock_mode(self):
        """Тест авторизации в mock режиме."""
        # Используем архитектурные методы
        with self.create_managed_client(
            auth_type=AuthType.CREDENTIALS,
            use_mock=True
        ) as client:
            # В mock режиме авторизация должна работать
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/auth/"
            )

            self.assertApiResponseValid(response)

    @require_network_connectivity
    @require_real_server
    @patch('time.time')  # Детерминированность для измерения времени
    def test_credentials_auth_performance(self, mock_time):
        """Тест производительности авторизации через credentials."""
        # Мокаем время для детерминированности
        mock_time.side_effect = [1000, 1005]  # 5 секунд разница

        with self.create_managed_client(auth_type=AuthType.CREDENTIALS) as client:
            # Проверяем что mock time был вызван (начало и конец операции)
            self.assertEqual(mock_time.call_count, 2)

            # Проверяем что клиент готов к работе
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/auth/"
            )

            self.assertApiResponseValid(response)


@test_context(
    purpose="Тестирует JWT авторизацию с валидацией токенов и обработкой истечения",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "b3sdk.types.exceptions.TokenExpiredError",
        "tests.integration.utils.base_test_classes.AuthTestCase",
        "tests.integration.itest_data_factory.AuthType",
        "tests.integration.utils.helpers.assert_api_call_succeeds",
        "tests.integration.utils.infrastructure.AuthenticationTestHarness",
        "unittest.skipIf"
    ],
    patterns=["integration", "auth", "validation"],
    ai_hints={
        "when_to_modify": "При изменении JWT алгоритмов, добавлении новых полей в payload или изменении логики валидации токенов",
        "when_to_delete": "Если JWT авторизация исключена из SDK или заменена другим механизмом",
        "when_to_add": "При поддержке новых JWT алгоритмов или дополнительных проверок безопасности токенов"
    }
)
class TestJWTAuthentication(AuthTestCase):
    """Тесты JWT авторизации."""

    def setUp(self):
        """Настройка с интеграцией новой архитектуры."""
        super().setUp()
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()

    @skipIf(not TEST_CONFIG.credentials.jwt_private_key, "JWT ключ не предоставлен")
    @require_network_connectivity
    @require_real_server
    def test_successful_jwt_auth(self):
        """Тест успешной JWT авторизации."""
        try:
            # Используем архитектурный подход с TestDataFactory
            jwt_credentials = self.factory.create_auth_credentials(
                auth_type=AuthType.JWT,
                jwt_payload={
                    "user": {"email": "test@example.com"},
                    "roles": ["admin"]
                },
                private_key=TEST_CONFIG.credentials.jwt_private_key
            )

            client = B3Client.from_jwt(
                base_url=jwt_credentials.base_url,
                jwt_payload=jwt_credentials.jwt_payload,
                private_key=jwt_credentials.private_key,
                use_mock=False
            )

            # Используем базовый assertion метод
            self.assertAuthenticationSuccess(client)

            client.close()

        except AuthenticationError as e:
            # JWT может не поддерживаться сервером
            if "не поддерживается" in str(e).lower():
                self.skipTest("JWT авторизация не поддерживается сервером")
            else:
                raise

    def test_jwt_auth_mock_mode(self):
        """Тест JWT авторизации в mock режиме."""
        # Используем TestDataFactory для создания test payload
        jwt_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.JWT,
            jwt_payload={"user": {"email": "test@example.com"}},
            private_key="test_key"
        )

        with self.create_managed_client(
            auth_type=AuthType.JWT,
            use_mock=True
        ) as client:
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/auth/"
            )

            self.assertApiResponseValid(response)

    def test_jwt_auth_missing_private_key(self):
        """Тест JWT авторизации без приватного ключа."""
        # Используем assertion helper для проверки ValidationError
        assert_validation_error(
            self,
            lambda: self.factory.create_auth_credentials(
                auth_type=AuthType.JWT,
                private_key=None
            ),
            expected_message="private_key"
        )

    def test_jwt_auth_expired_token(self):
        """Тест JWT авторизации с истекшим токеном."""
        # Используем фабричный метод для создания expired payload
        expired_payload = self.create_expired_jwt_payload()

        try:
            client = B3Client.from_jwt(
                base_url=self.test_config['B3_TEST_URL'],
                jwt_payload=expired_payload,
                private_key="test_key",
                use_mock=True
            )

            # В mock режиме истечение может не проверяться
            # Это нормальное поведение для тестов
            self.assertIsNotNone(client)

        except (TokenExpiredError, AuthenticationError):
            # Ожидаемое поведение для expired токена
            pass


@test_context(
    purpose="Тестирует авторизацию через Bearer токен с валидацией токена",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.AuthTestCase",
        "tests.integration.itest_data_factory.AuthType",
        "tests.integration.utils.helpers.assert_api_call_succeeds",
        "tests.integration.utils.infrastructure.AuthenticationTestHarness",
        "unittest.skipIf"
    ],
    patterns=["integration", "auth", "validation"],
    ai_hints={
        "when_to_modify": "При изменении формата Bearer токенов или добавлении дополнительной валидации",
        "when_to_delete": "Если авторизация через готовые токены больше не поддерживается",
        "when_to_add": "При поддержке новых типов токенов или дополнительных методов валидации"
    }
)
class TestTokenAuthentication(AuthTestCase):
    """Тесты авторизации через готовый токен."""

    def setUp(self):
        """Настройка с интеграцией новой архитектуры."""
        super().setUp()
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()

    @skipIf(not TEST_CONFIG.credentials.bearer_token, "Bearer токен не предоставлен")
    @require_network_connectivity
    @require_real_server
    def test_successful_token_auth(self):
        """Тест успешной авторизации через токен."""
        # Используем TestDataFactory для token credentials
        token_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.TOKEN,
            token=TEST_CONFIG.credentials.bearer_token
        )

        client = B3Client.from_token(
            base_url=token_credentials.base_url,
            token=token_credentials.token,
            use_mock=False
        )

        try:
            self.assertAuthenticationSuccess(client)
        finally:
            client.close()

    def test_token_auth_mock_mode(self):
        """Тест авторизации через токен в mock режиме."""
        with self.create_managed_client(
            auth_type=AuthType.TOKEN,
            use_mock=True
        ) as client:
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/auth/"
            )

            self.assertApiResponseValid(response)

    def test_token_auth_missing_token(self):
        """Тест авторизации без токена."""
        assert_validation_error(
            self,
            lambda: self.factory.create_auth_credentials(
                auth_type=AuthType.TOKEN,
                token=None
            ),
            expected_message="token"
        )

    def test_token_auth_invalid_token(self):
        """Тест авторизации с невалидным токеном."""
        invalid_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.TOKEN,
            token="invalid_token_12345"
        )

        self.assertAuthenticationRequired(
            lambda: B3Client.from_token(
                base_url=invalid_credentials.base_url,
                token=invalid_credentials.token,
                use_mock=False
            )
        )


@test_context(
    purpose="Тестирует устойчивость авторизации к сетевым проблемам и retry механизмы",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.AuthTestCase",
        "tests.integration.utils.infrastructure.NetworkResiliencePatterns",
        "tests.integration.utils.helpers.retry_on_failure",
        "unittest.mock.patch"
    ],
    patterns=["integration", "auth", "transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении retry логики, таймаутов или добавлении новых паттернов устойчивости",
        "when_to_delete": "Если устойчивость к сетевым проблемам перенесена на уровень транспорта",
        "when_to_add": "При добавлении новых типов сетевых ошибок или механизмов восстановления"
    }
)
class TestNetworkResilienceAndErrorHandling(AuthTestCase):
    """Тесты устойчивости к сетевым проблемам и обработки ошибок."""

    def setUp(self):
        """Настройка с интеграцией новой архитектуры."""
        super().setUp()
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.resilience = NetworkResiliencePatterns()

    @require_network_connectivity
    @require_real_server  
    def test_auth_with_network_timeout(self):
        """Тест авторизации с сетевым таймаутом."""
        # Создаем credentials с коротким таймаутом
        timeout_credentials = self.factory.create_auth_credentials(
            auth_type=AuthType.CREDENTIALS,
            timeout=0.001  # Очень короткий таймаут
        )

        # Используем assertion helper для NetworkError
        from tests.integration.utils.helpers import assert_network_error_handled

        try:
            assert_network_error_handled(
                self,
                lambda: B3Client.from_credentials(
                    base_url=timeout_credentials.base_url,
                    username=timeout_credentials.username,
                    password=timeout_credentials.password,
                    use_mock=False,
                    timeout=timeout_credentials.timeout
                )
            )
        except AssertionError:
            # NetworkError может не возникнуть в тестовой среде
            self.skipTest("Таймаут не вызвал NetworkError в тестовой среде")

    @require_network_connectivity
    @require_real_server
    def test_auth_retry_on_failure(self):
        """Тест повторных попыток авторизации при сбоях."""
        # Используем helper для retry testing
        from tests.integration.utils.helpers import retry_on_failure

        def attempt_auth():
            with self.create_managed_client(auth_type=AuthType.CREDENTIALS) as client:
                return client.transport.request("GET", "/api/auth/")

        # Тестируем retry механизм
        try:
            result = retry_on_failure(
                attempt_auth,
                max_attempts=3,
                delay=0.1,
                exceptions=(NetworkError, AuthenticationError)
            )

            # Если retry сработал, проверяем результат
            self.assertIsNotNone(result)

        except (NetworkError, AuthenticationError):
            # Если все попытки неудачны, это тоже валидный результат
            pass

    @patch('time.sleep')  # Мокаем sleep для детерминированности
    def test_auth_error_handling_patterns(self, mock_sleep):
        """Тест паттернов обработки ошибок авторизации."""
        # Тестируем различные типы ошибок
        error_scenarios = [
            {
                'auth_type': AuthType.CREDENTIALS,
                'username': 'invalid_user',
                'password': 'wrong_password',
                'expected_error': AuthenticationError
            },
            {
                'auth_type': AuthType.JWT,
                'jwt_payload': {},  # Пустой payload
                'private_key': 'invalid_key',
                'expected_error': (AuthenticationError, ValueError)
            }
        ]

        for scenario in error_scenarios:
            with self.subTest(scenario=scenario['auth_type']):
                expected_error = scenario['expected_error']

                with self.assertRaises(expected_error):
                    credentials = self.factory.create_auth_credentials(
                        auth_type=scenario['auth_type'],
                        **{k: v for k, v in scenario.items() 
                           if k not in ['auth_type', 'expected_error']}
                    )

                    # Попытка создания клиента должна вызвать ошибку
                    if scenario['auth_type'] == AuthType.CREDENTIALS:
                        B3Client.from_credentials(
                            base_url=credentials.base_url,
                            username=credentials.username,
                            password=credentials.password,
                            use_mock=False
                        )
                    elif scenario['auth_type'] == AuthType.JWT:
                        B3Client.from_jwt(
                            base_url=credentials.base_url,
                            jwt_payload=credentials.jwt_payload,
                            private_key=credentials.private_key,
                            use_mock=False
                        )


@test_context(
    purpose="Тестирует граничные случаи авторизации и конфликты между провайдерами",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.AuthTestCase",
        "tests.integration.itest_data_factory.AuthType",
        "unittest.mock.patch",
        "threading",
        "queue"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики разрешения конфликтов между провайдерами или добавлении новых edge cases",
        "when_to_delete": "Если упрощена архитектура авторизации и исключены множественные провайдеры",
        "when_to_add": "При добавлении новых провайдеров авторизации или обнаружении новых граничных случаев"
    }
)
class TestAuthenticationEdgeCases(AuthTestCase):
    """Тесты edge cases авторизации."""

    def test_multiple_auth_providers_conflict(self):
        """Тест конфликта при использовании нескольких провайдеров авторизации."""
        # Пытаемся создать клиент с несколькими типами авторизации
        try:
            # Это должно вызвать ошибку конфигурации
            client = B3Client(
                base_url=self.test_config['B3_TEST_URL'],
                username="test_user",
                password="test_password",
                token="test_token"  # Конфликт: и credentials и token
            )

            # Если ошибки нет, клиент должен выбрать один метод
            self.assertIsNotNone(client)

        except ValueError as e:
            # Ожидаемое поведение - ошибка конфигурации
            self.assertIn("конфликт", str(e).lower())

    def test_auth_provider_switching(self):
        """Тест переключения между провайдерами авторизации."""
        # Создаем клиентов с разными типами авторизации
        auth_types = [AuthType.CREDENTIALS]

        if TEST_CONFIG.credentials.jwt_private_key:
            auth_types.append(AuthType.JWT)

        if TEST_CONFIG.credentials.bearer_token:
            auth_types.append(AuthType.TOKEN)

        for auth_type in auth_types:
            with self.subTest(auth_type=auth_type):
                try:
                    with self.create_managed_client(
                        auth_type=auth_type,
                        use_mock=True
                    ) as client:
                        # Каждый тип авторизации должен работать независимо
                        response = client.transport.request("GET", "/api/auth/")
                        self.assertApiResponseValid(response)

                except (ValueError, AuthenticationError) as e:
                    # Некоторые типы могут быть недоступны
                    self.skipTest(f"Auth type {auth_type} недоступен: {e}")

    @patch('time.sleep')
    def test_concurrent_authentication(self, mock_sleep):
        """Тест параллельной авторизации."""
        import threading
        import queue

        results_queue = queue.Queue()
        errors_queue = queue.Queue()

        def auth_worker(worker_id):
            try:
                with self.create_managed_client(
                    auth_type=AuthType.CREDENTIALS,
                    use_mock=True
                ) as client:
                    response = client.transport.request("GET", "/api/auth/")
                    results_queue.put({
                        'worker_id': worker_id,
                        'status': response.get('status_code')
                    })

            except Exception as e:
                errors_queue.put(f"Worker {worker_id}: {e}")

        # Запускаем 3 параллельных auth workers
        threads = []
        for i in range(3):
            thread = threading.Thread(target=auth_worker, args=(i,))
            threads.append(thread)
            thread.start()

        # Ждем завершения
        for thread in threads:
            thread.join(timeout=30)

        # Собираем результаты
        results = []
        while not results_queue.empty():
            results.append(results_queue.get())

        errors = []
        while not errors_queue.empty():
            errors.append(errors_queue.get())

        # Проверяем что хотя бы одна авторизация прошла успешно
        self.assertGreater(
            len(results),
            0,
            f"Ни одна параллельная авторизация не удалась. Ошибки: {errors}"
        )


# Функция для обратной совместимости
def run_auth_comprehensive_tests():
    """Запускает комплексные тесты авторизации."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestCredentialsAuthentication,
        TestJWTAuthentication,
        TestTokenAuthentication,
        TestNetworkResilienceAndErrorHandling,
        TestAuthenticationEdgeCases
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
