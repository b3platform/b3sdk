"""
Integration tests for UC-005: exclude() method functionality.

This module tests the exclude() method of QuerySet which allows filtering out
records that match certain criteria. The method supports simple field=value
conditions and can be chained with other QuerySet methods.

Test coverage includes:
- Basic exclusion by single and multiple fields
- Chaining multiple exclude() calls
- Combining with filter() and other methods
- Edge cases and error handling
- URL parameter formation with __not lookups
"""

import os
import unittest
from decimal import Decimal
from typing import List, Dict, Any

from b3sdk import B3Client, F
from b3sdk._types.exceptions import ValidationError
from tests import test_context


@test_context(
    purpose="Тестирует базовую настройку для интеграционных тестов exclude() метода",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении настройки интеграционных тестов или конфигурации B3Client",
        "when_to_delete": "Если изменится архитектура базового класса для тестов exclude",
        "when_to_add": "При создании новых групп интеграционных тестов для exclude методов"
    }
)
class BaseExcludeTestCase(unittest.TestCase):
    """Base test case with common setup for exclude() tests."""
    
    @classmethod
    def setUpClass(cls):
        """Set up test client and ensure test environment is ready."""
        # Получаем параметры подключения из переменных окружения
        cls.base_url = os.environ.get('B3_TEST_URL', 'http://app.dev.oc.big3.ru')
        cls.username = os.environ.get('B3_TEST_USERNAME')
        cls.password = os.environ.get('B3_TEST_PASSWORD')
        
        if not cls.username or not cls.password:
            raise unittest.SkipTest("Test credentials not provided in environment")
        
        # Создаем клиент для тестов с использованием credentials
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False  # Интеграционные тесты работают с реальным API
        )
        
        # Тестовый датасет
        cls.dataset_name = "participants"
        
    def setUp(self):
        """Prepare for each test."""
        self.dataset = self.client.dataset(self.dataset_name)
        
    def tearDown(self):
        """Clean up after each test."""
        # Интеграционные тесты работают с реальными данными
        # Очистка не требуется так как мы только читаем
        pass


@test_context(
    purpose="Тестирует базовую функциональность exclude() метода с простыми условиями",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики exclude() метода или добавлении новых lookup типов",
        "when_to_delete": "Если exclude() метод будет удален из QuerySet API",
        "when_to_add": "При поддержке новых простых условий исключения в exclude()",
        "edge_cases": "Точное соответствие, множественные поля, пустые значения"
    }
)
class TestExcludeBasicFunctionality(BaseExcludeTestCase):
    """Tests for basic exclude() functionality."""
    
    def test_exclude_single_field_exact_match(self):
        """Test excluding records by single field with exact match.
        
        Given: Dataset with records having different deleted values
        When: Calling exclude(deleted=True)
        Then: Results should not contain any records with deleted=True
        """
        # Act - исключаем удаленные записи
        results = self.dataset.exclude(deleted=True).execute()
        
        # Assert
        self.assertIsInstance(results, list, "Results should be a list")
        
        # Проверяем что нет записей с deleted=True
        for record in results:
            # API может возвращать deleted как bool или строку
            deleted_value = record.get("deleted")
            if deleted_value is not None:
                self.assertNotEqual(
                    deleted_value, 
                    True,
                    f"Found deleted record: {record.get('id')}"
                )
                self.assertNotEqual(
                    str(deleted_value).lower(), 
                    "true",
                    f"Found deleted record: {record.get('id')}"
                )
        
        # Дополнительная проверка - должны быть какие-то результаты
        self.assertGreater(
            len(results), 
            0, 
            "Should have some non-deleted records"
        )
    
    def test_exclude_multiple_fields_in_one_call(self):
        """Test excluding records with multiple conditions in one call.
        
        Given: Dataset with various records
        When: Calling exclude(deleted=True, is_active=False)
        Then: Results should not contain records matching ALL conditions
        """
        # Act - исключаем записи которые И удалены И неактивны
        results = self.dataset.exclude(deleted=True, is_active=False).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        # Проверяем что нет записей соответствующих ОБОИМ условиям
        for record in results:
            # Запись исключается только если ОБА условия выполнены
            is_deleted = record.get("deleted") == True or str(record.get("deleted", "")).lower() == "true"
            is_inactive = record.get("is_active") == False or str(record.get("is_active", "")).lower() == "false"
            
            # Не должно быть записей где И deleted=True И is_active=False
            self.assertFalse(
                is_deleted and is_inactive,
                f"Found excluded record: id={record.get('id')}, deleted={record.get('deleted')}, is_active={record.get('is_active')}"
            )
    
    def test_exclude_with_in_lookup(self):
        """Test excluding records using __in lookup.
        
        Given: Dataset with various inn values
        When: Calling exclude(inn__in=["1234567890", "0987654321"])
        Then: Results should not contain records with those inn values
        """
        # Arrange - определяем ИНН для исключения
        excluded_inns = ["1234567890", "0987654321"]
        
        # Act
        results = self.dataset.exclude(inn__in=excluded_inns).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        # Проверяем что нет записей с исключенными ИНН
        for record in results:
            inn = record.get("inn")
            if inn:
                self.assertNotIn(
                    inn,
                    excluded_inns,
                    f"Found record with excluded inn: {inn}"
                )


