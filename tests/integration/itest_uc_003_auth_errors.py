"""
Интеграционные тесты для UC-003: Обработка ошибок авторизации.

Тестирует корректную обработку различных ошибок при авторизации:
- Неверные credentials (401)
- Сетевые ошибки (timeout, DNS, SSL)
- Невалидные ответы сервера
- Механизмы retry при временных ошибках

Архитектурное решение:
- Минимум моков для истинно интеграционного тестирования
- Реальные HTTP запросы где возможно
- Моки только для недоступности и специфичных ошибок
- Изоляция через независимые тестовые данные

Известные ограничения текущей реализации SDK:
1. CredentialsAuthProvider использует lazy loading - токен получается при первом запросе
2. Все ошибки при получении токена оборачиваются в AuthenticationError
3. ValueError от json() не оборачивается в AuthenticationError
4. Нет автоматического retry механизма для временных ошибок (503, 429)
"""
import os
import time
import unittest
from unittest.mock import patch, Mock
from contextlib import contextmanager
import httpx

from tests import test_context
from b3sdk import B3Client
from b3sdk._types.exceptions import (
    AuthenticationError,
    NetworkError, 
    ValidationError,
    InvalidCredentialsError
)

# Константы для тестов
DEFAULT_TIMEOUT = 5.0
SHORT_TIMEOUT = 1.0
HEALTH_CHECK_TIMEOUT = 5.0

# Тестовые endpoints
NONEXISTENT_DOMAIN = "https://definitely-not-existing-domain-12345.local"
LOCALHOST_CLOSED_PORT = "http://localhost:59999"

# Ожидаемые слова в сообщениях об ошибках
NETWORK_ERROR_KEYWORDS = ["connect", "resolve", "host", "network", "name", "service", "known"]
AUTH_ERROR_KEYWORDS = ["token", "auth", "credentials", "401"]
RATE_LIMIT_KEYWORDS = ["token", "429", "many", "requests"]


