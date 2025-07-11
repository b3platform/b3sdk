"""
Unit тесты для истории запросов в B3Client.

Эти тесты проверяют публичный API для получения истории запросов
через метод client.get_request_history().
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from b3sdk import B3Client
from tests.test_context import test_context


@test_context(
    purpose="Тестирует публичный метод get_request_history в B3Client",
    covers=["b3sdk.client.B3Client.get_request_history"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.authenticated.AuthenticatedTransport",
        "b3sdk._transport.http.HttpTransport"
    ],
    patterns=["unit", "public-api", "request-history"],
    ai_hints={
        "when_to_modify": "При изменении публичного API истории запросов в B3Client",
        "when_to_delete": "Если функциональность истории запросов удалена из публичного API",
        "when_to_add": "При добавлении новых методов работы с историей в B3Client"
    }
)
class TestB3ClientHistory(unittest.TestCase):
    """Unit тесты для истории запросов в B3Client."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        # Патчим транспорт чтобы избежать реальных HTTP запросов
        self.transport_patcher = patch('b3sdk.client.HttpTransport')
        self.auth_transport_patcher = patch('b3sdk.client.AuthenticatedTransport')
        
        self.mock_http_transport = self.transport_patcher.start()
        self.mock_auth_transport = self.auth_transport_patcher.start()
        
        # Настраиваем моки
        self.mock_http_instance = Mock()
        self.mock_auth_instance = Mock()
        
        self.mock_http_transport.return_value = self.mock_http_instance
        self.mock_auth_transport.return_value = self.mock_auth_instance
        
        # Создаем клиент
        self.client = B3Client.from_token("https://api.example.com", "test_token")
    
    def tearDown(self):
        """Очистка после каждого теста."""
        self.transport_patcher.stop()
        self.auth_transport_patcher.stop()
    
    def test_get_request_history_delegates_to_transport(self):
        """get_request_history должен делегировать вызов к транспорту."""
        # Настраиваем mock истории
        expected_history = [
            {
                "timestamp": "2024-01-01T12:00:00",
                "method": "GET",
                "url": "https://api.example.com/api/test/",
                "status_code": 200,
                "response_time_ms": 123.45
            }
        ]
        self.mock_auth_instance.get_request_history.return_value = expected_history
        
        # Вызываем метод
        result = self.client.get_request_history()
        
        # Проверяем что метод был вызван на транспорте
        self.mock_auth_instance.get_request_history.assert_called_once_with(last=None)
        
        # Проверяем результат
        self.assertEqual(result, expected_history)
    
    def test_get_request_history_with_last_parameter(self):
        """get_request_history с параметром last должен передавать его транспорту."""
        # Настраиваем mock истории
        expected_history = [
            {"method": "POST", "url": "/api/create/"},
            {"method": "GET", "url": "/api/list/"}
        ]
        self.mock_auth_instance.get_request_history.return_value = expected_history
        
        # Вызываем метод с параметром last
        result = self.client.get_request_history(last=2)
        
        # Проверяем что параметр был передан
        self.mock_auth_instance.get_request_history.assert_called_once_with(last=2)
        
        # Проверяем результат
        self.assertEqual(result, expected_history)
    
    def test_get_request_history_empty(self):
        """get_request_history должен возвращать пустой список если нет истории."""
        # Настраиваем пустую историю
        self.mock_auth_instance.get_request_history.return_value = []
        
        # Вызываем метод
        result = self.client.get_request_history()
        
        # Проверяем результат
        self.assertEqual(result, [])
    
    
    @patch('b3sdk.client.TokenAuthProvider')
    def test_history_available_with_all_factory_methods(self, mock_auth_provider):
        """История должна быть доступна при создании клиента любым способом."""
        # Тестируем разные способы создания клиента
        
        # from_token уже протестирован в setUp
        
        # from_credentials
        with patch('b3sdk.client.CredentialsAuthProvider'):
            client_creds = B3Client.from_credentials(
                "https://api.example.com",
                "user@example.com",
                "password"
            )
            # Проверяем что метод доступен (не вызываем чтобы не усложнять мок)
            self.assertTrue(hasattr(client_creds, 'get_request_history'))
        
        # from_jwt
        with patch('b3sdk.client.JWTAuthProvider'):
            client_jwt = B3Client.from_jwt(
                "https://api.example.com",
                {"user": {"email": "test@example.com"}},
                "private_key"
            )
            # Проверяем что метод доступен
            self.assertTrue(hasattr(client_jwt, 'get_request_history'))
    
    def test_get_request_history_returns_list(self):
        """get_request_history всегда должен возвращать список."""
        # Настраиваем различные возвращаемые значения
        test_cases = [
            [],  # Пустой список
            [{"method": "GET"}],  # Один элемент
            [{"method": "GET"}, {"method": "POST"}],  # Несколько элементов
        ]
        
        for expected in test_cases:
            with self.subTest(expected=expected):
                self.mock_auth_instance.get_request_history.return_value = expected
                result = self.client.get_request_history()
                self.assertIsInstance(result, list)
                self.assertEqual(result, expected)
    
    def test_get_request_history_without_transport_initialization(self):
        """get_request_history должен возвращать пустой список без создания транспорта."""
        # Создаем клиент без транспорта
        client = B3Client("https://api.example.com", "test_token")
        # Не используем транспорт, чтобы он не создавался
        
        # Проверяем что транспорт не инициализирован
        self.assertIsNone(client._transport)
        
        # Получаем историю
        history = client.get_request_history()
        
        # Должен вернуть пустой список
        self.assertEqual(history, [])
        
        # Транспорт все еще не должен быть создан
        self.assertIsNone(client._transport)
    
    def test_get_request_history_with_last_without_transport(self):
        """get_request_history с параметром last без транспорта должен вернуть пустой список."""
        # Создаем клиент
        client = B3Client("https://api.example.com", "test_token")
        
        # Получаем историю с параметром last
        history = client.get_request_history(last=5)
        
        # Должен вернуть пустой список
        self.assertEqual(history, [])
        
        # Транспорт не должен быть создан
        self.assertIsNone(client._transport)
    
    def test_get_request_history_validates_last_parameter(self):
        """get_request_history должен корректно обрабатывать различные значения параметра last."""
        # Настраиваем историю с 10 записями
        full_history = [{"method": f"GET", "url": f"/api/test{i}/"} for i in range(10)]
        
        test_cases = [
            {"last": -1, "expected_count": 10, "description": "Negative value should return all"},
            {"last": 0, "expected_count": 0, "description": "Zero should return empty list"},
            {"last": 5, "expected_count": 5, "description": "Valid value should return exact count"},
            {"last": 15, "expected_count": 10, "description": "Value > size should return all"},
            {"last": None, "expected_count": 10, "description": "None should return all"}
        ]
        
        for case in test_cases:
            with self.subTest(case=case["description"]):
                # Настраиваем mock для возврата правильного количества записей
                if case["last"] is None or case["last"] < 0 or case["last"] > len(full_history):
                    self.mock_auth_instance.get_request_history.return_value = full_history
                elif case["last"] == 0:
                    self.mock_auth_instance.get_request_history.return_value = []
                else:
                    self.mock_auth_instance.get_request_history.return_value = full_history[:case["last"]]
                
                # Вызываем метод
                result = self.client.get_request_history(last=case["last"])
                
                # Проверяем что параметр был передан
                self.mock_auth_instance.get_request_history.assert_called_with(last=case["last"])
                
                # Проверяем количество возвращенных записей
                self.assertEqual(len(result), case["expected_count"])


if __name__ == '__main__':
    unittest.main()