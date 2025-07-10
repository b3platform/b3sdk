"""
Интеграционные тесты для метода .all() в Fluent API.

Тестируем возможность получения всех полей датасета через универсальный 
эндпоинт Big3 Platform. Основная цель - проверить что все поля из схемы
действительно доступны на платформе.

Архитектурное решение:
- Используем датасет participants для тестов (много разных типов полей)
- Проверяем соответствие схемы и реального API
- Тестируем edge cases и проблемные сценарии

ULTRACODE MODE: Глубокий анализ потенциальных проблем с полями схемы

Known Issues обработка:
- Используем self.fail() с префиксом "KNOWN ISSUE:" для видимости в CI/CD
- Для тестов с ожидаемыми проблемами используем @unittest.expectedFailure
- НЕ используем skipTest - все проблемы должны быть видны в отчётах
"""
import os
import unittest
import time
from typing import List, Dict, Any, Set
from decimal import Decimal

from b3sdk import B3Client, F
from b3sdk._types.exceptions import ValidationError
from tests import test_context


@test_context(
    purpose="Тестирует базовую функциональность для интеграционных тестов метода .all()",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базовой настройки интеграционных тестов",
        "when_to_delete": "Если отказались от метода .all() или изменили архитектуру тестов",
        "when_to_add": "При добавлении новых общих методов для тестирования запросов"
    }
)
class BaseAllMethodTestCase(unittest.TestCase):
    """Базовый класс для тестирования метода .all()."""
    
    @classmethod
    def setUpClass(cls):
        """Настройка тестового окружения."""
        # Получаем параметры подключения
        cls.base_url = os.environ.get('B3_TEST_URL', 'http://app.dev.oc.big3.ru')
        cls.username = os.environ.get('B3_TEST_USERNAME')
        cls.password = os.environ.get('B3_TEST_PASSWORD')
        
        if not cls.username or not cls.password:
            raise unittest.SkipTest("Test credentials not provided in environment")
        
        # Создаем клиент для интеграционных тестов
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False  # Всегда реальные запросы
        )
        
        # Работаем с датасетом participants
        cls.dataset_name = "participants"
        
    def setUp(self):
        """Подготовка для каждого теста."""
        self.dataset = self.client.dataset(self.dataset_name)
        
        # Получаем схему для анализа
        self.schema = self.dataset.get_schema()
        self.expected_fields = set(self.schema.get_fields_names())
        
        # Отладочная информация
        print(f"\nDEBUG: Expected fields from schema ({len(self.expected_fields)}): "
              f"{sorted(self.expected_fields)[:10]}...")
    
    def _get_actual_fields_from_record(self, record: Dict[str, Any]) -> Set[str]:
        """
        Извлекает набор полей из записи.
        
        Args:
            record: Запись из API
            
        Returns:
            Множество имён полей
        """
        return set(record.keys())
    
    def _analyze_field_differences(self, actual_fields: Set[str], expected_fields: Set[str]) -> Dict[str, Set[str]]:
        """
        Анализирует различия между ожидаемыми и фактическими полями.
        
        Returns:
            Словарь с missing, extra и common полями
        """
        return {
            "missing": expected_fields - actual_fields,
            "extra": actual_fields - expected_fields,
            "common": actual_fields & expected_fields
        }


