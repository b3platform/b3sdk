"""
Тесты для системы авторизации B3SDK.

Архитектурное решение:
- TDD подход - тесты пишутся до кода
- Покрытие всех auth providers
- Проверка интеграции с B3Client
- Валидация обратной совместимости
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta, timezone
import json
import base64

# Импорт декоратора для аннотирования тестов
from tests import test_context

# Импорты будущих классов (пока не существуют)
# from b3sdk import B3Client
# from b3sdk._transport.auth.base import AuthProvider
# from b3sdk._transport.auth.token import TokenAuthProvider
# from b3sdk._transport.auth.credentials import CredentialsAuthProvider
# from b3sdk._transport.auth.jwt import JWTAuthProvider
# from b3sdk._transport.authenticated import AuthenticatedTransport
# from b3sdk._types.exceptions import AuthenticationError, TokenExpiredError, InvalidCredentialsError, JWTError


@test_context(
    purpose="Тестирует базовый интерфейс AuthProvider для определения обязательных методов авторизации",
    covers=["b3sdk._transport.auth.base.AuthProvider"],
    depends_on=[
        "b3sdk._transport.auth.base.AuthProvider",
        "unittest.TestCase"
    ],
    patterns=["unit", "auth", "validation"],
    ai_hints={
        "when_to_modify": "При изменении базового интерфейса AuthProvider или добавлении новых обязательных методов",
        "when_to_delete": "Если AuthProvider интерфейс удален или полностью изменен",
        "when_to_add": "При добавлении новых методов в базовый интерфейс авторизации",
        "edge_cases": "Проверка наличия всех обязательных методов в интерфейсе"
    }
)
class TestAuthProviderInterface(unittest.TestCase):
    """Тесты для базового интерфейса AuthProvider."""
    
    def test_auth_provider_interface_methods(self):
        """AuthProvider должен определять необходимые методы."""
        # Arrange
        from b3sdk._transport.auth.base import AuthProvider
        
        # Assert - проверяем что интерфейс определяет нужные методы
        self.assertTrue(hasattr(AuthProvider, 'get_auth_headers'))
        self.assertTrue(hasattr(AuthProvider, 'refresh_if_needed'))
        self.assertTrue(hasattr(AuthProvider, 'force_refresh'))


@test_context(
    purpose="Тестирует TokenAuthProvider для авторизации готовыми Bearer токенами",
    covers=["b3sdk._transport.auth.token.TokenAuthProvider"],
    depends_on=[
        "b3sdk._transport.auth.token.TokenAuthProvider",
        "unittest.TestCase"
    ],
    patterns=["unit", "auth", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки статических токенов или валидации",
        "when_to_delete": "Если TokenAuthProvider заменен другой реализацией",
        "when_to_add": "При добавлении новых методов валидации токенов",
        "common_failures": "Пустые токены, некорректные форматы токенов"
    }
)
class TestTokenAuthProvider(unittest.TestCase):
    """Тесты для TokenAuthProvider - готовый Bearer токен."""
    
    def test_init_with_valid_token(self):
        """TokenAuthProvider должен принимать валидный токен."""
        # Arrange
        from b3sdk._transport.auth.token import TokenAuthProvider
        token = "valid_token_123"
        
        # Act
        provider = TokenAuthProvider(token)
        
        # Assert
        self.assertIsNotNone(provider)
    
    def test_init_with_empty_token_raises_error(self):
        """TokenAuthProvider должен отклонять пустой токен."""
        # Arrange
        from b3sdk._transport.auth.token import TokenAuthProvider
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            TokenAuthProvider("")
        
        self.assertIn("токен не может быть пустым", str(ctx.exception).lower())
    
    def test_get_auth_headers_returns_bearer_token(self):
        """get_auth_headers должен возвращать заголовок Authorization."""
        # Arrange
        from b3sdk._transport.auth.token import TokenAuthProvider
        token = "test_token_456"
        provider = TokenAuthProvider(token)
        
        # Act
        headers = provider.get_auth_headers()
        
        # Assert
        self.assertEqual(headers, {"Authorization": "Bearer test_token_456"})
    
    def test_refresh_if_needed_does_nothing(self):
        """refresh_if_needed не должен ничего делать для статического токена."""
        # Arrange
        from b3sdk._transport.auth.token import TokenAuthProvider
        provider = TokenAuthProvider("static_token")
        
        # Act & Assert - не должно быть исключений
        provider.refresh_if_needed()
    
    def test_force_refresh_raises_not_implemented(self):
        """force_refresh должен выбрасывать NotImplementedError."""
        # Arrange
        from b3sdk._transport.auth.token import TokenAuthProvider
        provider = TokenAuthProvider("static_token")
        
        # Act & Assert
        with self.assertRaises(NotImplementedError) as ctx:
            provider.force_refresh()
        
        self.assertIn("готовый токен не может быть обновлен", str(ctx.exception).lower())


@test_context(
    purpose="Тестирует CredentialsAuthProvider для авторизации через логин/пароль с получением токенов",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "unittest.mock.patch",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["unit", "auth", "_transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении API авторизации, логики refresh токенов или обработки ошибок HTTP",
        "when_to_delete": "Если CredentialsAuthProvider заменен другим механизмом авторизации",
        "when_to_add": "При поддержке новых endpoints авторизации или типов токенов",
        "common_failures": "Сетевые ошибки, невалидные credentials, истекшие refresh токены"
    }
)
class TestCredentialsAuthProvider(unittest.TestCase):
    """Тесты для CredentialsAuthProvider - логин/пароль."""
    
    @patch('httpx.Client')
    def test_init_with_credentials(self, mock_client_class):
        """CredentialsAuthProvider должен принимать логин и пароль."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        # Act
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="user@example.com",
            password="password123"
        )
        
        # Assert
        self.assertIsNotNone(provider)
        self.assertEqual(provider._base_url, "https://api.big3.ru")
        self.assertEqual(provider._username, "user@example.com")
        self.assertEqual(provider._password, "password123")
    
    @patch('httpx.Client')
    def test_get_auth_headers_obtains_token_on_first_call(self, mock_client_class):
        """get_auth_headers должен получить токен при первом вызове."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock успешный ответ от /api/token-auth/
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "token": "obtained_token_789",
            "token_refresh": "refresh_token_123",
            "token_expire": "2024-01-01T12:00:00Z"
        }
        mock_response.raise_for_status = MagicMock()
        mock_client.post.return_value = mock_response
        
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="user@example.com",
            password="password123"
        )
        
        # Act
        headers = provider.get_auth_headers()
        
        # Assert
        self.assertEqual(headers, {"Authorization": "Bearer obtained_token_789"})
        mock_client.post.assert_called_once_with(
            "https://api.big3.ru/api/token-auth/",
            json={
                "username": "user@example.com",
                "password": "password123"
            }
        )
    
    @patch('httpx.Client')
    @patch('time.time')
    def test_refresh_if_needed_refreshes_expiring_token(self, mock_time, mock_client_class):
        """refresh_if_needed должен обновлять истекающий токен."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="user@example.com",
            password="password123"
        )
        
        # Установим текущий токен и время истечения
        provider._current_token = "old_token"
        provider._refresh_token = "refresh_token"
        provider._token_expires_at = 1000.0  # Время истечения
        
        # Mock текущее время близко к истечению
        mock_time.return_value = 800.0  # За 200 секунд до истечения (< 300)
        
        # Mock успешный refresh
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "token": "new_token_456",
            "token_refresh": "new_refresh_token"
        }
        mock_response.raise_for_status = MagicMock()
        mock_client.post.return_value = mock_response
        
        # Act
        provider.refresh_if_needed()
        
        # Assert
        self.assertEqual(provider._current_token, "new_token_456")
        self.assertEqual(provider._refresh_token, "new_refresh_token")
    
    @patch('httpx.Client')
    def test_force_refresh_with_error_gets_new_token(self, mock_client_class):
        """force_refresh должен получить новый токен если refresh не работает."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        import httpx
        
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="user@example.com",
            password="password123"
        )
        
        provider._current_token = "expired_token"
        provider._refresh_token = "invalid_refresh"
        
        # Mock неудачный refresh, но успешный новый токен
        mock_client.post.side_effect = [
            httpx.HTTPError("Refresh failed"),  # Первый вызов - refresh
            MagicMock(  # Второй вызов - новый токен
                json=MagicMock(return_value={
                    "token": "brand_new_token",
                    "token_refresh": "brand_new_refresh"
                }),
                raise_for_status=MagicMock()
            )
        ]
        
        # Act
        provider.force_refresh()
        
        # Assert
        self.assertEqual(provider._current_token, "brand_new_token")
        self.assertEqual(mock_client.post.call_count, 2)
    
    def test_credentials_provider_with_mock_http_client(self):
        """CredentialsAuthProvider должен использовать переданный mock http клиент."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        # Создаем mock HTTP клиент
        mock_http_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "token": "mock_token_123",
            "token_refresh": "mock_refresh_456",
            "token_expire": "2024-01-01T12:00:00Z"
        }
        mock_response.raise_for_status = MagicMock()
        mock_http_client.post.return_value = mock_response
        
        # Act - создаем provider с mock клиентом
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="test@example.com",
            password="password",
            http_client=mock_http_client  # Передаем mock клиент
        )
        
        # Получаем заголовки, что должно вызвать авторизацию
        headers = provider.get_auth_headers()
        
        # Assert
        self.assertEqual(headers, {"Authorization": "Bearer mock_token_123"})
        mock_http_client.post.assert_called_once_with(
            "https://api.big3.ru/api/token-auth/",
            json={
                "username": "test@example.com",
                "password": "password"
            }
        )
    
    def test_credentials_provider_creates_default_client_when_none_provided(self):
        """CredentialsAuthProvider должен создавать httpx.Client по умолчанию."""
        # Arrange
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        # Act - создаем provider без http_client
        provider = CredentialsAuthProvider(
            base_url="https://api.big3.ru",
            username="test@example.com",
            password="password"
        )
        
        # Assert - проверяем что создался дефолтный клиент
        self.assertIsNotNone(provider._http_client)
        # Проверяем что это httpx.Client (или его mock)
        self.assertTrue(hasattr(provider._http_client, 'post'))


