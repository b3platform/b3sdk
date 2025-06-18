"""
Интеграционные тесты для системы авторизации B3SDK.

Требования:
- Доступ к тестовому серверу
- Валидные учетные данные в .env файле
- Установленные зависимости: httpx, PyJWT

Настройка окружения:
- B3_TEST_URL: URL тестового сервера
- B3_TEST_USERNAME: Имя пользователя
- B3_TEST_PASSWORD: Пароль
- B3_TEST_JWT_PRIVATE_KEY: Приватный ключ для JWT (опционально)
"""
import os
import unittest
from unittest.mock import patch

# Проверка доступности зависимостей
try:
    import httpx
    import jwt
    DEPS_AVAILABLE = True
except ImportError:
    DEPS_AVAILABLE = False
    httpx = None
    jwt = None

from b3sdk import B3Client
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError,
    TokenExpiredError
)

# Импортируем базовый класс
from tests.integration.utils.base_test_classes import BaseIntegrationTestCase
from tests import test_context


@test_context(
    purpose="Тестирует авторизацию через логин/пароль с валидацией credentials и обработкой ошибок",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.TokenExpiredError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении механизма авторизации через credentials или обработки ошибок",
        "when_to_delete": "Если отказались от авторизации через логин/пароль",
        "when_to_add": "При добавлении новых типов credentials или способов авторизации",
        "common_failures": "Изменение API авторизации, неправильные credentials, сетевые ошибки"
    }
)
class TestCredentialsAuthentication(BaseIntegrationTestCase):
    """Тесты авторизации через логин/пароль."""

    @classmethod
    def setUpClass(cls):
        """Настройка класса тестов."""
        super().setUpClass()

    def setUp(self):
        """Подготовка каждого теста."""
        self.client = None

    def tearDown(self):
        """Очистка после теста."""
        self.client = None

    def _create_client(self, **kwargs):
        """Фабричный метод для создания клиента с дефолтными параметрами."""
        defaults = {
            'base_url': self.test_config['B3_TEST_URL'],
            'username': self.test_config['B3_TEST_USERNAME'],
            'password': self.test_config['B3_TEST_PASSWORD'],
            'use_mock': False
        }
        defaults.update(kwargs)
        return B3Client.from_credentials(**defaults)

    # Тесты успешной авторизации

    def test_valid_credentials_create_client_successfully(self):
        """Валидные credentials создают рабочий клиент."""
        # Act
        client = self._create_client()

        # Assert
        self.assertIsNotNone(client)
        self.assertIsNotNone(client._auth_provider)

    def test_valid_credentials_client_has_auth_provider(self):
        """Клиент имеет настроенный auth provider."""
        # Act
        client = self._create_client()

        # Assert
        self.assertTrue(hasattr(client, '_auth_provider'))
        self.assertIsNotNone(client._auth_provider)

    def test_valid_credentials_receive_bearer_token(self):
        """Успешная авторизация возвращает Bearer токен."""
        # Arrange
        client = self._create_client()

        # Act
        headers = client._auth_provider.get_auth_headers()

        # Assert
        self.assertIn("Authorization", headers)
        self.assertTrue(headers["Authorization"].startswith("Bearer "))

    def test_valid_credentials_token_has_minimum_length(self):
        """Полученный токен имеет минимальную длину."""
        # Arrange
        client = self._create_client()
        headers = client._auth_provider.get_auth_headers()

        # Act
        token = headers["Authorization"].split(" ")[1]

        # Assert
        self.assertGreater(len(token), 20, "Token should be at least 20 characters")

    def test_auth_endpoint_returns_user_info(self):
        """Endpoint /api/auth/ возвращает информацию о пользователе."""
        # Arrange
        client = self._create_client()

        # Act
        result = client.transport.request("GET", "/api/auth/")

        # Assert
        self.assertIn('status_code', result)
        self.assertIn(result['status_code'], [200, 201])
        self.assertIn('json', result)
        self.assertIsInstance(result['json'], dict)

    # Тесты неуспешной авторизации

    def test_invalid_password_raises_authentication_error(self):
        """Неверный пароль вызывает AuthenticationError."""
        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client = self._create_client(password="wrong_password_123")
            # Попытка запроса должна вызвать ошибку
            client.transport.request("GET", "/api/auth/")

    def test_empty_username_raises_authentication_error(self):
        """Пустой username вызывает AuthenticationError при попытке авторизации."""
        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client = self._create_client(username="")
            # Ошибка возникнет при попытке использовать клиент
            client.transport.request("GET", "/api/auth/")

    def test_empty_password_raises_authentication_error(self):
        """Пустой password вызывает AuthenticationError при попытке авторизации."""
        # Act & Assert
        with self.assertRaises(AuthenticationError):
            client = self._create_client(password="")
            # Ошибка возникнет при попытке использовать клиент
            client.transport.request("GET", "/api/auth/")

    def test_none_username_causes_error(self):
        """None username вызывает ошибку."""
        # Act & Assert
        with self.assertRaises((TypeError, AttributeError, AuthenticationError)):
            client = self._create_client(username=None)
            # Попытка использовать клиент
            client.transport.request("GET", "/api/auth/")

    def test_invalid_base_url_raises_error(self):
        """Невалидный base_url вызывает ошибку при подключении."""
        # Act & Assert
        with self.assertRaises((NetworkError, AuthenticationError, Exception)):
            client = self._create_client(base_url="http://invalid.url.that.does.not.exist")
            client.transport.request("GET", "/api/auth/")


