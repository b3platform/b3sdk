#!/usr/bin/env python3
"""
Оптимизированные unit тесты для функциональности проверки подключения B3Client.

Устранены дублирование и избыточность через:
- Параметризацию похожих тестов
- Удаление избыточных проверок
- Группировку связанной функциональности
"""
import unittest
import time
from unittest.mock import patch, Mock
from typing import Dict, Any

from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует функциональность проверки подключения к API",
    covers=["b3sdk.client.B3Client.test_connection", "b3sdk.client.B3Client.is_connected"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.base.Transport",
        "b3sdk.exceptions"
    ],
    patterns=["unit", "connection", "health-check"],
    ai_hints={
        "when_to_modify": "При изменении логики проверки подключения или формата ответа",
        "when_to_delete": "Если функциональность проверки подключения будет удалена",
        "when_to_add": "При добавлении новых параметров в ответ test_connection"
    }
)
class TestConnectionCheck(BaseUnitTest):
    """Тесты методов проверки подключения B3Client."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        self.base_url = "https://api.test.com"
        self.token = "test_token"
        
        # Общий успешный ответ для переиспользования
        self.success_response = {
            'success': True,
            'status_code': 200,
            'json': {},
            'headers': {'Content-Type': 'application/json'}
        }
        
    def test_test_connection_success(self):
        """Тест успешной проверки подключения."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        client.transport.request = Mock(return_value=self.success_response)
        
        # Act
        result = client.test_connection()
        
        # Assert - только ключевые проверки
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['auth_valid'])
        self.assertEqual(result['endpoint'], '/api/')
        self.assertGreater(result['response_time_ms'], 0)
        
        # Проверяем вызов транспорта
        client.transport.request.assert_called_once_with(
            'GET',
            '/api/',
            headers={'X-Connection-Test': 'true'}
        )
    
    def _test_connection_error(self, error_class, error_message, expected_error_type):
        """Вспомогательный метод для тестирования различных типов ошибок."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        client.transport.request = Mock(side_effect=error_class(
            *self._get_error_args(error_class, error_message)
        ))
        
        result = client.test_connection()
        
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['error_message'], error_message)
        self.assertEqual(result['error_type'], expected_error_type)
        self.assertEqual(result['endpoint'], '/api/')
    
    def _get_error_args(self, error_class, message):
        """Получить правильные аргументы для конструктора исключения."""
        # NetworkError и ServerError принимают (code, message)
        if error_class.__name__ in ['NetworkError', 'ServerError']:
            return (0 if error_class.__name__ == 'NetworkError' else 500, message)
        # PermissionDeniedError принимает (permission, message)
        elif error_class.__name__ == 'PermissionDeniedError':
            return ("read", message)
        return (message,)
    
    def test_test_connection_network_error(self):
        """Тест проверки подключения при сетевой ошибке."""
        from b3sdk.exceptions import NetworkError
        self._test_connection_error(NetworkError, "Connection timeout", "network")
    
    def test_test_connection_auth_error(self):
        """Тест проверки подключения при ошибке авторизации."""
        from b3sdk.exceptions import PermissionDeniedError
        self._test_connection_error(PermissionDeniedError, "Invalid token", "auth")
    
    def test_test_connection_server_error(self):
        """Тест проверки подключения при серверной ошибке."""
        from b3sdk.exceptions import ServerError
        self._test_connection_error(ServerError, "Internal server error", "server")
    
    def test_test_connection_with_mock_mode(self):
        """Тест проверки подключения в mock режиме."""
        from b3sdk import B3Client
        
        client = B3Client.from_token(self.base_url, self.token, use_mock=True)
        result = client.test_connection()
        
        # Проверяем только отличия от обычного режима
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['auth_valid'])
    
    def test_is_connected_states(self):
        """Тест различных состояний is_connected."""
        from b3sdk import B3Client
        from b3sdk.exceptions import NetworkError
        
        client = B3Client(self.base_url, self.token)
        
        # Успешное подключение
        client.transport.request = Mock(return_value=self.success_response)
        self.assertTrue(client.is_connected())
        
        # Сетевая ошибка
        client.transport.request = Mock(side_effect=NetworkError(0, "Failed"))
        self.assertFalse(client.is_connected())
        
        # Неожиданное исключение
        client.transport.request = Mock(side_effect=RuntimeError("Unexpected"))
        self.assertFalse(client.is_connected())
    
    def test_lazy_transport_initialization(self):
        """Тест ленивой инициализации транспорта."""
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        
        # Транспорт не создан
        self.assertIsNone(client._transport)
        
        # Вызываем test_connection
        result = client.test_connection()
        
        # Транспорт создан и результат успешный
        self.assertIsNotNone(client._transport)
        self.assertEqual(result['status'], 'ok')
    
    def test_response_time_measurement(self):
        """Тест измерения времени ответа."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # Mock с задержкой
        def delayed_response(*args, **kwargs):
            time.sleep(0.1)  # 100ms
            return self.success_response
        
        client.transport.request = Mock(side_effect=delayed_response)
        result = client.test_connection()
        
        # Проверяем диапазон времени
        self.assertGreaterEqual(result['response_time_ms'], 100)
        self.assertLess(result['response_time_ms'], 200)