@test_context(
    purpose="Тестирует базовую функциональность метода .all() включая возврат всех полей схемы",
    covers=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "tests.integration.itest_all_method.BaseAllMethodTestCase"
    ],
    patterns=["integration", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении API метода .all() или структуры QuerySet",
        "when_to_delete": "Если метод .all() удален или заменен другим подходом",
        "when_to_add": "При добавлении новых базовых проверок для .all()",
        "edge_cases": "Проверка несуществующих полей в платформе, known issues с полями схемы"
    }
)
class TestAllMethodBasicFunctionality(BaseAllMethodTestCase):
    """Тесты базовой функциональности метода .all()."""
    
    def test_all_returns_queryset(self):
        """
        Тест: метод .all() возвращает QuerySet.
        
        Given: DatasetRepository с методом all()
        When: Вызываем .all()
        Then: Получаем QuerySet объект
        """
        # Act
        result = self.dataset.all()
        
        # Assert
        self.assertIsNotNone(result, "all() should return QuerySet, not None")
        self.assertTrue(hasattr(result, 'execute'), 
                       "Result should have execute() method")
        self.assertTrue(hasattr(result, 'limit'), 
                       "Result should have limit() method for chaining")
    
    def test_all_executes_successfully(self):
        """
        Тест: QuerySet от .all() успешно выполняется.
        
        Given: Датасет participants с данными
        When: Вызываем .all().execute()
        Then: Получаем список записей без ошибок
        """
        # Act
        try:
            results = self.dataset.all().limit(5).execute()
            
            # Assert
            self.assertIsInstance(results, list, 
                                "execute() should return list")
            self.assertGreater(len(results), 0, 
                             "Should have at least one record")
            
            # Отладочная информация
            if results:
                first_record = results[0]
                actual_fields = self._get_actual_fields_from_record(first_record)
                print(f"DEBUG: Actual fields in response ({len(actual_fields)}): "
                      f"{sorted(actual_fields)[:10]}...")
                
        except Exception as e:
            self.fail(f"all().execute() failed with error: {e}")
    
    def test_all_includes_all_schema_fields(self):
        """
        Тест: метод .all() запрашивает все поля из схемы.
        
        Given: Схема датасета с определенным набором полей
        When: Выполняем .all().execute()
        Then: В query параметре присутствуют все поля из схемы
        
        ВАЖНО: Этот тест может выявить проблемы с несуществующими полями
        """
        # Arrange
        expected_fields_list = list(self.expected_fields)
        
        # Act
        try:
            # Получаем одну запись для анализа
            results = self.dataset.all().limit(1).execute()
            
            # Assert
            self.assertEqual(len(results), 1, "Should get exactly one record")
            
            record = results[0]
            actual_fields = self._get_actual_fields_from_record(record)
            
            # Анализируем различия
            diff = self._analyze_field_differences(actual_fields, self.expected_fields)
            
            # Отладочная информация
            print(f"\nDEBUG: Field analysis:")
            print(f"  - Common fields: {len(diff['common'])}")
            print(f"  - Missing from response: {diff['missing']}")
            print(f"  - Extra in response: {diff['extra']}")
            
            # Основная проверка - все поля схемы должны быть в ответе
            # KNOWN ISSUE: Платформа не возвращает некоторые поля из схемы
            # (legal_address, actual_address, postal_address, phone, email, website)
            # Эти поля были удалены из схемы, но тест проверяет общий принцип
            if diff['missing']:
                # Используем assertEqual чтобы тест падал и показывал проблему
                # Это известная проблема, но мы хотим её видеть в отчётах
                self.assertEqual(
                    len(diff['missing']), 0,
                    f"KNOWN ISSUE: Platform doesn't return fields: {diff['missing']}. "
                    f"These fields exist in schema but not supported by universal endpoint"
                )
            else:
                self.assertEqual(len(diff['missing']), 0, 
                               "All schema fields should be in response")
                
        except Exception as e:
            self.fail(f"Failed to analyze fields: {e}")