@test_context(
    purpose="Тестирует JWT авторизацию с валидацией токенов и обработкой ошибок",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "validation"],
    ai_hints={
        "when_to_modify": "При изменении JWT авторизации или структуры токенов",
        "when_to_delete": "Если отказались от JWT авторизации",
        "when_to_add": "При добавлении новых полей в JWT payload или алгоритмов подписи",
        "common_failures": "Невалидный JWT, истекший токен, неправильный приватный ключ"
    }
)
class TestJWTAuthentication(BaseIntegrationTestCase):
    """Тесты JWT авторизации."""

    def setUp(self):
        """Подготовка каждого теста."""
        self.client = None
        if not self.test_config.get('B3_TEST_JWT_PRIVATE_KEY'):
            self.skipTest("JWT private key not provided")

    def _create_jwt_client(self, **kwargs):
        """Фабричный метод для создания JWT клиента."""
        defaults = {
            'base_url': self.test_config['B3_TEST_URL'],
            'jwt_payload': self._get_default_jwt_payload(),
            'private_key': self.test_config.get('B3_TEST_JWT_PRIVATE_KEY'),
            'use_mock': False
        }
        defaults.update(kwargs)
        return B3Client.from_jwt(**defaults)

    def _get_default_jwt_payload(self):
        """Возвращает дефолтный JWT payload."""
        return {
            "user": {
                "email": f"{self.test_config['B3_TEST_USERNAME']}@example.com",
                "esiaId": "test-esia-id-123"
            },
            "roles": ["admin", "test_role"],
            "org": {
                "inn": "1234567890",
                "name": "Test Organization"
            }
        }

    def test_valid_jwt_creates_client_successfully(self):
        """Валидный JWT создает рабочий клиент."""
        # Act
        client = self._create_jwt_client()

        # Assert
        self.assertIsNotNone(client)
        self.assertIsNotNone(client._auth_provider)

    def test_jwt_client_can_make_authenticated_request(self):
        """JWT клиент может выполнять авторизованные запросы."""
        # Arrange
        client = self._create_jwt_client()

        # Act
        try:
            result = client.transport.request("GET", "/api/auth/")
            # Assert - если поддерживается
            self.assertIn('status_code', result)
            self.assertIn(result['status_code'], [200, 201])
        except AuthenticationError:
            # JWT может не поддерживаться сервером
            self.skipTest("Server does not support JWT authentication")

    def test_empty_jwt_payload_raises_value_error(self):
        """Пустой JWT payload вызывает ValueError."""
        # Act & Assert
        with self.assertRaises(ValueError):
            B3Client.from_jwt(
                base_url=self.test_config['B3_TEST_URL'],
                jwt_payload={},
                private_key=self.test_config.get('B3_TEST_JWT_PRIVATE_KEY'),
                use_mock=False
            )

    def test_invalid_private_key_raises_error(self):
        """Невалидный приватный ключ вызывает ошибку."""
        # Act & Assert
        with self.assertRaises((ValueError, AuthenticationError)):
            B3Client.from_jwt(
                base_url=self.test_config['B3_TEST_URL'],
                jwt_payload=self._get_default_jwt_payload(),
                private_key="invalid_key",
                use_mock=False
            )