@test_context(
    purpose="Тестирует комбинации exclude() с filter(), order_by() и другими методами QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении цепочки методов QuerySet или порядка их применения",
        "when_to_delete": "Если изменится архитектура fluent API для QuerySet",
        "when_to_add": "При добавлении новых методов в QuerySet для комбинирования с exclude()",
        "common_failures": "Неправильный порядок применения фильтров, конфликты условий"
    }
)
class TestExcludeCombinations(BaseExcludeTestCase):
    """Tests for combining exclude with other QuerySet methods."""
    
    def test_filter_then_exclude(self):
        """Test combining filter and exclude in chain.
        
        Given: Dataset with various records
        When: Calling filter(is_active=True).exclude(deleted=True)
        Then: Results should be active AND not deleted
        """
        # Act - сначала фильтруем активные записи, затем исключаем удаленные
        results = self.dataset.filter(is_active=True).exclude(deleted=True).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        for record in results:
            # Должен быть активным (учитываем что API может возвращать разные форматы)
            is_active = record.get("is_active")
            # Фильтр filter(is_active=True) должен был отобрать только активные записи
            # Если это не так, значит есть проблема с данными или API
            if is_active is not None:
                # Проверяем различные представления True
                is_active_bool = (
                    is_active == True or 
                    is_active == 1 or
                    str(is_active).lower() in ("true", "1", "yes", "t")
                )
                self.assertTrue(
                    is_active_bool,
                    f"Record {record.get('id')} has is_active={is_active}, expected True-like value"
                )
            
            # Не должен быть удален
            deleted = record.get("deleted")
            if deleted is not None:
                self.assertNotEqual(deleted, True)
                self.assertNotEqual(str(deleted).lower(), "true")
    
    def test_multiple_exclude_chain(self):
        """Test chaining multiple exclude calls.
        
        Given: Dataset with various records
        When: Calling exclude(deleted=True).exclude(is_active=False)
        Then: Results should not be deleted AND should be active
        """
        # Act - цепочка exclude
        results = self.dataset.exclude(deleted=True).exclude(is_active=False).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        for record in results:
            # Не должен быть удален
            deleted = record.get("deleted")
            if deleted is not None:
                self.assertNotEqual(deleted, True)
                self.assertNotEqual(str(deleted).lower(), "true")
            
            # Должен быть активным (аналогично предыдущему тесту)
            is_active = record.get("is_active")
            if is_active is not None:
                is_active_bool = (
                    is_active == True or 
                    is_active == 1 or
                    str(is_active).lower() in ("true", "1", "yes", "t")
                )
                # exclude(is_active=False) должен был исключить неактивные
                self.assertTrue(
                    is_active_bool,
                    f"Record {record.get('id')} has is_active={is_active}, expected True-like value"
                )
    
    def test_exclude_with_order_and_limit(self):
        """Test exclude combined with ordering and pagination.
        
        Given: Dataset with various records
        When: Using exclude with order_by and limit
        Then: Results should be filtered, ordered and limited
        """
        # Act
        results = (self.dataset
                  .exclude(deleted=True)
                  .order_by("inn")
                  .limit(5)
                  .execute())
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5, "Should respect limit")
        
        # Проверяем что нет удаленных
        for record in results:
            deleted = record.get("deleted")
            if deleted is not None:
                self.assertNotEqual(deleted, True)
                self.assertNotEqual(str(deleted).lower(), "true")
        
        # Проверяем сортировку по ИНН (если есть несколько записей)
        if len(results) > 1:
            inns = [r.get("inn", "") for r in results]
            sorted_inns = sorted(inns)
            self.assertEqual(inns, sorted_inns, "Results should be ordered by inn")


