"""
Unit тесты для истории HTTP запросов в HttpTransport.

Эти тесты проверяют корректность сохранения истории запросов,
включая измерение времени, ограничение размера и thread-safety.
"""
import unittest
import time
import json
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from b3sdk._transport.http import HttpTransport
from tests.test_context import test_context


@test_context(
    purpose="Тестирует сохранение истории запросов в HttpTransport",
    covers=["b3sdk._transport.http.HttpTransport.get_request_history"],
    depends_on=[
        "b3sdk._transport.http.HttpTransport",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "_transport", "request-history"],
    ai_hints={
        "when_to_modify": "При изменении структуры истории запросов или добавлении новых полей",
        "when_to_delete": "Если функциональность истории запросов удалена из HttpTransport",
        "when_to_add": "При добавлении новых аспектов истории (например, request body, response size)"
    }
)
class TestHttpTransportHistory(unittest.TestCase):
    """Unit тесты для истории запросов в HttpTransport."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.transport = HttpTransport(
            base_url="https://api.example.com",
            token="test_token",
            force_real_requests=True  # Избегаем auto-mock
        )
    
    def test_request_history_initialized_empty(self):
        """История запросов должна инициализироваться пустым списком."""
        history = self.transport.get_request_history()
        self.assertEqual(history, [])
    
    def test_request_saved_to_history(self):
        """Каждый запрос должен сохраняться в историю."""
        # Мокаем requests чтобы не делать реальный запрос
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"result": "success"}
            mock_response.headers = {"Content-Type": "application/json"}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Выполняем запрос
            self.transport.request("GET", "/api/test/")
            
            # Проверяем историю
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 1)
            
            # Проверяем структуру записи
            entry = history[0]
            self.assertIn("timestamp", entry)
            self.assertIn("method", entry)
            self.assertIn("url", entry)
            self.assertIn("params", entry)
            self.assertIn("status_code", entry)
            self.assertIn("response_time_ms", entry)
            self.assertIn("error", entry)
            
            # Проверяем значения
            self.assertEqual(entry["method"], "GET")
            self.assertIn("/api/test/", entry["url"])
            self.assertEqual(entry["status_code"], 200)
            self.assertIsNone(entry["error"])
            self.assertIsInstance(entry["response_time_ms"], float)
            self.assertGreaterEqual(entry["response_time_ms"], 0)
            
            # Проверяем что timestamp - это ISO строка
            self.assertIsInstance(entry["timestamp"], str)
            parsed = datetime.fromisoformat(entry["timestamp"])
            self.assertIsInstance(parsed, datetime)
            
            # Проверяем JSON сериализацию
            json_str = json.dumps(entry)
            self.assertIsInstance(json_str, str)
    
    def test_history_chronological_order(self):
        """История должна возвращаться в обратном хронологическом порядке."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Делаем несколько запросов
            self.transport.request("GET", "/api/first/")
            time.sleep(0.01)  # Небольшая задержка для различия по времени
            self.transport.request("POST", "/api/second/")
            time.sleep(0.01)
            self.transport.request("PUT", "/api/third/")
            
            # Проверяем порядок
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 3)
            
            # Последний запрос должен быть первым в истории
            self.assertEqual(history[0]["method"], "PUT")
            self.assertEqual(history[1]["method"], "POST")
            self.assertEqual(history[2]["method"], "GET")
    
    def test_history_with_last_parameter(self):
        """Параметр last должен ограничивать количество возвращаемых записей."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Делаем 5 запросов
            for i in range(5):
                self.transport.request("GET", f"/api/test{i}/")
            
            # Запрашиваем только последние 3
            history = self.transport.get_request_history(last=3)
            self.assertEqual(len(history), 3)
            
            # Проверяем что это действительно последние 3
            self.assertIn("test4", history[0]["url"])
            self.assertIn("test3", history[1]["url"])
            self.assertIn("test2", history[2]["url"])
    
    def test_history_limit_1000_entries(self):
        """История должна быть ограничена 1000 записями (FIFO)."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Делаем 1005 запросов
            for i in range(1005):
                self.transport.request("GET", f"/api/test{i}/")
            
            # Проверяем что история содержит только последние 1000
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 1000)
            
            # Первые 5 запросов должны быть удалены
            # Самый старый в истории должен быть test5
            oldest_url = history[-1]["url"]
            self.assertIn("test5", oldest_url)
            
            # Самый новый должен быть test1004
            newest_url = history[0]["url"]
            self.assertIn("test1004", newest_url)
    
    def test_history_with_error_response(self):
        """Ошибочные запросы должны сохраняться в историю с информацией об ошибке."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_response.json.return_value = {"error": "Not found"}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Выполняем запрос (не должен выбросить исключение)
            result = self.transport.request("GET", "/api/missing/")
            
            # Проверяем историю
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 1)
            
            entry = history[0]
            self.assertEqual(entry["status_code"], 404)
            # HttpTransport возвращает результат, а не выбрасывает исключение
            # Поэтому error должен быть None
            self.assertIsNone(entry["error"])
    
    def test_history_with_network_error(self):
        """Сетевые ошибки должны сохраняться в историю."""
        # Импортируем реальное исключение
        from requests.exceptions import RequestException
        
        with patch('b3sdk._transport.http.requests.Session') as mock_session_class:
            # Создаем mock session
            mock_session = Mock()
            mock_session_class.return_value = mock_session
            
            # Настраиваем ошибку при вызове request
            mock_session.request.side_effect = RequestException("Connection refused")
            
            # Пытаемся выполнить запрос
            from b3sdk._types.exceptions import NetworkError
            with self.assertRaises(NetworkError):
                self.transport.request("GET", "/api/test/")
            
            # Проверяем историю
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 1)
            
            entry = history[0]
            self.assertEqual(entry["method"], "GET")
            self.assertIsNotNone(entry["error"])
            self.assertIn("Connection refused", entry["error"])
            # При ошибке status_code может быть None или 0
            self.assertIn(entry["status_code"], [None, 0])
    
    def test_history_with_params(self):
        """Query параметры должны сохраняться в истории."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Запрос с параметрами
            params = {"filter": "active", "limit": 10}
            self.transport.request("GET", "/api/items/", params=params)
            
            # Проверяем историю
            history = self.transport.get_request_history()
            entry = history[0]
            self.assertEqual(entry["params"], params)
    
    def test_mock_requests_saved_to_history(self):
        """Mock запросы тоже должны сохраняться в историю."""
        # Создаем транспорт с mock режимом
        mock_transport = HttpTransport(
            base_url="https://api.test.example.com",  # содержит 'test'
            token="test_token"
            # force_real_requests=False по умолчанию, будет использовать mock
        )
        
        # Выполняем mock запрос
        with patch('warnings.warn'):  # Подавляем deprecation warning
            result = mock_transport.request("GET", "/api/wf__participants__participant/")
        
        # Проверяем историю
        history = mock_transport.get_request_history()
        self.assertEqual(len(history), 1)
        
        entry = history[0]
        self.assertEqual(entry["method"], "GET")
        self.assertEqual(entry["status_code"], 200)
        self.assertIsNone(entry["error"])
        self.assertIsInstance(entry["response_time_ms"], float)
    
    def test_response_time_measurement(self):
        """Время ответа должно измеряться корректно."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            # Имитируем задержку в 100ms
            def delayed_response(*args, **kwargs):
                time.sleep(0.1)
                response = Mock()
                response.status_code = 200
                response.json.return_value = {}
                response.headers = {}
                return response
            
            mock_requests.Session.return_value.request.side_effect = delayed_response
            
            # Выполняем запрос
            self.transport.request("GET", "/api/slow/")
            
            # Проверяем время ответа
            history = self.transport.get_request_history()
            entry = history[0]
            
            # Время должно быть около 100ms (с небольшой погрешностью)
            self.assertGreaterEqual(entry["response_time_ms"], 90)
            self.assertLessEqual(entry["response_time_ms"], 200)
    
    def test_thread_safe_history_retrieval(self):
        """get_request_history должен быть thread-safe при создании копии."""
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Заполняем историю несколькими запросами
            for i in range(5):
                self.transport.request("GET", f"/api/test{i}/")
            
            # Получаем историю
            history1 = self.transport.get_request_history()
            
            # Симулируем добавление еще одного запроса
            self.transport.request("POST", "/api/new/")
            
            # Первая история не должна измениться
            self.assertEqual(len(history1), 5)
            
            # Новая история должна содержать 6 элементов
            history2 = self.transport.get_request_history()
            self.assertEqual(len(history2), 6)
            
            # Проверяем что history1 не изменилась
            self.assertIn("test4", history1[0]["url"])


if __name__ == '__main__':
    unittest.main()