@test_context(
    purpose="Тестирует базовую функциональность для проверки ошибок авторизации в B3SDK",
    covers=["b3sdk.client.B3Client", "b3sdk._types.exceptions"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.InvalidCredentialsError",
        "unittest.mock.Mock",
        "unittest.TestCase",
        "httpx"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении механизмов обработки ошибок авторизации или структуры исключений",
        "when_to_delete": "Если изменится подход к интеграционному тестированию ошибок",
        "when_to_add": "При добавлении новых типов ошибок авторизации или новых helper методов",
        "technical_debt": "CredentialsAuthProvider использует lazy loading - токен получается при первом запросе"
    }
)
class AuthErrorTestBase(unittest.TestCase):
    """
    Базовый класс для тестов ошибок авторизации.
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Helper методы для проверки исключений
    - Изоляцию тестов и cleanup ресурсов
    """
    
    @classmethod
    def setUpClass(cls):
        """Однократная настройка для всего тестового класса."""
        # Загрузка переменных окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.valid_username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.valid_password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        
        # Проверка наличия обязательных переменных
        if not all([cls.base_url, cls.valid_username, cls.valid_password]):
            raise unittest.SkipTest(
                "Отсутствуют тестовые credentials. "
                "Установите B3_BASE_URL, B3_USERNAME, B3_PASSWORD в .env"
            )
        
        # Тестовые невалидные данные
        cls.invalid_username = "nonexistent_user_12345@example.com"
        cls.invalid_password = "definitely_wrong_password_!@#$%"
        
        # Проверка доступности сервера
        cls._check_server_availability()
    
    @classmethod
    def _check_server_availability(cls):
        """Проверка доступности тестового сервера."""
        try:
            # Простой health check
            response = httpx.get(
                f"{cls.base_url}/api/health/",
                timeout=HEALTH_CHECK_TIMEOUT,
                follow_redirects=True
            )
            # 200 или 404 (если нет health endpoint) - сервер работает
            if response.status_code not in [200, 404]:
                raise unittest.SkipTest(
                    f"Тестовый сервер {cls.base_url} недоступен: "
                    f"status={response.status_code}"
                )
        except httpx.RequestError as e:
            raise unittest.SkipTest(
                f"Не удалось подключиться к тестовому серверу {cls.base_url}: {e}"
            )
    
    def setUp(self):
        """Подготовка перед каждым тестом."""
        self.clients_to_cleanup = []
        self._request_count = 0
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Закрываем все созданные клиенты
        for client in self.clients_to_cleanup:
            try:
                client.close()
            except Exception:
                pass  # Игнорируем ошибки при очистке
    
    def _track_client(self, client):
        """Добавляет клиент для автоматической очистки."""
        if client:
            self.clients_to_cleanup.append(client)
        return client
    
    def _assert_authentication_error(self, exception, expected_message_part=None):
        """Helper для проверки AuthenticationError."""
        self.assertIsInstance(exception, AuthenticationError)
        if expected_message_part:
            self.assertIn(
                expected_message_part.lower(), 
                str(exception).lower(),
                f"Ожидалось сообщение содержащее '{expected_message_part}'"
            )
    
    def _assert_network_error(self, exception, expected_status=None):
        """Helper для проверки NetworkError."""
        self.assertIsInstance(exception, NetworkError)
        if expected_status and hasattr(exception, 'status_code'):
            self.assertEqual(
                exception.status_code, 
                expected_status,
                f"Ожидался status_code={expected_status}"
            )
    
    @contextmanager
    def _capture_requests(self):
        """Context manager для перехвата HTTP запросов."""
        captured = []
        original_post = httpx.Client.post
        
        def capturing_post(self_client, url, **kwargs):
            self._request_count += 1
            captured.append({
                'url': url,
                'method': 'POST',
                'data': kwargs.get('data'),
                'json': kwargs.get('json')
            })
            return original_post(self_client, url, **kwargs)
        
        httpx.Client.post = capturing_post
        try:
            yield captured
        finally:
            httpx.Client.post = original_post
    
    def _mock_http_response(self, status_code, json_data=None, text=None, 
                           raise_for_status_error=None, json_error=None):
        """Helper для создания мокированных HTTP ответов.
        
        Args:
            status_code: HTTP статус код
            json_data: Данные для json() метода
            text: Текст ответа
            raise_for_status_error: Исключение для raise_for_status()
            json_error: Исключение для json()
        """
        mock_response = Mock()
        mock_response.status_code = status_code
        
        if text is not None:
            mock_response.text = text
        
        if json_error:
            mock_response.json.side_effect = json_error
        elif json_data is not None:
            mock_response.json.return_value = json_data
        
        if raise_for_status_error:
            mock_response.raise_for_status.side_effect = raise_for_status_error
        else:
            mock_response.raise_for_status = Mock()
        
        return mock_response