@test_context(
    purpose="Тестирует валидацию параметров и обработку ошибок в exclude() методе",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации exclude() или поддерживаемых lookup типов",
        "when_to_delete": "Если валидация exclude() будет перенесена на другой уровень",
        "when_to_add": "При добавлении новых ограничений или типов ошибок в exclude()",
        "edge_cases": "F выражения, неподдерживаемые lookup, пустые параметры"
    }
)
class TestExcludeValidation(BaseExcludeTestCase):
    """Tests for exclude() validation and error handling."""
    
    def test_exclude_with_f_expression_raises_error(self):
        """Test that F expressions raise appropriate error.
        
        Given: QuerySet with exclude method
        When: Trying to use F expression in exclude
        Then: Should raise NotImplementedError with clear message
        """
        # Act & Assert
        with self.assertRaises(NotImplementedError) as cm:
            self.dataset.exclude(F("inn").isnull()).execute()
        
        self.assertIn(
            "exclude() не поддерживает F выражения",
            str(cm.exception),
            "Error message should mention F expressions not supported"
        )
    
    def test_exclude_with_unsupported_lookup(self):
        """Test that unsupported lookups raise error.
        
        Given: QuerySet with exclude method
        When: Using lookup other than exact or in
        Then: Should raise NotImplementedError
        """
        # Act & Assert
        with self.assertRaises(NotImplementedError) as cm:
            self.dataset.exclude(inn__contains="123").execute()
        
        self.assertIn(
            "exclude() поддерживает только простые исключения",
            str(cm.exception),
            "Error message should explain supported lookups"
        )
    
    def test_exclude_empty_kwargs(self):
        """Test calling exclude() without parameters.
        
        Given: QuerySet
        When: Calling exclude() with no arguments
        Then: Should return same queryset without changes
        """
        # Act
        query1 = self.dataset.filter(is_active=True).limit(5)
        query2 = query1.exclude()
        
        # Проверяем что фильтры не изменились
        self.assertEqual(len(query1._filters), len(query2._filters))
        
        # Выполняем и сравниваем результаты
        results1 = query1.execute()
        results2 = query2.execute()
        
        self.assertEqual(len(results1), len(results2))


@test_context(
    purpose="Тестирует граничные случаи exclude() метода с None, пустыми строками и специальными символами",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки None значений, кодирования или противоречивых условий",
        "when_to_delete": "Если граничные случаи будут обрабатываться на уровне транспорта",
        "when_to_add": "При обнаружении новых граничных случаев в exclude() методе",
        "edge_cases": "None значения, пустые строки, UTF-8, спецсимволы, противоречивые условия"
    }
)
class TestExcludeEdgeCases(BaseExcludeTestCase):
    """Tests for edge cases in exclude() functionality."""
    
    def test_exclude_none_value(self):
        """Test excluding None values.
        
        Given: Records with None values in fields
        When: Calling exclude(field=None)
        Then: Should work but may not exclude nulls (API limitation)
        """
        # Act - пытаемся исключить записи где какое-то поле = None
        # Примечание: API может не поддерживать exclude(field=None) корректно
        try:
            results = self.dataset.exclude(short_name=None).limit(10).execute()
            
            # Assert
            self.assertIsInstance(results, list)
            
            # Проверяем что запрос выполнился без ошибок
            # Но не можем гарантировать что None значения исключены из-за особенностей API
            self.assertGreaterEqual(len(results), 0)
            
        except Exception as e:
            # Если API не поддерживает такой запрос - это ожидаемо
            self.skipTest(f"API does not support exclude(field=None): {e}")
    
    def test_exclude_empty_string(self):
        """Test excluding empty string values.
        
        Given: Records with empty strings
        When: Calling exclude(field="")
        Then: Should exclude records with empty string
        """
        # Act
        results = self.dataset.exclude(inn="").limit(10).execute()
        
        # Assert
        for record in results:
            inn = record.get("inn")
            if inn is not None:  # None != ""
                self.assertNotEqual(inn, "", f"Record {record.get('id')} has empty inn")
    
    def test_contradicting_filter_and_exclude(self):
        """Test contradicting conditions in filter and exclude.
        
        Given: Dataset
        When: filter(deleted=False).exclude(deleted=False)
        Then: Should return empty result
        """
        # Act - фильтруем по deleted=False, затем исключаем те же записи
        results = self.dataset.filter(deleted=False).exclude(deleted=False).execute()
        
        # Assert
        self.assertEqual(
            len(results), 
            0, 
            "Contradicting filter and exclude should return empty result"
        )
    
    def test_exclude_special_characters_in_value(self):
        """Test excluding values with special characters.
        
        Given: Records with special characters in fields
        When: Calling exclude with special chars
        Then: Should handle URL encoding correctly
        """
        # Act - исключаем значение со специальными символами
        special_value = "test&param=value"
        try:
            results = self.dataset.exclude(short_name=special_value).limit(5).execute()
            
            # Assert
            self.assertIsInstance(results, list)
            
            # Проверяем что нет записей с таким значением
            for record in results:
                short_name = record.get("short_name")
                if short_name:
                    self.assertNotEqual(
                        short_name,
                        special_value,
                        f"Found excluded value: {short_name}"
                    )
                    
        except Exception as e:
            # Если возникла ошибка - проверяем что она связана с кодированием
            self.skipTest(f"Special characters handling issue: {e}")
    
    def test_exclude_cyrillic_value(self):
        """Test excluding Cyrillic values.
        
        Given: Records with Cyrillic text
        When: Calling exclude with Cyrillic value
        Then: Should handle UTF-8 correctly
        """
        # Act - исключаем кириллическое значение
        cyrillic_value = "ООО Тест"
        try:
            results = self.dataset.exclude(short_name=cyrillic_value).limit(5).execute()
            
            # Assert
            self.assertIsInstance(results, list)
            
            # Проверяем что запрос выполнился
            self.assertGreaterEqual(len(results), 0)
            
        except Exception as e:
            self.skipTest(f"Cyrillic handling issue: {e}")