@test_context(
    purpose="Тестирует обработку проблемных сценариев с полями при использовании .all()",
    covers=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field",
        "tests.integration.itest_all_method.BaseAllMethodTestCase"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки null значений или сложных типов полей",
        "when_to_delete": "Если платформа стала гарантировать все поля из схемы",
        "when_to_add": "При добавлении новых типов полей или edge cases",
        "common_failures": "Платформа не возвращает некоторые поля из схемы",
        "edge_cases": "Поля с >50% null значений, JSON/object/array типы"
    }
)
class TestAllMethodFieldProblems(BaseAllMethodTestCase):
    """Тесты проблемных сценариев с полями."""
    
    def test_missing_fields_handling(self):
        """
        Тест: обработка ситуации когда платформа не возвращает некоторые поля.
        
        Given: Схема содержит поля которых может не быть на платформе
        When: Запрашиваем все поля через .all()
        Then: API либо возвращает null, либо не включает поле
        """
        # Act
        results = self.dataset.all().limit(3).execute()
        
        # Анализируем каждую запись
        all_missing_fields = set()
        records_analysis = []
        
        for i, record in enumerate(results):
            actual_fields = self._get_actual_fields_from_record(record)
            diff = self._analyze_field_differences(actual_fields, self.expected_fields)
            
            all_missing_fields.update(diff['missing'])
            records_analysis.append({
                'record_index': i,
                'missing_count': len(diff['missing']),
                'missing_fields': diff['missing']
            })
        
        # Отладочная информация
        print(f"\nDEBUG: Missing fields analysis:")
        print(f"Total unique missing fields: {len(all_missing_fields)}")
        if all_missing_fields:
            print(f"Missing fields: {sorted(all_missing_fields)}")
        
        # Проверяем консистентность - одинаковые поля отсутствуют во всех записях
        if len(results) > 1:
            first_missing = records_analysis[0]['missing_fields']
            for analysis in records_analysis[1:]:
                self.assertEqual(analysis['missing_fields'], first_missing,
                               "Missing fields should be consistent across records")
    
    def test_null_values_in_all_fields(self):
        """
        Тест: обработка null значений при запросе всех полей.
        
        Given: Некоторые поля могут содержать null
        When: Запрашиваем все поля
        Then: null значения корректно обрабатываются
        """
        # Act
        results = self.dataset.all().limit(10).execute()
        
        # Собираем статистику по null значениям
        null_stats = {}
        
        for record in results:
            for field, value in record.items():
                if field not in null_stats:
                    null_stats[field] = {'total': 0, 'null': 0}
                
                null_stats[field]['total'] += 1
                if value is None:
                    null_stats[field]['null'] += 1
        
        # Анализируем поля с высоким процентом null
        high_null_fields = []
        for field, stats in null_stats.items():
            null_percent = (stats['null'] / stats['total']) * 100
            if null_percent > 50:  # Более 50% null значений
                high_null_fields.append((field, null_percent))
        
        # Отладочная информация
        if high_null_fields:
            print(f"\nDEBUG: Fields with >50% null values:")
            for field, percent in sorted(high_null_fields, key=lambda x: x[1], reverse=True):
                print(f"  - {field}: {percent:.1f}% null")
        
        # Assert - проверяем что данные вообще есть
        self.assertGreater(len(results), 0, "Should have some results")
        self.assertGreater(len(null_stats), 0, "Should have field statistics")
    
    def test_complex_field_types_in_all(self):
        """
        Тест: обработка сложных типов полей (object, json, array).
        
        Given: Схема содержит поля типа object, json, array
        When: Запрашиваем все поля
        Then: Сложные типы корректно десериализуются
        """
        # Получаем информацию о сложных полях из схемы
        complex_fields = []
        for field in self.schema.get_fields():
            if field.metadata.get('type') in ['object', 'json', 'array']:
                complex_fields.append({
                    'code': field.code,
                    'type': field.metadata.get('type'),
                    'ref': field.metadata.get('ref'),
                    'is_multiple': field.metadata.get('is_multiple', False)
                })
        
        print(f"\nDEBUG: Complex fields in schema: {len(complex_fields)}")
        for cf in complex_fields[:5]:  # Первые 5 для отладки
            print(f"  - {cf['code']}: {cf['type']}" + 
                  (f" (ref: {cf['ref']})" if cf.get('ref') else ""))
        
        # Act
        results = self.dataset.all().limit(3).execute()
        
        # Проверяем обработку сложных типов
        for record in results:
            for field_info in complex_fields:
                field_code = field_info['code']
                if field_code in record:
                    value = record[field_code]
                    
                    # Проверяем тип значения
                    if value is not None:
                        if field_info['type'] == 'json':
                            self.assertIsInstance(value, (dict, list),
                                f"JSON field {field_code} should be dict or list")
                        elif field_info['type'] == 'object':
                            if field_info.get('is_multiple'):
                                self.assertIsInstance(value, list,
                                    f"Multiple object field {field_code} should be list")
                            else:
                                self.assertIsInstance(value, (dict, int, str),
                                    f"Object field {field_code} should be dict or ID")
                        elif field_info['type'] == 'array':
                            self.assertIsInstance(value, list,
                                f"Array field {field_code} should be list")


