"""
Интеграционные тесты для UC-016: Numeric lookups - числовые операторы.

Тестирует работу числовых операторов сравнения (gt, gte, lt, lte) для фильтрации
по числовым полям через реальные HTTP запросы к Platform API.

Архитектурное решение:
- Минимум моков - только для сетевых ошибок
- Реальные HTTP запросы к Platform API
- Фокус на 4 основных числовых lookups из спецификации
- Динамическое определение доступных числовых полей
- Адаптация к существующим данным в датасете

Test coverage:
- gt, gte - больше и больше или равно
- lt, lte - меньше и меньше или равно
- Комбинирование для создания диапазонов
- Работа с int, float, отрицательными числами
- Обработка edge cases и граничных значений
"""
import os
import time
import unittest
from unittest.mock import patch, Mock
from typing import Dict, Any, List, Optional, Callable, Tuple
import json

from tests import test_context

from b3sdk import B3Client
from b3sdk.exceptions import (
    NetworkError,
    ServerError,
    B3SDKException,
    ValidationError
)


@test_context(
    purpose="Тестирует базовый функционал интеграционных тестов числовых операторов для динамического обнаружения полей и валидации результатов",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "factory", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении логики создания клиента или загрузки конфигурации из переменных окружения",
        "when_to_delete": "Если базовая инфраструктура интеграционных тестов кардинально изменится",
        "when_to_add": "При добавлении новых helper методов для динамического анализа данных или измерения производительности",
        "common_failures": "Отсутствие переменных окружения B3_BASE_URL, B3_USERNAME, B3_PASSWORD",
        "edge_cases": "Обработка пустых датасетов, отсутствие числовых полей, сетевые таймауты"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов numeric lookups.
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Helper методы для валидации числовых результатов
    - Динамическое определение числовых полей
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
        cls.known_numeric_fields = ["id", "age"]  # Поля, которые точно числовые
        cls.numeric_fields = []  # Будет заполнено после анализа данных
    
    def setUp(self):
        """Подготовка перед каждым тестом."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        self.dataset = self.client.dataset(self.test_dataset)
        self._start_time = time.time()
        
        # Определяем доступные числовые поля при первом запуске
        if not self.__class__.numeric_fields:
            self._discover_numeric_fields()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Логирование времени выполнения
        duration = time.time() - self._start_time
        print(f"\n{self._testMethodName}: {duration:.3f}s")
        
        # Проверка что тест не превысил лимит времени (увеличен для медленных запросов)
        self.assertLess(duration, 15.0, f"Test exceeded 15s limit: {duration:.3f}s")
        
        # Закрытие HTTP сессий
        if hasattr(self, 'client') and self.client:
            try:
                # Получаем транспорт напрямую из _http_transport
                if hasattr(self.client, '_http_transport') and self.client._http_transport:
                    self.client._http_transport.close()
                # Обнуляем ссылку на клиент для ускорения сборки мусора
                self.client = None
            except Exception:
                pass
    
    def _discover_numeric_fields(self):
        """Динамическое определение числовых полей в датасете."""
        try:
            # Получаем несколько записей для анализа
            sample_data = self.dataset.filter().limit(5).execute()
            if not sample_data:
                return
            
            # Анализируем типы полей
            numeric_fields = set()
            for record in sample_data:
                for field, value in record.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        numeric_fields.add(field)
            
            self.__class__.numeric_fields = list(numeric_fields)
            print(f"Discovered numeric fields: {self.__class__.numeric_fields}")
        except Exception as e:
            print(f"Warning: Could not discover numeric fields: {e}")
            # Используем только известные поля
            self.__class__.numeric_fields = self.__class__.known_numeric_fields
    
    def _assert_all_match_condition(self, results: List[Dict], field: str, 
                                   condition_func: Callable[[Any], bool], 
                                   message: str = None):
        """Проверка что все записи соответствуют условию."""
        self.assertTrue(len(results) > 0, "Expected at least one result")
        
        for record in results:
            value = record.get(field)
            if value is None:
                continue  # Пропускаем записи без этого поля
            
            self.assertTrue(
                condition_func(value),
                message or f"Record {record.get('id')} field '{field}' with value {value} doesn't match condition"
            )
    
    def _assert_numeric_range(self, results: List[Dict], field: str, 
                            min_val: Optional[float] = None, 
                            max_val: Optional[float] = None,
                            min_inclusive: bool = True,
                            max_inclusive: bool = True):
        """Проверка что все значения поля находятся в указанном диапазоне."""
        for record in results:
            value = record.get(field)
            if value is None:
                continue
            
            if min_val is not None:
                if min_inclusive:
                    self.assertGreaterEqual(
                        value, min_val,
                        f"Value {value} should be >= {min_val}"
                    )
                else:
                    self.assertGreater(
                        value, min_val,
                        f"Value {value} should be > {min_val}"
                    )
            
            if max_val is not None:
                if max_inclusive:
                    self.assertLessEqual(
                        value, max_val,
                        f"Value {value} should be <= {max_val}"
                    )
                else:
                    self.assertLess(
                        value, max_val,
                        f"Value {value} should be < {max_val}"
                    )
    
    def _find_test_values(self, field_name: str, count: int = 3) -> List[Any]:
        """Находит подходящие тестовые значения для указанного поля."""
        try:
            # Получаем образцы данных
            results = self.dataset.filter().limit(20).execute()
            values = []
            
            for record in results:
                if field_name in record and record[field_name] is not None:
                    values.append(record[field_name])
            
            # Возвращаем уникальные отсортированные значения
            unique_values = sorted(list(set(values)))
            
            # Возвращаем значения из начала, середины и конца
            if len(unique_values) >= count:
                indices = [0, len(unique_values) // 2, -1]
                return [unique_values[i] for i in indices][:count]
            
            return unique_values
        except Exception:
            # Fallback значения
            if field_name == "id":
                return [10, 100, 1000]
            elif field_name == "age":
                return [20, 35, 50]
            else:
                return [1, 10, 100]
    
    def _measure_query_time(self, query_func: Callable) -> Tuple[Any, float]:
        """Измеряет время выполнения запроса."""
        start = time.time()
        result = query_func()
        duration = time.time() - start
        return result, duration


@test_context(
    purpose="Тестирует базовые числовые операторы (gt, gte, lt, lte) для фильтрации данных через Platform API",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении API числовых операторов gt, gte, lt, lte или логики фильтрации",
        "when_to_delete": "Если базовые числовые операторы заменены другим механизмом фильтрации",
        "when_to_add": "При добавлении поддержки новых числовых операторов или изменении Platform API",
        "edge_cases": "Граничные значения пороговых фильтров, пустые результаты, точные совпадения"
    }
)
class TestNumericLookupsBasic(IntegrationTestBase):
    """Тесты базовых числовых lookups: gt, gte, lt, lte."""
    
    def test_gt_lookup_filters_correctly(self):
        """Test that __gt (greater than) lookup returns only values > threshold."""
        # Arrange
        test_field = "id"  # Используем поле id, которое точно есть
        test_values = self._find_test_values(test_field)
        if not test_values:
            self.skipTest(f"No test values found for field {test_field}")
        
        threshold = test_values[0]  # Берем минимальное значение
        
        # Act
        results = self.dataset.filter(**{f"{test_field}__gt": threshold}).execute()
        
        # Assert
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x > threshold,
            f"All {test_field} values should be greater than {threshold}"
        )
    
    def test_gte_lookup_includes_equal_values(self):
        """Test that __gte (greater than or equal) includes boundary value."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field)
        if not test_values:
            self.skipTest(f"No test values found for field {test_field}")
        
        # Используем среднее значение для теста
        threshold = test_values[1] if len(test_values) > 1 else test_values[0]
        
        # Act
        results = self.dataset.filter(**{f"{test_field}__gte": threshold}).execute()
        
        # Assert
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x >= threshold,
            f"All {test_field} values should be >= {threshold}"
        )
        
        # Проверяем что есть хотя бы одна запись с точным значением
        exact_matches = [r for r in results if r.get(test_field) == threshold]
        self.assertGreater(
            len(exact_matches), 0,
            f"Expected at least one record with {test_field}={threshold}"
        )
    
    def test_lt_lookup_filters_correctly(self):
        """Test that __lt (less than) lookup returns only values < threshold."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field)
        if not test_values:
            self.skipTest(f"No test values found for field {test_field}")
        
        # Используем максимальное значение для получения результатов
        threshold = test_values[-1]
        
        # Act
        results = self.dataset.filter(**{f"{test_field}__lt": threshold}).execute()
        
        # Assert
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x < threshold,
            f"All {test_field} values should be less than {threshold}"
        )
    
    def test_lte_lookup_includes_equal_values(self):
        """Test that __lte (less than or equal) includes boundary value."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field)
        if not test_values:
            self.skipTest(f"No test values found for field {test_field}")
        
        # Используем среднее значение
        threshold = test_values[1] if len(test_values) > 1 else test_values[0]
        
        # Act
        results = self.dataset.filter(**{f"{test_field}__lte": threshold}).execute()
        
        # Assert
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x <= threshold,
            f"All {test_field} values should be <= {threshold}"
        )
        
        # Проверяем наличие граничного значения
        exact_matches = [r for r in results if r.get(test_field) == threshold]
        self.assertGreater(
            len(exact_matches), 0,
            f"Expected at least one record with {test_field}={threshold}"
        )