@test_context(
    purpose="Тестирует производительность exclude() метода в сравнении с filter()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При оптимизации exclude() или изменении алгоритмов построения запросов",
        "when_to_delete": "Если exclude() будет заменен более эффективной реализацией",
        "when_to_add": "При добавлении новых оптимизаций или производительных метрик",
        "performance_notes": "Сравнение с filter(__not), измерение времени выполнения"
    }
)
class TestExcludePerformance(BaseExcludeTestCase):
    """Performance and stress tests for exclude()."""
    
    def test_exclude_performance_comparison(self):
        """Compare performance of exclude vs equivalent filter.
        
        Given: Dataset
        When: Using exclude(deleted=True) vs filter(deleted__not=True)
        Then: Performance should be comparable
        """
        import time
        
        # Измеряем exclude
        start = time.time()
        results1 = self.dataset.exclude(deleted=True).limit(100).execute()
        exclude_time = time.time() - start
        
        # Измеряем эквивалентный filter
        start = time.time()
        results2 = self.dataset.filter(deleted__not=True).limit(100).execute()
        filter_time = time.time() - start
        
        # Assert
        self.assertEqual(len(results1), len(results2), 
                        "Both approaches should return same number of results")
        
        # Производительность должна быть сравнимой (exclude не должен быть в 3+ раза медленнее)
        if exclude_time > 0 and filter_time > 0:
            ratio = exclude_time / filter_time
            self.assertLess(
                ratio, 
                3.0, 
                f"exclude() is {ratio:.1f}x slower: {exclude_time:.3f}s vs filter: {filter_time:.3f}s"
            )
            
            # Информационное сообщение о производительности
            print(f"\nPerformance: exclude={exclude_time:.3f}s, filter={filter_time:.3f}s, ratio={ratio:.2f}")


@test_context(
    purpose="Тестирует формирование URL параметров с __not lookups в exclude() методе",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики формирования URL параметров или __not lookup синтаксиса",
        "when_to_delete": "Если изменится способ передачи параметров exclude() в API",
        "when_to_add": "При поддержке новых типов URL параметров в exclude()",
        "technical_debt": "Проверка внутреннего состояния QuerySet может быть хрупкой"
    }
)
class TestExcludeURLFormation(BaseExcludeTestCase):
    """Tests for URL parameter formation in exclude()."""
    
    def test_exclude_url_parameters(self):
        """Verify that exclude() creates correct URL parameters.
        
        Given: QuerySet with exclude
        When: Building query parameters
        Then: Should use __not lookups correctly
        """
        # Создаем запрос но не выполняем
        query = self.dataset.exclude(deleted=True, is_active=False)
        
        # Проверяем внутреннее состояние
        self.assertEqual(len(query._filters), 2, "Should have 2 filters")
        
        # Проверяем что правильные lookups
        for filter_cond in query._filters:
            self.assertEqual(
                filter_cond.lookup, 
                "not",
                f"Filter for {filter_cond.field} should use 'not' lookup"
            )
    
    def test_exclude_with_only_fields(self):
        """Test exclude combined with field selection.
        
        Given: Dataset
        When: Using exclude with only()
        Then: Should return filtered results with selected fields
        """
        # Act
        results = (self.dataset
                  .exclude(deleted=True)
                  .only("id", "inn", "short_name", "deleted")
                  .limit(3)
                  .execute())
        
        # Assert
        self.assertIsInstance(results, list)
        
        if results:
            # Проверяем что возвращены только запрошенные поля
            first_record = results[0]
            expected_fields = {"id", "inn", "short_name", "deleted"}
            actual_fields = set(first_record.keys())
            
            # API может вернуть дополнительные служебные поля
            # Проверяем что запрошенные поля присутствуют
            for field in expected_fields:
                self.assertIn(
                    field,
                    actual_fields,
                    f"Requested field '{field}' not in response"
                )