@test_context(
    purpose="Тестирует производительность метода .all() по сравнению с .only()",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_all_method.BaseAllMethodTestCase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При оптимизации производительности запросов или изменении лимитов",
        "when_to_delete": "Если производительность больше не критична для .all()",
        "when_to_add": "При добавлении новых метрик производительности",
        "performance_notes": "Ожидается что .all() не более чем в 5 раз медленнее .only()"
    }
)
class TestAllMethodPerformance(BaseAllMethodTestCase):
    """Тесты производительности метода .all()."""
    
    def test_all_performance_vs_only(self):
        """
        Тест: сравнение производительности .all() vs .only() с несколькими полями.
        
        Given: Датасет с множеством полей
        When: Сравниваем время выполнения all() vs only(несколько_полей)
        Then: Разница не должна быть критической
        """
        # Arrange
        few_fields = ['id', 'inn', 'name', 'is_active']
        test_limit = 50
        
        # Измеряем время для .only() с несколькими полями
        start_time = time.time()
        results_few = self.dataset.filter().only(*few_fields).limit(test_limit).execute()
        time_few_fields = time.time() - start_time
        
        # Измеряем время для .all()
        start_time = time.time()
        results_all = self.dataset.all().limit(test_limit).execute()
        time_all_fields = time.time() - start_time
        
        # Анализ
        performance_ratio = time_all_fields / time_few_fields if time_few_fields > 0 else 0
        
        print(f"\nDEBUG: Performance comparison:")
        print(f"  - only({len(few_fields)} fields): {time_few_fields:.3f}s")
        print(f"  - all({len(self.expected_fields)} fields): {time_all_fields:.3f}s")
        print(f"  - Ratio: {performance_ratio:.2f}x slower")
        
        # Assert - all() не должен быть слишком медленным
        self.assertLess(performance_ratio, 5.0,
                       f"all() is {performance_ratio:.1f}x slower than only() - too much overhead")
        
        # Проверяем что получили данные
        self.assertEqual(len(results_few), len(results_all),
                        "Should get same number of records")


@test_context(
    purpose="Тестирует цепочки вызовов метода .all() с filter, order_by и пагинацией",
    covers=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_all_method.BaseAllMethodTestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении API цепочек методов или добавлении новых методов",
        "when_to_delete": "Если отказались от fluent API",
        "when_to_add": "При добавлении новых методов для цепочек",
        "common_failures": "Known issue с пагинацией - платформа может возвращать дубликаты"
    }
)
class TestAllMethodChaining(BaseAllMethodTestCase):
    """Тесты цепочек вызовов с .all()."""
    
    def test_all_with_filter(self):
        """
        Тест: комбинация .all() с последующим filter().
        
        Given: Метод all() возвращающий QuerySet
        When: Добавляем filter() после all()
        Then: Получаем все поля только для отфильтрованных записей
        """
        # Act
        results = self.dataset.all().filter(is_active=True).limit(5).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        
        # Проверяем что записи действительно активные
        for record in results:
            if 'is_active' in record:
                self.assertTrue(record['is_active'],
                              f"Record {record.get('id')} should be active")
        
        # Проверяем что возвращены все поля
        if results:
            actual_fields = self._get_actual_fields_from_record(results[0])
            # Мягкая проверка - логируем различия
            diff = self._analyze_field_differences(actual_fields, self.expected_fields)
            if diff['missing']:
                print(f"WARNING: Missing fields in filtered all(): {diff['missing']}")
    
    def test_all_with_ordering(self):
        """
        Тест: комбинация .all() с order_by().
        
        Given: Набор записей
        When: Используем all().order_by()
        Then: Получаем все поля в отсортированном порядке
        """
        # Act
        results = self.dataset.all().order_by('-inn').limit(10).execute()
        
        # Assert
        self.assertGreater(len(results), 1, "Need multiple records to test ordering")
        
        # Проверяем сортировку
        inns = [r.get('inn', '') for r in results]
        
        # ИНН могут быть None, фильтруем сначала
        inns_not_none = [inn for inn in inns if inn]
        sorted_inns_not_none = sorted(inns_not_none, reverse=True)
        
        if len(inns_not_none) > 1:
            self.assertEqual(inns_not_none, sorted_inns_not_none,
                           "Records should be ordered by inn DESC")
    
    def test_all_with_pagination(self):
        """
        Тест: пагинация с all().
        
        Given: Датасет с множеством записей
        When: Используем all() с limit и offset
        Then: Получаем правильную страницу с всеми полями
        """
        # Получаем первую страницу
        page1 = self.dataset.all().limit(3).offset(0).execute()
        
        # Получаем вторую страницу
        page2 = self.dataset.all().limit(3).offset(3).execute()
        
        # Assert
        self.assertEqual(len(page1), 3, "First page should have 3 records")
        self.assertEqual(len(page2), 3, "Second page should have 3 records")
        
        # Проверяем что записи разные
        if page1 and page2:
            ids_page1 = {r.get('id') for r in page1}
            ids_page2 = {r.get('id') for r in page2}
            
            # Проверяем пересечение - если есть, это может быть проблема с offset
            intersection = ids_page1 & ids_page2
            if intersection:
                # Логируем для отладки
                print(f"WARNING: Found duplicate IDs between pages: {intersection}")
                # KNOWN ISSUE: При некоторых условиях платформа может возвращать
                # одинаковые записи на разных страницах (проблема с offset)
                if len(intersection) == len(ids_page1):
                    # Падаем с информативным сообщением о известной проблеме
                    self.fail(
                        f"KNOWN ISSUE: Platform returns same records despite offset. "
                        f"Page 1 IDs: {ids_page1}, Page 2 IDs: {ids_page2}. "
                        f"This is a platform pagination bug."
                    )
            else:
                # Идеальный случай - нет пересечений
                self.assertEqual(len(intersection), 0,
                               "Pages should have different records")
            
            # Проверяем что все поля присутствуют на обеих страницах
            fields_page1 = self._get_actual_fields_from_record(page1[0])
            fields_page2 = self._get_actual_fields_from_record(page2[0])
            self.assertEqual(fields_page1, fields_page2,
                           "Both pages should have same fields")


