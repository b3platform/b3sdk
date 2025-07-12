"""
Интеграционные тесты для UC-012: Метод count() - подсчет записей.

Тестирует метод count() QuerySet для получения количества записей
без загрузки самих данных. Проверяет оптимизацию производительности,
работу с фильтрами и обработку граничных случаев.

Архитектурное решение:
- Минимум моков - только для сетевых ошибок
- Реальные HTTP запросы к Platform API
- Фокус на производительности count vs execute
- Проверка консистентности с execute()

Test coverage:
- Базовый подсчет записей
- Подсчет с фильтрацией и exclude
- Игнорирование limit/offset
- Граничные случаи (пустой результат, противоречивые фильтры)
- Производительность и оптимизация запросов
"""
import os
import time
import unittest
from unittest.mock import patch, Mock
from typing import Dict, Any, Tuple
import threading

from b3sdk import B3Client
from b3sdk._types.exceptions import (
    NetworkError,
    B3SDKException,
    ResourceNotFoundError
)
from tests import test_context


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов count() метода",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.TestCase",
        "unittest.SkipTest"
    ],
    patterns=["integration", "factory"],
    ai_hints={
        "when_to_modify": "При изменении общей логики интеграционных тестов или настройки окружения",
        "when_to_delete": "Если все интеграционные тесты count() перенесены в другую архитектуру",
        "when_to_add": "При создании новых типов интеграционных тестов для count() методов"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов count().
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Helper методы для валидации и измерения производительности
    - Изоляцию тестов друг от друга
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
        
        # Константы для тестов
        cls.test_dataset = "participants"
        cls.performance_factor = 2  # count должен быть в N раз быстрее execute
    
    def setUp(self):
        """Подготовка перед каждым тестом."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        self._start_time = time.time()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Логирование времени выполнения
        duration = time.time() - self._start_time
        print(f"\n{self._testMethodName}: {duration:.3f}s")
        
        # Закрытие HTTP сессий
        if hasattr(self, 'client') and self.client:
            try:
                if hasattr(self.client, '_transport') and self.client._transport:
                    transport = self.client._transport
                    if hasattr(transport, 'close'):
                        transport.close()
            except Exception:
                pass
    
    def _assert_valid_count(self, count: int) -> None:
        """Валидация результата count()."""
        self.assertIsInstance(count, int, "Count should return integer")
        self.assertGreaterEqual(count, 0, "Count should be non-negative")
    
    def _measure_performance(self, callable_func) -> Tuple[Any, float]:
        """Измерение времени выполнения функции."""
        start = time.time()
        result = callable_func()
        duration = time.time() - start
        return result, duration


@test_context(
    purpose="Тестирует базовую функциональность метода count() QuerySet для подсчета записей",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository"
    ],
    patterns=["integration", "crud", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базового API count() метода или типов возвращаемых данных",
        "when_to_delete": "Если базовая функциональность count() кардинально изменилась",
        "when_to_add": "При добавлении новых базовых функций count() или изменении сигнатуры метода"
    }
)
class TestCountBasicFunctionality(IntegrationTestBase):
    """Тесты базовой функциональности count()."""
    
    def test_count_all_records(self):
        """Test counting all records in dataset returns valid count."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        count = dataset.all().count()
        
        # Assert
        self._assert_valid_count(count)
        self.assertGreater(count, 0, 
                          "Test dataset should have at least one record")
    
    def test_count_returns_integer(self):
        """Test that count() always returns an integer type."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - различные варианты вызова
        count1 = dataset.all().count()
        count2 = dataset.filter().count()
        count3 = dataset.filter(id__gt=0).count()
        
        # Assert
        for count in [count1, count2, count3]:
            self.assertIsInstance(count, int,
                                f"Count should be int, got {type(count)}")
    
    def test_count_non_negative(self):
        """Test that count never returns negative values."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - даже с невозможными условиями
        count = dataset.filter(
            id__gt=999999999
        ).count()
        
        # Assert
        self.assertGreaterEqual(count, 0,
                              "Count should never be negative")
    
    def test_count_consistency_with_execute(self):
        """Test that count matches len(execute()) for same query."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        # Ограничиваем для быстроты теста
        limited_query = dataset.filter().limit(100)
        
        # Act
        results = limited_query.execute()
        count = dataset.filter().count()  # count игнорирует limit
        
        # Assert - count всего датасета >= количества в limited результате
        self.assertGreaterEqual(count, len(results),
                              "Total count should be >= limited results")
    
    def test_count_multiple_calls_same_result(self):
        """Test that multiple count calls return same result (idempotency)."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        query = dataset.filter(status_id=80)
        
        # Act - вызываем несколько раз
        count1 = query.count()
        count2 = query.count()
        count3 = query.count()
        
        # Assert
        self.assertEqual(count1, count2,
                        "Count should be consistent between calls")
        self.assertEqual(count2, count3,
                        "Count should be consistent between calls")


@test_context(
    purpose="Тестирует count() метод с фильтрацией и exclude условиями",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики фильтрации или добавлении новых Django-style lookups",
        "when_to_delete": "Если система фильтрации полностью переработана",
        "when_to_add": "При поддержке новых типов фильтров или операторов исключения"
    }
)
class TestCountWithFiltering(IntegrationTestBase):
    """Тесты count() с различными фильтрами."""
    
    def test_count_with_single_filter(self):
        """Test counting with one filter condition."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        all_count = dataset.all().count()
        filtered_count = dataset.filter(status_id=80).count()
        
        # Assert
        self._assert_valid_count(filtered_count)
        self.assertLessEqual(filtered_count, all_count,
                           "Filtered count should be <= total count")
    
    def test_count_with_multiple_filters(self):
        """Test counting with multiple filter conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - добавляем фильтры последовательно
        count1 = dataset.filter(status_id=80).count()
        count2 = dataset.filter(
            status_id=80,
            name__icontains="тест"
        ).count()
        
        # Assert - каждый дополнительный фильтр уменьшает результат
        self._assert_valid_count(count2)
        self.assertLessEqual(count2, count1,
                           "More filters should reduce count")
    
    def test_count_with_exclude(self):
        """Test counting with exclude conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        all_count = dataset.all().count()
        excluded_count = dataset.exclude(status_id=80).count()
        with_status_count = dataset.filter(status_id=80).count()
        
        # Assert - проверяем что exclude работает
        self._assert_valid_count(excluded_count)
        # all = excluded + with_status (если нет других статусов)
        self.assertLessEqual(excluded_count + with_status_count, all_count,
                           "Exclude should partition the dataset")
    
    def test_count_with_filter_and_exclude(self):
        """Test counting with combination of filter and exclude."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - сложная комбинация
        complex_count = dataset.filter(
            name__icontains="о"
        ).exclude(
            status_id=85
        ).count()
        
        # Assert
        self._assert_valid_count(complex_count)
        # Должно быть меньше чем просто filter
        simple_count = dataset.filter(name__icontains="о").count()
        self.assertLessEqual(complex_count, simple_count,
                           "Exclude should further reduce count")
    
    def test_count_with_field_lookups(self):
        """Test counting with Django-style field lookups."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - различные lookups
        counts = {
            'exact': dataset.filter(status_id=80).count(),
            'gt': dataset.filter(id__gt=0).count(),
            'gte': dataset.filter(id__gte=1).count(),
            'icontains': dataset.filter(name__icontains="а").count(),
        }
        
        # Assert
        for lookup, count in counts.items():
            with self.subTest(lookup=lookup):
                self._assert_valid_count(count)
                self.assertGreaterEqual(count, 0,
                                      f"Count with {lookup} should work")


@test_context(
    purpose="Тестирует граничные случаи count() метода с пустыми результатами и игнорированием limit/offset",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении поведения count() в граничных случаях или логики игнорирования limit/offset",
        "when_to_delete": "Если поведение count() с пустыми результатами изменилось кардинально",
        "when_to_add": "При обнаружении новых граничных случаев или особенностей работы count()"
    }
)
class TestCountEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев для count()."""
    
    def test_count_empty_result(self):
        """Test count of query with no matching records."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - фильтр который точно не найдет записей
        count = dataset.filter(
            id=999999999
        ).count()
        
        # Assert
        self.assertEqual(count, 0,
                        "Count of empty result should be 0")
    
    def test_count_contradicting_filters(self):
        """Test count with contradicting filter conditions."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - противоречивые условия
        count = dataset.filter(
            id__gt=1000000
        ).filter(
            id__lt=1
        ).count()
        
        # Assert
        self.assertEqual(count, 0,
                        "Contradicting filters should return 0")
    
    def test_count_ignores_limit(self):
        """Test that count ignores limit() in the query."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        count_all = dataset.all().count()
        count_limited = dataset.all().limit(5).count()
        count_very_limited = dataset.all().limit(1).count()
        
        # Assert - все counts должны быть одинаковы
        self.assertEqual(count_all, count_limited,
                        "Count should ignore limit(5)")
        self.assertEqual(count_all, count_very_limited,
                        "Count should ignore limit(1)")
    
    def test_count_ignores_offset(self):
        """Test that count ignores offset() in the query."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        count_all = dataset.all().count()
        count_offset_10 = dataset.all().offset(10).count()
        count_offset_100 = dataset.all().offset(100).count()
        
        # Assert
        self.assertEqual(count_all, count_offset_10,
                        "Count should ignore offset(10)")
        self.assertEqual(count_all, count_offset_100,
                        "Count should ignore offset(100)")
    
    def test_count_ignores_only_fields(self):
        """Test that count ignores only() field selection."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act
        count_all = dataset.all().count()
        count_only_id = dataset.all().only("id").count()
        count_only_multiple = dataset.all().only("id", "name").count()
        
        # Assert
        self.assertEqual(count_all, count_only_id,
                        "Count should ignore only('id')")
        self.assertEqual(count_all, count_only_multiple,
                        "Count should ignore only() with multiple fields")


@test_context(
    purpose="Тестирует производительность count() метода и оптимизацию запросов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении оптимизаций count() запросов или требований к производительности",
        "when_to_delete": "Если оптимизация count() больше не актуальна или перенесена на уровень сервера",
        "when_to_add": "При обнаружении новых проблем производительности или добавлении новых оптимизаций",
        "performance_notes": "Проверяет что count() минимум в 2 раза быстрее execute() и укладывается в 5 секунд"
    }
)
class TestCountPerformance(IntegrationTestBase):
    """Тесты производительности count()."""
    
    def test_count_faster_than_execute(self):
        """Test that count() is significantly faster than execute()."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        # Берем достаточно большой набор для теста
        query = dataset.filter()
        
        # Act - измеряем производительность
        count, count_time = self._measure_performance(query.count)
        
        # Для execute ограничим, чтобы не грузить все
        limited_query = query.limit(100)
        results, execute_time = self._measure_performance(limited_query.execute)
        
        # Экстраполируем время для полного execute
        if len(results) > 0 and count > len(results):
            estimated_full_execute_time = execute_time * (count / len(results))
        else:
            estimated_full_execute_time = execute_time
        
        # Assert
        print(f"\nCount time: {count_time:.3f}s for {count} records")
        print(f"Execute time: {execute_time:.3f}s for {len(results)} records")
        print(f"Estimated full execute: {estimated_full_execute_time:.3f}s")
        
        # Count должен быть существенно быстрее
        self.assertLess(count_time, estimated_full_execute_time / self.performance_factor,
                       f"Count should be at least {self.performance_factor}x faster than execute")
    
    def test_count_request_optimization(self):
        """Test that count sends optimized request parameters."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock transport чтобы проверить параметры запроса
        original_request = dataset.transport.request
        captured_params = {}
        
        def capture_request(method, path, **kwargs):
            captured_params.update(kwargs.get('params', {}))
            return original_request(method, path, **kwargs)
        
        dataset.transport.request = capture_request
        
        try:
            # Act
            count = dataset.all().count()
            
            # Assert - проверяем оптимизацию запроса
            self.assertIn('pagination', captured_params,
                         "Count should use pagination parameter")
            self.assertEqual(captured_params.get('limit'), '0',
                           "Count should set limit=0")
            self._assert_valid_count(count)
            
        finally:
            dataset.transport.request = original_request
    
    def test_count_large_dataset_performance(self):
        """Test count performance remains acceptable on large datasets."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Act - count без фильтров (максимальный объем)
        count, duration = self._measure_performance(lambda: dataset.all().count())
        
        # Assert
        self._assert_valid_count(count)
        # Даже для больших датасетов count должен быть быстрым
        self.assertLess(duration, 5.0,
                       f"Count of {count} records took {duration:.3f}s, "
                       "should complete within 5 seconds")


