#!/usr/bin/env python3
"""
Unit тесты для функциональности проверки подключения B3Client.

Тестирует методы test_connection() и is_connected():
- Успешная проверка подключения
- Обработка различных типов ошибок (network, auth, server)
- Работа с mock режимом
- Различные типы авторизации
- Корректность возвращаемых данных

Следует TDD принципам - тесты написаны до реализации.
"""
import unittest
import time
from unittest.mock import patch, Mock, MagicMock
from decimal import Decimal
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
        
    def test_test_connection_success(self):
        """Тест успешной проверки подключения."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем mock транспорта для успешного ответа
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {
                'version': '1.0',
                'status': 'ok'
            },
            'headers': {'Content-Type': 'application/json'}
        }
        client.transport.request = Mock(return_value=mock_response)
        
        # Замеряем время для проверки response_time_ms
        start_time = time.time()
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertIsInstance(result, dict, "Результат должен быть словарем")
        self.assertEqual(result['status'], 'ok', "Статус должен быть 'ok' при успешном подключении")
        self.assertEqual(result['api_version'], '1.0', "Версия API должна быть извлечена из ответа")
        self.assertTrue(result['auth_valid'], "Авторизация должна быть валидной при успешном ответе")
        self.assertEqual(result['endpoint'], '/api/v1/', "Endpoint должен соответствовать используемому")
        self.assertIn('response_time_ms', result, "Должно быть время ответа")
        self.assertIsInstance(result['response_time_ms'], float, "Время ответа должно быть числом")
        self.assertGreater(result['response_time_ms'], 0, "Время ответа должно быть положительным")
        
        # Проверяем вызов транспорта
        client.transport.request.assert_called_once_with(
            'GET',
            '/api/v1/',
            headers={'X-Connection-Test': 'true'}
        )
    
    def test_test_connection_network_error(self):
        """Тест проверки подключения при сетевой ошибке."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk.exceptions import NetworkError
        
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем mock для сетевой ошибки
        client.transport.request = Mock(side_effect=NetworkError(0, "Connection timeout"))
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'error', "Статус должен быть 'error' при сетевой ошибке")
        self.assertEqual(result['error_message'], "Connection timeout", "Сообщение об ошибке должно быть сохранено")
        self.assertEqual(result['error_type'], 'network', "Тип ошибки должен быть 'network'")
        self.assertEqual(result['endpoint'], '/api/v1/', "Endpoint должен быть указан даже при ошибке")
    
    def test_test_connection_auth_error(self):
        """Тест проверки подключения при ошибке авторизации."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk.exceptions import PermissionError
        
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем mock для ошибки авторизации
        client.transport.request = Mock(side_effect=PermissionError("read", "Invalid token"))
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'error', "Статус должен быть 'error' при ошибке авторизации")
        self.assertEqual(result['error_message'], "Invalid token", "Сообщение об ошибке авторизации")
        self.assertEqual(result['error_type'], 'auth', "Тип ошибки должен быть 'auth'")
    
    def test_test_connection_server_error(self):
        """Тест проверки подключения при серверной ошибке."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk.exceptions import ServerError
        
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем mock для серверной ошибки
        client.transport.request = Mock(side_effect=ServerError(500, "Internal server error"))
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'error', "Статус должен быть 'error' при серверной ошибке")
        self.assertEqual(result['error_message'], "Internal server error", "Сообщение о серверной ошибке")
        self.assertEqual(result['error_type'], 'server', "Тип ошибки должен быть 'server'")
    
    def test_test_connection_with_mock_mode(self):
        """Тест проверки подключения в mock режиме."""
        # Arrange
        from b3sdk import B3Client
        
        # Создаем клиент с mock режимом
        client = B3Client.from_token(self.base_url, self.token, use_mock=True)
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok', "Mock режим должен возвращать успешный статус")
        self.assertEqual(result['api_version'], '1.0', "Mock режим должен возвращать версию API")
        self.assertTrue(result['auth_valid'], "Mock режим должен показывать валидную авторизацию")
        self.assertGreater(result['response_time_ms'], 0, "Mock режим должен симулировать время ответа")
    
    def test_is_connected_success(self):
        """Тест успешной проверки доступности API."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем успешный ответ
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {'version': '1.0', 'status': 'ok'},
            'headers': {}
        }
        client.transport.request = Mock(return_value=mock_response)
        
        # Act
        is_connected = client.is_connected()
        
        # Assert
        self.assertTrue(is_connected, "is_connected должен возвращать True при успешном подключении")
    
    def test_is_connected_failure(self):
        """Тест проверки доступности API при ошибке."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk.exceptions import NetworkError
        
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем ошибку
        client.transport.request = Mock(side_effect=NetworkError(0, "Connection failed"))
        
        # Act
        is_connected = client.is_connected()
        
        # Assert
        self.assertFalse(is_connected, "is_connected должен возвращать False при ошибке подключения")
    
    def test_is_connected_handles_any_exception(self):
        """Тест что is_connected обрабатывает любые исключения."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем неожиданное исключение
        client.transport.request = Mock(side_effect=RuntimeError("Unexpected error"))
        
        # Act
        is_connected = client.is_connected()
        
        # Assert
        self.assertFalse(is_connected, "is_connected должен возвращать False при любом исключении")
    
    def test_test_connection_without_initialized_transport(self):
        """Тест проверки подключения когда транспорт еще не создан."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client(self.base_url, self.token)
        
        # Убеждаемся что транспорт не создан
        self.assertIsNone(client._transport, "Транспорт не должен быть создан до первого использования")
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertIsNotNone(client._transport, "Транспорт должен быть создан при вызове test_connection")
        self.assertEqual(result['status'], 'ok', "Должен вернуться успешный результат (mock mode)")
    
    def test_test_connection_response_time_accuracy(self):
        """Тест точности измерения времени ответа."""
        # Arrange
        from b3sdk import B3Client
        import time
        
        client = B3Client(self.base_url, self.token)
        
        # Настраиваем задержку в mock
        def delayed_response(*args, **kwargs):
            time.sleep(0.1)  # 100ms задержка
            return {
                'success': True,
                'status_code': 200,
                'json': {'version': '1.0'},
                'headers': {}
            }
        
        client.transport.request = Mock(side_effect=delayed_response)
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertGreaterEqual(result['response_time_ms'], 100, 
                               "Время ответа должно быть >= 100ms с учетом задержки")
        self.assertLess(result['response_time_ms'], 200, 
                       "Время ответа не должно превышать 200ms для 100ms задержки")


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
    
    def test_connection_with_credentials_auth(self):
        """Тест проверки подключения с авторизацией через credentials."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        # Мокаем CredentialsAuthProvider
        with patch('b3sdk._transport.auth.credentials.CredentialsAuthProvider') as mock_creds_provider:
            # Настраиваем mock
            mock_instance = Mock(spec=CredentialsAuthProvider)
            mock_instance.get_auth_headers.return_value = {'Authorization': 'Bearer test_token'}
            mock_creds_provider.return_value = mock_instance
            
            # Создаем клиент с credentials авторизацией
            client = B3Client.from_credentials(
                "https://api.test.com",
                "user@example.com",
                "password",
                use_mock=True
            )
        
        # Настраиваем mock транспорта для успешного ответа
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {'version': '1.0', 'status': 'ok'},
            'headers': {}
        }
        client.transport.request = Mock(return_value=mock_response)
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok', "Должен работать с credentials авторизацией")
        self.assertTrue(result['auth_valid'], "Авторизация должна быть валидной")
    
    def test_connection_with_jwt_auth(self):
        """Тест проверки подключения с JWT авторизацией."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        jwt_payload = {
            "user": {"esiaId": "123", "email": "user@example.com"},
            "roles": ["carrier_company"],
            "org": {"inn": "123456789"}
        }
        private_key = "test_private_key"
        
        # Мокаем JWTAuthProvider
        with patch('b3sdk._transport.auth.jwt.JWTAuthProvider') as mock_jwt_provider:
            # Настраиваем mock
            mock_instance = Mock(spec=JWTAuthProvider)
            mock_instance.get_auth_headers.return_value = {'Authorization': 'Bearer jwt_token'}
            mock_jwt_provider.return_value = mock_instance
            
            # Создаем клиент с JWT авторизацией
            client = B3Client.from_jwt(
                "https://api.test.com",
                jwt_payload,
                private_key,
                use_mock=True
            )
        
        # Настраиваем mock транспорта для успешного ответа
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {'version': '1.0', 'status': 'ok'},
            'headers': {}
        }
        client.transport.request = Mock(return_value=mock_response)
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok', "Должен работать с JWT авторизацией")
        self.assertTrue(result['auth_valid'], "JWT авторизация должна быть валидной")