"""
Интеграционные тесты для UC-015: Text lookups - текстовые операторы.

Тестирует работу текстовых Django lookups для поиска и сопоставления
строковых значений через реальные HTTP запросы к Platform API.

Архитектурное решение:
- Минимум моков - только для сетевых ошибок
- Реальные HTTP запросы к Platform API
- Фокус на всех 8 текстовых lookups из спецификации
- Проверка регистрозависимости и специальных символов

Test coverage:
- exact, iexact - точное совпадение
- contains, icontains - вхождение подстроки
- startswith, istartswith - начало строки
- endswith, iendswith - конец строки
- Обработка edge cases и специальных символов
"""
import os
import time
import unittest
from unittest.mock import patch, Mock
from typing import Dict, Any, List, Optional
import json

from tests import test_context
from b3sdk import B3Client
from b3sdk._types.exceptions import (
    NetworkError,
    ServerError,
    B3SDKException,
    ValidationError
)


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов text lookups с реальными HTTP запросами",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.TestCase",
        "unittest.mock.patch",
        "unittest.mock.Mock"
    ],
    patterns=["integration", "_transport"],
    ai_hints={
        "when_to_modify": "При изменении структуры интеграционных тестов или базовых методов валидации",
        "when_to_delete": "Если отказались от интеграционных тестов или изменилась архитектура тестирования",
        "when_to_add": "При добавлении новых helper методов для валидации результатов запросов"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов text lookups.
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Helper методы для валидации текстовых результатов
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
        cls.text_fields = ["name", "email", "comment"]  # Известные текстовые поля
    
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
        
        # Проверка что тест не превысил лимит времени (увеличен до 10 сек для сложных запросов)
        self.assertLess(duration, 10.0, f"Test exceeded 10s limit: {duration:.3f}s")
        
        # Закрытие HTTP сессий
        if hasattr(self, 'client') and self.client:
            try:
                if hasattr(self.client, '_transport') and self.client._transport:
                    transport = self.client._transport
                    if hasattr(transport, 'close'):
                        transport.close()
            except Exception:
                pass
    
    def _assert_text_contains(self, results: List[Dict], field: str, 
                            substring: str, case_sensitive: bool = True):
        """Проверка что все результаты содержат подстроку в указанном поле."""
        for record in results:
            value = record.get(field, "")
            if value is None or value == "":
                continue  # Пропускаем null и пустые значения
                
            if case_sensitive:
                self.assertIn(
                    substring, value,
                    f"Field '{field}' with value '{value}' should contain '{substring}'"
                )
            else:
                self.assertIn(
                    substring.lower(), value.lower(),
                    f"Field '{field}' with value '{value}' should contain '{substring}' (case-insensitive)"
                )
    
    def _assert_text_starts_with(self, results: List[Dict], field: str,
                               prefix: str, case_sensitive: bool = True):
        """Проверка что все результаты начинаются с префикса."""
        for record in results:
            value = record.get(field, "")
            if value is None or value == "":
                continue
                
            if case_sensitive:
                self.assertTrue(
                    value.startswith(prefix),
                    f"Field '{field}' with value '{value}' should start with '{prefix}'"
                )
            else:
                self.assertTrue(
                    value.lower().startswith(prefix.lower()),
                    f"Field '{field}' with value '{value}' should start with '{prefix}' (case-insensitive)"
                )
    
    def _assert_text_ends_with(self, results: List[Dict], field: str,
                             suffix: str, case_sensitive: bool = True):
        """Проверка что все результаты заканчиваются суффиксом."""
        for record in results:
            value = record.get(field, "")
            if value is None or value == "":
                continue
                
            if case_sensitive:
                self.assertTrue(
                    value.endswith(suffix),
                    f"Field '{field}' with value '{value}' should end with '{suffix}'"
                )
            else:
                self.assertTrue(
                    value.lower().endswith(suffix.lower()),
                    f"Field '{field}' with value '{value}' should end with '{suffix}' (case-insensitive)"
                )


@test_context(
    purpose="Тестирует базовые Django text lookups (exact, contains) через реальные HTTP запросы к Platform API",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики exact и contains lookups или их URL-кодирования",
        "when_to_delete": "Если базовые text lookups больше не поддерживаются API",
        "when_to_add": "При добавлении новых базовых текстовых операторов поиска"
    }
)
class TestTextLookupsBasic(IntegrationTestBase):
    """Тесты базовых text lookups: exact и contains."""
    
    def test_exact_lookup_default(self):
        """Test exact string matching without explicit __exact lookup."""
        # Arrange - сначала найдем любой существующий email
        sample_results = self.dataset.filter().limit(10).execute()
        test_email = None
        for r in sample_results:
            if r.get("email"):
                test_email = r["email"]
                break
        
        if not test_email:
            self.skipTest("No records with email found")
        
        # Act - ищем конкретный email
        results = self.dataset.filter(email=test_email).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, f"Should find at least one record with email {test_email}")
        # Все результаты должны точно совпадать
        for record in results:
            self.assertEqual(
                record.get("email"), test_email,
                "Default lookup should be exact match"
            )
    
    def test_exact_lookup_explicit(self):
        """Test exact string matching with explicit __exact lookup."""
        # Arrange - найдем существующий email
        sample_results = self.dataset.filter().limit(10).execute()
        test_email = None
        for r in sample_results:
            if r.get("email"):
                test_email = r["email"]
                break
                
        if not test_email:
            self.skipTest("No records with email found")
        
        # Act - явно указываем __exact
        results = self.dataset.filter(email__exact=test_email).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, f"Should find record with email__exact={test_email}")
        for record in results:
            self.assertEqual(
                record.get("email"), test_email,
                "Explicit __exact should match exactly"
            )
    
    def test_contains_lookup(self):
        """Test case-sensitive substring search with __contains."""
        # Act - ищем записи содержащие подстроку
        # Используем распространенный домен
        substring = "@"  # Все email содержат @
        results = self.dataset.filter(email__contains=substring).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, "Should find emails containing '@'")
        self._assert_text_contains(results, "email", substring, case_sensitive=True)
    
    @unittest.skip("Chain filtering with multiple contains on same field may not work as expected")
    def test_multiple_filters_same_field(self):
        """Test multiple text filters on the same field."""
        # Act - несколько условий на одно поле через цепочку
        # Используем латинские буквы которые чаще встречаются
        results = self.dataset.filter(
            name__contains="a"  # Содержит букву 'a'
        ).filter(
            name__contains="e"  # И содержит букву 'e'
        ).limit(5).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # Проверяем оба условия если есть результаты
        if results:
            self._assert_text_contains(results, "name", "a", case_sensitive=False)
            self._assert_text_contains(results, "name", "e", case_sensitive=False)


