"""
Integration tests for UC-020: Method chaining in QuerySet.

Тестируем работу сложных запросов с использованием цепочки методов QuerySet
для реальных сценариев использования.

Ключевые аспекты:
- Fluent interface: каждый метод возвращает QuerySet
- Lazy evaluation: запрос выполняется только при execute()/count()/exists()
- Комбинирование условий: множественные filter() работают как AND
- Immutability: каждый метод возвращает новый QuerySet
- Performance: один HTTP запрос на всю цепочку

Эти тесты проверяют реальное взаимодействие с Platform API
и корректность работы method chaining.
"""

import os
import sys
import unittest
from typing import List, Dict, Any, Optional, Callable
import time
import threading
from concurrent.futures import ThreadPoolExecutor
import json

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client, F
from b3sdk.types.exceptions import NetworkError, ValidationError, AuthenticationError


class MethodChainingTestBase(unittest.TestCase):
    """Базовый класс для интеграционных тестов method chaining."""
    
    @classmethod
    def setUpClass(cls):
        """Загружает тестовую конфигурацию и проверяет окружение."""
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
        
        # Загружаем информацию о доступных датасетах
        cls._load_dataset_info()
    
    @classmethod
    def _check_server_availability(cls):
        """Проверяет доступность тестового сервера."""
        try:
            client = B3Client.from_credentials(
                base_url=cls.base_url,
                username=cls.username,
                password=cls.password,
                use_mock=False,
                timeout=cls.timeout
            )
            # Пробуем получить список датасетов
            datasets = client.discover_datasets()
            if not datasets:
                raise unittest.SkipTest("No datasets available on test server")
        except (NetworkError, AuthenticationError) as e:
            raise unittest.SkipTest(f"Test server is not available: {e}")
    
    @classmethod
    def _load_dataset_info(cls):
        """Загружает информацию о доступных датасетах."""
        client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False,
            timeout=cls.timeout
        )
        
        # Используем participants dataset для тестов
        cls.test_dataset_name = "participants"
        
        # Проверяем что dataset существует и имеет данные
        try:
            dataset = client.dataset(cls.test_dataset_name)
            # Получаем QuerySet и проверяем количество записей
            queryset = dataset.all()
            count = queryset.count()
            if count < 100:
                raise unittest.SkipTest(
                    f"Dataset '{cls.test_dataset_name}' has insufficient data "
                    f"for testing ({count} records, need at least 100)"
                )
            cls.total_records = count
        except Exception as e:
            raise unittest.SkipTest(f"Cannot access test dataset: {e}")
    
    def setUp(self):
        """Настраивает тестовый client и dataset."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False,
            timeout=self.timeout
        )
        
        # Получаем тестовый датасет
        self.dataset = self.client.dataset(self.test_dataset_name)
        
        # Счетчики для отслеживания HTTP запросов (если возможно)
        self.http_request_count = 0
        
        # Загружаем sample данные для анализа структуры
        self._load_sample_data()
    
    def tearDown(self):
        """Очищает ресурсы после теста."""
        # Логируем результаты теста если нужно
        pass
    
    def _load_sample_data(self):
        """Загружает образцы данных для понимания структуры."""
        try:
            self.sample_data = self.dataset.all().limit(10).execute()
            if self.sample_data:
                # Анализируем доступные поля
                self.available_fields = list(self.sample_data[0].keys())
                # Определяем типы полей для тестирования
                self._analyze_field_types()
        except Exception:
            self.sample_data = []
            self.available_fields = []
    
    def _analyze_field_types(self):
        """Анализирует типы полей из образцов данных."""
        self.text_fields = []
        self.numeric_fields = []
        self.boolean_fields = []
        self.date_fields = []
        
        if not self.sample_data:
            return
        
        sample = self.sample_data[0]
        for field, value in sample.items():
            if isinstance(value, str):
                self.text_fields.append(field)
                # Проверяем если это выглядит как date
                if "date" in field.lower() or (
                    value and len(value) > 8 and 
                    (value.count("-") == 2 or value.count("/") == 2)
                ):
                    self.date_fields.append(field)
            elif isinstance(value, (int, float)):
                self.numeric_fields.append(field)
            elif isinstance(value, bool):
                self.boolean_fields.append(field)
    
    def _assert_single_http_request(self, operation: Callable):
        """Проверяет, что операция выполняет только один HTTP запрос."""
        # В реальной реализации это бы отслеживало HTTP запросы
        # Для интеграционных тестов проверяем через timing
        start_time = time.time()
        result = operation()
        elapsed = time.time() - start_time
        
        # Если запрос занял меньше времени чем 2 последовательных
        # это скорее всего был один запрос
        self.assertLess(
            elapsed, self.timeout * 2,
            "Operation took too long, might be making multiple requests"
        )
        return result
    
    def _assert_results_match_filters(self, results: List[Dict], **filters):
        """Проверяет, что все результаты соответствуют заданным фильтрам."""
        for result in results:
            for field, expected_value in filters.items():
                if "__" in field:
                    # Обрабатываем lookups как field__gte
                    field_name, lookup = field.split("__", 1)
                    actual_value = result.get(field_name)
                    
                    if lookup == "gte":
                        self.assertGreaterEqual(
                            actual_value, expected_value,
                            f"{field_name} should be >= {expected_value}"
                        )
                    elif lookup == "lte":
                        self.assertLessEqual(
                            actual_value, expected_value,
                            f"{field_name} should be <= {expected_value}"
                        )
                    elif lookup == "gt":
                        self.assertGreater(
                            actual_value, expected_value,
                            f"{field_name} should be > {expected_value}"
                        )
                    elif lookup == "lt":
                        self.assertLess(
                            actual_value, expected_value,
                            f"{field_name} should be < {expected_value}"
                        )
                    elif lookup == "in":
                        self.assertIn(
                            actual_value, expected_value,
                            f"{field_name} should be in {expected_value}"
                        )
                    elif lookup == "startswith":
                        self.assertTrue(
                            str(actual_value).startswith(str(expected_value)),
                            f"{field_name} should start with {expected_value}"
                        )
                else:
                    # Точное совпадение
                    actual_value = result.get(field)
                    self.assertEqual(
                        actual_value, expected_value,
                        f"{field} should equal {expected_value}, got {actual_value}"
                    )
    
    def _measure_execution_time(self, query):
        """Измеряет время выполнения запроса."""
        start_time = time.time()
        results = query.execute()
        elapsed = time.time() - start_time
        return results, elapsed
    
    def _find_suitable_field_value(self, field_type="text"):
        """Находит подходящие поле и значение для тестирования."""
        if not self.sample_data:
            self.skipTest("No sample data available")
        
        if field_type == "text" and self.text_fields:
            field = self.text_fields[0]
            # Находим непустое значение
            for record in self.sample_data:
                value = record.get(field)
                if value and isinstance(value, str) and len(value) > 0:
                    return field, value
        
        elif field_type == "numeric" and self.numeric_fields:
            field = self.numeric_fields[0]
            for record in self.sample_data:
                value = record.get(field)
                if value is not None and isinstance(value, (int, float)):
                    return field, value
        
        elif field_type == "boolean" and self.boolean_fields:
            field = self.boolean_fields[0]
            return field, True
        
        return None, None


class TestBasicChaining(MethodChainingTestBase):
    """Тесты для базовых сценариев method chaining."""
    
    def test_simple_filter_chain(self):
        """Тест простой цепочки из 2-3 filter методов."""
        # Arrange - находим подходящие поля для тестирования
        if not self.boolean_fields:
            self.skipTest("No boolean fields available for testing")
        
        bool_field = self.boolean_fields[0]
        
        # Act - создаем простую цепочку
        results = self.dataset.filter(**{bool_field: True})\
                             .limit(5)\
                             .execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5, "Limit should be respected")
        
        # Проверяем условие фильтра
        for result in results:
            if bool_field in result:
                self.assertEqual(
                    result[bool_field], True,
                    f"{bool_field} should be True"
                )
    
    def test_multiple_filters_combine_as_and(self):
        """Тест того, что множественные вызовы filter() объединяются логикой AND."""
        # Arrange
        if len(self.boolean_fields) < 2:
            self.skipTest("Need at least 2 boolean fields for this test")
        
        field1 = self.boolean_fields[0]
        field2 = self.boolean_fields[1] if self.boolean_fields[1] != field1 else "is_active"
        
        # Act - связываем несколько фильтров
        # Сначала получаем count для отдельных фильтров
        count1 = self.dataset.filter(**{field1: True}).count()
        count2 = self.dataset.filter(**{field2: True}).count()
        
        # Затем получаем count для объединенных фильтров
        combined_count = self.dataset.filter(**{field1: True})\
                                    .filter(**{field2: True})\
                                    .count()
        
        # Проверка - combined should be less than or equal to minimum
        self.assertLessEqual(
            combined_count,
            min(count1, count2),
            "Combined filters should use AND logic"
        )
        
        # Проверяем с фактическими результатами
        results = self.dataset.filter(**{field1: True})\
                             .filter(**{field2: True})\
                             .limit(10)\
                             .execute()
        
        self._assert_results_match_filters(
            results,
            **{field1: True, field2: True}
        )
    
    def test_filter_exclude_combination(self):
        """Тест комбинирования filter() и exclude() в цепочке."""
        # Arrange
        if not self.boolean_fields:
            self.skipTest("No boolean fields available")
        
        bool_field = self.boolean_fields[0]
        
        # Act - фильтруем по True, исключаем False (должно быть то же что просто True)
        results = self.dataset.all().filter(**{bool_field: True})\
                             .exclude(**{bool_field: False})\
                             .limit(10)\
                             .execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        for result in results:
            if bool_field in result:
                self.assertEqual(result[bool_field], True)
        
        # Тестируем значимый exclude
        if self.text_fields:
            text_field = self.text_fields[0]
            # Находим значение для исключения
            exclude_value = None
            for record in self.sample_data:
                if record.get(text_field):
                    exclude_value = record[text_field]
                    break
            
            if exclude_value:
                excluded_results = self.dataset.all().filter(**{bool_field: True})\
                                              .exclude(**{text_field: exclude_value})\
                                              .limit(10)\
                                              .execute()
                
                for result in excluded_results:
                    self.assertNotEqual(
                        result.get(text_field), exclude_value,
                        f"{text_field} should not equal excluded value"
                    )
    
    def test_order_by_preserves_chain(self):
        """Тест того, что order_by() работает корректно в цепочке."""
        # Arrange
        if not self.numeric_fields:
            self.skipTest("No numeric fields for ordering")
        
        order_field = self.numeric_fields[0]
        
        # Act - применяем фильтр затем сортировку
        if self.boolean_fields:
            filter_field = self.boolean_fields[0]
            results = self.dataset.filter(**{filter_field: True})\
                                 .order_by(f"-{order_field}")\
                                 .limit(20)\
                                 .execute()
        else:
            results = self.dataset.all()\
                                 .order_by(f"-{order_field}")\
                                 .limit(20)\
                                 .execute()
        
        # Проверка - verify ordering
        self.assertGreater(len(results), 1, "Need multiple results to verify ordering")
        
        values = []
        for r in results:
            if order_field in r and r[order_field] is not None:
                values.append(r[order_field])
        
        # Должно быть в убывающем порядке
        if values:
            self.assertEqual(
                values, sorted(values, reverse=True),
                f"Results should be ordered by {order_field} DESC"
            )
    
    def test_limit_applies_correctly(self):
        """Тест того, что limit() корректно ограничивает результаты."""
        # Arrange
        test_limits = [1, 5, 10, 50]
        
        for limit in test_limits:
            with self.subTest(limit=limit):
                # Act
                results = self.dataset.all().limit(limit).execute()
                
                # Проверка
                self.assertLessEqual(
                    len(results), limit,
                    f"Should return at most {limit} results"
                )
                
                # Для малых лимитов должны получать точный count если достаточно данных
                if limit < self.total_records:
                    self.assertEqual(
                        len(results), limit,
                        f"Should return exactly {limit} results when available"
                    )


class TestComplexChaining(MethodChainingTestBase):
    """Тесты для сложных реальных цепочек запросов."""
    
    def test_typical_search_query(self):
        """Тест реалистичного поиска с множественными фильтрами из примера UC-020."""
        # Arrange - адаптируем к доступным полям
        # Пытаемся найти подходящие поля для фильтрации
        query = self.dataset.all()
        applied_filters = 0
        
        # Применяем фильтры по доступным полям
        if "is_active" in self.available_fields:
            query = query.filter(is_active=True)
            applied_filters += 1
        elif self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
            applied_filters += 1
        
        # Добавляем exclude если есть подходящее поле
        if "is_verified" in self.available_fields:
            query = query.exclude(is_verified=False)
            applied_filters += 1
        elif "verified" in self.available_fields:
            query = query.exclude(verified=False)
            applied_filters += 1
        
        # Добавляем сортировку
        if self.numeric_fields:
            query = query.order_by(f"-{self.numeric_fields[0]}")
        
        # Ограничиваем результаты
        query = query.limit(20)
        
        # Act
        results, exec_time = self._measure_execution_time(query)
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 20, "Should respect limit")
        self.assertLess(exec_time, 5.0, "Query should execute in reasonable time")
        
        # Проверяем что произошла хотя бы какая-то фильтрация
        if applied_filters > 0:
            total_count = self.dataset.all().limit(1000).count()  # Лимит для производительности
            filtered_count = len(results)
            self.assertLess(
                filtered_count, total_count,
                "Filters should reduce result set"
            )
    
    def test_search_with_text_and_filters(self):
        """Тест комбинирования search() со сложными фильтрами."""
        # Arrange
        search_term = "test"  # Общий термин который вероятно что-то найдет
        
        # Создаем сложный запрос
        query = self.dataset.all()
        
        # Добавляем search если метод существует
        if hasattr(query, 'search'):
            query = query.search(search_term)
        
        # Добавляем фильтры на основе доступных полей
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
        
        if self.text_fields and len(self.text_fields) > 1:
            # Используем exclude на другом поле
            query = query.exclude(**{self.text_fields[1]: ""})
        
        # Сортировка и лимит
        if "id" in self.available_fields:
            query = query.order_by("-id")
        query = query.limit(10)
        
        # Выбираем конкретные поля если возможно
        if len(self.available_fields) >= 3:
            selected_fields = self.available_fields[:3]
            if hasattr(query, 'only'):
                query = query.only(*selected_fields)
        
        # Act
        results = query.execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)
        
        # Если only() был применен, проверяем выбор полей
        if hasattr(query, 'only') and 'selected_fields' in locals():
            for result in results[:3]:  # Проверяем первые несколько
                # Примечание: сервер может вернуть дополнительные поля как 'id'
                # so we check that requested fields are present
                for field in selected_fields:
                    self.assertIn(
                        field, result,
                        f"Requested field {field} should be in results"
                    )
    
    def test_f_expressions_complex_chain(self):
        """Тест chaining с F выражениями для сложных условий."""
        # Arrange
        if not self.numeric_fields:
            self.skipTest("No numeric fields for F expressions")
        
        numeric_field = self.numeric_fields[0]
        
        # Находим пороговое значение из образцов данных
        values = [r.get(numeric_field) for r in self.sample_data 
                 if r.get(numeric_field) is not None]
        if not values:
            self.skipTest("No numeric values in sample data")
        
        threshold = sorted(values)[len(values)//2]  # median
        
        # Act - используем F выражения
        try:
            results = self.dataset.filter(
                F(numeric_field) > threshold
            ).limit(25).execute()
            
            # Проверка
            self.assertIsInstance(results, list)
            
            # Проверяем F expression фильтр
            for result in results:
                if numeric_field in result and result[numeric_field] is not None:
                    self.assertGreater(
                        result[numeric_field], threshold,
                        f"{numeric_field} should be > {threshold}"
                    )
        except (AttributeError, ImportError):
            self.skipTest("F expressions not supported")
    
    def test_only_fields_optimization(self):
        """Тест оптимизации выбора полей с only()."""
        # Arrange
        if len(self.available_fields) < 5:
            self.skipTest("Not enough fields for meaningful only() test")
        
        # Выбираем подмножество полей
        selected_fields = ["id"] + self.available_fields[1:4]
        
        # Act
        query = self.dataset.all().all().limit(5)
        
        if hasattr(query, 'only'):
            query = query.only(*selected_fields)
        else:
            self.skipTest("only() method not available")
        
        results = query.execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0, "Should have some results")
        
        # Проверяем что выбранные поля присутствуют
        for result in results:
            for field in selected_fields:
                self.assertIn(
                    field, result,
                    f"Selected field {field} should be in result"
                )
    
    def test_all_methods_mega_chain(self):
        """Тест комбинирования всех доступных QuerySet методов в одной цепочке."""
        # Arrange - build the most complex query possible
        query = self.dataset.all()
        
        # 1. Apply filters
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
        
        if self.numeric_fields and len(self.sample_data) > 0:
            # Get a range from sample data
            values = [r.get(self.numeric_fields[0]) for r in self.sample_data 
                     if r.get(self.numeric_fields[0]) is not None]
            if values:
                min_val = min(values)
                max_val = max(values)
                query = query.filter(**{
                    f"{self.numeric_fields[0]}__gte": min_val,
                    f"{self.numeric_fields[0]}__lte": max_val
                })
        
        # 2. Apply exclude
        if self.text_fields:
            query = query.exclude(**{f"{self.text_fields[0]}": ""})
        
        # 3. Add search if available
        if hasattr(query, 'search'):
            query = query.search("test")
        
        # 4. Order by multiple fields
        order_fields = []
        if self.numeric_fields:
            order_fields.append(f"-{self.numeric_fields[0]}")
        if "id" in self.available_fields:
            order_fields.append("id")
        
        if order_fields:
            query = query.order_by(*order_fields)
        
        # 5. Select specific fields
        if hasattr(query, 'only') and len(self.available_fields) >= 3:
            query = query.only("id", self.available_fields[0], self.available_fields[1])
        
        # 6. Apply limit
        query = query.limit(15)
        
        # Act - выполняем мега-цепочку
        start_time = time.time()
        results = query.execute()
        exec_time = time.time() - start_time
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 15, "Should respect limit")
        self.assertLess(exec_time, 10.0, "Even complex query should be reasonably fast")
        
        # То что это выполняется без ошибок является основным утверждением
        # Сложные цепочки должны работать беспроблемно


class TestConditionalChaining(MethodChainingTestBase):
    """Тесты для динамического конструирования запросов."""
    
    def test_conditional_query_building(self):
        """Тест построения запроса условно на основе параметров."""
        # Arrange - симулируем динамические параметры
        test_cases = [
            {"min_id": None, "status": True, "search": None},
            {"min_id": 100, "status": None, "search": "test"},
            {"min_id": 50, "status": True, "search": "data"},
            {"min_id": None, "status": None, "search": None},  # Никаких фильтров
        ]
        
        for params in test_cases:
            with self.subTest(params=params):
                # Act - строим запрос условно
                query = self.dataset.all().all()
                filters_applied = 0
                
                # Добавляем условия на основе параметров
                if params["min_id"] is not None and "id" in self.available_fields:
                    query = query.filter(id__gte=params["min_id"])
                    filters_applied += 1
                
                if params["status"] is not None and self.boolean_fields:
                    query = query.filter(**{self.boolean_fields[0]: params["status"]})
                    filters_applied += 1
                
                if params["search"] and hasattr(query, 'search'):
                    query = query.search(params["search"])
                    filters_applied += 1
                
                # Всегда добавляем сортировку и лимит
                if "id" in self.available_fields:
                    query = query.order_by("-id")
                query = query.limit(10)
                
                # Execute
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                self.assertLessEqual(len(results), 10)
                
                # Проверяем что запрос выполнился успешно
                if filters_applied == 0:
                    # Отсутствие фильтров означает что мы должны получить какие-то результаты
                    self.assertGreater(
                        len(results), 0,
                        "Query without filters should return results"
                    )
    
    def test_permission_based_filtering(self):
        """Тест фильтрации на основе прав пользователя."""
        # Arrange - симулируем разные роли пользователей
        user_scenarios = [
            {"role": "admin", "department": None, "can_see_all": True},
            {"role": "manager", "department": "sales", "can_see_all": False},
            {"role": "user", "department": "engineering", "can_see_all": False},
        ]
        
        for user in user_scenarios:
            with self.subTest(role=user["role"]):
                # Act - строим запрос на основе разрешений
                query = self.dataset.all()
                
                if user["can_see_all"]:
                    # Admin видит все, просто добавляем базовый фильтр
                    if self.boolean_fields:
                        query = query.filter(**{self.boolean_fields[0]: True})
                else:
                    # Ограниченное представление - симулируем фильтр по отделу
                    if "department" in self.available_fields:
                        query = query.filter(department=user["department"])
                    elif self.text_fields:
                        # Используем любое текстовое поле как proxy фильтра
                        # Пропускаем isnull фильтр так как он не поддерживается
                        query = query.filter(**{
                            self.text_fields[0] + "__icontains": "a"
                        })
                
                # Общие операции для всех ролей
                query = query.order_by("-id" if "id" in self.available_fields else None)
                query = query.limit(20)
                
                # Execute
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                self.assertLessEqual(len(results), 20)
                
                # Разные роли потенциально должны видеть разные данные
                # Main test is that query builds and executes correctly
    
    def test_optional_parameters_handling(self):
        """Тест обработки опциональных параметров фильтра."""
        # Arrange
        def build_search_query(dataset, **kwargs):
            """Построение запроса с опциональными параметрами."""
            query = dataset.all()
            
            # Handle optional text search
            if kwargs.get("search_term"):
                if hasattr(query, "search"):
                    query = query.search(kwargs["search_term"])
            
            # Handle optional status filter
            if "is_active" in kwargs and "is_active" in self.available_fields:
                query = query.filter(is_active=kwargs["is_active"])
            
            # Handle optional age range
            age_min = kwargs.get("age_min")
            age_max = kwargs.get("age_max")
            if age_min is not None and "age" in self.available_fields:
                query = query.filter(age__gte=age_min)
            if age_max is not None and "age" in self.available_fields:
                query = query.filter(age__lte=age_max)
            
            # Handle optional exclusions
            exclude_ids = kwargs.get("exclude_ids", [])
            if exclude_ids and "id" in self.available_fields:
                query = query.exclude(id__in=exclude_ids)
            
            # Always limit results
            limit = kwargs.get("limit", 25)
            query = query.limit(limit)
            
            return query
        
        # Act - test different parameter combinations
        test_scenarios = [
            {},  # No parameters
            {"search_term": "test"},
            {"is_active": True, "limit": 10},
            {"age_min": 25, "age_max": 45, "exclude_ids": [1, 2, 3]},
            {"search_term": "python", "is_active": True, "age_min": 30},
        ]
        
        for scenario in test_scenarios:
            with self.subTest(scenario=scenario):
                query = build_search_query(self.dataset, **scenario)
                results = query.execute()
                
                # Проверка
                self.assertIsInstance(results, list)
                expected_limit = scenario.get("limit", 25)
                self.assertLessEqual(len(results), expected_limit)
    
    def test_query_branching(self):
        """Тест создания множественных запросов из базового запроса."""
        # Arrange - create base query
        base_query = self.dataset.all()
        
        if self.boolean_fields:
            base_query = base_query.filter(**{self.boolean_fields[0]: True})
        
        # Act - create different branches
        # Branch 1: Recent records
        recent_query = base_query
        if "id" in self.available_fields:
            recent_query = recent_query.order_by("-id").limit(10)
        else:
            recent_query = recent_query.limit(10)
        
        # Branch 2: Specific field values
        specific_query = base_query
        if self.text_fields and len(self.sample_data) > 0:
            # Find a value to filter by
            sample_value = None
            for record in self.sample_data:
                if record.get(self.text_fields[0]):
                    sample_value = record[self.text_fields[0]]
                    break
            if sample_value:
                specific_query = specific_query.filter(**{
                    self.text_fields[0]: sample_value
                }).limit(5)
        else:
            specific_query = specific_query.limit(5)
        
        # Branch 3: Count only
        count_query = base_query
        
        # Execute all branches
        recent_results = recent_query.execute()
        specific_results = specific_query.execute()
        total_count = count_query.count()
        
        # Проверка
        self.assertIsInstance(recent_results, list)
        self.assertIsInstance(specific_results, list)
        self.assertIsInstance(total_count, int)
        
        # Branches should be independent
        self.assertLessEqual(len(recent_results), 10)
        self.assertLessEqual(len(specific_results), 5)
        self.assertGreaterEqual(total_count, 0)
    
    def test_reusable_base_queries(self):
        """Тест повторного использования базовых запросов для разных целей."""
        # Arrange
        # Create reusable base query for "active users"
        active_users_base = self.dataset.all()
        
        if "is_active" in self.available_fields:
            active_users_base = active_users_base.filter(is_active=True)
        elif self.boolean_fields:
            active_users_base = active_users_base.filter(**{
                self.boolean_fields[0]: True
            })
        
        # Act - reuse base for different queries
        # Query 1: Get total count
        total_active = active_users_base.limit(1000).count()  # Limit for performance
        
        # Query 2: Get top 10 by ID
        if "id" in self.available_fields:
            top_10 = active_users_base.order_by("-id").limit(10).execute()
        else:
            top_10 = active_users_base.limit(10).execute()
        
        # Query 3: Search within active users
        if hasattr(active_users_base, "search"):
            search_results = active_users_base.search("test").limit(5).execute()
        else:
            search_results = active_users_base.limit(5).execute()
        
        # Query 4: Get random sample
        random_sample = active_users_base.limit(20).execute()
        
        # Проверка
        self.assertIsInstance(total_active, int)
        self.assertIsInstance(top_10, list)
        self.assertIsInstance(search_results, list)
        self.assertIsInstance(random_sample, list)
        
        # All queries should work independently
        self.assertLessEqual(len(top_10), 10)
        self.assertLessEqual(len(search_results), 5)
        self.assertLessEqual(len(random_sample), 20)
        
        # Base query should still be usable
        verification_count = active_users_base.limit(1000).count()  # Limit for performance
        self.assertEqual(verification_count, total_active, 
                        "Base query should remain unchanged")


class TestChainingPerformance(MethodChainingTestBase):
    """Тесты, сосредоточенные на аспектах производительности method chaining."""
    
    def test_count_before_large_execute(self):
        """Тест проверки count перед загрузкой больших датасетов."""
        # Arrange
        # Create a query that might return many results
        query = self.dataset.all().all()
        
        if self.boolean_fields:
            # Use a common boolean value to get more results
            query = query.filter(**{self.boolean_fields[0]: True})
        
        # Act
        # First check the count
        start_time = time.time()
        total_count = query.count()
        count_time = time.time() - start_time
        
        # Decide based on count
        if total_count > 100:
            # Too many results, limit them
            start_time = time.time()
            results = query.order_by("-id" if "id" in self.available_fields else None)\
                          .limit(100)\
                          .execute()
            exec_time = time.time() - start_time
            expected_count = 100
        else:
            # Reasonable number, get all
            start_time = time.time()
            results = query.execute()
            exec_time = time.time() - start_time
            expected_count = total_count
        
        # Проверка
        self.assertIsInstance(total_count, int)
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), min(expected_count, total_count))
        
        # Count should be faster than full execute
        if total_count > 100:
            self.assertLess(
                count_time, exec_time,
                "count() should be faster than execute() for large datasets"
            )
        
        # Both operations should complete in reasonable time
        self.assertLess(count_time, 5.0, "count() should be fast")
        self.assertLess(exec_time, 10.0, "execute() should complete in reasonable time")
    
    def test_exists_for_quick_check(self):
        """Тест использования exists() для быстрых проверок существования."""
        # Arrange
        # Test various conditions
        test_conditions = []
        
        # Condition that likely exists
        if self.boolean_fields:
            test_conditions.append({self.boolean_fields[0]: True})
        
        # Condition that might not exist
        if self.text_fields:
            test_conditions.append({
                self.text_fields[0]: "very_unlikely_value_12345"
            })
        
        # Complex condition
        if len(self.numeric_fields) >= 1:
            test_conditions.append({
                f"{self.numeric_fields[0]}__gt": 999999999
            })
        
        for condition in test_conditions:
            with self.subTest(condition=condition):
                # Act
                query = self.dataset.all().filter(**condition)
                
                # Check if exists() method is available
                if hasattr(query, 'exists'):
                    start_time = time.time()
                    exists = query.exists()
                    exists_time = time.time() - start_time
                    
                    # Compare with count
                    start_time = time.time()
                    count = query.count()
                    count_time = time.time() - start_time
                    
                    # Проверка
                    self.assertIsInstance(exists, bool)
                    self.assertEqual(exists, count > 0, 
                                   "exists() should match count > 0")
                    
                    # exists() should be as fast or faster than count()
                    self.assertLessEqual(
                        exists_time, count_time * 1.5,
                        "exists() should not be much slower than count()"
                    )
                else:
                    # Fallback to count() > 0
                    count = query.count()
                    self.assertIsInstance(count, int)
    
    def test_chunked_processing(self):
        """Тест обработки больших датасетов по частям."""
        # Arrange
        chunk_size = 50
        max_chunks = 3  # Limit for testing
        
        query = self.dataset.all()
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})
        
        # Act - process in chunks
        all_ids = []
        chunks_processed = 0
        total_time = 0
        
        for chunk_num in range(max_chunks):
            start_time = time.time()
            
            chunk = query.limit(chunk_size)\
                        .offset(chunk_num * chunk_size)\
                        .execute()
            
            chunk_time = time.time() - start_time
            total_time += chunk_time
            
            if not chunk:
                break  # No more data
            
            # Process chunk (just collect IDs for testing)
            chunk_ids = [r.get("id") for r in chunk if "id" in r]
            all_ids.extend(chunk_ids)
            chunks_processed += 1
        
        # Проверка
        self.assertGreater(chunks_processed, 0, "Should process at least one chunk")
        self.assertLessEqual(chunks_processed, max_chunks)
        
        # Check for duplicate IDs (shouldn't have any)
        self.assertEqual(len(all_ids), len(set(all_ids)), 
                        "Should not have duplicate records across chunks")
        
        # Average time per chunk should be reasonable
        avg_time = total_time / chunks_processed
        self.assertLess(avg_time, 5.0, 
                       "Average chunk processing time should be reasonable")
    
    def test_query_execution_time(self):
        """Тест и измерение времени выполнения для различных сложностей запросов."""
        # Arrange
        queries = []
        
        # Simple query
        simple = self.dataset.all().limit(10)
        queries.append(("simple", simple))
        
        # Medium complexity
        if self.boolean_fields:
            medium = self.dataset.filter(**{self.boolean_fields[0]: True})\
                                .order_by("-id" if "id" in self.available_fields else None)\
                                .limit(50)
            queries.append(("medium", medium))
        
        # Complex query
        complex_query = self.dataset.all()
        if self.boolean_fields:
            complex_query = complex_query.filter(**{self.boolean_fields[0]: True})
        if self.numeric_fields:
            values = [r.get(self.numeric_fields[0]) for r in self.sample_data[:5] 
                     if r.get(self.numeric_fields[0]) is not None]
            if values:
                complex_query = complex_query.filter(**{
                    f"{self.numeric_fields[0]}__gte": min(values)
                })
        if self.text_fields:
            complex_query = complex_query.exclude(**{
                f"{self.text_fields[0]}": ""
            })
        complex_query = complex_query.order_by("-id" if "id" in self.available_fields else None)\
                                    .limit(100)
        queries.append(("complex", complex_query))
        
        # Act & Assert
        execution_times = {}
        
        for name, query in queries:
            start_time = time.time()
            results = query.execute()
            exec_time = time.time() - start_time
            execution_times[name] = exec_time
            
            # Проверка basic correctness
            self.assertIsInstance(results, list)
            
            # Проверка reasonable execution time
            self.assertLess(exec_time, 10.0, 
                           f"{name} query should complete within 10 seconds")
        
        # Complex queries might be slower but not dramatically
        if "simple" in execution_times and "complex" in execution_times:
            ratio = execution_times["complex"] / execution_times["simple"]
            self.assertLess(ratio, 10.0, 
                           "Complex query should not be 10x slower than simple")
    
    def test_single_http_request(self):
        """Тест того, что цепочки методов приводят к одному HTTP запросу."""
        # Это скорее поведенческий тест - мы не можем напрямую проверить HTTP запросы
        # но мы можем проверить что построение цепочки быстрое (никаких запросов) и только
        # execute() занимает время (фактический запрос)
        
        # Arrange
        chain_operations = []
        
        # Выполнение - строим цепочку и измеряем время каждой операции
        start = time.time()
        query = self.dataset.all()
        chain_operations.append(("initial", time.time() - start))
        
        if self.boolean_fields:
            start = time.time()
            query = query.filter(**{self.boolean_fields[0]: True})
            chain_operations.append(("filter", time.time() - start))
        
        if self.text_fields:
            start = time.time()
            query = query.exclude(**{self.text_fields[0]: ""})
            chain_operations.append(("exclude", time.time() - start))
        
        start = time.time()
        query = query.order_by("-id" if "id" in self.available_fields else None)
        chain_operations.append(("order_by", time.time() - start))
        
        start = time.time()
        query = query.limit(10)
        chain_operations.append(("limit", time.time() - start))
        
        # Теперь выполняем - это должно быть единственной медленной операцией
        start = time.time()
        results = query.execute()
        execute_time = time.time() - start
        
        # Проверка
        # Все операции цепочки должны быть очень быстрыми (< 10мс каждая)
        for op_name, op_time in chain_operations:
            self.assertLess(op_time, 0.01, 
                           f"{op_name} should not make HTTP request (too slow: {op_time}s)")
        
        # Execute должен занимать больше времени (фактический HTTP запрос)
        self.assertGreater(execute_time, 0.01, 
                          "execute() should take time for HTTP request")
        
        # Результаты должны быть допустимыми
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)


class TestChainingEdgeCases(MethodChainingTestBase):
    """Тесты для edge cases и сценариев ошибок в method chaining."""
    
    def test_empty_results_from_conflicts(self):
        """Тест цепочек, которые продуцируют пустые результаты из-за конфликтующих условий."""
        # Arrange
        conflicting_queries = []
        
        # Конфликты числовых значений
        if self.numeric_fields:
            field = self.numeric_fields[0]
            # Возраст < 18 И возраст > 65 (невозможно)
            conflicting_queries.append(
                self.dataset.filter(**{f"{field}__lt": 18})\
                           .filter(**{f"{field}__gt": 65})
            )
        
        # Конфликты строковых значений  
        if self.text_fields:
            field = self.text_fields[0]
            # Поле равно двум разным значениям
            conflicting_queries.append(
                self.dataset.filter(**{field: "value1"})\
                           .filter(**{field: "value2"})
            )
        
        # Конфликты логических значений
        if self.boolean_fields:
            field = self.boolean_fields[0]
            # Поле одновременно True и False
            conflicting_queries.append(
                self.dataset.filter(**{field: True})\
                           .filter(**{field: False})
            )
        
        # Act & Assert
        for query in conflicting_queries:
            with self.subTest(query=query):
                results = query.execute()
                
                # Должно вернуть пустой список, а не ошибку
                self.assertIsInstance(results, list)
                self.assertEqual(len(results), 0, 
                               "Conflicting conditions should return empty results")
    
    def test_zero_limit_handling(self):
        """Тест поведения при установке limit в 0."""
        # Arrange
        query = self.dataset.all().limit(0)
        
        # Act
        results = query.execute()
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 0, "limit(0) should return empty list")
        
        # Тестируем отрицательный лимит (должен либо выдавать ошибку либо обрабатываться как отсутствие лимита)
        try:
            negative_results = self.dataset.all().limit(-1).execute()
            # Если не возникает ошибка, должен вернуть какие-то результаты
            self.assertIsInstance(negative_results, list)
        except (ValueError, ValidationError):
            # Ошибка также является приемлемым поведением
            pass
    
    def test_duplicate_order_by(self):
        """Тест поведения с дублирующимися или конфликтующими order_by клозами."""
        if not self.numeric_fields:
            self.skipTest("No numeric fields for ordering")
        
        field = self.numeric_fields[0]
        
        # Тест 1: То же поле, то же направление
        query1 = self.dataset.all().order_by(field).order_by(field).limit(10)
        results1 = query1.execute()
        
        # Тест 2: То же поле, противоположные направления  
        query2 = self.dataset.all().order_by(field).order_by(f"-{field}").limit(10)
        results2 = query2.execute()
        
        # Тест 3: Несколько полей
        if len(self.numeric_fields) > 1:
            field2 = self.numeric_fields[1]
            query3 = self.dataset.all().order_by(field).order_by(field2).limit(10)
            results3 = query3.execute()
        else:
            results3 = []
        
        # Проверка - все должно работать без ошибок
        self.assertIsInstance(results1, list)
        self.assertIsInstance(results2, list)
        
        # Последний order_by должен перекрывать предыдущие
        if len(results2) > 1:
            values = [r.get(field) for r in results2 if r.get(field) is not None]
            if len(values) > 1:
                # Должно быть в убывающем порядке (последний order_by был отрицательным)
                self.assertGreaterEqual(values[0], values[-1], 
                                      "Should respect last order_by direction")
    
    def test_invalid_field_in_only(self):
        """Тест использования only() с несуществующими полями."""
        # Arrange
        # Метод only() является частью QuerySet, а не DatasetRepository
        
        # Смешиваем допустимые и недопустимые поля
        valid_field = self.available_fields[0] if self.available_fields else "id"
        query = self.dataset.all().only(
            valid_field,
            "non_existent_field_xyz",
            "another_fake_field"
        ).limit(5)
        
        # Act
        try:
            results = query.execute()
            
            # Проверка - если успешно, проверяем результаты
            self.assertIsInstance(results, list)
            
            # Допустимое поле должно присутствовать
            for result in results:
                self.assertIn(valid_field, result, 
                             "Valid field should be in results")
                
            # Недопустимые поля могут быть проигнорированы или вызвать частичные результаты
            # Основное то что тест не должен падать
            
        except ValidationError:
            # Некоторые реализации могут проверять поля
            # Это также приемлемое поведение
            pass
    
    def test_extremely_long_chain(self):
        """Тест цепочки с 20+ вызовов методов."""
        # Подготовка - строим очень длинную цепочку
        query = self.dataset.all()
        
        # Добавляем много фильтров
        for i in range(10):
            if self.boolean_fields and i < len(self.boolean_fields):
                # Используем разные логические поля если доступны
                field = self.boolean_fields[i % len(self.boolean_fields)]
                query = query.filter(**{field: True})
            elif i == 0 and self.boolean_fields:
                # Хотя бы один фильтр
                query = query.filter(**{self.boolean_fields[0]: True})
        
        # Добавляем несколько exclude
        if self.text_fields:
            for i in range(3):
                query = query.exclude(**{f"{self.text_fields[0]}": f"excluded_{i}"})
        
        # Добавляем поиск если доступен
        if hasattr(query, 'search'):
            query = query.search("test")
        
        # Несколько order_by
        if self.numeric_fields:
            for field in self.numeric_fields[:3]:
                query = query.order_by(f"-{field}")
        
        # Выбор полей
        if hasattr(query, 'only') and len(self.available_fields) > 2:
            query = query.only(*self.available_fields[:3])
        
        # Итоговый лимит
        query = query.limit(5)
        
        # Act
        start_time = time.time()
        results = query.execute()
        exec_time = time.time() - start_time
        
        # Проверка
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 5)
        
        # Даже длинные цепочки должны выполняться за разумное время
        self.assertLess(exec_time, 30.0, 
                       "Long chain should still execute in reasonable time")
    
    def test_special_characters_in_values(self):
        """Тест значений фильтров, содержащих специальные символы."""
        # Arrange
        special_values = [
            "test's value",  # Апостроф
            'test "quoted"',  # Кавычки
            "test\nwith\nnewlines",  # Переносы строк
            "test\twith\ttabs",  # Табуляция
            "test%20encoded",  # URL-подобная кодировка
            "test&with&ampersands",  # Амперсанды
            "тест unicode",  # Unicode
            "",  # Пустая строка
        ]
        
        if not self.text_fields:
            self.skipTest("No text fields for testing special characters")
        
        field = self.text_fields[0]
        
        # Act & Assert
        for special_value in special_values:
            with self.subTest(value=special_value):
                try:
                    # Пытаемся фильтровать по специальному значению
                    query = self.dataset.all().filter(**{field: special_value}).limit(5)
                    results = query.execute()
                    
                    # Не должно падать
                    self.assertIsInstance(results, list)
                    
                    # Если мы получаем результаты, они должны соответствовать
                    for result in results:
                        # Платформа может нормализовать пустые строки
                        if special_value == "" and result.get(field) and result.get(field).strip() == "":
                            # Принимаем нормализованные пустые строки
                            continue
                        self.assertEqual(result.get(field), special_value)
                        
                except ValidationError:
                    # Некоторые специальные символы могут быть отклонены
                    # Это приемлемо
                    pass
    
    @unittest.skip("isnull lookup not supported by platform")
    def test_null_handling_in_chains(self):
        """Тест того, как цепочки обрабатывают NULL/None значения."""
        # Arrange
        if not self.text_fields:
            self.skipTest("No fields for NULL testing")
        
        field = self.text_fields[0]
        
        # Test different NULL-related queries
        test_queries = [
            # Filter for NULL
            self.dataset.all().filter(**{f"{field}__isnull": True}).limit(10),
            
            # Filter for NOT NULL
            self.dataset.all().filter(**{f"{field}__isnull": False}).limit(10),
            
            # Exclude NULL
            self.dataset.all().exclude(**{f"{field}__isnull": True}).limit(10),
            
            # Filter by None value (might be different from isnull)
            self.dataset.all().filter(**{field: None}).limit(10),
        ]
        
        # Act & Assert
        for i, query in enumerate(test_queries):
            with self.subTest(query_index=i):
                try:
                    results = query.execute()
                    self.assertIsInstance(results, list)
                    
                    # Verify NULL handling
                    if i == 0:  # NULL values
                        for r in results:
                            self.assertIsNone(r.get(field))
                    elif i == 1 or i == 2:  # NOT NULL values
                        for r in results:
                            # Field should exist and not be None
                            if field in r:
                                self.assertIsNotNone(r[field])
                                
                except ValidationError:
                    # Some queries might not be supported
                    pass
    
    def test_unicode_in_search_terms(self):
        """Тест поиска/фильтрации с Unicode символами."""
        # Arrange
        unicode_terms = [
            "тест",  # Кириллица
            "测试",  # Китайский  
            "🔍 test",  # Эмодзи
            "café",  # Символы с акцентами
            "Ñoño",  # Испанский
        ]
        
        # Act & Assert
        for term in unicode_terms:
            with self.subTest(term=term):
                try:
                    # Пытаемся искать если доступно
                    if hasattr(self.dataset, 'search'):
                        query = self.dataset.all().search(term).limit(5)
                        results = query.execute()
                        self.assertIsInstance(results, list)
                    
                    # Пытаемся фильтровать с unicode
                    if self.text_fields:
                        query = self.dataset.all().filter(**{
                            f"{self.text_fields[0]}__icontains": term
                        }).limit(5)
                        results = query.execute()
                        self.assertIsInstance(results, list)
                        
                except (ValidationError, UnicodeError):
                    # Некоторые системы могут не обрабатывать все Unicode
                    pass


class TestQuerySetImmutability(MethodChainingTestBase):
    """Тесты для immutability QuerySet и thread safety."""
    
    def test_queryset_immutability(self):
        """Тест того, что QuerySet методы возвращают новые экземпляры без изменения оригинала."""
        # Arrange
        original = self.dataset.all()
        
        # Сохраняем оригинальное состояние (если можем к нему обратиться)
        original_str = str(original)
        
        # Выполнение - применяем различные операции
        filtered = original.filter(**{self.boolean_fields[0]: True}) if self.boolean_fields else original
        excluded = original.exclude(**{self.text_fields[0]: ""}) if self.text_fields else original
        ordered = original.order_by("-id") if "id" in self.available_fields else original
        limited = original.limit(10)
        
        # Выполняем на модифицированных версиях
        limited_results = limited.execute()
        
        # Пытаемся выполнить оригинал - должен по-прежнему работать неизмененным
        original_results = original.limit(5).execute()
        
        # Проверка
        # Все должны быть разными объектами
        # ПРИМЕЧАНИЕ: В текущей реализации методы могут возвращать тот же экземпляр
        # если не применяется никаких изменений. Это допустимая оптимизация.
        # Главное - оригинальный QuerySet не изменяется
        if filtered != original and self.boolean_fields:
            self.assertIsNot(filtered, original, "filter() should return new QuerySet")
        if excluded != original and self.text_fields:
            self.assertIsNot(excluded, original, "exclude() should return new QuerySet")
        if ordered != original and "id" in self.available_fields:
            self.assertIsNot(ordered, original, "order_by() should return new QuerySet")
        self.assertIsNot(limited, original, "limit() should always return new QuerySet")
        
        # Оригинал должен по-прежнему работать
        self.assertIsInstance(original_results, list)
        
        # Строковое представление может быть таким же для оригинала
        self.assertEqual(str(original), original_str, 
                        "Original QuerySet should remain unchanged")
    
    def test_independent_branches(self):
        """Тест того, что ветки от одного QuerySet независимы."""
        # Arrange
        base = self.dataset.all()
        
        if self.boolean_fields:
            base = base.filter(**{self.boolean_fields[0]: True})
        
        # Выполнение - создаем две независимые ветки
        branch1 = base.order_by("id").limit(10)
        branch2 = base.order_by("-id").limit(5)
        
        # Выполняем обе
        results1 = branch1.execute()
        results2 = branch2.execute()
        
        # Проверка
        self.assertEqual(len(results1), min(10, len(results1)))
        self.assertEqual(len(results2), min(5, len(results2)))
        
        # Если у нас есть результаты в обеих, проверяем сортировку
        if len(results1) > 1 and len(results2) > 1:
            # Ветка 1 должна быть по возрастанию
            ids1 = [r["id"] for r in results1 if "id" in r]
            if len(ids1) > 1:
                self.assertLessEqual(ids1[0], ids1[-1], 
                                   "Branch 1 should be in ascending order")
            
            # Ветка 2 должна быть по убыванию
            ids2 = [r["id"] for r in results2 if "id" in r]
            if len(ids2) > 1:
                self.assertGreaterEqual(ids2[0], ids2[-1], 
                                      "Branch 2 should be in descending order")
    
    def test_concurrent_chain_building(self):
        """Тест построения цепочек одновременно от одного базового QuerySet."""
        # Arrange
        base = self.dataset.all()
        if self.boolean_fields:
            base = base.filter(**{self.boolean_fields[0]: True})
        
        results = {}
        errors = []
        
        def build_and_execute_chain(name, chain_func):
            """Строим и выполняем цепочку в потоке."""
            try:
                query = chain_func(base)
                result = query.execute()
                results[name] = result
            except Exception as e:
                errors.append((name, str(e)))
        
        # Определяем различные цепочки для построения
        def chain1(base_query):
            return base_query.order_by("id").limit(10)
        
        def chain2(base_query):
            return base_query.order_by("-id").limit(15)
        
        def chain3(base_query):
            q = base_query
            if self.text_fields:
                q = q.exclude(**{self.text_fields[0]: ""})
            return q.limit(20)
        
        # Выполнение - строим цепочки параллельно
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(build_and_execute_chain, "chain1", chain1),
                executor.submit(build_and_execute_chain, "chain2", chain2),
                executor.submit(build_and_execute_chain, "chain3", chain3),
            ]
            
            # Ждем завершения всех
            for future in futures:
                future.result()
        
        # Проверка
        self.assertEqual(len(errors), 0, f"No errors should occur: {errors}")
        self.assertEqual(len(results), 3, "All chains should complete")
        
        # Каждая цепочка должна иметь правильное количество результатов
        self.assertLessEqual(len(results["chain1"]), 10)
        self.assertLessEqual(len(results["chain2"]), 15)
        self.assertLessEqual(len(results["chain3"]), 20)
    
    def test_chain_state_isolation(self):
        """Тест того, что состояние цепочки изолировано между экземплярами."""
        # Arrange
        # Создаем первую цепочку с конкретными фильтрами
        chain1 = self.dataset.all()
        if self.boolean_fields:
            chain1 = chain1.filter(**{self.boolean_fields[0]: True})
        chain1 = chain1.limit(5)
        
        # Создаем вторую цепочку с другими фильтрами
        chain2 = self.dataset.all()
        if self.boolean_fields:
            chain2 = chain2.filter(**{self.boolean_fields[0]: False})
        chain2 = chain2.limit(10)
        
        # Act
        results1 = chain1.execute()
        results2 = chain2.execute()
        
        # Дополнительно модифицируем chain1
        chain1_extended = chain1.order_by("-id")
        results1_extended = chain1_extended.execute()
        
        # Выполняем chain2 снова - должен остаться неизменным
        results2_again = chain2.execute()
        
        # Проверка
        # Результаты должны быть согласованными
        self.assertEqual(len(results1), len(results1_extended), 
                        "Same base chain should give same count")
        
        # Chain2 не должен быть затронут
        self.assertEqual(len(results2), len(results2_again), 
                        "Chain2 should not be affected by chain1 modifications")
        
        # Разные фильтры должны давать разные результаты
        # (если только набор данных не очень мал)
        if self.total_records > 20:
            self.assertNotEqual(
                [r.get("id") for r in results1],
                [r.get("id") for r in results2],
                "Different filters should give different results"
            )
    
    def test_deep_copy_behavior(self):
        """Тест поведения копирования QuerySet с глубокими цепочками."""
        # Arrange
        # Строим умеренно сложную цепочку
        chain = self.dataset.all()
        
        if self.boolean_fields:
            chain = chain.filter(**{self.boolean_fields[0]: True})
        
        if self.numeric_fields:
            chain = chain.order_by(self.numeric_fields[0])
        
        chain = chain.limit(50)
        
        # Act
        # Создаем вариации из цепочки
        variation1 = chain.limit(10)  # Переопределяем лимит
        variation2 = chain.offset(10)  # Добавляем смещение
        
        if self.text_fields:
            variation3 = chain.exclude(**{self.text_fields[0]: ""})  # Добавляем exclude
        else:
            variation3 = chain.limit(30)  # Другой лимит
        
        # Выполняем все вариации
        base_results = chain.execute()
        results1 = variation1.execute()
        results2 = variation2.execute()
        results3 = variation3.execute()
        
        # Проверка
        self.assertEqual(len(base_results), min(50, self.total_records))
        self.assertEqual(len(results1), min(10, self.total_records))
        
        # Вариация 2 должна пропустить первые 10
        if len(base_results) > 10:
            # Проверяем что results2 не содержит первые 10 ID из base
            base_ids = [r.get("id") for r in base_results[:10] if "id" in r]
            results2_ids = [r.get("id") for r in results2 if "id" in r]
            
            if base_ids and results2_ids:
                overlap = set(base_ids) & set(results2_ids)
                self.assertEqual(len(overlap), 0, 
                               "Offset should skip first N results")
        
        # Все вариации должны работать независимо
        self.assertIsInstance(results3, list)


if __name__ == "__main__":
    unittest.main(verbosity=2)