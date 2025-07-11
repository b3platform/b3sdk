#!/usr/bin/env python3
"""
Edge case тесты для функциональности проверки подключения.

Покрывает граничные случаи и нестандартные сценарии:
- Некорректные ответы сервера
- Граничные случаи классификации ошибок
- Проверка истории запросов
- Конкурентные вызовы
"""
import unittest
from unittest.mock import patch, Mock
from typing import Dict, Any

from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует edge cases для проверки подключения",
    covers=["b3sdk.client.B3Client.test_connection", "b3sdk.client.B3Client._classify_connection_error"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.exceptions"
    ],
    patterns=["unit", "edge-case", "connection"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки нестандартных ответов",
        "when_to_delete": "Никогда - edge cases важны для надежности",
        "when_to_add": "При обнаружении новых граничных случаев в production"
    }
)
class TestConnectionEdgeCases(BaseUnitTest):
    """Edge case тесты для проверки подключения."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        self.base_url = "https://api.test.com"
        self.token = "test_token"
    
    def test_test_connection_with_empty_json_response(self):
        """Тест обработки пустого JSON в ответе."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # Сервер вернул пустой JSON
        client.transport.request = Mock(return_value={
            'success': True,
            'status_code': 200,
            'json': {},  # Пустой JSON
            'headers': {}
        })
        
        result = client.test_connection()
        
        # Проверяем базовые поля
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['auth_valid'])
        self.assertIn('response_time_ms', result)
    
    def test_test_connection_with_none_json_response(self):
        """Тест обработки None вместо JSON."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # Сервер не вернул JSON
        client.transport.request = Mock(return_value={
            'success': True,
            'status_code': 200,
            'json': None,  # None вместо dict
            'headers': {}
        })
        
        result = client.test_connection()
        
        # Должна быть корректная обработка
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['auth_valid'])
    
    def test_test_connection_non_200_success_codes(self):
        """Тест обработки успешных не-200 кодов (201, 204)."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # 201 Created - тоже успешный код
        client.transport.request = Mock(return_value={
            'success': True,
            'status_code': 201,
            'json': {},
            'headers': {}
        })
        
        result = client.test_connection()
        
        # Должен считаться успешным
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['auth_valid'])
    
    def test_classify_connection_error_all_auth_types(self):
        """Тест классификации всех типов ошибок авторизации."""
        from b3sdk import B3Client
        from b3sdk.exceptions import (
            AuthenticationError, TokenExpiredError, 
            InvalidCredentialsError, JWTError
        )
        
        client = B3Client(self.base_url, self.token)
        
        # Проверяем все подтипы AuthenticationError
        auth_errors = [
            (AuthenticationError("Auth failed"), 'auth'),
            (TokenExpiredError("Token expired"), 'auth'),
            (InvalidCredentialsError("Bad credentials"), 'auth'),
            (JWTError("JWT decode failed"), 'auth'),
        ]
        
        for error, expected_type in auth_errors:
            with self.subTest(error_class=error.__class__.__name__):
                error_type = client._classify_connection_error(error)
                self.assertEqual(error_type, expected_type)
    
    def test_classify_connection_error_unknown_exception(self):
        """Тест классификации неизвестных исключений."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # Неизвестные исключения должны классифицироваться как network
        unknown_errors = [
            ValueError("Some value error"),
            TypeError("Some type error"),
            RuntimeError("Some runtime error"),
            Exception("Generic exception")
        ]
        
        for error in unknown_errors:
            with self.subTest(error_class=error.__class__.__name__):
                error_type = client._classify_connection_error(error)
                self.assertEqual(error_type, 'network', 
                               f"{error.__class__.__name__} должен классифицироваться как 'network'")
    
    def test_test_connection_records_in_history(self):
        """Тест что test_connection записывается в историю запросов."""
        from b3sdk import B3Client
        
        # Создаем клиент с URL содержащим 'test' для автоматического mock режима
        client = B3Client.from_token("https://api.test.com", self.token, use_mock=True)
        
        # Проверяем историю до вызова
        history_before = client.get_request_history()
        initial_count = len(history_before)
        
        # Вызываем test_connection
        result = client.test_connection()
        
        # Убеждаемся что запрос прошел
        self.assertEqual(result['status'], 'ok')
        
        # Проверяем что запрос добавлен в историю
        history_after = client.get_request_history()
        self.assertGreater(len(history_after), initial_count, 
                          "Запрос должен быть добавлен в историю")
        
        # Проверяем последний запрос
        if len(history_after) > 0:
            last_request = history_after[-1]
            self.assertEqual(last_request['method'], 'GET')
            self.assertIn('/api/v1/', last_request['url'])
    
    def test_is_connected_with_malformed_test_connection_response(self):
        """Тест is_connected когда test_connection возвращает некорректную структуру."""
        from b3sdk import B3Client
        
        client = B3Client(self.base_url, self.token)
        
        # Мокаем test_connection чтобы вернуть некорректную структуру
        with patch.object(client, 'test_connection') as mock_test:
            # Случай 1: Возвращает None
            mock_test.return_value = None
            self.assertFalse(client.is_connected())
            
            # Случай 2: Возвращает строку вместо dict
            mock_test.return_value = "not a dict"
            self.assertFalse(client.is_connected())
            
            # Случай 3: Dict без поля 'status'
            mock_test.return_value = {'response_time_ms': 10.0}
            self.assertFalse(client.is_connected())
            
            # Случай 4: status не равен 'ok'
            mock_test.return_value = {'status': 'unknown'}
            self.assertFalse(client.is_connected())
    
    def test_test_connection_concurrent_calls(self):
        """Тест одновременных вызовов test_connection."""
        from b3sdk import B3Client
        import threading
        import time
        
        client = B3Client(self.base_url, self.token)
        results = []
        errors = []
        
        # Mock с небольшой задержкой для симуляции реального запроса
        def delayed_response(*args, **kwargs):
            time.sleep(0.01)  # 10ms
            return {
                'success': True,
                'status_code': 200,
                'json': {},
                'headers': {}
            }
        
        client.transport.request = Mock(side_effect=delayed_response)
        
        # Функция для потока
        def check_connection():
            try:
                result = client.test_connection()
                results.append(result)
            except Exception as e:
                errors.append(e)
        
        # Запускаем 5 потоков одновременно
        threads = []
        for _ in range(5):
            t = threading.Thread(target=check_connection)
            threads.append(t)
            t.start()
        
        # Ждем завершения
        for t in threads:
            t.join()
        
        # Проверяем результаты
        self.assertEqual(len(errors), 0, "Не должно быть ошибок при конкурентных вызовах")
        self.assertEqual(len(results), 5, "Все вызовы должны вернуть результат")
        
        # Все результаты должны быть успешными
        for result in results:
            self.assertEqual(result['status'], 'ok')
    
    def test_test_connection_with_very_long_response_time(self):
        """Тест обработки очень долгого времени ответа."""
        from b3sdk import B3Client
        import time
        
        client = B3Client(self.base_url, self.token)
        
        # Симулируем очень долгий ответ (но в пределах таймаута)
        def very_slow_response(*args, **kwargs):
            time.sleep(2)  # 2 секунды
            return {
                'success': True,
                'status_code': 200,
                'json': {},
                'headers': {}
            }
        
        client.transport.request = Mock(side_effect=very_slow_response)
        
        # Измеряем время
        start = time.time()
        result = client.test_connection()
        duration = time.time() - start
        
        # Проверяем
        self.assertEqual(result['status'], 'ok')
        self.assertGreaterEqual(result['response_time_ms'], 2000, 
                               "Время ответа должно быть >= 2000ms")
        self.assertGreaterEqual(duration, 2, 
                               "Общее время выполнения должно быть >= 2 секунд")
    
    def test_test_connection_preserves_exception_details(self):
        """Тест что test_connection сохраняет детали исключения."""
        from b3sdk import B3Client
        from b3sdk.exceptions import NetworkError
        
        client = B3Client(self.base_url, self.token)
        
        # Детальное сообщение об ошибке
        detailed_error = "Connection failed: HTTPSConnectionPool(host='api.example.com', port=443): Max retries exceeded with url: /api/v1/ (Caused by NewConnectionError('<urllib3.connection.HTTPSConnection object>: Failed to establish a new connection: [Errno -2] Name or service not known'))"
        
        client.transport.request = Mock(side_effect=NetworkError(0, detailed_error))
        
        result = client.test_connection()
        
        # Проверяем что детали сохранены
        self.assertEqual(result['error_message'], detailed_error)
        self.assertIn('HTTPSConnectionPool', result['error_message'])
        self.assertIn('Max retries exceeded', result['error_message'])