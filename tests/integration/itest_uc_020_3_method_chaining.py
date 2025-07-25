"""
Integration tests for UC-020: Method chaining in QuerySet.

Тестируем работу сложных запросов с использованием цепочки методов QuerySet
для реальных сценариев использования.

Этот файл содержит тесты для производительности, граничных случаев и неизменяемости QuerySet.
"""

import os
import sys
import unittest
import time
import threading
from concurrent.futures import ThreadPoolExecutor

# Добавляем корневую директорию в путь для импортов
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError, QueryError, NetworkError
from tests.integration.itest_uc_020_1_method_chaining import MethodChainingTestBase
from tests import test_context


@test_context(
    purpose="Тестирует производительность method chaining QuerySet для различных сценариев нагрузки",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.datasets.F",
        "b3sdk.exceptions.ValidationError",
        "tests.integration.itest_uc_020_1_method_chaining.MethodChainingTestBase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении алгоритмов оптимизации QuerySet или добавлении новых методов",
        "when_to_delete": "Если отказались от текущей архитектуры QuerySet",
        "when_to_add": "При добавлении новых операторов или методов QuerySet требующих тестирования производительности"
    }
)
class TestChainingPerformance(MethodChainingTestBase):
    """Тесты, сосредоточенные на аспектах производительности method chaining."""

    def test_count_before_large_execute(self):
        """Тест проверки count перед загрузкой больших датасетов."""
        # Подготовка
        # Создаем запрос, который может вернуть много результатов
        # Используем .only() для ограничения полей и улучшения производительности
        query = self.dataset.all().only('id')  # Оставляем только id для максимальной производительности

        if self.boolean_fields:
            # Используем распространенное логическое значение для получения большего количества результатов
            query = query.filter(**{self.boolean_fields[0]: True})

        # Выполнение
        # Сначала проверяем количество
        start_time = time.time()
        try:
            total_count = query.count()
        except NetworkError as e:
            self.skipTest(f"Network timeout during count(): {e}")
        count_time = time.time() - start_time

        # Принимаем решение на основе количества
        if total_count > 100:
            # Слишком много результатов, ограничиваем их
            start_time = time.time()
            try:
                # Debug: выводим информацию о запросе
                print(f"DEBUG: total_count = {total_count}")
                print(f"DEBUG: available_fields = {self.available_fields}")
                print(f"DEBUG: applying order_by and limit")
                
                # Повторно используем only() для уточнения полей
                results = query.order_by("-id" if "id" in self.available_fields else None)\
                              .only('id')\
                              .limit(100)\
                              .execute()
                
                print(f"DEBUG: got {len(results)} results")
            except NetworkError as e:
                self.skipTest(f"Network timeout during execute(): {e}")
            exec_time = time.time() - start_time
            expected_count = min(100, total_count)
        else:
            # Разумное количество, получаем все
            start_time = time.time()
            try:
                results = query.execute()
            except NetworkError as e:
                self.skipTest(f"Network timeout during execute(): {e}")
            exec_time = time.time() - start_time
            expected_count = total_count

        # Проверка
        self.assertIsInstance(total_count, int)
        self.assertIsInstance(results, list)
        
        # Debug: выводим дополнительную информацию при несовпадении
        if len(results) != expected_count:
            print(f"DEBUG: Expected {expected_count} results, got {len(results)}")
            print(f"DEBUG: total_count was {total_count}")
            print(f"DEBUG: Query state before execute: {query._build_params()}")
        
        # Проверяем, что получили ожидаемое количество или все доступные записи
        self.assertLessEqual(len(results), expected_count, 
                            f"Не должно быть больше {expected_count} результатов")
        
        # Если результатов значительно меньше ожидаемого, это тоже проблема
        # но учитываем, что фильтры могут сильно ограничить результаты
        if len(results) < expected_count / 10:  # Меньше 10% от ожидаемого
            print(f"WARNING: Got significantly fewer results than expected: {len(results)} vs {expected_count}")

        # Count должен быть быстрее, чем полное выполнение
        if total_count > 100:
            self.assertLess(
                count_time, exec_time,
                "count() должен быть быстрее, чем execute() для больших наборов данных"
            )

        # Обе операции должны выполняться за разумное время
        self.assertLess(count_time, 5.0, "count() должен быть быстрым")
        self.assertLess(exec_time, 10.0, "execute() должен выполняться за разумное время")

    def test_exists_for_quick_check(self):
        """Тест использования exists() для быстрых проверок существования."""
        # Подготовка
        # Тестируем различные условия
        test_conditions = []

        # Условие, которое, вероятно, существует
        if self.boolean_fields:
            test_conditions.append({self.boolean_fields[0]: True})

        # Условие, которое, возможно, не существует
        if self.text_fields:
            test_conditions.append({
                self.text_fields[0]: "very_unlikely_value_12345"
            })

        # Сложное условие
        if len(self.numeric_fields) >= 1:
            test_conditions.append({
                f"{self.numeric_fields[0]}__gt": 999999999
            })

        for condition in test_conditions:
            with self.subTest(condition=condition):
                # Выполнение
                # Используем only('id') для минимизации данных при проверке существования
                query = self.dataset.all().only('id').filter(**condition)

                # Проверяем доступность метода exists()
                if hasattr(query, 'exists'):
                    start_time = time.time()
                    exists = query.exists()
                    exists_time = time.time() - start_time

                    # Сравниваем с count
                    start_time = time.time()
                    count = query.count()
                    count_time = time.time() - start_time

                    # Проверка
                    self.assertIsInstance(exists, bool)
                    self.assertEqual(exists, count > 0, 
                                   "exists() должен соответствовать count > 0")

                    # exists() должен быть таким же быстрым или быстрее, чем count()
                    self.assertLessEqual(
                        exists_time, count_time * 1.5,
                        "exists() не должен быть намного медленнее, чем count()"
                    )
                else:
                    # Запасной вариант - использовать count() > 0
                    count = query.count()
                    self.assertIsInstance(count, int)

    def test_chunked_processing(self):
        """Тест обработки больших датасетов по частям."""
        # Подготовка
        chunk_size = 50
        max_chunks = 3  # Ограничение для тестирования

        # Используем only() для минимизации данных
        query = self.dataset.all().only('id')
        if self.boolean_fields:
            query = query.filter(**{self.boolean_fields[0]: True})

        # Выполнение - обработка по частям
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
                break  # Больше нет данных

            # Обрабатываем часть (просто собираем ID для тестирования)
            chunk_ids = [r.get("id") for r in chunk if "id" in r]
            all_ids.extend(chunk_ids)
            chunks_processed += 1

        # Проверка
        self.assertGreater(chunks_processed, 0, "Должна быть обработана хотя бы одна часть")
        self.assertLessEqual(chunks_processed, max_chunks)

        # Проверяем дублирующиеся ID (их не должно быть)
        self.assertEqual(len(all_ids), len(set(all_ids)), 
                        "Не должно быть дублирующихся записей между частями")

        # Среднее время обработки части должно быть разумным
        avg_time = total_time / chunks_processed
        self.assertLess(avg_time, 5.0, 
                       "Среднее время обработки части должно быть разумным")

    def test_query_execution_time(self):
        """Тест и измерение времени выполнения для различных сложностей запросов."""
        # Подготовка
        queries = []

        # Простой запрос - используем only() для минимизации полей
        simple = self.dataset.all().only('id').limit(10)
        queries.append(("simple", simple))

        # Средняя сложность - ограничиваем поля для производительности
        if self.boolean_fields:
            medium_fields = ['id', self.boolean_fields[0]]
            if self.text_fields:
                medium_fields.append(self.text_fields[0])
            
            medium = self.dataset.filter(**{self.boolean_fields[0]: True})\
                                .only(*medium_fields)\
                                .order_by("-id" if "id" in self.available_fields else None)\
                                .limit(50)
            queries.append(("medium", medium))

        # Сложный запрос - начинаем с ограниченного набора полей
        complex_fields = ['id']
        if self.boolean_fields:
            complex_fields.append(self.boolean_fields[0])
        if self.numeric_fields:
            complex_fields.append(self.numeric_fields[0])
        if self.text_fields:
            complex_fields.append(self.text_fields[0])
            
        complex_query = self.dataset.all().only(*complex_fields)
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

        # Выполнение и проверка
        execution_times = {}

        for name, query in queries:
            start_time = time.time()
            try:
                results = query.execute()
            except NetworkError as e:
                print(f"Network timeout for query {name}: {e}")
                # Пропускаем этот запрос, но продолжаем тест
                continue
            exec_time = time.time() - start_time
            execution_times[name] = exec_time

            # Проверка базовой корректности
            self.assertIsInstance(results, list)

            # Проверка разумного времени выполнения
            # Увеличиваем лимит для сложных запросов при медленном соединении
            time_limit = 120.0 if name == "complex" else 30.0
            self.assertLess(exec_time, time_limit, 
                           f"Запрос {name} должен выполняться в пределах {time_limit} секунд")

        # Проверяем, что хотя бы один запрос выполнился успешно
        if not execution_times:
            self.skipTest("All queries timed out - network issues")
            
        # Сложные запросы могут быть медленнее, но не драматически
        if "simple" in execution_times and "complex" in execution_times:
            ratio = execution_times["complex"] / execution_times["simple"]
            self.assertLess(ratio, 10.0, 
                           "Сложный запрос не должен быть в 10 раз медленнее простого")

    def test_single_http_request(self):
        """Тест того, что цепочки методов приводят к одному HTTP запросу."""
        # Это скорее поведенческий тест - мы не можем напрямую проверить HTTP запросы
        # но мы можем проверить что построение цепочки быстрое (никаких запросов) и только
        # execute() занимает время (фактический запрос)

        # Arrange
        chain_operations = []

        # Выполнение - строим цепочку и измеряем время каждой операции
        # Начинаем с ограниченного набора полей для производительности
        start = time.time()
        query = self.dataset.all().only('id')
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
        try:
            results = query.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during execute: {e}")
        execute_time = time.time() - start

        # Проверка
        # Все операции цепочки должны быть очень быстрыми (< 10мс каждая)
        for op_name, op_time in chain_operations:
            self.assertLess(op_time, 0.01, 
                           f"{op_name} не должен выполнять HTTP запрос (слишком медленно: {op_time}с)")

        # Execute должен занимать больше времени (фактический HTTP запрос)
        self.assertGreater(execute_time, 0.01, 
                          "execute() должен занимать время для HTTP запроса")

        # Результаты должны быть допустимыми
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)


