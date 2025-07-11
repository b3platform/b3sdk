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
    
    def test_http_transport_saves_all_requests(self):
        """HTTP транспорт должен сохранять все типы запросов в историю."""
        test_cases = [
            {
                "name": "successful_request",
                "status_code": 200,
                "response": {"result": "success"},
                "error": None,
                "expected_error": None
            },
            {
                "name": "error_response",
                "status_code": 404,
                "response": {"error": "Not found"},
                "error": None,
                "expected_error": None
            },
            {
                "name": "mock_request",
                "status_code": 200,
                "response": {"results": [{"id": 1}], "total_count": 1},
                "error": None,
                "expected_error": None,
                "use_mock_transport": True
            }
        ]
        
        for case in test_cases:
            with self.subTest(case=case["name"]):
                # Создаем новый транспорт для каждого теста чтобы изолировать историю
                if case.get("use_mock_transport"):
                    transport = HttpTransport(
                        base_url="https://api.test.example.com",
                        token="test_token"
                    )
                else:
                    transport = HttpTransport(
                        base_url="https://api.example.com",
                        token="test_token",
                        force_real_requests=True
                    )
                
                with patch('b3sdk._transport.http.requests') as mock_requests:
                    mock_response = Mock()
                    mock_response.status_code = case["status_code"]
                    mock_response.json.return_value = case["response"]
                    mock_response.headers = {"Content-Type": "application/json"}
                    
                    mock_requests.Session.return_value.request.return_value = mock_response
                    
                    # Выполняем запрос
                    if case.get("use_mock_transport"):
                        with patch('warnings.warn'):  # Подавляем deprecation warning
                            result = transport.request("GET", "/api/wf__participants__participant/")
                    else:
                        result = transport.request("GET", "/api/test/")
                    
                    # Проверяем историю
                    history = transport.get_request_history()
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
                    self.assertEqual(entry["status_code"], case["status_code"])
                    self.assertEqual(entry["error"], case["expected_error"])
                    self.assertIsInstance(entry["response_time_ms"], float)
                    self.assertGreaterEqual(entry["response_time_ms"], 0)
                    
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
    
    def test_history_thread_safety(self):
        """История запросов должна быть thread-safe при параллельном доступе."""
        import threading
        import concurrent.futures
        
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Функция для выполнения запросов в потоке
            def make_requests(thread_id, count):
                for i in range(count):
                    self.transport.request("GET", f"/api/thread{thread_id}_req{i}/")
            
            # Функция для чтения истории в потоке
            def read_history(results, index):
                history = self.transport.get_request_history()
                results[index] = len(history)
            
            # Запускаем несколько потоков одновременно
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                # Запускаем 5 потоков, каждый делает по 10 запросов
                futures = []
                for i in range(5):
                    future = executor.submit(make_requests, i, 10)
                    futures.append(future)
                
                # Ждем завершения всех потоков
                concurrent.futures.wait(futures)
            
            # Проверяем что все 50 запросов сохранены
            history = self.transport.get_request_history()
            self.assertEqual(len(history), 50)
            
            # Проверяем что история читается корректно из разных потоков
            results = [None] * 5
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = []
                for i in range(5):
                    future = executor.submit(read_history, results, i)
                    futures.append(future)
                
                concurrent.futures.wait(futures)
            
            # Все потоки должны увидеть одинаковое количество записей
            self.assertTrue(all(r == 50 for r in results))
    
    def test_history_performance_with_1000_entries(self):
        """get_request_history должен быстро работать с 1000 записей."""
        import time
        
        with patch('b3sdk._transport.http.requests') as mock_requests:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {}
            mock_response.headers = {}
            
            mock_requests.Session.return_value.request.return_value = mock_response
            
            # Заполняем историю 1000 записями
            for i in range(1000):
                self.transport.request("GET", f"/api/perf_test_{i}/")
            
            # Измеряем время получения полной истории
            start_time = time.time()
            history = self.transport.get_request_history()
            full_time = time.time() - start_time
            
            # Должно быть быстро (< 100ms)
            self.assertLess(full_time, 0.1, 
                          f"Получение 1000 записей заняло {full_time:.3f}s, должно быть < 0.1s")
            
            # Измеряем время получения последних 10
            start_time = time.time()
            history_last_10 = self.transport.get_request_history(last=10)
            partial_time = time.time() - start_time
            
            # Должно быть еще быстрее (< 10ms)
            self.assertLess(partial_time, 0.01,
                          f"Получение 10 записей заняло {partial_time:.3f}s, должно быть < 0.01s")
            
            self.assertEqual(len(history), 1000)
            self.assertEqual(len(history_last_10), 10)
    
    def test_history_json_serializable(self):
        """Все записи истории должны быть JSON-сериализуемыми."""
        # Создаем различные типы запросов для проверки сериализации
        test_requests = [
            {
                "method": "GET",
                "url": "/api/simple/",
                "params": None,
                "response": {"data": "test"}
            },
            {
                "method": "POST", 
                "url": "/api/complex/",
                "params": {
                    "filter": "active",
                    "ids": [1, 2, 3],
                    "nested": {"key": "value"}
                },
                "response": {
                    "results": [{"id": 1, "name": "Test"}],
                    "meta": {"total": 1, "page": 1}
                }
            },
            {
                "method": "PUT",
                "url": "/api/with_error/",
                "params": {"id": 123},
                "response": None,
                "error": "Connection timeout"
            }
        ]
        
        with patch('b3sdk._transport.http.requests') as mock_requests:
            for req in test_requests:
                if req.get("error"):
                    # Симулируем ошибку
                    from requests.exceptions import RequestException
                    mock_requests.Session.return_value.request.side_effect = RequestException(req["error"])
                    
                    try:
                        self.transport.request(req["method"], req["url"], params=req["params"])
                    except:
                        pass  # Ожидаемая ошибка
                else:
                    # Обычный ответ
                    mock_response = Mock()
                    mock_response.status_code = 200
                    mock_response.json.return_value = req["response"]
                    mock_response.headers = {}
                    
                    mock_requests.Session.return_value.request.return_value = mock_response
                    self.transport.request(req["method"], req["url"], params=req["params"])
        
        # Получаем всю историю
        history = self.transport.get_request_history()
        
        # Проверяем что вся история сериализуется в JSON
        json_str = json.dumps(history, indent=2)
        self.assertIsInstance(json_str, str)
        
        # Проверяем что можно десериализовать обратно
        parsed = json.loads(json_str)
        self.assertEqual(len(parsed), len(history))
        
        # Проверяем структуру каждой записи после десериализации
        for entry in parsed:
            self.assertIn("timestamp", entry)
            self.assertIn("method", entry)
            self.assertIn("url", entry)
            self.assertIn("params", entry)
            self.assertIn("status_code", entry)
            self.assertIn("response_time_ms", entry)
            self.assertIn("error", entry)


if __name__ == '__main__':
    unittest.main()