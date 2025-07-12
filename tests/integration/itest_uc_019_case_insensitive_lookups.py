"""
Integration tests for UC-019: Case-insensitive lookups.

Тестируем регистронезависимые операторы для фильтрации:
- __iexact: точное совпадение без учета регистра
- __icontains: вхождение подстроки без учета регистра
- __istartswith: начало строки без учета регистра
- __iendswith: окончание строки без учета регистра

Эти тесты проверяют реальное взаимодействие с Platform API
и корректность работы case-insensitive lookups.
"""

import os
import sys
import unittest
from typing import List, Dict, Any, Optional
import time
import random

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from tests import test_context
from b3sdk import B3Client
from b3sdk._types.exceptions import NetworkError, ValidationError, AuthenticationError


@test_context(
    purpose="Тестирует базовую инфраструктуру для регистронезависимых lookup операций",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении механизма подключения к Platform API или конфигурации окружения",
        "when_to_delete": "Если базовый класс больше не нужен или заменен другой архитектурой",
        "when_to_add": "При добавлении новой общей функциональности для case-insensitive тестов",
        "common_failures": "Недоступность тестового сервера, неправильные credentials",
        "edge_cases": "Тестирование без переменных окружения, таймауты соединения"
    }
)
class CaseInsensitiveLookupsTestBase(unittest.TestCase):
    """Base class for case-insensitive lookups integration tests."""
    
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
        """Set up test client and dataset."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False,
            timeout=self.timeout
        )
        
        # Получаем тестовый датасет
        self.dataset = self.client.dataset("participants")
        
        # Загружаем sample данные для анализа
        self.sample_data = self.dataset.all().limit(20).execute()
        
        # Подготавливаем тестовые данные
        self._prepare_test_data()
    
    def tearDown(self):
        """Clean up after test."""
        if hasattr(self, 'client'):
            # Закрываем соединения если нужно
            pass
    
    def _prepare_test_data(self):
        """Prepare test data and variations."""
        # Ищем подходящее текстовое поле для тестирования
        self.test_field = None
        self.test_value = None
        
        # Пробуем разные текстовые поля в порядке приоритета
        text_fields = ["inn", "name", "email", "full_name", "short_name"]
        
        for field in text_fields:
            for record in self.sample_data:
                value = record.get(field)
                if value and isinstance(value, str) and len(value) > 3:
                    # Для inn проверяем, что это не технический суффикс
                    if field == "inn" and "_del" in value:
                        continue
                    self.test_field = field
                    self.test_value = value
                    break
            if self.test_field:
                break
        
        if not self.test_field:
            # Используем inn из первой записи по умолчанию
            if self.sample_data and self.sample_data[0].get("inn"):
                self.test_field = "inn"
                self.test_value = self.sample_data[0]["inn"]
        
        # Генерируем варианты регистра
        if self.test_value:
            self.value_variations = self._generate_case_variations(self.test_value)
    
    def _generate_case_variations(self, text: str) -> List[str]:
        """Generate different case variations of text."""
        variations = [
            text.lower(),
            text.upper(),
            text.title(),
            self._random_case(text)
        ]
        return variations
    
    def _random_case(self, text: str) -> str:
        """Convert text to random case."""
        return ''.join(
            char.upper() if random.choice([True, False]) else char.lower()
            for char in text
        )


@test_context(
    purpose="Тестирует оператор __iexact для точного совпадения без учета регистра",
    covers=["b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_019_case_insensitive_lookups.CaseInsensitiveLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики __iexact оператора или Django lookup API",
        "when_to_delete": "Если __iexact оператор больше не поддерживается",
        "when_to_add": "При добавлении новых регистронезависимых операторов точного совпадения",
        "common_failures": "Изменение в Platform API, неконсистентность между регистрами",
        "edge_cases": "Пустые строки, NULL значения, специальные символы"
    }
)
class TestIExactLookup(CaseInsensitiveLookupsTestBase):
    """Test cases for __iexact lookup operator."""
    
    def test_iexact_basic_matching(self):
        """Test that iexact finds exact matches regardless of case."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Act - пробуем найти с разными вариантами регистра
        results_by_case = {}
        
        for variation in self.value_variations:
            kwargs = {f"{self.test_field}__iexact": variation}
            results = self.dataset.filter(**kwargs).execute()
            results_by_case[variation] = results
        
        # Assert
        # Все варианты должны вернуть одинаковое количество результатов
        counts = [len(results) for results in results_by_case.values()]
        unique_counts = set(counts)
        
        self.assertEqual(
            len(unique_counts), 1,
            f"All case variations should return same count. Got counts: {counts} "
            f"for variations: {list(results_by_case.keys())}"
        )
        
        # Если есть результаты, проверяем консистентность
        if counts[0] > 0:
            # Получаем ID из первого варианта
            first_variation = list(results_by_case.keys())[0]
            first_ids = {r["id"] for r in results_by_case[first_variation]}
            
            # Проверяем что все варианты возвращают те же ID
            for variation, results in results_by_case.items():
                result_ids = {r["id"] for r in results}
                self.assertEqual(
                    first_ids, result_ids,
                    f"Results for '{variation}' should match '{first_variation}'"
                )
    
    def test_iexact_vs_exact_comparison(self):
        """Test that iexact returns more or equal results than exact."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Act - сравниваем exact и iexact
        exact_kwargs = {f"{self.test_field}__exact": self.test_value}
        exact_results = self.dataset.filter(**exact_kwargs).execute()
        
        iexact_kwargs = {f"{self.test_field}__iexact": self.test_value}
        iexact_results = self.dataset.filter(**iexact_kwargs).execute()
        
        # Assert
        # iexact должен найти как минимум то же что и exact
        self.assertGreaterEqual(
            len(iexact_results),
            len(exact_results),
            f"iexact should find at least as many results as exact. "
            f"exact: {len(exact_results)}, iexact: {len(iexact_results)}"
        )
        
        # Все результаты exact должны быть в iexact
        if exact_results:
            exact_ids = {r["id"] for r in exact_results}
            iexact_ids = {r["id"] for r in iexact_results}
            self.assertTrue(
                exact_ids.issubset(iexact_ids),
                "All exact results should be in iexact results"
            )
    
    def test_iexact_empty_string(self):
        """Test iexact behavior with empty string."""
        # Arrange & Act
        kwargs = {f"{self.test_field}__iexact": ""}
        results = self.dataset.filter(**kwargs).execute()
        
        # Assert
        # Должны найти записи с пустым значением поля
        self.assertIsInstance(results, list)
        # Проверяем что если есть результаты, то поле действительно пустое
        for result in results[:10]:
            value = result.get(self.test_field, None)
            if value is not None:  # NULL и пустая строка - разные вещи
                self.assertEqual(value, "", f"Expected empty string in {self.test_field}")


@test_context(
    purpose="Тестирует оператор __icontains для поиска подстроки без учета регистра",
    covers=["b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_019_case_insensitive_lookups.CaseInsensitiveLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики __icontains оператора или алгоритма поиска подстрок",
        "when_to_delete": "Если __icontains оператор больше не поддерживается",
        "when_to_add": "При добавлении новых операторов поиска подстрок",
        "common_failures": "Изменение в Platform API, неправильная обработка специальных символов",
        "edge_cases": "Пустые подстроки, Unicode символы, очень длинные строки"
    }
)
class TestIContainsLookup(CaseInsensitiveLookupsTestBase):
    """Test cases for __icontains lookup operator."""
    
    def test_icontains_basic_substring(self):
        """Test that icontains finds substrings regardless of case."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Используем часть значения как подстроку
        if len(self.test_value) < 4:
            self.skipTest("Test value too short for substring test")
        
        substring = self.test_value[1:-1] if len(self.test_value) > 2 else self.test_value
        
        # Act - пробуем разные варианты регистра
        lowercase_kwargs = {f"{self.test_field}__icontains": substring.lower()}
        lowercase_results = self.dataset.filter(**lowercase_kwargs).execute()
        
        uppercase_kwargs = {f"{self.test_field}__icontains": substring.upper()}
        uppercase_results = self.dataset.filter(**uppercase_kwargs).execute()
        
        # Assert
        self.assertEqual(
            len(lowercase_results),
            len(uppercase_results),
            f"icontains should return same count for different cases of '{substring}'"
        )
        
        # Проверяем что все результаты действительно содержат подстроку
        for result in lowercase_results[:10]:
            value = result.get(self.test_field, "")
            if value:
                self.assertIn(
                    substring.lower(),
                    value.lower(),
                    f"Result should contain '{substring}' case-insensitively"
                )
    
    def test_icontains_empty_string(self):
        """Test icontains behavior with empty string."""
        # Arrange & Act
        kwargs = {f"{self.test_field}__icontains": ""}
        results = self.dataset.filter(**kwargs).execute()
        
        # Assert
        # Пустая строка должна найти все записи с непустым значением
        self.assertIsInstance(results, list)
        # Результатов должно быть много
        self.assertGreater(len(results), 0, "Empty icontains should return records")