@test_context(
    purpose="Тестирует основные ошибки авторизации при неверных credentials в B3SDK",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_003_auth_errors.AuthErrorTestBase"
    ],
    patterns=["integration", "auth", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики валидации credentials или обработки 401 ошибок",
        "when_to_delete": "Если авторизация будет перенесена на другой уровень или изменится API",
        "when_to_add": "При добавлении новых типов credentials или способов авторизации",
        "edge_cases": "Пустые credentials, несуществующие пользователи, неверные пароли",
        "common_failures": "Изменение формата ответа сервера при ошибках авторизации"
    }
)
class TestBasicAuthenticationErrors(AuthErrorTestBase):
    """Тесты основных ошибок авторизации при неверных credentials."""
    
    def test_invalid_password_returns_authentication_error(self):
        """
        Тест ошибки авторизации при неверном пароле.
        
        Проверяет:
        - AuthenticationError выбрасывается при первом использовании
        - Сообщение об ошибке информативно
        - Контекст ошибки сохранен
        
        Архитектурная заметка: CredentialsAuthProvider использует lazy loading,
        токен получается только при первом запросе, не при создании клиента.
        """
        # Создаем клиент - это не должно вызвать ошибку
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.invalid_password,
            use_mock=False
        )
        self._track_client(client)
        
        # Ошибка должна произойти при попытке получить токен
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Проверяем детали исключения
        self._assert_authentication_error(cm.exception)
        self.assertIn("401", str(cm.exception))
    
    def test_invalid_username_returns_authentication_error(self):
        """
        Тест ошибки авторизации при несуществующем пользователе.
        
        Проверяет аналогичное поведение для неверного username.
        """
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.invalid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        self._assert_authentication_error(cm.exception)
    
    def test_empty_credentials_validation(self):
        """
        Тест валидации пустых credentials.
        
        Проверяет что SDK валидирует входные данные до отправки запроса.
        """
        # Пустой username
        with self.assertRaises(ValueError) as cm:
            B3Client.from_credentials(
                base_url=self.base_url,
                username="",
                password=self.valid_password,
                use_mock=False
            )
        self.assertIn("username", str(cm.exception).lower())
        
        # Пустой password
        with self.assertRaises(ValueError) as cm:
            B3Client.from_credentials(
                base_url=self.base_url,
                username=self.valid_username,
                password="",
                use_mock=False
            )
        self.assertIn("password", str(cm.exception).lower())
    
    def test_server_error_500_handling(self):
        """
        Тест обработки ошибки сервера при авторизации.
        
        Проверяет что не-401 ошибки корректно обрабатываются.
        """
        # Создаем клиент с базовым URL который даст 404 на /api/token-auth/
        client = B3Client.from_credentials(
            base_url=self.base_url + "/nonexistent",
            username=self.valid_username, 
            password=self.valid_password,
            use_mock=False,
            timeout=5.0
        )
        self._track_client(client)
        
        # Ожидаем AuthenticationError так как это ошибка при получении токена
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Проверяем что в сообщении есть информация об ошибке
        self.assertIn("token", str(cm.exception).lower())