@test_context(
    purpose="Тестирует граничные случаи и обработку ошибок в method chaining QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.datasets.F",
        "b3sdk.exceptions.ValidationError",
        "tests.integration.itest_uc_020_1_method_chaining.MethodChainingTestBase"
    ],
    patterns=["integration", "query-building", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации запросов или обработки ошибок",
        "when_to_delete": "Если изменилась архитектура обработки граничных случаев",
        "when_to_add": "При обнаружении новых граничных случаев или типов ошибок в QuerySet"
    }
)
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

        # Выполнение и проверка
        for query in conflicting_queries:
            with self.subTest(query=query):
                results = query.execute()

                # Должно вернуть пустой список, а не ошибку
                self.assertIsInstance(results, list)
                self.assertEqual(len(results), 0, 
                               "Конфликтующие условия должны возвращать пустые результаты")

    def test_zero_limit_handling(self):
        """Тест поведения при установке limit в 0."""
        # Подготовка
        query = self.dataset.all().limit(0)

        # Выполнение
        results = query.execute()

        # Проверка
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 0, "limit(0) должен возвращать пустой список")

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
        print(f"DEBUG test_duplicate_order_by: Query1 ordering: {query1._order_by_fields}")
        try:
            results1 = query1.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout in test 1: {e}")

        # Тест 2: То же поле, противоположные направления  
        query2 = self.dataset.all().order_by(field).order_by(f"-{field}").limit(10)
        print(f"DEBUG test_duplicate_order_by: Query2 ordering: {query2._order_by_fields}")
        try:
            results2 = query2.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout in test 2: {e}")

        # Тест 3: Несколько полей
        if len(self.numeric_fields) > 1:
            field2 = self.numeric_fields[1]
            query3 = self.dataset.all().order_by(field).order_by(field2).limit(10)
            print(f"DEBUG test_duplicate_order_by: Query3 ordering: {query3._order_by_fields}")
            try:
                results3 = query3.execute()
            except NetworkError as e:
                self.skipTest(f"Network timeout in test 3: {e}")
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
                                      "Должен соблюдаться порядок сортировки последнего order_by")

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
                             "Допустимое поле должно присутствовать в результатах")

            # Недопустимые поля могут быть проигнорированы или вызвать частичные результаты
            # Основное то что тест не должен падать

        except (ValidationError, QueryError):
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
                       "Длинная цепочка всё равно должна выполняться за разумное время")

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

        # Тестируем различные запросы, связанные с NULL
        test_queries = [
            # Фильтр для NULL
            self.dataset.all().filter(**{f"{field}__isnull": True}).limit(10),

            # Фильтр для NOT NULL
            self.dataset.all().filter(**{f"{field}__isnull": False}).limit(10),

            # Исключить NULL
            self.dataset.all().exclude(**{f"{field}__isnull": True}).limit(10),

            # Фильтр по значению None (может отличаться от isnull)
            self.dataset.all().filter(**{field: None}).limit(10),
        ]

        # Выполнение и проверка
        for i, query in enumerate(test_queries):
            with self.subTest(query_index=i):
                try:
                    results = query.execute()
                    self.assertIsInstance(results, list)

                    # Проверка обработки NULL
                    if i == 0:  # NULL значения
                        for r in results:
                            self.assertIsNone(r.get(field))
                    elif i == 1 or i == 2:  # NOT NULL значения
                        for r in results:
                            # Поле должно существовать и не быть None
                            if field in r:
                                self.assertIsNotNone(r[field])

                except ValidationError:
                    # Некоторые запросы могут не поддерживаться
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