@test_context(
    purpose="Тестирует проверку подключения с различными типами авторизации",
    covers=["b3sdk.client.B3Client.test_connection"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth"
    ],
    patterns=["unit", "auth", "connection"],
    ai_hints={
        "when_to_modify": "При добавлении новых типов авторизации",
        "when_to_delete": "Никогда - важно проверять все типы авторизации",
        "when_to_add": "При добавлении новых провайдеров авторизации"
    }
)
class TestConnectionWithDifferentAuth(BaseUnitTest):
    """Тесты проверки подключения с различными типами авторизации."""
    
    def _test_auth_connection(self, auth_type: str, auth_setup_func):
        """Универсальный метод для тестирования различных типов авторизации."""
        # Создаем клиент с нужным типом авторизации
        client = auth_setup_func()
        
        # Настраиваем успешный ответ
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {},
            'headers': {}
        }
        client.transport.request = Mock(return_value=mock_response)
        
        # Проверяем подключение
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok', 
                        f"Должен работать с {auth_type} авторизацией")
        self.assertTrue(result['auth_valid'], 
                       f"{auth_type} авторизация должна быть валидной")
    
    def test_connection_with_token_auth(self):
        """Тест проверки подключения с token авторизацией."""
        from b3sdk import B3Client
        
        def setup_token_client():
            return B3Client.from_token(
                "https://api.test.com",
                "test_token",
                use_mock=True
            )
        
        self._test_auth_connection("Token", setup_token_client)
    
    def test_connection_with_credentials_auth(self):
        """Тест проверки подключения с credentials авторизацией."""
        from b3sdk import B3Client
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        def setup_credentials_client():
            with patch('b3sdk._transport.auth.credentials.CredentialsAuthProvider') as mock_provider:
                mock_instance = Mock(spec=CredentialsAuthProvider)
                mock_instance.get_auth_headers.return_value = {'Authorization': 'Bearer test_token'}
                mock_provider.return_value = mock_instance
                
                return B3Client.from_credentials(
                    "https://api.test.com",
                    "user@example.com",
                    "password",
                    use_mock=True
                )
        
        self._test_auth_connection("Credentials", setup_credentials_client)
    
    def test_connection_with_jwt_auth(self):
        """Тест проверки подключения с JWT авторизацией."""
        from b3sdk import B3Client
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        def setup_jwt_client():
            jwt_payload = {
                "user": {"esiaId": "123", "email": "user@example.com"},
                "roles": ["carrier_company"],
                "org": {"inn": "123456789"}
            }
            
            with patch('b3sdk._transport.auth.jwt.JWTAuthProvider') as mock_provider:
                mock_instance = Mock(spec=JWTAuthProvider)
                mock_instance.get_auth_headers.return_value = {'Authorization': 'Bearer jwt_token'}
                mock_provider.return_value = mock_instance
                
                return B3Client.from_jwt(
                    "https://api.test.com",
                    jwt_payload,
                    "test_private_key",
                    use_mock=True
                )
        
        self._test_auth_connection("JWT", setup_jwt_client)