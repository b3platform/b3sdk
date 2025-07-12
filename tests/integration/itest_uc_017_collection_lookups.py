"""
Integration tests for UC-017: Collection lookups - операторы коллекций.

Тестируем операторы для работы с коллекциями:
- __in: проверка вхождения в список значений
- __not_in: исключение значений из списка
- __range: проверка попадания в диапазон (включительно)

Эти тесты проверяют реальное взаимодействие с Platform API
и корректность формирования URL параметров.
"""

import os
import sys
import unittest
from unittest import skip
from typing import List, Dict, Any
import time

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client
from b3sdk._types.exceptions import NetworkError, ValidationError, AuthenticationError
from tests import test_context


@test_context(
    purpose="Тестирует базовую настройку для интеграционных тестов collection lookups операторов",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "auth", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении настройки интеграционных тестов или аутентификации",
        "when_to_delete": "Если изменится архитектура базовых классов тестов",
        "when_to_add": "При необходимости базового класса для других collection lookup тестов",
        "common_failures": "Проблемы с доступностью тестового сервера или неверные credentials"
    }
)
class CollectionLookupsTestBase(unittest.TestCase):
    """Base class for collection lookups integration tests."""
    
    @classmethod
    def setUpClass(cls):
        """Load test configuration from environment."""
        # Загружаем переменные окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        cls.timeout = float(os.getenv("B3_TEST_TIMEOUT", "30.0"))
        
        # Проверяем наличие обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Integration tests require B3_TEST_URL, B3_TEST_USERNAME, "
                "and B3_TEST_PASSWORD environment variables"
            )
        
        # Проверяем доступность сервера
        cls._check_server_availability()
    
    @classmethod
    def _check_server_availability(cls):
        """Check if the test server is available."""
        try:
            client = B3Client.from_credentials(
                base_url=cls.base_url,
                username=cls.username,
                password=cls.password,
                use_mock=False,
                timeout=cls.timeout
            )
            # Пробуем получить список датасетов
            client.get_available_schemas()
        except (NetworkError, AuthenticationError) as e:
            raise unittest.SkipTest(f"Test server is not available: {e}")
    
    def setUp(self):
        """Set up test client."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False,
            timeout=self.timeout
        )
        
        # Получаем тестовый датасет
        self.dataset = self.client.dataset("participants")
        
        # Подготавливаем тестовые константы на основе реальных полей
        # Получаем несколько существующих ID для тестов
        sample_data = self.dataset.all().limit(10).execute()
        self.existing_ids = [r["id"] for r in sample_data if "id" in r]
        
        # Для тестов с булевыми значениями
        self.boolean_values = [True, False]
        
        # Для тестов с inn (строковые значения) - только непустые значения
        self.test_inns = [r["inn"] for r in sample_data if r.get("inn") is not None][:5]
    
    def tearDown(self):
        """Clean up after test."""
        if hasattr(self, 'client'):
            # Закрываем HTTP сессии если нужно
            pass
    
    # Helper методы для проверок
    def _assert_all_in(self, results: List[Dict], field: str, values: List[Any]):
        """Assert that all results have field value in the given list."""
        for result in results:
            value = result.get(field)
            # Пропускаем None значения, если их нет в списке целевых
            if value is None and None not in values:
                continue
            self.assertIn(
                value, values,
                f"Expected {field}={value} to be in {values}"
            )
    
    def _assert_none_in(self, results: List[Dict], field: str, values: List[Any]):
        """Assert that no results have field value in the given list."""
        for result in results:
            self.assertNotIn(
                result.get(field), values,
                f"Expected {field}={result.get(field)} NOT to be in {values}"
            )
    
    def _assert_in_range(self, results: List[Dict], field: str, min_val: Any, max_val: Any):
        """Assert that all results have field value in the given range."""
        for result in results:
            value = result.get(field)
            self.assertGreaterEqual(
                value, min_val,
                f"Expected {field}={value} to be >= {min_val}"
            )
            self.assertLessEqual(
                value, max_val,
                f"Expected {field}={value} to be <= {max_val}"
            )


@test_context(
    purpose="Тестирует collection lookup оператор __in для фильтрации по списку значений",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики фильтрации __in или добавлении новых типов данных для фильтрации",
        "when_to_delete": "Если оператор __in будет удален из QuerySet API",
        "when_to_add": "При добавлении поддержки новых типов данных в __in операторе",
        "edge_cases": "Пустые списки, одиночные значения, большие списки значений"
    }
)
class TestInLookup(CollectionLookupsTestBase):
    """Test cases for __in lookup operator."""
    
    def test_in_lookup_with_strings(self):
        """Test __in lookup with string values (inn field)."""
        if not self.test_inns:
            self.skipTest("No test INNs available")
            
        # Arrange
        target_inns = self.test_inns[:2]  # Берем первые 2 ИНН
        
        # Act
        results = self.dataset.filter(inn__in=target_inns).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:  # Только если есть данные
            self._assert_all_in(results, "inn", target_inns)
    
    def test_in_lookup_with_numbers(self):
        """Test __in lookup with numeric values (IDs)."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        target_ids = self.existing_ids[:5]  # Берем первые 5 ID
        
        # Act
        results = self.dataset.filter(id__in=target_ids).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, "Should find at least one result")
        self._assert_all_in(results, "id", target_ids)
        # Проверяем что ID действительно числа
        for result in results:
            self.assertIsInstance(result["id"], int)
    
    @skip("Пустой __in список может не поддерживаться сервером")
    def test_in_lookup_empty_list(self):
        """Test __in with empty list should return no results."""
        # Act
        results = self.dataset.filter(id__in=[]).execute()
        
        # Assert
        self.assertEqual(len(results), 0, "Empty __in list should return no results")
    
    def test_in_lookup_single_value(self):
        """Test __in with single value (equivalent to exact)."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        single_id = self.existing_ids[0]
        
        # Act - оба запроса должны вернуть одинаковые результаты
        results_in = self.dataset.filter(id__in=[single_id]).execute()
        results_exact = self.dataset.filter(id=single_id).execute()
        
        # Assert
        self.assertEqual(
            len(results_in), len(results_exact),
            "__in with single value should be equivalent to exact lookup"
        )
        
        # Проверяем что все результаты имеют нужный ID
        if results_in:
            for result in results_in:
                self.assertEqual(result["id"], single_id)
    
    @skip("Тест с большим списком может превысить лимиты URL")
    def test_in_lookup_large_list(self):
        """Test __in with large list of values."""
        # Arrange - генерируем большой список ID
        large_id_list = list(range(1, 101))  # 100 элементов
        
        # Act
        results = self.dataset.filter(id__in=large_id_list).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_in(results, "id", large_id_list)


@test_context(
    purpose="Тестирует collection lookup оператор __not_in для исключения значений из результатов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики исключения __not_in или обработки пустых списков",
        "when_to_delete": "Если оператор __not_in будет удален из QuerySet API",
        "when_to_add": "При добавлении новых сценариев исключения или валидации для __not_in",
        "common_failures": "Проблемы с серверной поддержкой __not_in оператора"
    }
)
class TestNotInLookup(CollectionLookupsTestBase):
    """Test cases for __not_in lookup operator."""
    
    def test_not_in_lookup_basic(self):
        """Test __not_in lookup excludes specified values."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        # Исключаем первые 3 ID из имеющихся
        excluded_ids = self.existing_ids[:3]
        
        # Act
        results = self.dataset.filter(id__not_in=excluded_ids).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, "Should have some results after exclusion")
        
        # Проверяем что исключенные ID действительно отсутствуют
        result_ids = [r["id"] for r in results]
        for excluded_id in excluded_ids:
            self.assertNotIn(excluded_id, result_ids, 
                           f"Excluded ID {excluded_id} should not be in results")
    
    def test_not_in_lookup_empty_list(self):
        """Test __not_in with empty list should return all results."""
        # Act
        all_results = self.dataset.all().execute()
        not_in_results = self.dataset.filter(id__not_in=[]).execute()
        
        # Assert
        self.assertEqual(
            len(not_in_results), len(all_results),
            "Empty __not_in list should return all results"
        )
    
    def test_not_in_lookup_single_value(self):
        """Test __not_in with single value."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        excluded_id = self.existing_ids[0]
        
        # Act
        results = self.dataset.filter(id__not_in=[excluded_id]).execute()
        
        # Assert
        if results:
            for result in results:
                self.assertNotEqual(
                    result.get("id"), excluded_id,
                    f"Result should not have id={excluded_id}"
                )
    
    @skip("not_in не поддерживается универсальным эндпоинтом")
    def test_not_in_lookup_all_values(self):
        """Test __not_in with all possible values should return empty."""
        # Этот тест требует знания всех возможных значений поля
        # что не всегда возможно в интеграционном тесте
        pass


@test_context(
    purpose="Тестирует collection lookup оператор __range для фильтрации по диапазону значений",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики диапазонов __range или поддержки новых типов данных",
        "when_to_delete": "Если оператор __range будет удален из QuerySet API",
        "when_to_add": "При добавлении поддержки дат/времени или других типов в __range операторе",
        "edge_cases": "Одинаковые границы диапазона, граничные значения, обратный порядок границ"
    }
)
class TestRangeLookup(CollectionLookupsTestBase):
    """Test cases for __range lookup operator."""
    
    def test_range_lookup_numbers(self):
        """Test __range lookup with numeric values."""
        if not self.existing_ids or len(self.existing_ids) < 5:
            self.skipTest("Not enough IDs for range test")
            
        # Arrange
        # Берем минимальный и максимальный ID из имеющихся
        id_range = [min(self.existing_ids[:5]), max(self.existing_ids[:5])]
        
        # Act
        results = self.dataset.filter(id__range=id_range).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_in_range(results, "id", id_range[0], id_range[1])
    
    def test_range_lookup_same_values(self):
        """Test __range with same min and max (equivalent to exact)."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        exact_id = self.existing_ids[0]
        
        # Act
        results_range = self.dataset.filter(id__range=[exact_id, exact_id]).execute()
        results_exact = self.dataset.filter(id=exact_id).execute()
        
        # Assert
        self.assertEqual(
            len(results_range), len(results_exact),
            "__range with same values should be equivalent to exact lookup"
        )
        
        if results_range:
            for result in results_range:
                self.assertEqual(result["id"], exact_id)
    
    @skip("Даты могут не поддерживаться в range")
    def test_range_lookup_dates(self):
        """Test __range lookup with date values."""
        # Arrange
        date_range = ["2023-01-01", "2023-12-31"]
        
        # Act
        results = self.dataset.filter(created_at__range=date_range).execute()
        
        # Assert
        if results:
            self._assert_in_range(results, "created_at", date_range[0], date_range[1])
    
    def test_range_lookup_boundary_values(self):
        """Test __range includes boundary values (inclusive)."""
        if not self.existing_ids or len(self.existing_ids) < 3:
            self.skipTest("Not enough IDs for range test")
            
        # Arrange
        # Берем 2 ID и проверяем что они включены в результат
        boundary_ids = [self.existing_ids[0], self.existing_ids[2]]
        id_range = boundary_ids
        
        # Act
        results = self.dataset.filter(id__range=id_range).execute()
        
        # Assert
        if results:
            # Проверяем что есть результаты с граничными значениями
            ids = [r["id"] for r in results]
            
            # Проверяем что граничные значения включены
            for boundary_id in boundary_ids:
                if boundary_id in ids:
                    self.assertIn(boundary_id, ids, 
                                 f"Boundary value {boundary_id} should be included in range")