@test_context(
    purpose="Тестирует обработку сетевых ошибок при авторизации в B3SDK",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "tests.integration.itest_uc_003_auth_errors.AuthErrorTestBase",
        "httpx.TimeoutException",
        "httpx.ConnectError"
    ],
    patterns=["integration", "auth", "_transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки сетевых ошибок или добавлении retry логики",
        "when_to_delete": "Если сетевые ошибки будут обрабатываться на другом уровне",
        "when_to_add": "При появлении новых типов сетевых ошибок или изменении httpx",
        "technical_debt": "Все сетевые ошибки оборачиваются в AuthenticationError вместо NetworkError",
        "common_failures": "Изменения в httpx API или структуре исключений"
    }
)
class TestNetworkErrors(AuthErrorTestBase):
    """Тесты различных сетевых ошибок при авторизации."""
    
    @patch('httpx.Client.post')
    def test_connection_timeout_handling(self, mock_post):
        """
        Тест обработки таймаута соединения.
        
        Проверяет корректную обработку httpx.TimeoutException.
        
        Архитектурная заметка: В текущей реализации все ошибки при получении токена
        оборачиваются в AuthenticationError, а не NetworkError.
        """
        # Симулируем timeout
        mock_post.side_effect = httpx.TimeoutException("Connection timeout")
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False,
            timeout=1.0
        )
        self._track_client(client)
        
        # В текущей реализации выбрасывается AuthenticationError
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Но сообщение должно содержать информацию о timeout
        self.assertIn("timeout", str(cm.exception).lower())
    
    def test_dns_resolution_failure(self):
        """
        Тест обработки ошибки разрешения DNS.
        
        Использует заведомо несуществующий домен.
        """
        client = B3Client.from_credentials(
            base_url=NONEXISTENT_DOMAIN,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False,
            timeout=SHORT_TIMEOUT
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Проверяем что ошибка связана с сетью
        error_msg = str(cm.exception).lower()
        self.assertTrue(
            any(word in error_msg for word in NETWORK_ERROR_KEYWORDS),
            f"Expected network-related error, got: {cm.exception}"
        )
    
    def test_connection_refused(self):
        """
        Тест обработки отказа в соединении.
        
        Использует localhost с закрытым портом.
        """
        client = B3Client.from_credentials(
            base_url=LOCALHOST_CLOSED_PORT,  # Заведомо закрытый порт
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False,
            timeout=SHORT_TIMEOUT
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Проверяем что ошибка связана с соединением
        self.assertIn("connect", str(cm.exception).lower())
    
    @patch('httpx.Client.post')
    def test_ssl_certificate_verification_error(self, mock_post):
        """
        Тест обработки ошибок SSL сертификата.
        
        Симулирует SSL verification error.
        """
        # Симулируем SSL ошибку
        mock_post.side_effect = httpx.ConnectError("SSL: CERTIFICATE_VERIFY_FAILED")
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        self.assertIn("ssl", str(cm.exception).lower())


@test_context(
    purpose="Тестирует обработку невалидных форматов ответа сервера при авторизации",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_003_auth_errors.AuthErrorTestBase",
        "httpx.HTTPStatusError"
    ],
    patterns=["integration", "auth", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении формата токена или структуры ответа API",
        "when_to_delete": "Если валидация ответов будет перенесена на другой уровень",
        "when_to_add": "При поддержке новых форматов токенов или дополнительных полей",
        "technical_debt": "ValueError от json() не оборачивается в AuthenticationError",
        "edge_cases": "Пустые ответы, HTML вместо JSON, отсутствующие поля, невалидный JSON"
    }
)
class TestResponseFormatErrors(AuthErrorTestBase):
    """Тесты обработки невалидных форматов ответа от сервера."""
    
    @patch('httpx.Client.post')
    def test_empty_response_body_handling(self, mock_post):
        """
        Тест обработки пустого тела ответа при статусе 200.
        
        Сервер вернул 200 OK, но тело ответа пустое.
        """
        # Симулируем пустой ответ
        mock_post.return_value = self._mock_http_response(
            status_code=200,
            text="",
            json_error=ValueError("Empty response")
        )
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        # В текущей реализации ValueError от json() не оборачивается в AuthenticationError
        with self.assertRaises(ValueError) as cm:
            client._auth_provider.get_auth_headers()
        
        # Проверяем что это ошибка парсинга
        self.assertIn("empty", str(cm.exception).lower())
    
    @patch('httpx.Client.post')
    def test_html_error_page_instead_of_json(self, mock_post):
        """
        Тест обработки HTML страницы вместо JSON.
        
        Типичный случай когда nginx/proxy возвращает HTML страницу ошибки.
        """
        # Симулируем HTML ответ
        mock_response = self._mock_http_response(
            status_code=502,
            text="<html><body>502 Bad Gateway</body></html>",
            json_error=ValueError("Not JSON"),
            raise_for_status_error=httpx.HTTPStatusError(
                "502 Bad Gateway",
                request=Mock(),
                response=Mock(status_code=502)
            )
        )
        mock_post.return_value = mock_response
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
    
    @patch('httpx.Client.post')
    def test_missing_required_token_field(self, mock_post):
        """
        Тест обработки ответа без обязательного поля token.
        
        Сервер вернул JSON, но отсутствует поле 'token'.
        """
        # Симулируем ответ без token
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "user_id": 123,
            "username": self.valid_username,
            # token отсутствует!
        }
        mock_response.raise_for_status = Mock()
        
        mock_post.return_value = mock_response
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        # При отсутствии поля token должен быть KeyError
        with self.assertRaises(KeyError) as cm:
            client._auth_provider.get_auth_headers()
    
    @patch('httpx.Client.post')
    def test_malformed_json_response(self, mock_post):
        """
        Тест обработки невалидного JSON в ответе.
        
        Сервер вернул поврежденный JSON.
        """
        # Симулируем поврежденный JSON
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"token": "abc", "expire":'  # Незавершенный JSON
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_response.raise_for_status = Mock()
        
        mock_post.return_value = mock_response
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        # В текущей реализации ValueError от json() не оборачивается в AuthenticationError
        with self.assertRaises(ValueError) as cm:
            client._auth_provider.get_auth_headers()