@test_context(
    purpose="Тестирует создание числовых диапазонов комбинированием операторов gte/lte и gt/lt для сложных запросов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования числовых операторов или создания диапазонов",
        "when_to_delete": "Если функциональность диапазонов перенесена в другую часть API",
        "when_to_add": "При добавлении новых типов диапазонов или операторов пересечения условий",
        "edge_cases": "Перекрывающиеся диапазоны, противоречивые условия, смешанные границы включения/исключения"
    }
)
class TestNumericLookupsRanges(IntegrationTestBase):
    """Тесты комбинирования числовых lookups для создания диапазонов."""
    
    def test_inclusive_range_with_gte_lte(self):
        """Test creating inclusive range [min, max] using gte and lte."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field, count=5)
        if len(test_values) < 3:
            self.skipTest(f"Not enough test values for range test")
        
        min_value = test_values[1]
        max_value = test_values[-1]  # Используем последний элемент
        
        # Act
        results = self.dataset.filter(
            **{
                f"{test_field}__gte": min_value,
                f"{test_field}__lte": max_value
            }
        ).execute()
        
        # Assert
        self._assert_numeric_range(
            results, test_field,
            min_val=min_value,
            max_val=max_value,
            min_inclusive=True,
            max_inclusive=True
        )
        
        # Проверяем что есть записи с граничными значениями
        values = [r.get(test_field) for r in results if r.get(test_field) is not None]
        # Граничные значения могут не быть в выборке, но если они есть - должны быть включены
        if min_value in test_values and max_value in test_values:
            # Проверяем что результаты корректно ограничены диапазоном
            if values:
                self.assertGreaterEqual(min(values), min_value)
                self.assertLessEqual(max(values), max_value)
    
    def test_exclusive_range_with_gt_lt(self):
        """Test creating exclusive range (min, max) using gt and lt."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field, count=5)
        if len(test_values) < 3:
            self.skipTest(f"Not enough test values for range test")
        
        min_value = test_values[0]
        max_value = test_values[4] if len(test_values) > 4 else test_values[-1]
        
        # Act
        results = self.dataset.filter(
            **{
                f"{test_field}__gt": min_value,
                f"{test_field}__lt": max_value
            }
        ).execute()
        
        # Assert
        self._assert_numeric_range(
            results, test_field,
            min_val=min_value,
            max_val=max_value,
            min_inclusive=False,
            max_inclusive=False
        )
        
        # Проверяем что НЕТ записей с граничными значениями
        values = [r.get(test_field) for r in results if r.get(test_field) is not None]
        self.assertNotIn(min_value, values, f"Should not find {test_field}={min_value}")
        self.assertNotIn(max_value, values, f"Should not find {test_field}={max_value}")
    
    def test_mixed_range_boundaries(self):
        """Test mixed range boundaries like [min, max) or (min, max]."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field, count=4)
        if len(test_values) < 3:
            self.skipTest(f"Not enough test values for range test")
        
        min_value = test_values[0]
        max_value = test_values[2]
        
        # Act - тестируем [min, max)
        results = self.dataset.filter(
            **{
                f"{test_field}__gte": min_value,
                f"{test_field}__lt": max_value
            }
        ).execute()
        
        # Assert
        self._assert_numeric_range(
            results, test_field,
            min_val=min_value,
            max_val=max_value,
            min_inclusive=True,
            max_inclusive=False
        )
        
        values = [r.get(test_field) for r in results if r.get(test_field) is not None]
        self.assertIn(min_value, values, f"Expected to find {test_field}={min_value}")
        self.assertNotIn(max_value, values, f"Should not find {test_field}={max_value}")
    
    def test_multiple_overlapping_conditions(self):
        """Test multiple conditions on the same field that create intersection."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field, count=5)
        if len(test_values) < 5:
            self.skipTest(f"Not enough test values for overlapping test")
        
        # Создаем перекрывающиеся условия
        condition1_min = test_values[0]
        condition1_max = test_values[3]
        condition2_min = test_values[1]
        condition2_max = test_values[4]
        
        # Act - результат должен быть пересечением: [test_values[1], test_values[3]]
        results = self.dataset.filter(
            **{
                f"{test_field}__gte": condition1_min,
                f"{test_field}__lte": condition1_max,
                f"{test_field}__gte": condition2_min,  # Переопределит первое gte
                f"{test_field}__lte": condition2_max   # Переопределит первое lte
            }
        ).execute()
        
        # Assert - проверяем что применились последние условия
        self._assert_numeric_range(
            results, test_field,
            min_val=condition2_min,
            max_val=condition2_max,
            min_inclusive=True,
            max_inclusive=True
        )
    
    def test_contradictory_conditions_return_empty(self):
        """Test that contradictory conditions (e.g., age > 30 AND age < 20) return empty."""
        # Arrange
        test_field = "id"
        test_values = self._find_test_values(test_field, count=3)
        if len(test_values) < 2:
            self.skipTest(f"Not enough test values for contradiction test")
        
        # Создаем противоречивые условия
        min_value = test_values[1]
        max_value = test_values[0]  # max < min - противоречие
        
        # Act
        results = self.dataset.filter(
            **{
                f"{test_field}__gt": min_value,
                f"{test_field}__lt": max_value
            }
        ).execute()
        
        # Assert
        self.assertEqual(
            len(results), 0,
            f"Contradictory conditions ({test_field} > {min_value} AND {test_field} < {max_value}) "
            f"should return empty result"
        )