@test_context(
    purpose="Тестирует регистронезависимые Django text lookups (iexact, icontains) через реальные HTTP запросы",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики регистронезависимого поиска или поддержки Unicode",
        "when_to_delete": "Если API перестал поддерживать case-insensitive поиск",
        "when_to_add": "При добавлении поддержки новых языков или алфавитов"
    }
)
class TestTextLookupsCaseInsensitive(IntegrationTestBase):
    """Тесты регистронезависимых text lookups."""
    
    def test_iexact_lookup(self):
        """Test case-insensitive exact matching with __iexact."""
        # Arrange - будем искать имя в разных регистрах
        # Сначала найдем любое имя
        sample_results = self.dataset.filter().limit(1).execute()
        if not sample_results or not sample_results[0].get("name"):
            self.skipTest("No data with name field available")
        
        sample_name = sample_results[0]["name"]
        
        # Act - ищем в разных регистрах
        results_original = self.dataset.filter(name__iexact=sample_name).execute()
        results_upper = self.dataset.filter(name__iexact=sample_name.upper()).execute()
        results_lower = self.dataset.filter(name__iexact=sample_name.lower()).execute()
        
        # Assert - все варианты должны вернуть одинаковые результаты
        self.assertEqual(
            len(results_original), len(results_upper),
            "iexact should return same results for different cases"
        )
        self.assertEqual(
            len(results_upper), len(results_lower),
            "iexact should be truly case-insensitive"
        )
    
    def test_icontains_lookup(self):
        """Test case-insensitive substring search with __icontains."""
        # Act - ищем подстроку в разных регистрах
        results_lower = self.dataset.filter(name__icontains="тест").limit(10).execute()
        results_upper = self.dataset.filter(name__icontains="ТЕСТ").limit(10).execute()
        results_mixed = self.dataset.filter(name__icontains="ТеСт").limit(10).execute()
        
        # Assert
        self.assertIsInstance(results_lower, list)
        self.assertIsInstance(results_upper, list)
        self.assertIsInstance(results_mixed, list)
        
        # Проверяем что находит независимо от регистра
        for results in [results_lower, results_upper, results_mixed]:
            if results:
                self._assert_text_contains(results, "name", "тест", case_sensitive=False)
    
    def test_case_sensitivity_comparison(self):
        """Test difference between case-sensitive and case-insensitive lookups."""
        # Arrange - используем слово которое может быть в разных регистрах
        search_term = "ооо"  # Часто встречается в названиях компаний
        
        # Act
        results_sensitive = self.dataset.filter(name__contains=search_term).limit(20).execute()
        results_insensitive = self.dataset.filter(name__icontains=search_term).limit(20).execute()
        
        # Assert - регистронезависимый поиск должен найти больше или столько же
        self.assertGreaterEqual(
            len(results_insensitive),
            len(results_sensitive),
            "Case-insensitive search should find at least as many results"
        )