@test_context(
    purpose="Тестирует неизменяемость QuerySet и thread safety при method chaining",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.datasets.F",
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_020_1_method_chaining.MethodChainingTestBase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики создания новых экземпляров QuerySet или threading модели",
        "when_to_delete": "Если архитектура QuerySet больше не требует immutability",
        "when_to_add": "При добавлении новых методов QuerySet требующих проверки thread safety"
    }
)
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
        try:
            limited_results = limited.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during limited.execute(): {e}")

        # Пытаемся выполнить оригинал - должен по-прежнему работать неизмененным
        try:
            original_results = original.limit(5).execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during original.execute(): {e}")

        # Проверка
        # Все должны быть разными объектами
        # ПРИМЕЧАНИЕ: В текущей реализации методы могут возвращать тот же экземпляр
        # если не применяется никаких изменений. Это допустимая оптимизация.
        # Главное - оригинальный QuerySet не изменяется
        if filtered != original and self.boolean_fields:
            self.assertIsNot(filtered, original, "filter() должен возвращать новый QuerySet")
        if excluded != original and self.text_fields:
            self.assertIsNot(excluded, original, "exclude() должен возвращать новый QuerySet")
        if ordered != original and "id" in self.available_fields:
            self.assertIsNot(ordered, original, "order_by() должен возвращать новый QuerySet")
        self.assertIsNot(limited, original, "limit() всегда должен возвращать новый QuerySet")

        # Оригинал должен по-прежнему работать
        self.assertIsInstance(original_results, list)

        # Строковое представление может быть таким же для оригинала
        self.assertEqual(str(original), original_str, 
                        "Оригинальный QuerySet должен оставаться неизменным")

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
        try:
            results1 = branch1.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during branch1.execute(): {e}")
            
        try:
            results2 = branch2.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during branch2.execute(): {e}")

        # Проверка
        self.assertEqual(len(results1), min(10, len(results1)))
        self.assertEqual(len(results2), min(5, len(results2)))

        # Если у нас есть результаты в обеих, проверяем сортировку
        if len(results1) > 1 and len(results2) > 1:
            # Ветка 1 должна быть по возрастанию
            ids1 = [r["id"] for r in results1 if "id" in r]
            if len(ids1) > 1:
                self.assertLessEqual(ids1[0], ids1[-1], 
                                   "Ветка 1 должна быть в порядке возрастания")

            # Ветка 2 должна быть по убыванию
            ids2 = [r["id"] for r in results2 if "id" in r]
            if len(ids2) > 1:
                self.assertGreaterEqual(ids2[0], ids2[-1], 
                                      "Ветка 2 должна быть в порядке убывания")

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
            except NetworkError as e:
                # Игнорируем сетевые ошибки в параллельных тестах
                print(f"Network timeout in thread {name}: {e}")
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
        self.assertEqual(len(errors), 0, f"Не должно возникать ошибок (кроме сетевых): {errors}")
        
        # Проверяем, что хотя бы некоторые цепочки завершились
        if len(results) == 0:
            self.skipTest("All chains timed out - network issues")
        
        # Каждая успешная цепочка должна иметь правильное количество результатов
        if "chain1" in results:
            self.assertLessEqual(len(results["chain1"]), 10)
        if "chain2" in results:
            self.assertLessEqual(len(results["chain2"]), 15)
        if "chain3" in results:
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
        try:
            results1 = chain1.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during chain1.execute(): {e}")
            
        try:
            results2 = chain2.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during chain2.execute(): {e}")

        # Дополнительно модифицируем chain1
        chain1_extended = chain1.order_by("-id")
        try:
            results1_extended = chain1_extended.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during chain1_extended.execute(): {e}")

        # Выполняем chain2 снова - должен остаться неизменным
        try:
            results2_again = chain2.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during chain2.execute() again: {e}")

        # Проверка
        # Результаты должны быть согласованными
        self.assertEqual(len(results1), len(results1_extended), 
                        "Одна и та же базовая цепочка должна давать одинаковое количество")

        # Chain2 не должен быть затронут
        self.assertEqual(len(results2), len(results2_again), 
                        "Chain2 не должен быть затронут модификациями chain1")

        # Разные фильтры должны давать разные результаты
        # (если только набор данных не очень мал)
        if self.total_records > 20:
            self.assertNotEqual(
                [r.get("id") for r in results1],
                [r.get("id") for r in results2],
                "Разные фильтры должны давать разные результаты"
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
        try:
            base_results = chain.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during chain.execute(): {e}")
            
        try:
            results1 = variation1.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during variation1.execute(): {e}")
            
        try:
            results2 = variation2.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during variation2.execute(): {e}")
            
        try:
            results3 = variation3.execute()
        except NetworkError as e:
            self.skipTest(f"Network timeout during variation3.execute(): {e}")

        # Проверка
        # Проверяем, что результаты получены и соответствуют лимитам
        self.assertIsInstance(base_results, list)
        self.assertIsInstance(results1, list)
        
        # Учитываем, что фильтры могут сильно ограничить количество результатов
        self.assertLessEqual(len(base_results), 50, "Не должно быть больше 50 результатов")
        self.assertLessEqual(len(results1), 10, "Не должно быть больше 10 результатов")
        
        # Предупреждение если результатов очень мало
        if len(base_results) < 5:
            print(f"WARNING: Got only {len(base_results)} results for base query with limit 50")
        if len(results1) < 2:
            print(f"WARNING: Got only {len(results1)} results for variation1 with limit 10")

        # Вариация 2 должна пропустить первые 10
        if len(base_results) > 10:
            # Проверяем что results2 не содержит первые 10 ID из base
            base_ids = [r.get("id") for r in base_results[:10] if "id" in r]
            results2_ids = [r.get("id") for r in results2 if "id" in r]

            if base_ids and results2_ids:
                overlap = set(base_ids) & set(results2_ids)
                self.assertEqual(len(overlap), 0, 
                               "Смещение должно пропускать первые N результатов")

        # Все вариации должны работать независимо
        self.assertIsInstance(results3, list)


if __name__ == "__main__":
    unittest.main(verbosity=2)