@test_context(
    purpose="Тестирует JWTAuthProvider для авторизации через JWT токены с обменом на системные токены",
    covers=["b3sdk._transport.auth.jwt.JWTAuthProvider"],
    depends_on=[
        "b3sdk._transport.auth.jwt.JWTAuthProvider",
        "unittest.mock.patch",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["unit", "auth", "_transport", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении JWT payload структуры, алгоритмов подписи или API обмена токенов",
        "when_to_delete": "Если JWT авторизация заменена другим механизмом",
        "when_to_add": "При поддержке новых JWT алгоритмов или полей payload",
        "common_failures": "Невалидный JWT payload, ошибки подписи, сетевые ошибки при обмене токенов"
    }
)
class TestJWTAuthProvider(unittest.TestCase):
    """Тесты для JWTAuthProvider - JWT сквозная авторизация."""
    
    @patch('httpx.Client')
    def test_init_with_valid_payload(self, mock_client_class):
        """JWTAuthProvider должен принимать валидный JWT payload."""
        # Arrange
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        jwt_payload = {
            "user": {"esiaId": "123", "email": "user@example.com"},
            "roles": ["carrier_company"],
            "org": {"inn": "123456789"}
        }
        private_key = "fake_private_key"
        
        # Act
        provider = JWTAuthProvider(
            base_url="https://api.big3.ru",
            jwt_payload=jwt_payload,
            private_key=private_key
        )
        
        # Assert
        self.assertIsNotNone(provider)
        self.assertEqual(provider._jwt_payload, jwt_payload)
    
    @patch('httpx.Client')
    def test_init_with_missing_required_fields_raises_error(self, mock_client_class):
        """JWTAuthProvider должен отклонять payload без обязательных полей."""
        # Arrange
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        # Payload без поля "user"
        invalid_payload = {
            "roles": ["carrier_company"]
        }
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            JWTAuthProvider(
                base_url="https://api.big3.ru",
                jwt_payload=invalid_payload,
                private_key="fake_key"
            )
        
        self.assertIn("отсутствует обязательное поле", str(ctx.exception).lower())
        self.assertIn("user", str(ctx.exception).lower())
    
    @patch('httpx.Client')
    @patch('jwt.encode')
    def test_get_auth_headers_creates_jwt_and_exchanges_for_token(self, mock_jwt_encode, mock_client_class):
        """get_auth_headers должен создать JWT и обменять на системный токен."""
        # Arrange
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock JWT encoding
        mock_jwt_encode.return_value = "encoded_jwt_token"
        
        # Mock успешный обмен JWT на системный токен
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "token": "system_token_xyz",
            "token_expire": "2024-01-01T12:00:00Z"
        }
        mock_response.raise_for_status = MagicMock()
        mock_client.post.return_value = mock_response
        
        jwt_payload = {
            "user": {"esiaId": "123", "email": "user@example.com"},
            "roles": ["carrier_company"]
        }
        
        provider = JWTAuthProvider(
            base_url="https://api.big3.ru",
            jwt_payload=jwt_payload,
            private_key="fake_private_key"
        )
        
        # Act
        headers = provider.get_auth_headers()
        
        # Assert
        self.assertEqual(headers, {"Authorization": "Bearer system_token_xyz"})
        mock_client.post.assert_called_once_with(
            "https://api.big3.ru/api/auth/jwt/",
            headers={"Authorization": "bearer encoded_jwt_token"}
        )
        
        # Проверяем что JWT был создан с правильными полями
        jwt_args = mock_jwt_encode.call_args[0]
        self.assertIn("user", jwt_args[0])
        self.assertIn("roles", jwt_args[0])
        self.assertIn("iat", jwt_args[0])
        self.assertIn("exp", jwt_args[0])
        self.assertIn("jti", jwt_args[0])