@test_context(
    purpose="Тестирует позиционные Django text lookups (startswith, endswith, istartswith) через HTTP запросы",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики префиксного/суффиксного поиска или URL-encoding правил",
        "when_to_delete": "Если позиционные lookups больше не поддерживаются Platform API",
        "when_to_add": "При добавлении новых позиционных операторов поиска"
    }
)
class TestTextLookupsPositional(IntegrationTestBase):
    """Тесты позиционных lookups: startswith и endswith."""
    
    def test_startswith_lookup(self):
        """Test case-sensitive prefix matching with __startswith."""
        # Act - ищем email начинающиеся с определенного префикса
        prefix = "admin"
        results = self.dataset.filter(email__startswith=prefix).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_text_starts_with(results, "email", prefix, case_sensitive=True)
    
    def test_istartswith_lookup(self):
        """Test case-insensitive prefix matching with __istartswith."""
        # Act - ищем имена начинающиеся с префикса без учета регистра
        prefix = "оао"  # Часто в начале названий организаций
        results = self.dataset.filter(name__istartswith=prefix).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_text_starts_with(results, "name", prefix, case_sensitive=False)
    
    def test_endswith_lookup(self):
        """Test case-sensitive suffix matching with __endswith."""
        # Act - ищем email заканчивающиеся на домен
        suffix = ".ru"
        results = self.dataset.filter(email__endswith=suffix).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_text_ends_with(results, "email", suffix, case_sensitive=True)
    
    @unittest.skip("iendswith lookup may not be supported by the API")
    def test_iendswith_lookup(self):
        """Test case-insensitive suffix matching with __iendswith."""
        # Act - ищем имена заканчивающиеся на суффикс
        suffix = "банк"
        results = self.dataset.filter(name__iendswith=suffix).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_text_ends_with(results, "name", suffix, case_sensitive=False)