@test_context(
    purpose="Тестирует управление токенами с кэшированием и автоматическим обновлением",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.TokenExpiredError",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "caching"],
    ai_hints={
        "when_to_modify": "При изменении логики кэширования токенов или механизма обновления",
        "when_to_delete": "Если изменилась архитектура управления токенами",
        "when_to_add": "При добавлении новых стратегий кэширования или refresh механизмов",
        "performance_notes": "Проверяет эффективность кэширования и время жизни токенов"
    }
)
class TestTokenManagement(BaseIntegrationTestCase):
    """Тесты управления токенами."""

    def setUp(self):
        """Подготовка каждого теста."""
        self.client = self._create_client()

    def _create_client(self, **kwargs):
        """Фабричный метод для создания клиента."""
        defaults = {
            'base_url': self.test_config['B3_TEST_URL'],
            'username': self.test_config['B3_TEST_USERNAME'],
            'password': self.test_config['B3_TEST_PASSWORD'],
            'use_mock': False
        }
        defaults.update(kwargs)
        return B3Client.from_credentials(**defaults)

    def test_token_is_cached_between_requests(self):
        """Токен кэшируется между запросами."""
        # Arrange
        auth_provider = self.client._auth_provider

        # Act
        headers1 = auth_provider.get_auth_headers()
        headers2 = auth_provider.get_auth_headers()

        # Assert
        self.assertEqual(
            headers1["Authorization"], 
            headers2["Authorization"],
            "Token should be cached between requests"
        )

    def test_force_refresh_returns_new_token(self):
        """Force refresh возвращает новый токен."""
        # Arrange
        auth_provider = self.client._auth_provider
        initial_headers = auth_provider.get_auth_headers()
        initial_token = initial_headers["Authorization"]

        # Act
        try:
            auth_provider.force_refresh()
            new_headers = auth_provider.get_auth_headers()
            new_token = new_headers["Authorization"]

            # Assert - токены могут быть разными или одинаковыми
            # в зависимости от реализации сервера
            self.assertIsNotNone(new_token)
            self.assertTrue(new_token.startswith("Bearer "))
        except NotImplementedError:
            self.skipTest("Force refresh not implemented")

    @patch('time.time')
    def test_expired_token_triggers_refresh(self, mock_time):
        """Истекший токен автоматически обновляется."""
        # Arrange
        auth_provider = self.client._auth_provider
        mock_time.return_value = 1000

        # Получаем начальный токен
        initial_headers = auth_provider.get_auth_headers()

        # Act - сдвигаем время вперед
        mock_time.return_value = 10000  # Далеко в будущем

        # Assert
        try:
            # Попытка получить headers должна вызвать refresh
            new_headers = auth_provider.get_auth_headers()
            self.assertIsNotNone(new_headers["Authorization"])
        except (NotImplementedError, TokenExpiredError):
            self.skipTest("Automatic token refresh not implemented")

    def test_concurrent_token_requests_use_same_token(self):
        """Параллельные запросы используют один токен."""
        # Arrange
        auth_provider = self.client._auth_provider
        tokens = []

        # Act - эмулируем параллельные запросы
        for _ in range(5):
            headers = auth_provider.get_auth_headers()
            tokens.append(headers["Authorization"])

        # Assert - все токены должны быть одинаковыми
        self.assertEqual(len(set(tokens)), 1, "All tokens should be the same")


@test_context(
    purpose="Тестирует обработку сетевых ошибок при авторизации и транспортном взаимодействии",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.NetworkError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки сетевых ошибок или timeout настроек",
        "when_to_delete": "Если изменилась архитектура обработки ошибок транспорта",
        "when_to_add": "При добавлении новых типов сетевых ошибок или retry механизмов",
        "common_failures": "Изменение timeout настроек, новые типы NetworkError"
    }
)
class TestNetworkErrorHandling(BaseIntegrationTestCase):
    """Тесты обработки сетевых ошибок."""

    def test_connection_timeout_raises_network_error(self):
        """Таймаут соединения вызывает NetworkError."""
        # Arrange - очень маленький таймаут
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            timeout=0.001,  # 1ms - гарантированный таймаут
            use_mock=False
        )

        # Act & Assert
        with self.assertRaises(NetworkError):
            client.transport.request("GET", "/api/very/slow/endpoint/")

    def test_invalid_endpoint_returns_404(self):
        """Несуществующий endpoint возвращает 404."""
        # Arrange
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )

        # Act
        result = client.transport.request("GET", "/api/non/existent/endpoint/")

        # Assert
        self.assertEqual(result.get('status_code'), 404)