@test_context(
    purpose="Тестирует оператор __istartswith для поиска по началу строки без учета регистра",
    covers=["b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_019_case_insensitive_lookups.CaseInsensitiveLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики __istartswith оператора или алгоритма поиска префиксов",
        "when_to_delete": "Если __istartswith оператор больше не поддерживается",
        "when_to_add": "При добавлении новых операторов поиска по префиксам",
        "common_failures": "Изменение в Platform API, неправильная обработка начальных символов",
        "edge_cases": "Пустые префиксы, короткие строки, специальные символы в начале"
    }
)
class TestIStartsWithLookup(CaseInsensitiveLookupsTestBase):
    """Test cases for __istartswith lookup operator."""
    
    def test_istartswith_basic_prefix(self):
        """Test that istartswith finds prefixes regardless of case."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Используем первые несколько символов как префикс
        prefix_len = min(3, len(self.test_value) - 1)
        if prefix_len < 1:
            self.skipTest("Test value too short for prefix test")
        
        prefix = self.test_value[:prefix_len]
        
        # Act
        results_by_case = {}
        for case_func, case_name in [(str.lower, "lower"), (str.upper, "upper")]:
            kwargs = {f"{self.test_field}__istartswith": case_func(prefix)}
            results = self.dataset.filter(**kwargs).execute()
            results_by_case[case_name] = results
        
        # Assert
        # Оба варианта должны вернуть одинаковые результаты
        self.assertEqual(
            len(results_by_case["lower"]),
            len(results_by_case["upper"]),
            f"istartswith should return same count for '{prefix}' in different cases"
        )
        
        # Проверяем что результаты действительно начинаются с префикса
        for results in results_by_case.values():
            for result in results[:10]:
                value = result.get(self.test_field, "")
                if value:
                    self.assertTrue(
                        value.lower().startswith(prefix.lower()),
                        f"Value '{value}' should start with '{prefix}' case-insensitively"
                    )


@test_context(
    purpose="Тестирует оператор __iendswith для поиска по концу строки без учета регистра",
    covers=["b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_019_case_insensitive_lookups.CaseInsensitiveLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики __iendswith оператора или алгоритма поиска суффиксов",
        "when_to_delete": "Если __iendswith оператор больше не поддерживается",
        "when_to_add": "При добавлении новых операторов поиска по суффиксам",
        "common_failures": "Изменение в Platform API, неправильная обработка конечных символов",
        "edge_cases": "Пустые суффиксы, короткие строки, специальные символы в конце"
    }
)
class TestIEndsWithLookup(CaseInsensitiveLookupsTestBase):
    """Test cases for __iendswith lookup operator."""
    
    def test_iendswith_basic_suffix(self):
        """Test that iendswith finds suffixes regardless of case."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Используем последние несколько символов как суффикс
        suffix_len = min(3, len(self.test_value) - 1)
        if suffix_len < 1:
            self.skipTest("Test value too short for suffix test")
        
        suffix = self.test_value[-suffix_len:]
        
        # Act
        lowercase_kwargs = {f"{self.test_field}__iendswith": suffix.lower()}
        lowercase_results = self.dataset.filter(**lowercase_kwargs).execute()
        
        uppercase_kwargs = {f"{self.test_field}__iendswith": suffix.upper()}
        uppercase_results = self.dataset.filter(**uppercase_kwargs).execute()
        
        # Assert
        self.assertEqual(
            len(lowercase_results),
            len(uppercase_results),
            f"iendswith should return same count for '{suffix}' in different cases"
        )
        
        # Проверяем результаты
        for result in lowercase_results[:10]:
            value = result.get(self.test_field, "")
            if value:
                self.assertTrue(
                    value.lower().endswith(suffix.lower()),
                    f"Value '{value}' should end with '{suffix}' case-insensitively"
                )