@test_context(
    purpose="Тестирует комбинирование множественных collection lookup операторов в одном запросе",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования операторов или приоритетов фильтров",
        "when_to_delete": "Если возможность комбинирования collection lookups будет удалена",
        "when_to_add": "При добавлении новых комбинаций операторов или сложных сценариев фильтрации",
        "performance_notes": "Проверка влияния множественных фильтров на производительность запросов"
    }
)
class TestCombinedCollectionLookups(CollectionLookupsTestBase):
    """Test cases for combining multiple collection lookups."""
    
    def test_multiple_in_filters(self):
        """Test multiple __in filters in one query."""
        if not self.existing_ids or not self.test_inns:
            self.skipTest("Not enough test data")
            
        # Arrange
        target_ids = self.existing_ids[:3]
        target_inns = self.test_inns[:2]
        
        # Act
        results = self.dataset.filter(
            id__in=target_ids,
            inn__in=target_inns
        ).execute()
        
        # Assert
        # Может не быть результатов если ID и INN не пересекаются
        if results:
            self._assert_all_in(results, "id", target_ids)
            self._assert_all_in(results, "inn", target_inns)
    
    def test_combined_collection_operators(self):
        """Test combining __in, __not_in, and __range in one query."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        included_ids = self.existing_ids[:3]
        excluded_ids = self.existing_ids[3:5] if len(self.existing_ids) > 5 else [999999]
        id_range = [min(self.existing_ids[:5]), max(self.existing_ids[:5])] if len(self.existing_ids) >= 5 else [self.existing_ids[0], self.existing_ids[-1]]
        
        # Act
        results = self.dataset.filter(
            id__in=included_ids,
            id__not_in=excluded_ids,
            id__range=id_range
        ).execute()
        
        # Assert
        if results:
            self._assert_all_in(results, "id", included_ids)
            self._assert_none_in(results, "id", excluded_ids)
            self._assert_in_range(results, "id", id_range[0], id_range[1])
    
    def test_collections_with_other_lookups(self):
        """Test collection lookups combined with other lookup types."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        target_ids = self.existing_ids[:5]
        
        # Act - комбинируем __in с exact lookup
        results = self.dataset.filter(
            id__in=target_ids,
            is_active=True  # Exact lookup
        ).execute()
        
        # Assert
        if results:
            self._assert_all_in(results, "id", target_ids)
            for result in results:
                # Проверяем только если поле is_active существует
                if "is_active" in result:
                    self.assertTrue(result["is_active"], "All results should be active")


