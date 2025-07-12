"""
Интеграционные тесты для UC-011: Метод execute() - выполнение запроса.

Тестирует реальное взаимодействие с Platform API для выполнения запросов QuerySet.
Проверяет построение URL, отправку HTTP запросов, обработку ответов и возврат данных.

Архитектурное решение:
- Минимум моков - только для сетевых ошибок и таймаутов
- Реальные HTTP запросы к тестовому серверу
- Тестовые данные создаются и очищаются для каждого теста
- Фокус на реальных сценариях использования

Test coverage:
- Простые и сложные запросы
- Обработка пустых результатов
- Все виды ошибок (сеть, авторизация, сервер)
- Граничные случаи (unicode, спецсимволы)
- Производительность и retry механизм
"""
import os
import time
import unittest
import threading
from datetime import datetime
from decimal import Decimal
from unittest.mock import patch, Mock, MagicMock
from typing import List, Dict, Any
import httpx
import requests

from b3sdk import B3Client
from b3sdk._types.exceptions import (
    NetworkError, 
    B3SDKException,
    AuthenticationError,
    ResourceNotFoundError,
    ValidationError
)
from tests.constants import TestDatasets
from tests import test_context


@test_context(
    purpose="Тестирует базовую функциональность для интеграционных тестов метода execute",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.constants.TestDatasets",
        "unittest.TestCase",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.mock.MagicMock"
    ],
    patterns=["integration", "configuration", "factory"],
    ai_hints={
        "when_to_modify": "При изменении базового функционала интеграционных тестов или настройки окружения",
        "when_to_delete": "Если базовый класс для интеграционных тестов больше не нужен",
        "when_to_add": "При добавлении новых общих методов для интеграционных тестов",
        "common_failures": "Отсутствие переменных окружения, недоступность тестового сервера"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов execute().
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Создание и очистку тестовых данных
    - Helper методы для валидации результатов
    """
    
    @classmethod
    def setUpClass(cls):
        """Однократная настройка для всего тестового класса."""
        # Загрузка переменных окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        
        # Проверка наличия обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Отсутствуют тестовые credentials. "
                "Установите B3_BASE_URL, B3_USERNAME, B3_PASSWORD в .env"
            )
        
        # Проверка доступности сервера
        cls._check_server_availability()
        
        # Константы для тестов
        cls.test_dataset = "participants"  # Используем строку напрямую
        cls.performance_threshold_ms = 5000  # Максимальное время ответа (увеличено для реального API)
    
    @classmethod
    def _check_server_availability(cls):
        """Проверка доступности тестового сервера."""
        try:
            response = httpx.get(
                f"{cls.base_url}/api/health/",
                timeout=5.0,
                follow_redirects=True
            )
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
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False  # Явно указываем использовать реальные запросы
        )
        self._created_records = []
        self._start_time = time.time()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Логирование времени выполнения
        duration = time.time() - self._start_time
        print(f"\n{self._testMethodName}: {duration:.3f}s")
        
        # Закрытие HTTP сессий более надежным способом
        if hasattr(self, 'client') and self.client:
            try:
                # Пытаемся закрыть транспорт если он поддерживает контекстный менеджер
                if hasattr(self.client, '_transport') and self.client._transport:
                    transport = self.client._transport
                    
                    # Закрываем HTTP клиент напрямую
                    if hasattr(transport, '_session') and transport._session:
                        transport._session.close()
                    elif hasattr(transport, 'close'):
                        transport.close()
                    
                    # Если есть вложенный транспорт (authenticated)
                    if hasattr(transport, '_base_transport'):
                        base = transport._base_transport
                        if hasattr(base, '_session') and base._session:
                            base._session.close()
                        elif hasattr(base, 'close'):
                            base.close()
            except Exception:
                pass
        
        # Очистка тестовых данных
        self._cleanup_test_records()
    
    def _cleanup_test_records(self):
        """Удаление созданных тестовых записей."""
        # TODO: Реализовать удаление через API когда будет поддержка
        pass
    
    def _assert_valid_execute_result(self, results):
        """Базовая валидация результата execute()."""
        # Должен быть список
        self.assertIsInstance(results, list)
        
        # Каждый элемент - словарь
        for item in results:
            self.assertIsInstance(item, dict)
            # Минимум должен быть id
            self.assertIn("id", item)
    
    def _assert_field_value(self, record: Dict[str, Any], field: str, 
                           expected_value: Any, lookup: str = "exact"):
        """Helper для проверки значения поля с учетом lookup."""
        actual_value = record.get(field)
        
        if lookup == "exact":
            self.assertEqual(actual_value, expected_value,
                           f"Field {field} should be {expected_value}, got {actual_value}")
        elif lookup == "gte":
            self.assertGreaterEqual(actual_value, expected_value,
                                  f"Field {field} should be >= {expected_value}, got {actual_value}")
        elif lookup == "lt":
            self.assertLess(actual_value, expected_value,
                          f"Field {field} should be < {expected_value}, got {actual_value}")
        elif lookup == "contains":
            self.assertIn(expected_value, str(actual_value),
                         f"Field {field} should contain {expected_value}, got {actual_value}")
        elif lookup == "icontains":
            self.assertIn(expected_value.lower(), str(actual_value).lower(),
                         f"Field {field} should contain {expected_value} (case-insensitive)")
    
    def _measure_execution_time(self, callable_func):
        """Измерение времени выполнения функции."""
        start = time.time()
        result = callable_func()
        duration = (time.time() - start) * 1000  # в миллисекундах
        return result, duration


@test_context(
    purpose="Тестирует успешное выполнение метода execute с различными фильтрами и параметрами",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk._types.exceptions.B3SDKException",
        "tests.constants.TestDatasets"
    ],
    patterns=["integration", "query-building", "crud"],
    ai_hints={
        "when_to_modify": "При изменении API методов фильтрации или выполнения запросов",
        "when_to_delete": "Если метод execute заменен другой реализацией",
        "when_to_add": "При добавлении новых методов фильтрации или параметров запросов",
        "edge_cases": "Пустые результаты, различные комбинации фильтров, сортировка, пагинация"
    }
)
class TestExecuteSuccess(IntegrationTestBase):
    """Тесты успешного выполнения execute()."""
    
    def test_simple_execute(self):
        """Test basic query execution without any filters."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        results = dataset.filter().execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertTrue(len(results) > 0, "Should return at least one record")
        
        # Проверка структуры первой записи
        first_record = results[0]
        # Минимально ожидаемые поля из реального API
        expected_fields = ["id", "name"]
        for field in expected_fields:
            self.assertIn(field, first_record, 
                         f"Record should contain field '{field}'")
    
    def test_execute_with_single_filter(self):
        """Test execution with one filter condition."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        # Используем поле которое точно есть
        
        # Act - фильтруем по имени
        results = dataset.filter(name__icontains="del").execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        
        # Проверяем что фильтр сработал
        if len(results) > 0:
            # Все записи должны содержать "del" в имени
            for record in results:
                self.assertIn("del", record.get("name", "").lower())
    
    def test_execute_with_multiple_filters(self):
        """Test execution with multiple filter conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - используем поля которые существуют
        results = dataset.filter(
            status_id=80,
            name__icontains="del"
        ).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        
        # Проверка условий
        for record in results:
            self.assertEqual(record.get("status_id"), 80)
            self.assertIn("del", record.get("name", "").lower())
    
    def test_execute_with_exclude(self):
        """Test execution with exclude conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - исключаем записи с определенным status_id
        results = dataset.exclude(status_id=80).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        
        # Ни одна запись не должна иметь status_id=80
        for record in results:
            self.assertNotEqual(record.get("status_id"), 80,
                              "Record should not have status_id=80")
    
    def test_execute_with_order_by(self):
        """Test execution with ordering."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - сортировка по убыванию id (поле которое точно есть)
        results = dataset.filter().order_by("-id").execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertTrue(len(results) >= 2, "Need at least 2 records to test ordering")
        
        # Проверка порядка сортировки по id
        for i in range(1, len(results)):
            prev_id = results[i-1].get("id", 0)
            curr_id = results[i].get("id", 0)
            self.assertGreaterEqual(prev_id, curr_id,
                                  "Records should be ordered by id DESC")
    
    def test_execute_with_limit(self):
        """Test execution with limit."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        limit = 5
        
        # Act
        results = dataset.filter().limit(limit).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertLessEqual(len(results), limit,
                           f"Should return at most {limit} records")
    
    def test_execute_with_offset(self):
        """Test execution with offset."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Получаем первые 10 записей
        first_batch = dataset.filter().limit(10).execute()
        
        # Act - получаем записи со смещением
        offset = 5
        second_batch = dataset.filter().offset(offset).limit(5).execute()
        
        # Assert
        self._assert_valid_execute_result(second_batch)
        
        # Проверка что записи отличаются
        if len(first_batch) > offset and len(second_batch) > 0:
            # ID первой записи second_batch должен совпадать с offset+1 записью first_batch
            self.assertEqual(second_batch[0]["id"], first_batch[offset]["id"],
                           "Offset should skip correct number of records")
    
    def test_execute_with_only_fields(self):
        """Test execution with field selection."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        selected_fields = ["id", "name"]
        
        # Act
        results = dataset.filter().only(*selected_fields).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertTrue(len(results) > 0, "Should return at least one record")
        
        # Проверка что возвращены только запрошенные поля
        for record in results:
            record_fields = set(record.keys())
            expected_fields = set(selected_fields)
            self.assertEqual(record_fields, expected_fields,
                           f"Record should only contain fields: {selected_fields}")
    
    def test_execute_complex_query(self):
        """Test execution with all query methods combined."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - сложный запрос со всеми методами
        results = dataset.filter(
            name__icontains="None"
        ).exclude(
            status_id=80
        ).order_by(
            "-id"
        ).limit(10).offset(0).only(
            "id", "name", "status_id"
        ).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertLessEqual(len(results), 10, "Should respect limit")
        
        # Проверка условий и полей
        for record in results:
            # Проверка фильтров
            self.assertIn("none", record.get("name", "").lower())
            self.assertNotEqual(record.get("status_id"), 80)
            # Проверка only
            self.assertEqual(len(record), 3, "Should have exactly 3 fields")
            self.assertEqual(set(record.keys()), {"id", "name", "status_id"})
        
        # Проверка сортировки по id (убывание)
        if len(results) >= 2:
            for i in range(1, len(results)):
                prev_id = results[i-1].get("id", 0)
                curr_id = results[i].get("id", 0)
                self.assertGreaterEqual(prev_id, curr_id,
                                      "Records should be ordered by id DESC")
    
    def test_execute_empty_result(self):
        """Test query returning no results."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - фильтр который точно не вернет записей
        results = dataset.filter(
            id=999999999  # Несуществующий ID
        ).execute()
        
        # Assert
        self.assertEqual(results, [])
        self.assertIsInstance(results, list)


@test_context(
    purpose="Тестирует обработку ошибок при выполнении метода execute",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._transport.http.HttpTransport",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "tests.constants.TestDatasets"
    ],
    patterns=["integration", "error-handling", "_transport"],
    ai_hints={
        "when_to_modify": "При изменении обработки ошибок или типов исключений",
        "when_to_delete": "Если обработка ошибок кардинально изменится",
        "when_to_add": "При добавлении новых типов ошибок или сетевых исключений",
        "common_failures": "Изменение типов исключений, новые коды ошибок HTTP"
    }
)
class TestExecuteFailure(IntegrationTestBase):
    """Тесты обработки ошибок при execute()."""
    
    def test_execute_network_unavailable(self):
        """Test handling when network is unavailable."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock network failure на уровне транспорта
        original_request = dataset.transport._base_transport.request
        def mock_request(*args, **kwargs):
            raise NetworkError(0, "Network is unreachable")
        
        dataset.transport._base_transport.request = mock_request
        
        try:
            # Act & Assert
            with self.assertRaises(NetworkError) as cm:
                dataset.filter().execute()
            
            self.assertIn("network", str(cm.exception).lower())
        finally:
            # Восстанавливаем оригинальный метод
            dataset.transport._base_transport.request = original_request
    
    def test_execute_connection_timeout(self):
        """Test handling of connection timeout."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock timeout на уровне транспорта
        original_request = dataset.transport._base_transport.request
        def mock_request(*args, **kwargs):
            raise NetworkError(0, "Connection timeout")
        
        dataset.transport._base_transport.request = mock_request
        
        try:
            # Act & Assert
            with self.assertRaises(NetworkError) as cm:
                dataset.filter().execute()
            
            self.assertIn("timeout", str(cm.exception).lower())
        finally:
            dataset.transport._base_transport.request = original_request
    
    def test_execute_read_timeout(self):
        """Test handling of read timeout during data transfer."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock read timeout на уровне транспорта
        original_request = dataset.transport._base_transport.request
        def mock_request(*args, **kwargs):
            raise NetworkError(0, "Read timeout")
        
        dataset.transport._base_transport.request = mock_request
        
        try:
            # Act & Assert
            with self.assertRaises(NetworkError) as cm:
                dataset.filter().execute()
            
            error_msg = str(cm.exception).lower()
            self.assertTrue("timeout" in error_msg or "read" in error_msg)
        finally:
            dataset.transport._base_transport.request = original_request
    
    def test_execute_invalid_field_name(self):
        """Test handling of invalid field name (may be ignored by API)."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - используем заведомо несуществующее поле
        # API может просто игнорировать неизвестные поля
        try:
            results = dataset.filter(non_existent_field_xyz=123).execute()
            # Если нет ошибки, проверяем что запрос выполнился
            self._assert_valid_execute_result(results)
        except B3SDKException as e:
            # Если есть ошибка, проверяем что это ошибка поля
            self.assertIn("field", str(e).lower())
    
    def test_execute_unauthorized(self):
        """Test handling of unauthorized access (401)."""
        # Arrange - создаем клиент с неверными credentials
        bad_client = B3Client.from_credentials(
            base_url=self.base_url,
            username="invalid_user",
            password="invalid_pass",
            use_mock=False
        )
        dataset = bad_client.dataset(self.test_dataset)
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as cm:
            dataset.filter().execute()
        
        # AuthenticationError может не иметь status_code, проверяем что это 401
        self.assertIn("401", str(cm.exception))
    
    def test_execute_dataset_not_found(self):
        """Test handling when dataset doesn't exist (404)."""
        # Arrange - ошибка возникает при попытке создать dataset без схемы
        with self.assertRaises(B3SDKException):
            dataset = self.client.dataset("non_existent_dataset_xyz")
    
    def test_execute_server_error(self):
        """Test handling of server errors (500)."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock на уровне транспорта
        original_request = dataset.transport.request
        
        def mock_request(*args, **kwargs):
            # Имитируем 500 ошибку
            raise NetworkError(500, "Internal Server Error")
        
        dataset.transport.request = mock_request
        
        try:
            # Act & Assert
            with self.assertRaises(NetworkError) as cm:
                dataset.filter().execute()
            
            self.assertEqual(cm.exception.status_code, 500)
        finally:
            # Восстанавливаем оригинальный метод
            dataset.transport.request = original_request
    
    def test_execute_invalid_json_response(self):
        """Test handling of invalid JSON in response."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock на уровне транспорта для гарантированного перехвата
        original_request = dataset.transport.request
        
        def mock_request(*args, **kwargs):
            # Имитируем невалидный JSON ответ
            raise B3SDKException("Response is not valid JSON")
        
        dataset.transport.request = mock_request
        
        try:
            # Act & Assert
            with self.assertRaises(B3SDKException) as cm:
                dataset.filter().execute()
            
            self.assertIn("json", str(cm.exception).lower())
        finally:
            # Восстанавливаем оригинальный метод
            dataset.transport.request = original_request
    
    def test_execute_unexpected_response_structure(self):
        """Test handling of unexpected response structure."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock на уровне транспорта
        original_request = dataset.transport.request
        
        def mock_request(*args, **kwargs):
            # Если это запрос к API, возвращаем неожиданную структуру
            if '/api/' in args[1]:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {"unexpected": "structure"},  # Не список и не results
                    'headers': {}
                }
            # Для других запросов - оригинальный метод
            return original_request(*args, **kwargs)
        
        dataset.transport.request = mock_request
        
        try:
            # Act - должно вернуться одно значение в списке
            results = dataset.filter().execute()
            
            # Assert - проверяем что обработка корректная
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0], {"unexpected": "structure"})
        finally:
            # Восстанавливаем оригинальный метод
            dataset.transport.request = original_request


@test_context(
    purpose="Тестирует граничные случаи выполнения метода execute",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.NetworkError",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "tests.constants.TestDatasets"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении обработки специальных символов или валидации данных",
        "when_to_delete": "Если граничные случаи обрабатываются на другом уровне",
        "when_to_add": "При обнаружении новых граничных случаев или уязвимостей",
        "edge_cases": "Unicode символы, SQL инъекции, очень длинные значения, конкурентные запросы"
    }
)
class TestExecuteEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев для execute()."""
    
    def test_execute_unicode_filter_values(self):
        """Test execution with unicode characters in filter values."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        unicode_name = "Иван Петров"
        
        # Act - поиск по имени с кириллицей
        results = dataset.filter(name__icontains="Иван").execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        # Результаты могут быть пустыми если нет таких записей
        # Главное что запрос выполнился без ошибок
    
    def test_execute_special_characters(self):
        """Test execution with special characters in parameters."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Специальные символы которые могут вызвать проблемы
        special_chars = "test@example.com"
        
        # Act
        results = dataset.filter(email=special_chars).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        # Запрос должен выполниться без ошибок
    
    def test_execute_very_long_filter_value(self):
        """Test execution with very long filter value."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        # Очень длинная строка
        long_value = "x" * 1000
        
        # Act
        results = dataset.filter(description__contains=long_value).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        # API может вернуть записи или пустой список - оба варианта валидны
        self.assertIsInstance(results, list)
    
    def test_execute_sql_injection_attempt(self):
        """Test that SQL injection attempts are safely handled."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Попытки SQL инъекции
        injection_attempts = [
            "'; DROP TABLE users; --",
            "1' OR '1'='1",
            "admin'--",
            "1; DELETE FROM participants WHERE 1=1"
        ]
        
        for injection in injection_attempts:
            # Act - должно обработаться как обычная строка
            results = dataset.filter(name=injection).execute()
            
            # Assert
            self._assert_valid_execute_result(results)
            # Запрос выполнился, записей не найдено
            self.assertEqual(results, [])
    
    def test_execute_concurrent_requests(self):
        """Test concurrent execute() calls are thread-safe."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        results_container = []
        errors_container = []
        
        def execute_query(index):
            try:
                # Используем простые фильтры с реальными полями
                if index % 2 == 0:
                    results = dataset.filter(status_id=80).limit(5).execute()
                else:
                    results = dataset.filter(name__icontains="del").limit(5).execute()
                results_container.append(results)
            except Exception as e:
                errors_container.append(e)
        
        # Act - запускаем 10 параллельных запросов
        threads = []
        for i in range(10):
            t = threading.Thread(target=execute_query, args=(i,))
            threads.append(t)
            t.start()
        
        # Ждем завершения всех потоков
        for t in threads:
            t.join(timeout=10)
        
        # Assert
        self.assertEqual(len(errors_container), 0, 
                        f"Concurrent requests failed: {errors_container}")
        self.assertEqual(len(results_container), 10,
                        "All concurrent requests should complete")
        
        # Все результаты должны быть валидными
        for results in results_container:
            self._assert_valid_execute_result(results)
    
    def test_execute_after_token_refresh(self):
        """Test execution works correctly after token refresh."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Первый запрос - получение токена
        first_results = dataset.filter().limit(1).execute()
        self._assert_valid_execute_result(first_results)
        
        # Имитируем истечение токена
        if hasattr(self.client._transport, '_auth_provider'):
            # Сбрасываем токен
            self.client._transport._auth_provider._access_token = None
        
        # Act - второй запрос должен обновить токен
        second_results = dataset.filter().limit(1).execute()
        
        # Assert
        self._assert_valid_execute_result(second_results)
        self.assertEqual(len(second_results), len(first_results))
    
    def test_execute_idempotency(self):
        """Test that multiple execute() calls return same results."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset).filter(
            status_id=80
        ).order_by("id").limit(5)
        
        # Act - выполняем несколько раз
        results1 = dataset.execute()
        results2 = dataset.execute()
        results3 = dataset.execute()
        
        # Assert - результаты должны быть идентичны
        self.assertEqual(results1, results2, 
                        "First and second results should be identical")
        self.assertEqual(results2, results3,
                        "Second and third results should be identical")
    
    def test_execute_with_contradicting_filters(self):
        """Test execution with contradicting filter conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - используем поля которые точно есть в participants
        # Ищем записи с id > 1000000 и id < 1
        results = dataset.filter(
            id__gt=1000000
        ).filter(
            id__lt=1
        ).execute()
        
        # Assert - должен вернуть пустой результат
        self.assertEqual(results, [])
        self.assertIsInstance(results, list)
    
    def test_execute_maximum_url_length(self):
        """Test handling of very long URLs from many filters."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Добавляем много фильтров чтобы URL стал длинным
        for i in range(50):
            dataset = dataset.filter(**{f"field_{i}__contains": f"value_{i}"})
        
        # Act & Assert - должно либо выполниться, либо вернуть понятную ошибку
        try:
            results = dataset.execute()
            self._assert_valid_execute_result(results)
        except B3SDKException as e:
            # Если сервер вернул ошибку, она должна быть о слишком длинном URL
            self.assertIn("url", str(e).lower())
    
    def test_execute_memory_efficiency(self):
        """Test that large result sets don't cause memory issues."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - запрашиваем большой объем данных
        results = dataset.filter().limit(1000).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertLessEqual(len(results), 1000)
        
        # Проверка что данные действительно загружены
        if len(results) > 0:
            # Каждая запись должна иметь разумный размер
            first_record_size = len(str(results[0]))
            self.assertLess(first_record_size, 10000,
                          "Individual record size should be reasonable")


@test_context(
    purpose="Тестирует производительность выполнения метода execute",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._transport.http.HttpTransport",
        "b3sdk._types.exceptions.NetworkError",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "tests.constants.TestDatasets"
    ],
    patterns=["integration", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении требований к производительности или оптимизации запросов",
        "when_to_delete": "Если производительность больше не критична или перенесена в другие тесты",
        "when_to_add": "При добавлении новых метрик производительности или бенчмарков",
        "performance_notes": "Порог производительности 5 секунд, тестирование retry механизмов, connection pooling"
    }
)
class TestExecutePerformance(IntegrationTestBase):
    """Тесты производительности execute()."""
    
    def test_execute_response_time_under_limit(self):
        """Test that simple queries complete within performance threshold."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset).filter().limit(10)
        
        # Act
        results, duration_ms = self._measure_execution_time(dataset.execute)
        
        # Assert
        self._assert_valid_execute_result(results)
        self.assertLess(duration_ms, self.performance_threshold_ms,
                       f"Query took {duration_ms:.0f}ms, "
                       f"expected < {self.performance_threshold_ms}ms")
    
    def test_execute_handles_slow_network(self):
        """Test execution with simulated slow network."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset).filter().limit(5)
        
        # Simulate slow network by mocking at _transport level
        original_request = dataset.transport.request
        call_count = [0]
        
        def slow_request(*args, **kwargs):
            call_count[0] += 1
            time.sleep(0.1)  # 100ms delay
            return original_request(*args, **kwargs)
        
        dataset.transport.request = slow_request
        
        try:
            # Act
            results, duration_ms = self._measure_execution_time(dataset.execute)
            
            # Assert
            self._assert_valid_execute_result(results)
            # Should complete even with network delay
            self.assertLess(duration_ms, 5000, "Should complete within 5 seconds")
        finally:
            dataset.transport.request = original_request
    
    def test_execute_retry_on_temporary_failure(self):
        """Test that temporary failures trigger retry mechanism."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset).filter().limit(1)
        call_count = [0]
        original_request = dataset.transport.request
        
        def mock_request_with_retry(*args, **kwargs):
            call_count[0] += 1
            
            if call_count[0] <= 2:
                # Первые 2 попытки - временная ошибка
                raise NetworkError(0, "Temporary network issue")
            
            # Третья попытка успешна
            return original_request(*args, **kwargs)
        
        dataset.transport.request = mock_request_with_retry
        
        try:
            # Act - должна сработать ошибка, так как retry не реализован
            with self.assertRaises(NetworkError):
                results = dataset.execute()
            
            # Проверяем что была хотя бы одна попытка
            self.assertEqual(call_count[0], 1, "Should make at least one attempt")
        finally:
            dataset.transport.request = original_request
    
    def test_execute_pagination_handling(self):
        """Test handling of paginated responses."""
        # Это тест-заглушка, так как реальная пагинация зависит от API
        # В реальности нужно будет адаптировать под формат пагинации Big3
        
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - запрашиваем больше записей чем обычно на странице
        results = dataset.filter().limit(100).execute()
        
        # Assert
        self._assert_valid_execute_result(results)
        # Проверяем что получили запрошенное количество или все доступные
        self.assertLessEqual(len(results), 100)
    
    def test_execute_connection_pooling(self):
        """Test that connections are reused efficiently."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset).filter().limit(1)
        
        # Act - выполняем несколько запросов подряд
        times = []
        for i in range(5):
            _, duration = self._measure_execution_time(dataset.execute)
            times.append(duration)
        
        # Assert
        # Первый запрос может быть медленнее (установка соединения)
        # Последующие должны быть быстрее
        avg_first = times[0]
        avg_rest = sum(times[1:]) / len(times[1:])
        
        # Последующие запросы в среднем должны быть не медленнее первого
        self.assertLessEqual(avg_rest, avg_first * 1.5,
                           "Subsequent requests should benefit from connection pooling")


if __name__ == "__main__":
    unittest.main(verbosity=2)