@test_context(
    purpose="Тестирует комбинированное использование регистронезависимых lookup операторов",
    covers=["b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk._core.query_builder.QueryBuilder",
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_019_case_insensitive_lookups.CaseInsensitiveLookupsTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования lookup операторов или добавлении новых комбинаций",
        "when_to_delete": "Если комбинирование case-insensitive операторов больше не поддерживается",
        "when_to_add": "При добавлении новых способов комбинирования операторов",
        "common_failures": "Конфликты между операторами, неправильная логика AND/OR",
        "edge_cases": "Противоречивые условия, пересекающиеся операторы, производительность сложных запросов"
    }
)
class TestCombinedCaseInsensitiveLookups(CaseInsensitiveLookupsTestBase):
    """Test cases for combining case-insensitive lookups."""
    
    def test_multiple_i_lookups(self):
        """Test combining multiple case-insensitive lookups."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        # Подготовим условия
        if len(self.test_value) < 4:
            self.skipTest("Test value too short for combined test")
        
        prefix = self.test_value[:2]
        suffix = self.test_value[-2:]
        
        # Act - комбинируем istartswith и iendswith
        kwargs = {
            f"{self.test_field}__istartswith": prefix.upper(),
            f"{self.test_field}__iendswith": suffix.lower()
        }
        results = self.dataset.filter(**kwargs).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        # Проверяем что результаты удовлетворяют обоим условиям
        for result in results[:10]:
            value = result.get(self.test_field, "")
            if value:
                self.assertTrue(
                    value.lower().startswith(prefix.lower()),
                    f"Value should start with '{prefix}'"
                )
                self.assertTrue(
                    value.lower().endswith(suffix.lower()),
                    f"Value should end with '{suffix}'"
                )
    
    def test_case_sensitive_vs_insensitive_count(self):
        """Compare total results between case-sensitive and case-insensitive lookups."""
        # Arrange
        if not self.test_field or not self.test_value:
            self.skipTest("No suitable text field found in test data")
        
        substring = self.test_value[:3] if len(self.test_value) > 3 else self.test_value
        
        # Act
        # Case-sensitive
        cs_kwargs = {f"{self.test_field}__contains": substring}
        cs_results = self.dataset.filter(**cs_kwargs).execute()
        
        # Case-insensitive
        ci_kwargs = {f"{self.test_field}__icontains": substring}
        ci_results = self.dataset.filter(**ci_kwargs).execute()
        
        # Assert
        # Case-insensitive должен найти больше или столько же
        self.assertGreaterEqual(
            len(ci_results),
            len(cs_results),
            "Case-insensitive should find at least as many as case-sensitive"
        )
        
        # Все case-sensitive результаты должны быть в case-insensitive
        if cs_results:
            cs_ids = {r["id"] for r in cs_results}
            ci_ids = {r["id"] for r in ci_results}
            self.assertTrue(
                cs_ids.issubset(ci_ids),
                "All case-sensitive results should be in case-insensitive results"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)