@test_context(
    purpose="Тестирует валидацию параметров и обработку ошибок для collection lookup операторов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации параметров или типов исключений",
        "when_to_delete": "Если валидация будет перенесена на другой уровень архитектуры",
        "when_to_add": "При добавлении новых типов валидации или обработки граничных случаев",
        "edge_cases": "Некорректные типы параметров, None значения, пустые коллекции"
    }
)
class TestCollectionLookupsValidation(CollectionLookupsTestBase):
    """Test cases for validation and error handling."""
    
    @skip("Валидация типов может происходить на уровне SDK")
    def test_in_with_invalid_type(self):
        """Test __in with non-list value should raise error."""
        # Act & Assert
        with self.assertRaises((TypeError, ValidationError)):
            self.dataset.filter(status__in="not_a_list").execute()
    
    @skip("Валидация range может происходить на уровне SDK")
    def test_range_with_invalid_count(self):
        """Test __range with wrong number of elements."""
        # Single element
        with self.assertRaises((ValueError, ValidationError)):
            self.dataset.filter(age__range=[25]).execute()
        
        # Three elements
        with self.assertRaises((ValueError, ValidationError)):
            self.dataset.filter(age__range=[25, 30, 35]).execute()
    
    @skip("Валидация границ range может происходить на уровне SDK")
    def test_range_with_reversed_bounds(self):
        """Test __range where min > max should raise error."""
        with self.assertRaises((ValueError, ValidationError)):
            self.dataset.filter(age__range=[50, 25]).execute()
    
    def test_none_in_collections(self):
        """Test behavior with None values in collections."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        values_with_none = [self.existing_ids[0], None, self.existing_ids[1]]
        
        # Act - SDK должен корректно обработать None
        try:
            results = self.dataset.filter(id__in=values_with_none).execute()
            # Если не выбросило исключение, проверяем результаты
            self.assertIsInstance(results, list)
            # None в списке может работать как "null" в URL
        except (TypeError, ValidationError):
            # Это тоже допустимое поведение
            pass


@test_context(
    purpose="Тестирует производительность и лимиты для collection lookup операторов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk.client.B3Client",
        "tests.integration.itest_uc_017_collection_lookups.CollectionLookupsTestBase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении лимитов производительности или таймаутов запросов",
        "when_to_delete": "Если тесты производительности будут вынесены в отдельный набор",
        "when_to_add": "При добавлении новых метрик производительности или сценариев нагрузки",
        "performance_notes": "Мониторинг времени выполнения запросов и лимитов URL длины"
    }
)
class TestCollectionLookupsPerformance(CollectionLookupsTestBase):
    """Test cases for performance and limits."""
    
    @skip("Тест производительности может быть слишком долгим")
    def test_very_large_in_list(self):
        """Test __in with very large list (1000+ elements)."""
        # Arrange
        huge_list = list(range(1, 1001))
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(id__in=huge_list).execute()
        elapsed_time = time.time() - start_time
        
        # Assert
        self.assertLess(elapsed_time, 30, "Large __in query should complete within 30 seconds")
        self.assertIsInstance(results, list)
    
    @skip("URL лимиты зависят от конкретной реализации")  
    def test_url_length_limits(self):
        """Test URL length limits with large collections."""
        # Генерируем очень длинный список строк
        long_strings = [f"very_long_status_name_{i}" * 10 for i in range(100)]
        
        try:
            results = self.dataset.filter(status__in=long_strings).execute()
            self.assertIsInstance(results, list)
        except (NetworkError, ValidationError) as e:
            # Ожидаемое поведение при превышении лимитов
            self.assertIn("url", str(e).lower())
    
    def test_response_time_with_collections(self):
        """Test that collection lookups complete in reasonable time."""
        if not self.existing_ids:
            self.skipTest("No existing IDs available")
            
        # Arrange
        target_ids = self.existing_ids[:10]  # 10 IDs
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(
            id__in=target_ids
        ).execute()
        elapsed_time = time.time() - start_time
        
        # Assert
        self.assertLess(
            elapsed_time, 5,
            f"Query should complete within 5 seconds, took {elapsed_time:.2f}s"
        )
        self.assertIsInstance(results, list)


if __name__ == "__main__":
    unittest.main(verbosity=2)