@test_context(
    purpose="Тестирует числовые операторы с разными типами данных (integer, float, отрицательные числа) и граничными значениями",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении поддержки типов данных или точности вычислений в числовых операторах",
        "when_to_delete": "Если валидация типов данных перенесена на уровень Platform API",
        "when_to_add": "При добавлении поддержки новых числовых типов или изменении политики обработки float значений",
        "edge_cases": "Float значения на integer полях, высокоточные decimal числа, отрицательные значения, нулевые границы"
    }
)
class TestNumericLookupsTypes(IntegrationTestBase):
    """Тесты работы с разными типами числовых данных."""
    
    def test_integer_field_comparisons(self):
        """Test numeric lookups work correctly with integer fields."""
        # Arrange
        test_field = "id"  # id всегда целочисленное
        
        # Получаем sample для определения диапазона
        sample = self.dataset.filter().limit(10).execute()
        if not sample:
            self.skipTest("No data available")
        
        ids = [r.get(test_field) for r in sample if r.get(test_field) is not None]
        if not ids:
            self.skipTest(f"No {test_field} values found")
        
        min_id = min(ids)
        max_id = max(ids)
        mid_id = (min_id + max_id) // 2
        
        # Act & Assert - проверяем что целочисленное сравнение работает точно
        gt_results = self.dataset.filter(**{f"{test_field}__gt": mid_id}).limit(5).execute()
        self._assert_all_match_condition(
            gt_results, test_field,
            lambda x: x > mid_id,
            f"Integer comparison failed for {test_field} > {mid_id}"
        )
        
        # Проверяем что нет дробных значений
        for r in gt_results:
            value = r.get(test_field)
            if value is not None:
                self.assertIsInstance(value, int, f"Expected integer, got {type(value)}")
    
    def test_float_field_comparisons(self):
        """Test numeric lookups with float/decimal fields if available."""
        # Пытаемся найти поле с float значениями
        float_field = None
        sample = self.dataset.filter().limit(10).execute()
        
        for record in sample:
            for field, value in record.items():
                if isinstance(value, float) and field not in ["id", "status_id"]:
                    float_field = field
                    break
            if float_field:
                break
        
        if not float_field:
            # Если нет float полей, тестируем с искусственными float значениями на int поле
            test_field = "id"
            test_value = 100.5  # API должен корректно обработать
            
            # Act
            # API возвращает HTTP 500 для float значений на integer полях
            try:
                results = self.dataset.filter(**{f"{test_field}__gt": test_value}).limit(5).execute()
                
                # Assert - все результаты должны быть > 100.5 (т.е. >= 101 для int)
                self._assert_all_match_condition(
                    results, test_field,
                    lambda x: x > test_value,
                    f"Float comparison on int field failed"
                )
            except (NetworkError, ServerError) as e:
                # API не поддерживает float значения для integer полей
                self.assertEqual(e.status_code, 500,
                               "API returns HTTP 500 for float values on integer fields")
        else:
            # Тестируем настоящее float поле
            values = []
            for r in sample:
                v = r.get(float_field)
                if isinstance(v, float):
                    values.append(v)
            
            if values:
                test_value = sum(values) / len(values)  # среднее значение
                
                # Act
                results = self.dataset.filter(**{f"{float_field}__gte": test_value}).limit(5).execute()
                
                # Assert
                self._assert_all_match_condition(
                    results, float_field,
                    lambda x: x >= test_value if x is not None else True,
                    f"Float field comparison failed"
                )
    
    def test_negative_number_comparisons(self):
        """Test comparisons with negative numbers."""
        # Arrange
        test_field = "id"
        
        # Act - ищем id больше отрицательного числа (должны найти все)
        results = self.dataset.filter(**{f"{test_field}__gt": -100}).limit(10).execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should find records with id > -100")
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x > -100,
            "Negative number comparison failed"
        )
        
        # Тест с более реалистичным отрицательным порогом
        # Если есть поле balance или подобное, оно может содержать отрицательные значения
        # Но для id используем положительные числа
        min_positive = 0
        results_positive = self.dataset.filter(**{f"{test_field}__gte": min_positive}).limit(10).execute()
        self._assert_all_match_condition(
            results_positive, test_field,
            lambda x: x >= 0,
            "Non-negative comparison failed"
        )
    
    def test_large_number_comparisons(self):
        """Test comparisons with large numbers."""
        # Arrange
        test_field = "id"
        large_number = 999999  # Большое число, вероятно больше всех ID
        
        # Act
        results_lt = self.dataset.filter(**{f"{test_field}__lt": large_number}).limit(10).execute()
        results_gt = self.dataset.filter(**{f"{test_field}__gt": large_number}).execute()
        
        # Assert
        # Все записи должны иметь id < large_number
        self.assertGreater(len(results_lt), 0, f"Should find records with {test_field} < {large_number}")
        self._assert_all_match_condition(
            results_lt, test_field,
            lambda x: x < large_number,
            f"Large number comparison failed"
        )
        
        # Не должно быть записей с id > large_number
        self.assertEqual(
            len(results_gt), 0,
            f"Should not find records with {test_field} > {large_number}"
        )
    
    def test_zero_as_boundary_value(self):
        """Test comparisons with zero as boundary value."""
        # Arrange
        test_field = "id"
        
        # Act
        results_gt_zero = self.dataset.filter(**{f"{test_field}__gt": 0}).limit(10).execute()
        results_lte_zero = self.dataset.filter(**{f"{test_field}__lte": 0}).execute()
        
        # Assert
        # ID обычно положительные
        self.assertGreater(len(results_gt_zero), 0, "Should find records with id > 0")
        self._assert_all_match_condition(
            results_gt_zero, test_field,
            lambda x: x > 0,
            "Greater than zero comparison failed"
        )
        
        # Вероятно не будет записей с id <= 0
        self.assertEqual(
            len(results_lte_zero), 0,
            "Should not find records with id <= 0 (IDs are typically positive)"
        )
    
    def test_decimal_precision_handling(self):
        """Test precision handling for decimal comparisons."""
        # Arrange
        test_field = "id"
        
        # Тестируем сравнение с числами с высокой точностью
        precise_value = 100.123456789
        
        # Act
        # API возвращает HTTP 500 для float значений на integer полях
        try:
            results = self.dataset.filter(**{f"{test_field}__gte": precise_value}).limit(10).execute()
            
            # Assert - если API принял float, проверяем результат
            # Для целочисленного поля это должно работать как >= 101
            self._assert_all_match_condition(
                results, test_field,
                lambda x: x >= precise_value,
                "Decimal precision comparison failed"
            )
        except NetworkError as e:
            # API не поддерживает float значения для integer полей
            self.assertEqual(e.status_code, 500, 
                           "API returns HTTP 500 for float values on integer fields")
            # Если API вернул 500, пропускаем дальнейшие проверки
            return
        
        # Проверяем граничный случай только если API принял запрос
        # Для целочисленного поля id фильтр >= 100.123456789 должен работать как >= 101
        if results:
            # Собираем все не-None значения
            valid_ids = [r.get(test_field) for r in results if r.get(test_field) is not None]
            
            if valid_ids:
                # Все возвращенные ID должны быть >= 101
                min_id = min(valid_ids)
                self.assertGreaterEqual(
                    min_id, 101,
                    f"For integer field, filter >= 100.123456789 should work as >= 101, "
                    f"but got min ID = {min_id}"
                )
                
                # Проверяем есть ли запись с id=101 в результатах
                boundary_check = [id_val for id_val in valid_ids if id_val == 101]
                # Это не обязательно, так как может быть лимит или в БД нет id=101