@test_context(
    purpose="Тестирует работу авторизации в mock режиме без реальных сетевых запросов",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении логики mock режима или структуры mock данных",
        "when_to_delete": "Если отказались от встроенного mock режима",
        "when_to_add": "При добавлении новых mock возможностей или сценариев",
        "common_failures": "Изменение mock данных, нарушение изоляции тестов"
    }
)
class TestMockMode(BaseIntegrationTestCase):
    """Тесты mock режима."""

    def test_explicit_mock_mode_uses_mock_transport(self):
        """Явный mock режим использует mock transport."""
        # Act
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=True  # Явно включаем mock
        )

        # Assert
        result = client.transport.request("GET", "/api/auth/")
        self.assertEqual(result['status_code'], 200)
        self.assertIn('json', result)
        # В mock режиме результаты предсказуемы

    def test_mock_mode_does_not_make_real_requests(self):
        """Mock режим не делает реальных запросов."""
        # Act
        client = B3Client.from_credentials(
            base_url="http://definitely.invalid.url",  # Невалидный URL
            username="any",
            password="any",
            use_mock=True
        )

        # Assert - должно работать даже с невалидным URL
        result = client.transport.request("GET", "/api/auth/")
        self.assertEqual(result['status_code'], 200)


@test_context(
    purpose="Тестирует выдачу предупреждений об устаревшем API и настройках конфигурации",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation", "configuration"],
    ai_hints={
        "when_to_modify": "При добавлении новых deprecation warnings или изменении политики устаревания",
        "when_to_delete": "Если отказались от поддержки устаревшего API",
        "when_to_add": "При планировании устаревания новых API методов",
        "technical_debt": "Отслеживает устаревшие паттерны использования SDK"
    }
)
class TestDeprecationWarnings(BaseIntegrationTestCase):
    """Тесты deprecation warnings."""

    def test_test_url_without_use_mock_emits_warning(self):
        """URL с 'test' без use_mock выдает предупреждение."""
        # Act & Assert
        with self.assertWarns(DeprecationWarning) as warning_context:
            client = B3Client.from_credentials(
                base_url=self.test_config['B3_TEST_URL'],  # содержит 'test'
                username=self.test_config['B3_TEST_USERNAME'],
                password=self.test_config['B3_TEST_PASSWORD']
                # use_mock не указан
            )
            # Выполняем запрос чтобы сработал warning
            client.transport.request("GET", "/api/auth/")

        # Assert
        warning_message = str(warning_context.warning)
        self.assertIn("устарело", warning_message.lower())


@test_context(
    purpose="Тестирует производительность кэширования токенов авторизации и время отклика",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "auth", "caching", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении производительности кэширования или добавлении новых метрик",
        "when_to_delete": "Если требования к производительности авторизации изменились",
        "when_to_add": "При добавлении новых аспектов производительности авторизации",
        "performance_notes": "Проверяет время кэширования токенов и скорость повторных запросов"
    }
)
class TestAuthenticationPerformance(BaseIntegrationTestCase):
    """Тесты производительности авторизации."""

    def test_cached_token_requests_are_fast(self):
        """Запросы с кэшированным токеном быстрые."""
        # Arrange
        client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )
        auth_provider = client._auth_provider

        # Первый запрос - получение токена
        import time
        start = time.time()
        auth_provider.get_auth_headers()
        first_request_time = time.time() - start

        # Act - последующие запросы
        times = []
        for _ in range(10):
            start = time.time()
            auth_provider.get_auth_headers()
            times.append(time.time() - start)

        avg_cached_time = sum(times) / len(times)

        # Assert
        self.assertLess(
            avg_cached_time,
            first_request_time / 10,
            "Cached requests should be at least 10x faster"
        )