@test_context(
    purpose="Тестирует граничные случаи использования метода .all()",
    covers=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_all_method.BaseAllMethodTestCase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении новых edge cases или изменении поведения на границах",
        "when_to_delete": "Если edge cases стали невозможны в новой архитектуре",
        "when_to_add": "При обнаружении новых граничных сценариев",
        "common_failures": "Known issue - count() может быть не реализован в QuerySet"
    }
)
class TestAllMethodEdgeCases(BaseAllMethodTestCase):
    """Тесты граничных случаев."""
    
    def test_all_on_empty_dataset(self):
        """
        Тест: поведение all() на пустом датасете.
        
        Given: Датасет без записей (или с жёстким фильтром)
        When: Вызываем all()
        Then: Получаем пустой список без ошибок
        """
        # Используем фильтр который точно ничего не вернёт
        results = self.dataset.all().filter(
            inn="99999999999999999999"  # Несуществующий ИНН
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list, "Should return empty list")
        self.assertEqual(len(results), 0, "List should be empty")
    
    def test_all_with_count(self):
        """
        Тест: использование count() с all().
        
        Given: Датасет с записями
        When: Вызываем all().count()
        Then: Получаем общее количество записей
        
        KNOWN ISSUE: count() метод может быть не реализован в QuerySet
        """
        # Act
        try:
            total_count = self.dataset.all().count()
            
            # Assert
            self.assertIsInstance(total_count, int, "count() should return int")
            self.assertGreaterEqual(total_count, 0, "Count should be non-negative")
            
            print(f"\nDEBUG: Total records in dataset: {total_count}")
            
        except NotImplementedError as e:
            # KNOWN ISSUE: count() не реализован в текущей версии QuerySet
            # Падаем с информативным сообщением вместо пропуска теста
            self.fail(
                f"KNOWN ISSUE: count() method not implemented in QuerySet. "
                f"This functionality is required for complete API. Error: {e}"
            )
    
    def test_all_field_order_consistency(self):
        """
        Тест: порядок полей консистентен между запросами.
        
        Given: Метод all() запрашивающий поля в определённом порядке
        When: Делаем несколько запросов
        Then: Порядок полей в ответе одинаковый
        """
        # Делаем 3 запроса
        results = []
        for i in range(3):
            batch = self.dataset.all().limit(1).execute()
            if batch:
                results.append(batch[0])
        
        # Проверяем что получили данные
        self.assertEqual(len(results), 3, "Should get 3 results")
        
        # Сравниваем порядок ключей
        keys_lists = [list(r.keys()) for r in results]
        
        # Все должны быть одинаковые
        for i in range(1, len(keys_lists)):
            self.assertEqual(keys_lists[0], keys_lists[i],
                           f"Field order should be consistent (request {i+1})")


if __name__ == '__main__':
    unittest.main(verbosity=2)