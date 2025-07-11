"""
Unit тесты для проброса истории запросов через AuthenticatedTransport.

Эти тесты проверяют, что AuthenticatedTransport правильно пробрасывает
вызов get_request_history к базовому транспорту.
"""
import unittest
from unittest.mock import Mock, MagicMock
from b3sdk._transport.authenticated import AuthenticatedTransport
from b3sdk._transport.auth.base import AuthProvider
from tests.test_context import test_context


@test_context(
    purpose="Тестирует проброс метода get_request_history через AuthenticatedTransport",
    covers=["b3sdk._transport.authenticated.AuthenticatedTransport.get_request_history"],
    depends_on=[
        "b3sdk._transport.authenticated.AuthenticatedTransport",
        "b3sdk._transport.auth.base.AuthProvider"
    ],
    patterns=["unit", "_transport", "request-history", "decorator"],
    ai_hints={
        "when_to_modify": "При изменении AuthenticatedTransport или добавлении новых методов для проброса",
        "when_to_delete": "Если AuthenticatedTransport больше не используется или изменился паттерн декоратора",
        "when_to_add": "При добавлении новых методов в Transport, которые нужно пробросить"
    }
)
class TestAuthenticatedTransportHistory(unittest.TestCase):
    """Unit тесты для истории запросов в AuthenticatedTransport."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        # Создаем mock для базового транспорта
        self.base_transport = Mock()
        
        # Создаем mock для auth provider
        self.auth_provider = Mock(spec=AuthProvider)
        self.auth_provider.get_auth_headers.return_value = {"Authorization": "Bearer test_token"}
        self.auth_provider.refresh_if_needed.return_value = None
        
        # Создаем AuthenticatedTransport
        self.transport = AuthenticatedTransport(self.base_transport, self.auth_provider)
    
    def test_get_request_history_proxies_to_base_transport(self):
        """get_request_history должен пробрасываться к базовому транспорту."""
        # Настраиваем mock базового транспорта
        expected_history = [
            {"method": "GET", "url": "/api/test1/"},
            {"method": "POST", "url": "/api/test2/"}
        ]
        self.base_transport.get_request_history.return_value = expected_history
        
        # Вызываем метод без параметров
        result = self.transport.get_request_history()
        
        # Проверяем что метод был вызван на базовом транспорте с last=None
        self.base_transport.get_request_history.assert_called_once_with(last=None)
        
        # Проверяем что результат правильно возвращен
        self.assertEqual(result, expected_history)
    
    def test_get_request_history_with_last_parameter(self):
        """get_request_history с параметром last должен пробрасываться правильно."""
        # Настраиваем mock базового транспорта
        expected_history = [
            {"method": "GET", "url": "/api/test1/"}
        ]
        self.base_transport.get_request_history.return_value = expected_history
        
        # Вызываем метод с параметром last
        result = self.transport.get_request_history(last=1)
        
        # Проверяем что метод был вызван с правильным параметром
        self.base_transport.get_request_history.assert_called_once_with(last=1)
        
        # Проверяем результат
        self.assertEqual(result, expected_history)
    
    def test_authenticated_requests_still_saved_to_history(self):
        """Запросы через AuthenticatedTransport должны сохраняться в историю базового транспорта."""
        # Настраиваем mock ответа базового транспорта
        mock_response = {
            'success': True,
            'status_code': 200,
            'json': {'result': 'success'},
            'headers': {'Content-Type': 'application/json'}
        }
        self.base_transport.request.return_value = mock_response
        
        # Выполняем запрос через AuthenticatedTransport
        result = self.transport.request("GET", "/api/test/")
        
        # Проверяем что запрос был выполнен с добавленными заголовками авторизации
        self.base_transport.request.assert_called_once_with(
            "GET", "/api/test/",
            params=None,
            json=None,
            headers={"Authorization": "Bearer test_token"}
        )
        
        # Результат должен быть правильно возвращен
        self.assertEqual(result, mock_response)
    
    def test_get_request_history_when_base_transport_missing_method(self):
        """Если базовый транспорт не имеет get_request_history, должно быть понятное исключение."""
        # Удаляем метод из mock
        del self.base_transport.get_request_history
        
        # Пытаемся вызвать метод
        with self.assertRaises(AttributeError):
            self.transport.get_request_history()
    
    def test_authenticated_transport_preserves_request_history_order(self):
        """AuthenticatedTransport не должен изменять порядок истории."""
        # Настраиваем историю с определенным порядком
        expected_history = [
            {"method": "PUT", "url": "/api/newest/", "timestamp": "2024-01-01T12:00:03"},
            {"method": "POST", "url": "/api/middle/", "timestamp": "2024-01-01T12:00:02"},
            {"method": "GET", "url": "/api/oldest/", "timestamp": "2024-01-01T12:00:01"}
        ]
        self.base_transport.get_request_history.return_value = expected_history
        
        # Получаем историю
        result = self.transport.get_request_history()
        
        # Проверяем что порядок сохранен
        self.assertEqual(result, expected_history)
        self.assertEqual(result[0]["url"], "/api/newest/")
        self.assertEqual(result[2]["url"], "/api/oldest/")


if __name__ == '__main__':
    unittest.main()