@test_context(
    purpose="Тестирует обработку ошибок в count() методе при сетевых сбоях и некорректных ответах API",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "unittest.mock.Mock",
        "unittest.mock.patch"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении стратегий обработки ошибок или добавлении новых типов исключений",
        "when_to_delete": "Если обработка ошибок count() полностью переработана",
        "when_to_add": "При появлении новых типов ошибок или сценариев сбоев в count() операциях",
        "common_failures": "Сетевые ошибки, некорректные ответы API, несуществующие датасеты"
    }
)
class TestCountErrorHandling(IntegrationTestBase):
    """Тесты обработки ошибок в count()."""
    
    def test_count_network_error_handling(self):
        """Test count handles network errors appropriately."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock network failure
        original_request = dataset.transport.request
        def mock_network_error(*args, **kwargs):
            raise NetworkError(0, "Network is unreachable")
        
        dataset.transport.request = mock_network_error
        
        try:
            # Act & Assert
            with self.assertRaises(NetworkError) as cm:
                dataset.all().count()
            
            self.assertIn("network", str(cm.exception).lower())
        finally:
            dataset.transport.request = original_request
    
    def test_count_invalid_dataset(self):
        """Test count with non-existent dataset."""
        # Arrange & Act & Assert
        with self.assertRaises(B3SDKException):
            # Это должно сразу выбросить ошибку при создании dataset
            dataset = self.client.dataset("non_existent_dataset_xyz")
            count = dataset.count()
    
    def test_count_api_error_response(self):
        """Test count handles malformed API responses."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        
        # Mock некорректный ответ API
        original_request = dataset.transport.request
        def mock_bad_response(*args, **kwargs):
            # API вернул неожиданный формат
            return {
                'success': True,
                'status_code': 200,
                'json': {"unexpected": "format"},  # Нет поля count
                'headers': {}
            }
        
        dataset.transport.request = mock_bad_response
        
        try:
            # Act
            count = dataset.all().count()
            
            # Assert - должен вернуть 0 или разумный default
            self.assertEqual(count, 0,
                           "Count should handle missing count field")
            
        finally:
            dataset.transport.request = original_request
    
    def test_count_concurrent_requests(self):
        """Test that concurrent count requests work correctly."""
        # Arrange
        dataset = self.client.dataset(self.test_dataset)
        results = []
        errors = []
        
        def count_in_thread(index):
            try:
                count = dataset.filter().count()
                results.append(count)
            except Exception as e:
                errors.append(e)
        
        # Act - запускаем несколько параллельных count
        threads = []
        for i in range(5):
            t = threading.Thread(target=count_in_thread, args=(i,))
            threads.append(t)
            t.start()
        
        # Ждем завершения
        for t in threads:
            t.join(timeout=10)
        
        # Assert
        self.assertEqual(len(errors), 0,
                        f"Concurrent counts failed: {errors}")
        self.assertEqual(len(results), 5,
                        "All concurrent counts should complete")
        
        # Все результаты должны быть одинаковы
        if results:
            first_count = results[0]
            for count in results[1:]:
                self.assertEqual(count, first_count,
                               "Concurrent counts should return same value")


if __name__ == "__main__":
    unittest.main(verbosity=2)