"""
Unit тесты для проверки функциональности verify_ssl в HttpTransport и B3Client.

TDD подход: сначала пишем failing тесты, затем реализуем функциональность.
"""
import unittest
from unittest.mock import patch, Mock, MagicMock
from b3sdk._transport.http import HttpTransport
from b3sdk import B3Client
from tests import test_context


@test_context(
    purpose="Тестирует поддержку verify_ssl в HttpTransport",
    covers=["b3sdk._transport.http.HttpTransport"],
    depends_on=[
        "b3sdk._transport.http.HttpTransport",
        "requests",
        "unittest.mock"
    ],
    patterns=["unit", "_transport", "ssl"],
    ai_hints={
        "when_to_modify": "При изменении логики SSL верификации в HttpTransport",
        "when_to_delete": "Если verify_ssl функциональность удалена из транспорта",
        "when_to_add": "При добавлении новых параметров SSL безопасности"
    }
)
class TestHttpTransportVerifySSL(unittest.TestCase):
    """Unit тесты для verify_ssl в HttpTransport."""
    
    def test_http_transport_accepts_verify_ssl_parameter(self):
        """HttpTransport должен принимать параметр verify_ssl."""
        # RED: HttpTransport еще не поддерживает verify_ssl
        transport = HttpTransport(
            base_url="https://api.example.com",
            token="test_token",
            verify_ssl=False  # Новый параметр
        )
        
        # Проверяем что параметр сохранен
        self.assertEqual(transport.verify_ssl, False)
    
    def test_http_transport_defaults_verify_ssl_to_true(self):
        """HttpTransport должен по умолчанию использовать verify_ssl=True."""
        transport = HttpTransport(
            base_url="https://api.example.com",
            token="test_token"
            # verify_ssl не указан - должен быть True по умолчанию
        )
        
        # Проверяем значение по умолчанию
        self.assertEqual(transport.verify_ssl, True)
    
    @patch('b3sdk._transport.http.requests')
    def test_http_transport_passes_verify_to_requests(self, mock_requests):
        """HttpTransport должен передавать verify параметр в requests."""
        # Настраиваем mock
        mock_session = MagicMock()
        mock_requests.Session.return_value = mock_session
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": "test"}
        mock_response.headers = {}
        mock_session.request.return_value = mock_response
        
        # Создаем transport с verify_ssl=False и force_real_requests=True
        transport = HttpTransport(
            base_url="https://api.example.com",
            token="test_token",
            verify_ssl=False,
            force_real_requests=True  # Форсируем реальные запросы чтобы избежать mock
        )
        
        # Выполняем запрос
        transport.request('GET', '/test')
        
        # Проверяем что verify=False передано в requests
        mock_session.request.assert_called_once()
        call_kwargs = mock_session.request.call_args[1]
        self.assertEqual(call_kwargs['verify'], False)
    
    @patch('b3sdk._transport.http.requests')
    def test_http_transport_verify_true_passes_to_requests(self, mock_requests):
        """HttpTransport с verify_ssl=True должен передавать verify=True в requests."""
        # Настраиваем mock
        mock_session = MagicMock()
        mock_requests.Session.return_value = mock_session
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": "test"}
        mock_response.headers = {}
        mock_session.request.return_value = mock_response
        
        # Создаем transport с verify_ssl=True (по умолчанию) и force_real_requests=True
        transport = HttpTransport(
            base_url="https://api.example.com",
            token="test_token",
            force_real_requests=True  # Форсируем реальные запросы чтобы избежать mock
        )
        
        # Выполняем запрос
        transport.request('GET', '/test')
        
        # Проверяем что verify=True передано в requests
        mock_session.request.assert_called_once()
        call_kwargs = mock_session.request.call_args[1]
        self.assertEqual(call_kwargs['verify'], True)