@test_context(
    purpose="Тестирует AuthenticatedTransport декоратор для добавления авторизации к базовому транспорту",
    covers=["b3sdk._transport.authenticated.AuthenticatedTransport"],
    depends_on=[
        "b3sdk._transport.authenticated.AuthenticatedTransport",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["unit", "_transport", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики retry на 401 ошибки, добавления заголовков или декорирования транспорта",
        "when_to_delete": "Если AuthenticatedTransport заменен другой реализацией декоратора",
        "when_to_add": "При поддержке новых типов авторизации или стратегий retry",
        "common_failures": "401 ошибки, проблемы с refresh токенов, сетевые ошибки"
    }
)
class TestAuthenticatedTransport(unittest.TestCase):
    """Тесты для AuthenticatedTransport декоратора."""
    
    def test_init_with_base_transport_and_auth_provider(self):
        """AuthenticatedTransport должен принимать base _transport и auth provider."""
        # Arrange
        from b3sdk._transport.authenticated import AuthenticatedTransport
        
        mock_base_transport = Mock()
        mock_auth_provider = Mock()
        
        # Act
        transport = AuthenticatedTransport(mock_base_transport, mock_auth_provider)
        
        # Assert
        self.assertIsNotNone(transport)
        self.assertEqual(transport._base_transport, mock_base_transport)
        self.assertEqual(transport._auth_provider, mock_auth_provider)
    
    def test_request_adds_auth_headers(self):
        """request должен добавлять заголовки авторизации к запросу."""
        # Arrange
        from b3sdk._transport.authenticated import AuthenticatedTransport
        
        mock_base_transport = Mock()
        mock_base_transport.request.return_value = {"success": True, "data": "test"}
        
        mock_auth_provider = Mock()
        mock_auth_provider.get_auth_headers.return_value = {"Authorization": "Bearer test_token"}
        mock_auth_provider.refresh_if_needed.return_value = None
        
        transport = AuthenticatedTransport(mock_base_transport, mock_auth_provider)
        
        # Act
        result = transport.request(
            method="GET",
            path="/test",
            headers={"Custom": "Header"}
        )
        
        # Assert
        self.assertEqual(result, {"success": True, "data": "test"})
        mock_auth_provider.refresh_if_needed.assert_called_once()
        mock_auth_provider.get_auth_headers.assert_called_once()
        
        # Проверяем что заголовки были объединены
        mock_base_transport.request.assert_called_once_with(
            "GET",
            "/test",
            params=None,
            json=None,
            headers={"Custom": "Header", "Authorization": "Bearer test_token"}
        )
    
    def test_request_retries_on_401_error(self):
        """request должен повторить запрос после обновления токена при 401 ошибке."""
        # Arrange
        from b3sdk._transport.authenticated import AuthenticatedTransport
        from b3sdk._types.exceptions import NetworkError
        
        mock_base_transport = Mock()
        # Первый вызов - 401 ошибка, второй - успех
        mock_base_transport.request.side_effect = [
            NetworkError(401, "Unauthorized"),
            {"success": True, "data": "success"}
        ]
        
        mock_auth_provider = Mock()
        mock_auth_provider.get_auth_headers.return_value = {"Authorization": "Bearer new_token"}
        mock_auth_provider.refresh_if_needed.return_value = None
        mock_auth_provider.force_refresh.return_value = None
        
        transport = AuthenticatedTransport(mock_base_transport, mock_auth_provider)
        
        # Act
        result = transport.request("GET", "/test")
        
        # Assert
        self.assertEqual(result, {"success": True, "data": "success"})
        mock_auth_provider.force_refresh.assert_called_once()
        self.assertEqual(mock_base_transport.request.call_count, 2)
    
    def test_request_raises_authentication_error_on_second_401(self):
        """request должен выбросить AuthenticationError если токен не обновился."""
        # Arrange
        from b3sdk._transport.authenticated import AuthenticatedTransport
        from b3sdk._types.exceptions import NetworkError, AuthenticationError
        
        mock_base_transport = Mock()
        # Оба вызова возвращают 401
        mock_base_transport.request.side_effect = [
            NetworkError(401, "Unauthorized"),
            NetworkError(401, "Still unauthorized")
        ]
        
        mock_auth_provider = Mock()
        mock_auth_provider.get_auth_headers.return_value = {"Authorization": "Bearer token"}
        mock_auth_provider.refresh_if_needed.return_value = None
        mock_auth_provider.force_refresh.return_value = None
        
        transport = AuthenticatedTransport(mock_base_transport, mock_auth_provider)
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as ctx:
            transport.request("GET", "/test")
        
        self.assertIn("не удалось авторизоваться", str(ctx.exception).lower())


@test_context(
    purpose="Тестирует интеграцию системы авторизации с B3Client и фабричные методы создания клиентов",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.token.TokenAuthProvider",
        "unittest.mock.patch",
        "unittest.TestCase"
    ],
    patterns=["integration", "auth", "factory", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении новых фабричных методов B3Client или изменении логики авторизации",
        "when_to_delete": "Если архитектура создания клиентов кардинально изменена",
        "when_to_add": "При поддержке новых типов авторизации или способов создания клиентов",
        "common_failures": "Конфликты параметров авторизации, отсутствие обязательных параметров"
    }
)
class TestB3ClientAuthIntegration(unittest.TestCase):
    """Тесты интеграции авторизации с B3Client."""
    
    def test_b3client_backward_compatibility_with_token(self):
        """B3Client должен поддерживать старый способ с token параметром."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client("https://api.big3.ru", token="legacy_token")
        
        # Assert
        self.assertIsNotNone(client)
        self.assertEqual(client.token, "legacy_token")
    
    def test_b3client_from_token_factory_method(self):
        """B3Client.from_token должен создавать клиент с TokenAuthProvider."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client.from_token("https://api.big3.ru", "bearer_token")
        
        # Assert
        self.assertIsNotNone(client)
        self.assertEqual(client.base_url, "https://api.big3.ru")
    
    @patch('httpx.Client')
    def test_b3client_from_credentials_factory_method(self, mock_client_class):
        """B3Client.from_credentials должен создавать клиент с CredentialsAuthProvider."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client.from_credentials(
            "https://api.big3.ru",
            "user@example.com",
            "password123"
        )
        
        # Assert
        self.assertIsNotNone(client)
        self.assertEqual(client.base_url, "https://api.big3.ru")
    
    def test_b3client_from_credentials_with_use_mock_true(self):
        """B3Client.from_credentials с use_mock=True должен использовать mock для авторизации."""
        # Arrange
        from b3sdk import B3Client
        
        # Act - создаем клиент с use_mock=True
        client = B3Client.from_credentials(
            "https://app.test.oc.big3.ru",  # test URL для автоматического мокирования
            "test@example.com",
            "password",
            use_mock=True
        )
        
        # Assert
        self.assertIsNotNone(client)
        
        # Проверяем что auth provider использует mock
        auth_provider = client._auth_provider
        self.assertIsNotNone(auth_provider)
        
        # Получаем заголовки - должен вернуть mock токен без реальных запросов
        headers = auth_provider.get_auth_headers()
        self.assertIn("Authorization", headers)
        self.assertTrue(headers["Authorization"].startswith("Bearer "))
    
    def test_b3client_from_credentials_with_use_mock_false(self):
        """B3Client.from_credentials с use_mock=False должен использовать реальный httpx."""
        # Arrange
        from b3sdk import B3Client
        
        # Mock httpx.Client для перехвата
        with patch('httpx.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            
            # Act - создаем клиент с use_mock=False
            client = B3Client.from_credentials(
                "https://app.test.oc.big3.ru",
                "test@example.com",
                "password",
                use_mock=False  # Явно отключаем мокирование
            )
            
            # Assert - проверяем что создался реальный httpx.Client
            self.assertIsNotNone(client)
            mock_client_class.assert_called_once()  # httpx.Client был создан
    
    @patch('httpx.Client')
    def test_b3client_from_jwt_factory_method(self, mock_client_class):
        """B3Client.from_jwt должен создавать клиент с JWTAuthProvider."""
        # Arrange
        from b3sdk import B3Client
        
        jwt_payload = {
            "user": {"esiaId": "123", "email": "user@example.com"},
            "roles": ["carrier_company"]
        }
        
        # Act
        client = B3Client.from_jwt(
            "https://api.big3.ru",
            jwt_payload,
            "fake_private_key"
        )
        
        # Assert
        self.assertIsNotNone(client)
        self.assertEqual(client.base_url, "https://api.big3.ru")
    
    def test_b3client_raises_error_with_both_token_and_auth_provider(self):
        """B3Client должен отклонять одновременное использование token и auth_provider."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.token import TokenAuthProvider
        
        auth_provider = TokenAuthProvider("test_token")
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            B3Client("https://api.big3.ru", token="legacy_token", auth_provider=auth_provider)
        
        self.assertIn("нельзя использовать одновременно", str(ctx.exception).lower())
    
    def test_b3client_raises_error_without_auth(self):
        """B3Client должен требовать либо token либо auth_provider."""
        # Arrange
        from b3sdk import B3Client
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            B3Client("https://api.big3.ru")
        
        self.assertIn("необходимо указать token или auth_provider", str(ctx.exception).lower())


if __name__ == '__main__':
    unittest.main()