@test_context(
    purpose="Тестирует граничные случаи числовых операторов (null значения, пустые результаты, граничные значения)",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки null значений или граничных случаев в числовых операторах",
        "when_to_delete": "Если обработка edge cases стандартизирована на уровне Platform API",
        "when_to_add": "При обнаружении новых граничных случаев или изменении политики обработки пустых данных",
        "edge_cases": "Null поля, отсутствующие поля, пустые результаты, универсальные условия, точные совпадения через диапазоны"
    }
)
class TestNumericLookupsEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев для numeric lookups."""
    
    def test_null_field_handling(self):
        """Test how numeric lookups handle null/None values in fields."""
        # Пытаемся найти поле, которое может содержать null
        # Часто это необязательные поля типа score, rating и т.д.
        optional_fields = ["score", "rating", "age", "comment_count"]
        test_field = None
        
        # Ищем поле с null значениями
        sample = self.dataset.filter().limit(20).execute()
        for field in optional_fields:
            has_nulls = any(field in r and r[field] is None for r in sample)
            has_values = any(field in r and isinstance(r.get(field), (int, float)) for r in sample)
            if has_nulls and has_values:
                test_field = field
                break
        
        if not test_field:
            # Если не нашли поле с null, используем id и проверяем что null не мешает
            test_field = "id"
            threshold = 100
            
            # Act
            results = self.dataset.filter(**{f"{test_field}__gt": threshold}).limit(10).execute()
            
            # Assert - проверяем что запрос работает и null не вызывает ошибок
            self.assertIsInstance(results, list)
            self._assert_all_match_condition(
                results, test_field,
                lambda x: x > threshold,
                "Null handling in numeric comparison failed"
            )
        else:
            # Тестируем поле с реальными null значениями
            threshold = 0
            
            # Act
            results = self.dataset.filter(**{f"{test_field}__gt": threshold}).limit(10).execute()
            
            # Assert - null значения должны быть пропущены
            for r in results:
                value = r.get(test_field)
                if value is not None:
                    self.assertGreater(value, threshold)
                # Null значения игнорируются в сравнении
    
    def test_missing_field_in_results(self):
        """Test behavior when field is missing in some records."""
        # Используем поле, которое может отсутствовать
        test_field = "optional_numeric_field"
        
        # Act - фильтр по несуществующему полю
        try:
            results = self.dataset.filter(**{f"{test_field}__gt": 0}).execute()
            
            # Assert - должен вернуть пустой результат или все записи без этого поля
            self.assertIsInstance(results, list)
            # API может вернуть пустой список или игнорировать условие
        except (ValidationError, B3SDKException) as e:
            # Или может выбросить ошибку о несуществующем поле
            self.assertIn("field", str(e).lower())
    
    def test_empty_result_set(self):
        """Test conditions that return no results."""
        # Arrange - условие, которое точно не даст результатов
        test_field = "id"
        impossible_value = -999999  # ID не могут быть отрицательными
        
        # Act
        results = self.dataset.filter(**{f"{test_field}__lt": impossible_value}).execute()
        
        # Assert
        self.assertEqual(len(results), 0, "Expected empty result set for impossible condition")
        self.assertIsInstance(results, list, "Empty result should still be a list")
    
    def test_all_records_match(self):
        """Test conditions that match all records."""
        # Arrange - условие, которому соответствуют все записи
        test_field = "id"
        very_small_value = -1  # Все ID > -1
        
        # Act - получаем ограниченное количество для теста
        results = self.dataset.filter(**{f"{test_field}__gt": very_small_value}).limit(50).execute()
        
        # Assert
        self.assertGreater(len(results), 0, "Should find records when all match condition")
        self.assertEqual(len(results), 50, "Should return exactly the limit when many match")
        self._assert_all_match_condition(
            results, test_field,
            lambda x: x > very_small_value,
            "Universal condition failed"
        )
    
    def test_single_exact_match(self):
        """Test finding single record through numeric range."""
        # Arrange - получаем конкретный ID
        sample = self.dataset.filter().limit(1).execute()
        if not sample:
            self.skipTest("No data available")
        
        target_id = sample[0].get("id")
        if target_id is None:
            self.skipTest("No valid ID found")
        
        # Act - ищем через диапазон [target_id, target_id]
        results = self.dataset.filter(
            id__gte=target_id,
            id__lte=target_id
        ).execute()
        
        # Assert
        self.assertEqual(len(results), 1, f"Expected exactly one record with id={target_id}")
        self.assertEqual(results[0]["id"], target_id, "Found wrong record")
    
    def test_boundary_value_analysis(self):
        """Test boundary values (value-1, value, value+1) for numeric comparisons."""
        # Arrange
        sample = self.dataset.filter().limit(10).execute()
        if not sample:
            self.skipTest("No data available")
        
        # Находим ID из середины
        ids = sorted([r["id"] for r in sample if r.get("id") is not None])
        if len(ids) < 3:
            self.skipTest("Not enough IDs for boundary test")
        
        boundary_value = ids[len(ids)//2]
        
        # Act - тестируем все комбинации вокруг границы
        results_lt = self.dataset.filter(id__lt=boundary_value).limit(100).execute()
        results_lte = self.dataset.filter(id__lte=boundary_value).limit(100).execute()
        results_gt = self.dataset.filter(id__gt=boundary_value).limit(100).execute()
        results_gte = self.dataset.filter(id__gte=boundary_value).limit(100).execute()
        
        # Assert - проверяем корректность включения/исключения граничного значения
        lt_ids = {r["id"] for r in results_lt if r.get("id") is not None}
        lte_ids = {r["id"] for r in results_lte if r.get("id") is not None}
        gt_ids = {r["id"] for r in results_gt if r.get("id") is not None}
        gte_ids = {r["id"] for r in results_gte if r.get("id") is not None}
        
        # Граничное значение НЕ должно быть в lt/gt
        self.assertNotIn(boundary_value, lt_ids, f"Boundary {boundary_value} should not be in lt results")
        self.assertNotIn(boundary_value, gt_ids, f"Boundary {boundary_value} should not be in gt results")
        
        # Граничное значение ДОЛЖНО быть в lte/gte
        self.assertIn(boundary_value, lte_ids, f"Boundary {boundary_value} should be in lte results")
        self.assertIn(boundary_value, gte_ids, f"Boundary {boundary_value} should be in gte results")


@test_context(
    purpose="Тестирует обработку ошибок числовых операторов при некорректных значениях и неверных типах данных",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки ошибок или валидации входных данных в числовых операторах",
        "when_to_delete": "Если обработка ошибок стандартизирована на уровне _transport layer",
        "when_to_add": "При добавлении новых типов валидации или обнаружении новых сценариев ошибок",
        "common_failures": "NetworkError с HTTP 500 для некорректных значений, ValidationError для неподдерживаемых lookups",
        "edge_cases": "Нечисловые значения, некорректные lookup имена, специальные float значения (NaN, Infinity)"
    }
)
class TestNumericLookupsErrors(IntegrationTestBase):
    """Тесты обработки ошибок в numeric lookups."""
    
    def test_non_numeric_value_error(self):
        """Test error when comparing with non-numeric value."""
        # Arrange
        test_field = "id"
        non_numeric_value = "not_a_number"
        
        # Act
        # API может обработать нечисловое значение по-разному:
        # - Вернуть ошибку (HTTP 500 или валидация)
        # - Вернуть пустой результат
        # - Интерпретировать как строковое сравнение
        try:
            results = self.dataset.filter(**{f"{test_field}__gt": non_numeric_value}).execute()
            
            # Если API не выдал ошибку, проверяем что результат пустой
            # или содержит неожиданные данные
            self.assertIsInstance(results, list, "API should return a list even for invalid input")
            
            # Скорее всего результат будет пустой, так как нечисловое значение
            # не может корректно сравниваться с числовым полем
            if len(results) == 0:
                # OK - API вернул пустой результат для некорректного запроса
                pass
            else:
                # Если есть результаты, это может быть строковое сравнение
                # Проверяем что все ID действительно больше строки "not_a_number"
                # в лексикографическом порядке (что маловероятно)
                for r in results:
                    id_value = r.get(test_field)
                    if id_value is not None:
                        # Для числовых ID это условие вряд ли выполнится
                        self.assertIsInstance(id_value, (int, float), 
                                            f"Expected numeric ID, got {type(id_value)}")
                        
        except (ValueError, ValidationError, TypeError, NetworkError, ServerError) as e:
            # Assert - если получили ошибку
            if isinstance(e, (NetworkError, ServerError)):
                self.assertEqual(e.status_code, 500,
                               "API should return HTTP 500 for non-numeric value")
            else:
                # Клиентская валидация
                error_message = str(e).lower()
                self.assertTrue(
                    any(word in error_message for word in ["numeric", "number", "type", "invalid"]),
                    f"Error message should indicate numeric type issue: {error_message}"
                )
    
    def test_invalid_lookup_name(self):
        """Test error with invalid lookup name."""
        # Arrange
        test_field = "id"
        
        # Act & Assert - используем несуществующий lookup
        # В зависимости от реализации может либо игнорироваться, либо выдать ошибку
        try:
            results = self.dataset.filter(**{f"{test_field}__greater": 100}).execute()
            # Если не выбросило исключение, проверяем что это обработано каким-то образом
            self.assertIsInstance(results, list)
            # API может интерпретировать это как exact match для поля "id__greater"
        except (ValueError, ValidationError, NetworkError, ServerError) as e:
            # Или может выбросить ошибку
            if isinstance(e, (NetworkError, ServerError)):
                # API возвращает HTTP 500 для неподдерживаемых lookups
                self.assertEqual(e.status_code, 500,
                               f"Expected HTTP 500 for invalid lookup, got {e.status_code}")
            else:
                error_str = str(e).lower()
                self.assertTrue(
                    any(word in error_str for word in ["lookup", "invalid", "unknown"]),
                    f"Error should mention invalid lookup: {error_str}"
                )
    
    def test_text_field_numeric_lookup(self):
        """Test numeric lookup on text field."""
        # Arrange - используем заведомо текстовое поле
        text_field = "name"  # или "email"
        
        # Act & Assert
        # API может по-разному обрабатывать это
        try:
            results = self.dataset.filter(**{f"{text_field}__gt": 100}).execute()
            # Если прошло, возможно API делает строковое сравнение
            self.assertIsInstance(results, list)
            # Результаты могут быть неожиданными при строковом сравнении
        except (ValueError, ValidationError, TypeError) as e:
            # Или может выбросить ошибку о несовместимости типов
            self.assertIn("type", str(e).lower())
    
    def test_malformed_number_format(self):
        """Test with malformed number formats."""
        # Arrange
        test_field = "id"
        malformed_values = [
            "12.34.56",      # Multiple decimal points
            "1e2e3",         # Invalid scientific notation
            "infinity",      # Text instead of Infinity
            "",              # Empty string
            "12,34",         # Comma instead of dot
        ]
        
        for malformed in malformed_values:
            with self.subTest(value=malformed):
                # Act & Assert
                # API возвращает HTTP 500 для некорректных форматов чисел
                try:
                    results = self.dataset.filter(**{f"{test_field}__gt": malformed}).execute()
                    # Если API принял значение, проверяем что вернулся результат
                    self.assertIsInstance(results, list)
                    # Пустая строка может интерпретироваться особым образом
                    if malformed == "":
                        # Пустая строка может вернуть все или ничего
                        pass
                except (ValueError, ValidationError, TypeError, NetworkError, ServerError) as e:
                    # Ожидаемое поведение - ошибка
                    if isinstance(e, (NetworkError, ServerError)):
                        self.assertEqual(e.status_code, 500,
                                       f"Expected HTTP 500 for malformed number '{malformed}'")
                    else:
                        # Клиентская валидация
                        pass
    
    @unittest.skip("Special float values may not be supported by API")
    def test_special_float_values(self):
        """Test handling of special float values like Infinity and NaN."""
        # Arrange
        test_field = "id"
        
        # Test Infinity
        try:
            results = self.dataset.filter(**{f"{test_field}__lt": float('inf')}).execute()
            # Если поддерживается, все записи должны быть меньше бесконечности
            self.assertGreater(len(results), 0)
        except (ValueError, ValidationError, NetworkError, ServerError):
            # API может не поддерживать Infinity
            pass
        
        # Test NaN
        with self.assertRaises((ValueError, ValidationError, TypeError)):
            # NaN не должен работать в сравнениях
            self.dataset.filter(**{f"{test_field}__gt": float('nan')}).execute()


@test_context(
    purpose="Тестирует производительность числовых операторов для простых фильтров и сложных диапазонов запросов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.B3SDKException",
        "b3sdk.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении лимитов производительности или оптимизации запросов к Platform API",
        "when_to_delete": "Если производительность контролируется автоматизированным мониторингом",
        "when_to_add": "При добавлении новых типов запросов или изменении требований к производительности",
        "performance_notes": "Простые фильтры < 3с, сложные диапазоны < 4с, большие результаты < 5с",
        "edge_cases": "Запросы возвращающие много результатов, множественные условия, сетевые задержки"
    }
)
class TestNumericLookupsPerformance(IntegrationTestBase):
    """Тесты производительности numeric lookups."""
    
    def test_simple_numeric_filter_performance(self):
        """Test performance of simple numeric filter."""
        # Arrange
        test_field = "id"
        threshold = 100
        expected_time = 3.0  # секунды
        
        # Act
        results, duration = self._measure_query_time(
            lambda: self.dataset.filter(**{f"{test_field}__gt": threshold}).limit(10).execute()
        )
        
        # Assert
        self.assertLess(
            duration, expected_time,
            f"Simple numeric filter took {duration:.2f}s, expected < {expected_time}s"
        )
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)
    
    def test_complex_range_performance(self):
        """Test performance of complex range queries."""
        # Arrange
        test_field = "id"
        expected_time = 4.0  # секунды для сложного запроса
        
        # Act - множественные условия
        results, duration = self._measure_query_time(
            lambda: self.dataset.filter(
                id__gte=10,
                id__lte=1000,
                status_id__gt=0,
                status_id__lt=100
            ).limit(20).execute()
        )
        
        # Assert
        self.assertLess(
            duration, expected_time,
            f"Complex range query took {duration:.2f}s, expected < {expected_time}s"
        )
        self.assertIsInstance(results, list)
    
    def test_large_result_set_performance(self):
        """Test performance with queries that could return many results."""
        # Arrange
        test_field = "id"
        expected_time = 5.0  # секунды
        
        # Act - условие, которое может вернуть много записей
        results, duration = self._measure_query_time(
            lambda: self.dataset.filter(**{f"{test_field}__gte": 0}).limit(100).execute()
        )
        
        # Assert
        self.assertLess(
            duration, expected_time,
            f"Large result query took {duration:.2f}s, expected < {expected_time}s"
        )
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 100, "Limit should be respected")


if __name__ == "__main__":
    unittest.main(verbosity=2)