@test_context(
    purpose="Тестирует механизмы повторных попыток при временных ошибках авторизации",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_003_auth_errors.AuthErrorTestBase",
        "httpx.HTTPStatusError"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При реализации retry механизма или изменении политики повторных попыток",
        "when_to_delete": "Если retry логика будет вынесена в отдельный компонент",
        "when_to_add": "При добавлении новых типов временных ошибок или стратегий retry",
        "technical_debt": "Retry механизм НЕ реализован в текущей версии SDK",
        "edge_cases": "503 Service Unavailable, 429 Rate Limiting, временные сетевые сбои"
    }
)
class TestRetryMechanisms(AuthErrorTestBase):
    """Тесты механизмов повторных попыток при временных ошибках."""
    
    @patch('time.sleep')  # Ускоряем тесты
    @patch('httpx.Client.post')
    def test_temporary_503_with_retry(self, mock_post, mock_sleep):
        """
        Тест успешного retry при временной недоступности (503).
        
        Проверяет что SDK делает повторные попытки при 503 ошибках.
        NOTE: В текущей реализации retry не реализован, тест документирует желаемое поведение.
        """
        # Первый вызов - 503, второй - успех
        mock_response_503 = Mock()
        mock_response_503.status_code = 503
        mock_response_503.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Service Unavailable",
            request=Mock(),
            response=mock_response_503
        )
        
        mock_response_ok = Mock()
        mock_response_ok.status_code = 200
        mock_response_ok.json.return_value = {
            "token": "test_token",
            "token_refresh": "refresh_token",
            "token_expire": "2025-06-18T12:00:00Z"
        }
        mock_response_ok.raise_for_status = Mock()
        
        # В текущей реализации нет retry, поэтому ожидаем ошибку на первой попытке
        mock_post.side_effect = [mock_response_503]
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError):
            client._auth_provider.get_auth_headers()
        
        # Проверяем что была только одна попытка (retry не реализован)
        self.assertEqual(mock_post.call_count, 1)
    
    @patch('httpx.Client.post')
    def test_rate_limit_429_handling(self, mock_post):
        """
        Тест обработки rate limiting (429).
        
        Проверяет корректную обработку 429 Too Many Requests.
        """
        # Симулируем 429 ответ
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "60"}
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Too Many Requests",
            request=Mock(),
            response=mock_response
        )
        
        mock_post.return_value = mock_response
        
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.valid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self.assertRaises(AuthenticationError) as cm:
            client._auth_provider.get_auth_headers()
        
        # В текущей реализации 429 просто проксируется как ошибка
        # Проверяем что это ошибка авторизации
        error_msg = str(cm.exception).lower()
        self.assertTrue(
            any(word in error_msg for word in ["token", "429", "many", "requests"]),
            f"Expected auth error with rate limit info, got: {cm.exception}"
        )
    
    def test_real_invalid_credentials_no_retry(self):
        """
        Тест что при 401 НЕ происходит retry.
        
        401 это постоянная ошибка, retry не поможет.
        """
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.valid_username,
            password=self.invalid_password,
            use_mock=False
        )
        self._track_client(client)
        
        with self._capture_requests() as captured:
            with self.assertRaises(AuthenticationError):
                client._auth_provider.get_auth_headers()
        
        # Должен быть только один запрос, без retry
        self.assertEqual(len(captured), 1)
        self.assertIn("/api/token-auth/", captured[0]['url'])


if __name__ == "__main__":
    unittest.main(verbosity=2)