@test_context(
    purpose="Тестирует поддержку verify_ssl в B3Client и фабричных методах",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.http.HttpTransport",
        "unittest.mock"
    ],
    patterns=["unit", "factory", "ssl"],
    ai_hints={
        "when_to_modify": "При изменении параметра verify_ssl в B3Client",
        "when_to_delete": "Если verify_ssl функциональность удалена из клиента",
        "when_to_add": "При добавлении новых фабричных методов с поддержкой SSL параметров"
    }
)
class TestB3ClientVerifySSL(unittest.TestCase):
    """Unit тесты для verify_ssl в B3Client."""
    
    @patch('b3sdk.client.TokenAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_from_token_accepts_verify_ssl(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """from_token должен принимать параметр verify_ssl."""
        B3Client.from_token(
            "https://api.example.com",
            "test_token",
            verify_ssl=False
        )
        
        # Проверяем что HttpTransport создан с verify_ssl=False
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertEqual(call_kwargs['verify_ssl'], False)
    
    @patch('b3sdk.client.CredentialsAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_from_credentials_accepts_verify_ssl(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """from_credentials должен принимать параметр verify_ssl."""
        B3Client.from_credentials(
            "https://api.example.com",
            "user",
            "pass",
            verify_ssl=False
        )
        
        # Проверяем что HttpTransport создан с verify_ssl=False
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertEqual(call_kwargs['verify_ssl'], False)
    
    @patch('b3sdk.client.JWTAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_from_jwt_accepts_verify_ssl(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """from_jwt должен принимать параметр verify_ssl."""
        B3Client.from_jwt(
            "https://api.example.com",
            {"user": {"email": "test@example.com"}},
            "private_key",
            verify_ssl=False
        )
        
        # Проверяем что HttpTransport создан с verify_ssl=False
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertEqual(call_kwargs['verify_ssl'], False)
    
    @patch('b3sdk.client.TokenAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_verify_ssl_defaults_to_true(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """verify_ssl должен по умолчанию быть True."""
        B3Client.from_token(
            "https://api.example.com",
            "test_token"
            # verify_ssl не указан
        )
        
        # Проверяем что HttpTransport создан с verify_ssl=True по умолчанию
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        # По умолчанию verify_ssl=True передается в HttpTransport
        self.assertEqual(call_kwargs['verify_ssl'], True)
    
    @patch('b3sdk.client.TokenAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_verify_ssl_can_be_combined_with_use_mock(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """verify_ssl и use_mock должны работать вместе."""
        B3Client.from_token(
            "https://api.test.example.com",
            "test_token",
            use_mock=False,  # Форсируем реальные запросы
            verify_ssl=False  # Отключаем SSL проверку
        )
        
        # Проверяем что оба параметра переданы в HttpTransport
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertEqual(call_kwargs['force_real_requests'], True)
        self.assertEqual(call_kwargs['verify_ssl'], False)


@test_context(
    purpose="Тестирует интеграционные сценарии использования verify_ssl",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.http.HttpTransport"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.http.HttpTransport"
    ],
    patterns=["unit", "integration-style", "ssl"],
    ai_hints={
        "when_to_modify": "При изменении взаимодействия между B3Client и HttpTransport",
        "when_to_delete": "Если изменилась архитектура транспортного слоя",
        "when_to_add": "При добавлении новых сценариев использования SSL"
    }
)
class TestVerifySSLIntegration(unittest.TestCase):
    """Интеграционные тесты для verify_ssl функциональности."""
    
    def test_usage_example_from_task(self):
        """Проверяем пример использования из задачи."""
        # Пример кода из задачи должен работать
        with patch('b3sdk.client.CredentialsAuthProvider'):
            with patch('b3sdk.client.HttpTransport') as mock_transport:
                with patch('b3sdk.client.AuthenticatedTransport'):
                    # Используем B3Client вместо B3SDK как в примере
                    # (возможно, пользователь имел в виду B3Client)
                    client = B3Client.from_credentials(
                        base_url="https://api.example.com",  # Исправлено: base_url вместо api_url
                        username="user", 
                        password="password",
                        verify_ssl=False  # Отключаем проверку SSL
                    )
                    
                    # Проверяем что транспорт создан с правильными параметрами
                    mock_transport.assert_called()
                    call_kwargs = mock_transport.call_args[1]
                    self.assertEqual(call_kwargs['verify_ssl'], False)


if __name__ == '__main__':
    unittest.main()