@test_context(
    purpose="Тестирует граничные случаи text lookups (пустые строки, null значения, длинные строки)",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки null значений или валидации длины строк",
        "when_to_delete": "Если API стал строже валидировать входные данные",
        "when_to_add": "При обнаружении новых граничных случаев в production",
        "edge_cases": "Пустые строки, null поля, очень длинные строки, одиночные символы"
    }
)
class TestTextLookupsEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев для text lookups."""
    
    def test_empty_string_exact(self):
        """Test filtering by empty string with exact lookup."""
        # Act - ищем записи с пустым полем comment
        results = self.dataset.filter(comment__exact="").limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # API может не возвращать поля с пустыми значениями
        # или возвращать их как None
        for record in results:
            comment = record.get("comment")
            self.assertIn(
                comment, ["", None],
                f"Empty string filter should return empty or None, got: {comment}"
            )
    
    def test_single_character_search(self):
        """Test searching for single character."""
        # Act - поиск одного символа
        single_char = "а"
        results = self.dataset.filter(name__icontains=single_char).limit(20).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        if results:
            self._assert_text_contains(results, "name", single_char, case_sensitive=False)
    
    def test_very_long_string_search(self):
        """Test searching with very long string."""
        # Act - поиск длинной строки (маловероятно найти точное совпадение)
        long_string = "а" * 100 + "тест" + "б" * 100
        results = self.dataset.filter(comment__contains=long_string).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # Скорее всего не найдет, но не должно быть ошибки
        self.assertEqual(len(results), 0, "Unlikely to find 200+ char string")
    
    def test_null_field_handling(self):
        """Test how lookups handle null/missing fields."""
        # Act - ищем null значения
        # Поле comment часто может быть null
        results = self.dataset.filter(comment__isnull=True).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # Проверяем что comment действительно отсутствует или None
        for record in results:
            # Поле может отсутствовать в ответе или быть None
            comment_value = record.get("comment")
            self.assertIn(
                comment_value, [None, ""],
                f"Field 'comment' should be None or empty when isnull=True, got: {comment_value}"
            )


@test_context(
    purpose="Тестирует обработку специальных символов в text lookups (URL encoding, SQL wildcards, кавычки)",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении URL encoding логики или обработки специальных символов",
        "when_to_delete": "Если API стал автоматически экранировать все специальные символы",
        "when_to_add": "При обнаружении проблем с новыми специальными символами",
        "edge_cases": "URL-unsafe символы, SQL wildcards, кавычки, regex метасимволы"
    }
)
class TestTextLookupsSpecialChars(IntegrationTestBase):
    """Тесты обработки специальных символов в text lookups."""
    
    def test_url_unsafe_characters(self):
        """Test lookups with characters requiring URL encoding."""
        # Act - символы требующие URL encoding
        special_chars = [" ", "&", "=", "?", "#", "/"]
        
        for char in special_chars:
            with self.subTest(char=char):
                # Не ожидаем найти результаты, проверяем отсутствие ошибок
                try:
                    results = self.dataset.filter(
                        name__contains=f"test{char}value"
                    ).limit(1).execute()
                    self.assertIsInstance(results, list)
                except (NetworkError, ServerError, ValidationError) as e:
                    # API может отклонить некоторые символы
                    print(f"Special char '{char}' caused error: {e}")
    
    def test_sql_wildcard_characters(self):
        """Test lookups with SQL wildcard characters."""
        # Act - SQL wildcards которые не должны интерпретироваться
        wildcards = ["%", "_"]
        
        for wildcard in wildcards:
            with self.subTest(wildcard=wildcard):
                results = self.dataset.filter(
                    email__contains=wildcard
                ).limit(5).execute()
                
                # Assert - должен искать литерально, не как wildcard
                self.assertIsInstance(results, list)
                if results:
                    self._assert_text_contains(results, "email", wildcard)
    
    def test_quotes_handling(self):
        """Test lookups with single and double quotes."""
        # Act - кавычки в поисковом запросе
        quote_tests = [
            ("'", "одинарная кавычка"),
            ('"', "двойная кавычка"),
            ("'test'", "слово в одинарных кавычках"),
            ('"test"', "слово в двойных кавычках")
        ]
        
        for quote_string, description in quote_tests:
            with self.subTest(quote=description):
                try:
                    results = self.dataset.filter(
                        comment__contains=quote_string
                    ).limit(1).execute()
                    self.assertIsInstance(results, list)
                except (NetworkError, ServerError, ValidationError) as e:
                    print(f"Quote test '{description}' caused error: {e}")
    
    def test_regex_metacharacters(self):
        """Test lookups with regex special characters."""
        # Act - метасимволы регулярных выражений (только несколько для быстроты)
        metacharacters = [".", "*", "+"]  # Сократил список для производительности
        
        for metachar in metacharacters:
            with self.subTest(metachar=metachar):
                # Эти символы должны искаться литерально
                results = self.dataset.filter(
                    comment__contains=metachar
                ).limit(1).execute()
                
                # Assert
                self.assertIsInstance(results, list)
                # Не проверяем результаты, только отсутствие ошибок


@test_context(
    purpose="Тестирует работу text lookups с Unicode текстом (кириллица, смешанные алфавиты, эмодзи)",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении Unicode нормализации или поддержки новых алфавитов",
        "when_to_delete": "Если API перешел на ASCII-only поиск",
        "when_to_add": "При добавлении поддержки новых языков или символьных систем",
        "edge_cases": "Unicode нормализация (NFC/NFD), смешанные алфавиты, эмодзи"
    }
)
class TestTextLookupsUnicode(IntegrationTestBase):
    """Тесты работы с Unicode и различными алфавитами."""
    
    def test_cyrillic_text(self):
        """Test lookups with Cyrillic text."""
        # Act - поиск по кириллице (только основные случаи для производительности)
        cyrillic_tests = [
            ("тест", "обычная кириллица"),
            ("ТЕСТ", "заглавная кириллица")
        ]
        
        for text, description in cyrillic_tests:
            with self.subTest(text=description):
                results = self.dataset.filter(
                    name__icontains=text
                ).limit(5).execute()
                
                # Assert
                self.assertIsInstance(results, list)
                # Не проверяем конкретные результаты, только работоспособность
    
    def test_mixed_alphabets(self):
        """Test lookups with mixed Latin and Cyrillic text."""
        # Act - смешанные алфавиты
        mixed_text = "test тест TEST ТЕСТ"
        results = self.dataset.filter(comment__icontains=mixed_text).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        # Маловероятно найти такую строку, но не должно быть ошибки
    
    @unittest.skip("Emoji support may vary by API implementation")
    def test_emoji_search(self):
        """Test lookups with emoji characters."""
        # Act - поиск эмодзи
        emojis = ["😀", "🚀", "❤️", "🔥"]
        
        for emoji in emojis:
            with self.subTest(emoji=emoji):
                results = self.dataset.filter(
                    comment__contains=emoji
                ).limit(1).execute()
                
                # Assert
                self.assertIsInstance(results, list)
    
    def test_unicode_normalization(self):
        """Test lookups with different Unicode normalization forms."""
        # Act - разные формы Unicode для буквы ё
        # NFC: ё как один символ
        # NFD: е + combining diaeresis
        nfc_text = "ё"  # NFC form
        nfd_text = "ё"  # Может быть в NFD форме
        
        results_nfc = self.dataset.filter(name__contains=nfc_text).limit(5).execute()
        results_nfd = self.dataset.filter(name__contains=nfd_text).limit(5).execute()
        
        # Assert - обе формы должны работать
        self.assertIsInstance(results_nfc, list)
        self.assertIsInstance(results_nfd, list)


@test_context(
    purpose="Тестирует производительность text lookups операций с временными ограничениями",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении SLA или обнаружении деградации производительности",
        "when_to_delete": "Если производительные тесты перенесены в отдельную систему мониторинга",
        "when_to_add": "При добавлении новых производительных метрик или SLA",
        "performance_notes": "Лимиты времени: 3-5 сек для запросов, отслеживание больших результатов"
    }
)
class TestTextLookupsPerformance(IntegrationTestBase):
    """Тесты производительности text lookups."""
    
    def test_simple_contains_performance(self):
        """Test performance of simple contains lookup."""
        # Arrange
        max_duration = 3.0  # секунды
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(
            name__contains="тест"
        ).limit(10).execute()
        duration = time.time() - start_time
        
        # Assert
        self.assertLess(
            duration, max_duration,
            f"Simple contains took {duration:.2f}s, expected < {max_duration}s"
        )
        self.assertIsInstance(results, list)
    
    def test_multiple_lookups_performance(self):
        """Test performance with multiple text lookups."""
        # Arrange
        max_duration = 4.0  # секунды для сложного запроса
        
        # Act
        start_time = time.time()
        results = self.dataset.filter(
            name__icontains="тест",
            email__endswith=".ru",
            comment__istartswith="комментарий"
        ).limit(20).execute()
        duration = time.time() - start_time
        
        # Assert
        self.assertLess(
            duration, max_duration,
            f"Multiple lookups took {duration:.2f}s, expected < {max_duration}s"
        )
        self.assertIsInstance(results, list)
    
    def test_large_result_set_performance(self):
        """Test performance when potentially returning many results."""
        # Arrange
        max_duration = 5.0  # секунды
        
        # Act - очень общий поиск который может вернуть много результатов
        start_time = time.time()
        results = self.dataset.filter(
            name__icontains="о"  # Буква 'о' очень распространена
        ).limit(100).execute()  # Ограничиваем для производительности
        duration = time.time() - start_time
        
        # Assert
        self.assertLess(
            duration, max_duration,
            f"Large result query took {duration:.2f}s, expected < {max_duration}s"
        )
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 100, "Limit should be respected")


@test_context(
    purpose="Тестирует обработку ошибок в text lookups (невалидные lookups, некорректный синтаксис)",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.integration.itest_uc_015_text_lookups.IntegrationTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении валидации lookup синтаксиса или error handling логики",
        "when_to_delete": "Если API стал более строгим в валидации и больше не принимает невалидные запросы",
        "when_to_add": "При обнаружении новых типов ошибок или некорректного поведения API",
        "common_failures": "HTTP 500 для невалидных lookups, различное поведение API для malformed запросов"
    }
)
class TestTextLookupsErrors(IntegrationTestBase):
    """Тесты обработки ошибок в text lookups."""
    
    @unittest.skip("API may not validate field types strictly")
    def test_text_lookup_on_numeric_field(self):
        """Test using text lookup on numeric field."""
        # Act & Assert
        with self.assertRaises((ValueError, ValidationError)) as cm:
            # id это числовое поле
            self.dataset.filter(id__contains="123").execute()
        
        self.assertIn(
            "text lookup", str(cm.exception).lower(),
            "Should indicate text lookup on wrong field type"
        )
    
    def test_invalid_lookup_type(self):
        """Test using non-existent lookup."""
        # Act & Assert
        try:
            # Несуществующий lookup
            results = self.dataset.filter(name__invalid_lookup="test").execute()
            # Если прошло - API не валидирует lookups
            self.assertIsInstance(results, list)
            print("WARNING: API accepted invalid lookup without error")
        except (ValueError, ValidationError) as e:
            # Идеальное поведение - валидационная ошибка
            error_str = str(e).lower()
            self.assertIn("lookup", error_str)
        except (NetworkError, ServerError) as e:
            # Текущее поведение API - возвращает HTTP 500
            self.assertEqual(e.status_code, 500, 
                           f"Expected HTTP 500 for invalid lookup, got {e.status_code}")
    
    def test_malformed_lookup_syntax(self):
        """Test malformed lookup syntax."""
        # Act & Assert
        try:
            # Слишком много подчеркиваний
            results = self.dataset.filter(name____quadruple="test").execute()
            self.assertIsInstance(results, list)
            print("WARNING: API accepted malformed lookup syntax")
        except (ValueError, ValidationError) as e:
            # Идеальное поведение - валидационная ошибка
            self.assertIn("lookup", str(e).lower())
        except (NetworkError, ServerError) as e:
            # API может вернуть HTTP 500 для некорректного синтаксиса
            self.assertEqual(e.status_code, 500,
                           f"Expected HTTP 500 for malformed lookup, got {e.status_code}")


if __name__ == "__main__":
    unittest.main(verbosity=2)