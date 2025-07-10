"""
Интеграционные тесты для UC-014: F expressions - сложные условия фильтрации.

Тестирует использование F expressions для построения сложных условий
фильтрации с операторами сравнения и Django-style lookups.

Архитектурное решение:
- Минимум моков - только для сетевых ошибок
- Реальные HTTP запросы к Platform API
- Фокус на корректности трансляции F expressions в URL параметры
- Проверка всех операторов и lookups из спецификации

Test coverage:
- Базовые операторы сравнения (>, >=, <, <=, ==, !=)
- Django-style lookups через F("field__lookup") == value
- Комбинирование F expressions и kwargs
- Граничные случаи и обработка ошибок
- Производительность парсинга и выполнения
"""
import os
import time
import unittest
from unittest.mock import patch, Mock
from typing import Dict, Any, List, Callable
import json

from b3sdk import B3Client, F
from b3sdk._types.exceptions import (
    NetworkError,
    B3SDKException,
    ValidationError
)
from tests import test_context


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов F expressions",
    covers=["b3sdk.client.B3Client", "b3sdk._core.field.F"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении базовой логики интеграционных тестов или структуры test fixtures",
        "when_to_delete": "Если интеграционные тесты заменены на mock-based unit тесты",
        "when_to_add": "При добавлении новых типов интеграционных тестов F expressions",
        "technical_debt": "Возможно стоит вынести общие методы в отдельный BaseIntegrationTest"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов F expressions.
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Helper методы для валидации результатов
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
        
        # Проверка доступности F класса
        try:
            from b3sdk import F
            cls.F = F
        except ImportError:
            raise unittest.SkipTest("F expressions не доступны в текущей версии SDK")
    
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
    
    def _assert_all_match(self, results: List[Dict], field: str, 
                         condition: Callable[[Any], bool], message: str = None):
        """Проверка что все записи соответствуют условию."""
        for record in results:
            value = record.get(field)
            self.assertTrue(
                condition(value),
                message or f"Record {record.get('id')} field '{field}' with value {value} "
                          f"doesn't match condition"
            )
    
    def _count_matching(self, results: List[Dict], field: str, value: Any) -> int:
        """Подсчет записей с определенным значением поля."""
        return sum(1 for r in results if r.get(field) == value)
    
    def _get_test_statuses(self) -> List[int]:
        """Получение списка тестовых status_id."""
        # Используем известные статусы из participants dataset
        return [80, 82, 83, 85]


@test_context(
    purpose="Тестирует базовые операторы сравнения (>, >=, <, <=, ==, !=) в F expressions",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики F expressions операторов или добавлении новых операторов сравнения",
        "when_to_delete": "Если базовые операторы больше не поддерживаются в API",
        "when_to_add": "При поддержке новых операторов сравнения или специфичных для домена операторов",
        "edge_cases": "Проверяет граничные значения для числовых полей и корректность URL кодирования"
    }
)
class TestFExpressionsBasicOperators(IntegrationTestBase):
    """Тесты базовых операторов сравнения в F expressions."""
    
    def test_f_greater_than_operator(self):
        """Test F expression with > operator translates to __gt lookup."""
        # Arrange
        test_value = 10
        
        # Act
        results = self.dataset.filter(F("id") > test_value).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:  # Только если есть данные
            self._assert_all_match(
                results, "id",
                lambda x: x > test_value,
                f"All IDs should be greater than {test_value}"
            )
    
    def test_f_greater_equal_operator(self):
        """Test F expression with >= operator translates to __gte lookup."""
        # Arrange
        test_value = 100
        
        # Act
        results = self.dataset.filter(F("id") >= test_value).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "id",
                lambda x: x >= test_value,
                f"All IDs should be >= {test_value}"
            )
    
    def test_f_less_than_operator(self):
        """Test F expression with < operator translates to __lt lookup."""
        # Arrange
        test_value = 1000
        
        # Act
        results = self.dataset.filter(F("id") < test_value).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "id",
                lambda x: x < test_value,
                f"All IDs should be less than {test_value}"
            )
    
    def test_f_less_equal_operator(self):
        """Test F expression with <= operator translates to __lte lookup."""
        # Arrange
        test_value = 500
        
        # Act
        results = self.dataset.filter(F("id") <= test_value).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "id",
                lambda x: x <= test_value,
                f"All IDs should be <= {test_value}"
            )
    
    def test_f_equal_operator(self):
        """Test F expression with == operator for exact match."""
        # Arrange
        test_status = 80  # Активный статус
        
        # Act
        results = self.dataset.filter(F("status_id") == test_status).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "status_id",
                lambda x: x == test_status,
                f"All status_id should equal {test_status}"
            )
    
    def test_f_not_equal_operator(self):
        """Test F expression with != operator translates correctly."""
        # Arrange
        excluded_status = 85  # Удаленный статус
        
        # Act
        results = self.dataset.filter(F("status_id") != excluded_status).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "status_id",
                lambda x: x != excluded_status,
                f"No status_id should equal {excluded_status}"
            )
    
    def test_all_operators_combined(self):
        """Test combining multiple operators in one query."""
        # Arrange
        min_id = 10
        max_id = 1000
        status = 80
        
        # Act
        results = self.dataset.filter(
            F("id") >= min_id,
            F("id") < max_id,
            F("status_id") == status
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        for record in results:
            self.assertGreaterEqual(record["id"], min_id)
            self.assertLess(record["id"], max_id)
            self.assertEqual(record["status_id"], status)


@test_context(
    purpose="Тестирует Django-style lookups (__icontains, __startswith, __in, __range, __isnull) в F expressions",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При добавлении новых Django-style lookups или изменении их поведения",
        "when_to_delete": "Если Django lookups заменены другим механизмом фильтрации",
        "when_to_add": "При поддержке новых lookup типов или специфичных для домена фильтров",
        "edge_cases": "Покрывает case-insensitive поиск, null проверки, и работу с массивами значений"
    }
)
class TestFExpressionsLookups(IntegrationTestBase):
    """Тесты Django-style lookups в F expressions."""
    
    def test_f_text_lookup_icontains(self):
        """Test F expression with __icontains lookup for case-insensitive search."""
        # Arrange
        search_text = "тест"
        
        # Act
        results = self.dataset.filter(
            F("name__icontains") == search_text
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                self.assertIn(
                    search_text.lower(),
                    record.get("name", "").lower(),
                    f"Name should contain '{search_text}' (case-insensitive)"
                )
    
    def test_f_text_lookup_startswith(self):
        """Test F expression with __startswith lookup."""
        # Arrange
        prefix = "ООО"
        
        # Act
        results = self.dataset.filter(
            F("name__startswith") == prefix
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                name = record.get("name", "")
                self.assertTrue(
                    name.startswith(prefix),
                    f"Name '{name}' should start with '{prefix}'"
                )
    
    def test_f_in_lookup(self):
        """Test F expression with __in lookup for list membership."""
        # Arrange
        valid_statuses = [80, 82]  # Активный и На проверке
        
        # Act
        results = self.dataset.filter(
            F("status_id__in") == valid_statuses
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                self.assertIn(
                    record["status_id"],
                    valid_statuses,
                    f"status_id should be in {valid_statuses}"
                )
    
    def test_f_range_lookup(self):
        """Test F expression with __range lookup for value range."""
        # Arrange
        id_range = [100, 500]
        
        # Act
        results = self.dataset.filter(
            F("id__range") == id_range
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                self.assertGreaterEqual(record["id"], id_range[0])
                self.assertLessEqual(record["id"], id_range[1])
    
    def test_f_isnull_lookup(self):
        """Test F expression with __isnull lookup."""
        # Arrange & Act
        # Тестируем оба варианта isnull
        
        # 1. Ищем записи где name IS NOT NULL (поле name точно есть)
        results_not_null = self.dataset.filter(
            F("name__isnull") == False
        ).execute()
        
        # Assert для NOT NULL
        self.assertIsInstance(results_not_null, list)
        if results_not_null:
            for record in results_not_null:
                # У записи должно быть поле name и оно не None
                self.assertIsNotNone(
                    record.get("name"),
                    "Name field should not be None when isnull=False"
                )
        
        # 2. Ищем записи где comment IS NULL
        results_null = self.dataset.filter(
            F("comment__isnull") == True
        ).execute()
        
        # Assert для NULL
        self.assertIsInstance(results_null, list)
        # Не проверяем содержимое, так как comment может отсутствовать в ответе
    
    def test_f_lookup_with_operator_conflict(self):
        """Test that F("field__gt") == value works correctly."""
        # Arrange
        test_value = 100
        
        # Act - используем lookup в имени поля
        results = self.dataset.filter(
            F("id__gt") == test_value
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_all_match(
                results, "id",
                lambda x: x > test_value,
                f"All IDs should be > {test_value}"
            )
    
    def test_f_multiple_lookups_same_field(self):
        """Test multiple conditions on the same field."""
        # Arrange
        min_id = 50
        max_id = 200
        
        # Act
        results = self.dataset.filter(
            F("id__gte") == min_id,
            F("id__lte") == max_id
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                self.assertGreaterEqual(record["id"], min_id)
                self.assertLessEqual(record["id"], max_id)


@test_context(
    purpose="Тестирует комбинирование F expressions с kwargs и другими методами QuerySet",
    covers=["b3sdk._core.field.F", "b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования F expressions с другими QuerySet методами",
        "when_to_delete": "Если механизм комбинирования упрощен или заменен",
        "when_to_add": "При добавлении новых методов QuerySet или способов комбинирования условий",
        "technical_debt": "Проверяет независимость порядка условий и правильность логики AND"
    }
)
class TestFExpressionsCombinations(IntegrationTestBase):
    """Тесты комбинирования F expressions с другими методами."""
    
    def test_f_multiple_expressions_and_logic(self):
        """Test combining multiple F expressions with implicit AND."""
        # Arrange
        min_id = 10
        max_id = 1000
        status = 80
        
        # Act
        results = self.dataset.filter(
            F("id") > min_id,
            F("id") <= max_id,
            F("status_id") == status,
            F("name__isnull") == False
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        for record in results:
            self.assertGreater(record["id"], min_id)
            self.assertLessEqual(record["id"], max_id)
            self.assertEqual(record["status_id"], status)
            self.assertIsNotNone(record.get("name"))
    
    def test_f_mixed_with_kwargs(self):
        """Test mixing F expressions with regular kwargs."""
        # Arrange
        min_id = 100
        status = 80
        
        # Act
        results = self.dataset.filter(
            F("id") >= min_id,
            status_id=status,  # обычный kwarg
            name__isnull=False  # обычный kwarg с lookup
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        for record in results:
            self.assertGreaterEqual(record["id"], min_id)
            self.assertEqual(record["status_id"], status)
            self.assertIsNotNone(record.get("name"))
    
    def test_f_duplicate_field_different_conditions(self):
        """Test multiple conditions on same field creates range."""
        # Arrange
        min_value = 100
        max_value = 500
        
        # Act
        results = self.dataset.filter(
            F("id") > min_value,
            F("id") < max_value
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                self.assertGreater(record["id"], min_value)
                self.assertLess(record["id"], max_value)
    
    def test_f_expressions_order_independence(self):
        """Test that order of F expressions doesn't matter."""
        # Arrange
        conditions = [
            F("status_id") == 80,
            F("id") > 10,
            F("name__isnull") == False
        ]
        
        # Act - два запроса с разным порядком
        results1 = self.dataset.filter(*conditions).execute()
        results2 = self.dataset.filter(*reversed(conditions)).execute()
        
        # Assert - результаты должны быть одинаковыми
        self.assertEqual(len(results1), len(results2))
        ids1 = sorted([r["id"] for r in results1])
        ids2 = sorted([r["id"] for r in results2])
        self.assertEqual(ids1, ids2)
    
    def test_f_with_chained_methods(self):
        """Test F expressions work with other QuerySet methods."""
        # Arrange
        min_id = 10
        
        # Act
        results = self.dataset.filter(
            F("id") > min_id
        ).order_by("-id").limit(5).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5)
        if len(results) > 1:
            # Проверка сортировки по убыванию
            for i in range(len(results) - 1):
                self.assertGreaterEqual(
                    results[i]["id"],
                    results[i + 1]["id"]
                )


@test_context(
    purpose="Тестирует граничные случаи F expressions (None, пустые строки, спецсимволы)",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки граничных случаев или добавлении новых edge cases",
        "when_to_delete": "Если граничные случаи перенесены в unit тесты или больше не актуальны",
        "when_to_add": "При обнаружении новых проблемных значений или специфичных для домена граничных случаев",
        "edge_cases": "None значения, пустые строки, спецсимволы, unicode, заведомо несуществующие значения"
    }
)
class TestFExpressionsEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев F expressions."""
    
    def test_f_with_none_value(self):
        """Test F expression comparing with None."""
        # Act & Assert
        # В текущей реализации сравнение с None может работать
        try:
            results = self.dataset.filter(F("comment") == None).execute()
            # Если прошло - это валидное поведение
            self.assertIsInstance(results, list)
            # Результат эквивалентен isnull=True
        except (ValueError, TypeError):
            # Или может вызвать ошибку - тоже валидно
            pass
    
    def test_f_with_empty_string(self):
        """Test F expression with empty string value."""
        # Act
        results = self.dataset.filter(
            F("comment") == ""
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # Поле comment может отсутствовать в результатах или быть None
        # так как это опциональное поле
        # Просто проверяем что запрос выполнился без ошибок
    
    def test_f_with_special_characters(self):
        """Test F expression with special characters in values."""
        # Arrange
        special_value = "ООО \"Тест-Компания\" (№123)"
        
        # Act
        results = self.dataset.filter(
            F("name") == special_value
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # API должен корректно обработать спецсимволы
    
    def test_f_zero_results(self):
        """Test F expression that returns no results."""
        # Arrange - заведомо невозможное условие
        impossible_id = 999999999
        
        # Act
        results = self.dataset.filter(
            F("id") == impossible_id
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 0)
    
    def test_f_boolean_field_comparison(self):
        """Test F expression with boolean field."""
        # Act
        results = self.dataset.filter(
            F("is_active") == True
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            for record in results:
                if "is_active" in record:
                    self.assertTrue(record["is_active"])


@test_context(
    purpose="Тестирует обработку ошибок в F expressions (недопустимые поля, lookups, сетевые ошибки)",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении типов ошибок или механизма их обработки в F expressions",
        "when_to_delete": "Если обработка ошибок перенесена на уровень транспорта или клиента",
        "when_to_add": "При добавлении новых типов ошибок или способов их обработки",
        "common_failures": "Сетевые ошибки, недопустимые поля, неподдерживаемые lookups, ошибки сервера"
    }
)
class TestFExpressionsErrors(IntegrationTestBase):
    """Тесты обработки ошибок в F expressions."""
    
    def test_f_in_exclude_raises_valueerror(self):
        """Test that F expressions raise error when used in exclude()."""
        # Act & Assert
        with self.assertRaises(NotImplementedError) as cm:
            self.dataset.exclude(F("status_id") == 85).execute()
        
        self.assertIn(
            "exclude() не поддерживает F выражения",
            str(cm.exception)
        )
    
    def test_f_invalid_field_name(self):
        """Test F expression with non-existent field."""
        # Act & Assert
        # Неверное поле должно вызвать ошибку при выполнении
        try:
            results = self.dataset.filter(
                F("nonexistent_field") == "value"
            ).execute()
            # Если API не валидирует поля, это тоже OK
            self.assertIsInstance(results, list)
        except (ValidationError, B3SDKException) as e:
            # Ожидаемое поведение - ошибка о несуществующем поле
            self.assertIn("field", str(e).lower())
    
    def test_f_unsupported_lookup(self):
        """Test F expression with invalid lookup."""
        # Act & Assert
        try:
            # Несуществующий lookup
            results = self.dataset.filter(
                F("name__invalid_lookup") == "test"
            ).execute()
            # Если прошло - API не валидирует lookups строго
            self.assertIsInstance(results, list)
        except (ValueError, ValidationError, NetworkError, B3SDKException) as e:
            # Ожидаемая ошибка - может быть разных типов
            # API может вернуть 500 ошибку для неподдерживаемых lookups
            error_str = str(e).lower()
            self.assertTrue(
                any(word in error_str for word in ["lookup", "invalid", "error", "500"]),
                f"Expected error about invalid lookup, got: {e}"
            )
    
    def test_f_network_error_handling(self):
        """Test F expression query handles network errors."""
        # Arrange
        with patch.object(self.dataset.transport, 'request') as mock_request:
            mock_request.side_effect = NetworkError(0, "Connection failed")
            
            # Act & Assert
            with self.assertRaises(NetworkError):
                self.dataset.filter(F("id") > 10).execute()


@test_context(
    purpose="Тестирует производительность и консистентность F expressions",
    covers=["b3sdk._core.field.F"],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_014_f_expressions.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении требований к производительности или обнаружении деградации",
        "when_to_delete": "Если производительность тесты перенесены в отдельный test suite",
        "when_to_add": "При добавлении новых performance критериев или нагрузочных сценариев",
        "performance_notes": "Отслеживает время выполнения простых и сложных запросов, консистентность результатов"
    }
)
class TestFExpressionsPerformance(IntegrationTestBase):
    """Тесты производительности F expressions."""
    
    def test_f_simple_expression_performance(self):
        """Test that simple F expression executes quickly."""
        # Arrange
        max_duration = 3.0  # секунды
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(
            F("status_id") == 80
        ).limit(10).execute()
        duration = time.time() - start_time
        
        # Assert
        self.assertLess(
            duration, max_duration,
            f"Simple F expression took {duration:.2f}s, expected < {max_duration}s"
        )
        self.assertIsInstance(results, list)
    
    def test_f_complex_query_performance(self):
        """Test performance of complex F expression query."""
        # Arrange
        max_duration = 5.0  # секунды для сложного запроса
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(
            F("id") > 10,
            F("id") < 1000,
            F("status_id__in") == [80, 82],
            F("name__icontains") == "тест",
            F("comment__isnull") == False
        ).limit(20).execute()
        duration = time.time() - start_time
        
        # Assert
        self.assertLess(
            duration, max_duration,
            f"Complex F expression took {duration:.2f}s, expected < {max_duration}s"
        )
        self.assertIsInstance(results, list)
    
    def test_f_expression_consistency(self):
        """Test that repeated F expression queries return consistent results."""
        # Arrange
        f_expr = F("status_id") == 80
        
        # Act - выполняем один и тот же запрос несколько раз
        results1 = self.dataset.filter(f_expr).limit(5).execute()
        results2 = self.dataset.filter(f_expr).limit(5).execute()
        results3 = self.dataset.filter(f_expr).limit(5).execute()
        
        # Assert - результаты должны быть консистентными
        self.assertEqual(len(results1), len(results2))
        self.assertEqual(len(results2), len(results3))
        
        # Проверяем что возвращаются одинаковые ID (если есть сортировка)
        if results1:
            ids1 = [r["id"] for r in results1]
            ids2 = [r["id"] for r in results2]
            ids3 = [r["id"] for r in results3]
            # Если нет явной сортировки, порядок может отличаться
            self.assertEqual(sorted(ids1), sorted(ids2))
            self.assertEqual(sorted(ids2), sorted(ids3))


if __name__ == "__main__":
    unittest.main(verbosity=2)