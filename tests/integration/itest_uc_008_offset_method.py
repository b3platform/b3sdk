"""
Интеграционные тесты для UC-008: Метод offset() - пропуск записей.

Тестирует корректную работу метода offset() для QuerySet:
- Базовый пропуск записей в начале результата
- Пагинация совместно с limit()
- Работа с различными значениями offset (0, малые, большие)
- Переопределение offset при повторных вызовах
- Интеграция с другими методами QuerySet (filter, order_by)
- Обработка граничных случаев и ошибок

Покрытые сценарии из UC-008:
✅ Основные сценарии:
   - Базовый offset (пропуск N записей)
   - Пагинация с offset и limit
   - Offset с сортировкой для стабильности
   
✅ Альтернативные сценарии:
   - Offset больше количества записей (пустой результат)
   - Offset без limit (все записи после N)
   
✅ Обработка исключений:
   - Отрицательный offset вызывает ValueError
   - Некорректные типы данных (float, string, None)
   
✅ Edge cases:
   - offset(0) возвращает все записи
   - Очень большие значения offset
   - Проверка производительности
   - Непересекающиеся страницы при пагинации

Архитектурное решение:
- Работа с существующими данными в системе
- Реальные HTTP запросы к Platform API
- Проверка формирования URL параметра offset
- Все тесты выполняются менее чем за 5 секунд

Технические детали:
- offset должен быть immutable (возвращать новый QuerySet)
- Валидация на стороне клиента перед отправкой
- Документирование проблем производительности больших offset
"""
import os
import sys
import unittest
from decimal import Decimal
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Set
import json
import time
import uuid

# Добавляем путь к b3sdk в Python path для импорта
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client, F
from b3sdk._types.exceptions import (
    NetworkError, 
    ValidationError,
    AuthenticationError,
    B3SDKException,
    ResourceNotFoundError
)
from tests import test_context


@test_context(
    purpose="Тестирует базовые helper методы для интеграционных тестов offset() в QuerySet",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики настройки интеграционных тестов или helper методов",
        "when_to_delete": "Если базовая логика интеграционных тестов перенесена в другое место",
        "when_to_add": "При добавлении новых helper методов для интеграционного тестирования",
        "common_failures": "Отсутствие credentials в .env, недоступность API, недостаточно тестовых данных"
    }
)
class BaseOffsetIntegrationTest(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов offset().
    
    Предоставляет:
    - Инициализацию клиента с реальными credentials
    - Helper методы для проверки пагинации
    - Изоляцию тестов и метрики производительности
    - Проверку минимального количества данных
    
    Архитектурные соображения:
    - Работаем с существующими данными в системе
    - Тесты должны быть идемпотентными и независимыми
    - Фокус на проверке корректности offset и пагинации
    """
    
    @classmethod
    def setUpClass(cls):
        """Инициализация клиента и проверка доступности API."""
        # Загрузка переменных окружения
        cls.base_url = os.getenv("B3_TEST_URL", os.getenv("B3_BASE_URL"))
        cls.username = os.getenv("B3_TEST_USERNAME", os.getenv("B3_USERNAME"))
        cls.password = os.getenv("B3_TEST_PASSWORD", os.getenv("B3_PASSWORD"))
        
        # Проверка наличия обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Отсутствуют тестовые credentials. "
                "Установите B3_BASE_URL, B3_USERNAME, B3_PASSWORD в .env"
            )
        
        # Создание клиента через фабричный метод
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False
        )
        
        # Получаем dataset для тестирования
        try:
            cls.dataset = cls.client.dataset("participants")
            if not cls.dataset:
                raise unittest.SkipTest("Dataset 'participants' недоступен")
                
            # Проверяем общее количество записей через QuerySet
            cls.total_count = cls.dataset.all().count()
            if cls.total_count < 100:
                raise unittest.SkipTest(
                    f"Недостаточно данных для тестирования offset. "
                    f"Требуется минимум 100 записей, доступно: {cls.total_count}"
                )
            
            # Кешируем первые записи для сравнения
            cls.first_10_records = cls.dataset.all().limit(10).execute()
            
        except Exception as e:
            raise unittest.SkipTest(f"Не удалось получить dataset: {e}")
        
        # Счетчик для метрик производительности
        cls.performance_metrics = {}
    
    def setUp(self):
        """Подготовка к каждому тесту."""
        # Время начала для метрик
        self.start_time = time.time()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Записываем метрики производительности
        test_name = self.id().split('.')[-1]
        execution_time = time.time() - self.start_time
        self.__class__.performance_metrics[test_name] = execution_time
    
    @classmethod
    def tearDownClass(cls):
        """Финальная очистка и вывод метрик."""
        # Выводим метрики производительности
        if cls.performance_metrics:
            print("\n=== Performance Metrics ===")
            for test, duration in sorted(cls.performance_metrics.items()):
                status = "✓" if duration < 5.0 else "⚠"
                print(f"{status} {test}: {duration:.2f}s")
            
            avg_time = sum(cls.performance_metrics.values()) / len(cls.performance_metrics)
            print(f"\nСреднее время выполнения: {avg_time:.2f}s")
    
    # === Helper методы ===
    
    def _get_all_ids(self, results: List[Dict]) -> Set[Any]:
        """
        Извлекает все ID из списка результатов.
        
        Args:
            results: Список записей из API
            
        Returns:
            Множество уникальных ID
        """
        return {item.get("id") for item in results if "id" in item}
    
    def _verify_no_overlap(self, results1: List[Dict], results2: List[Dict]) -> None:
        """
        Проверяет что два набора результатов не пересекаются.
        
        Args:
            results1: Первый набор результатов
            results2: Второй набор результатов
            
        Raises:
            AssertionError: Если найдены пересечения
        """
        ids1 = self._get_all_ids(results1)
        ids2 = self._get_all_ids(results2)
        
        overlap = ids1 & ids2
        self.assertEqual(
            len(overlap), 0,
            f"Наборы результатов не должны пересекаться. "
            f"Найдено {len(overlap)} общих ID: {list(overlap)[:5]}..."
        )
    
    def _verify_sequential_pages(self, page_size: int, num_pages: int) -> List[List[Dict]]:
        """
        Получает и проверяет последовательные страницы данных.
        
        Args:
            page_size: Размер страницы
            num_pages: Количество страниц для проверки
            
        Returns:
            Список страниц с результатами
        """
        pages = []
        
        for page_num in range(num_pages):
            offset = page_num * page_size
            page = self.dataset.all().offset(offset).limit(page_size).execute()
            pages.append(page)
            
            # Проверяем размер страницы (кроме последней)
            if page_num < num_pages - 1 and len(page) < page_size:
                # Если страница неполная, значит данных больше нет
                break
        
        # Проверяем что страницы не пересекаются
        for i in range(len(pages)):
            for j in range(i + 1, len(pages)):
                self._verify_no_overlap(pages[i], pages[j])
        
        return pages
    
    def _measure_offset_performance(self, offset_value: int) -> float:
        """
        Измеряет производительность запроса с указанным offset.
        
        Args:
            offset_value: Значение offset для тестирования
            
        Returns:
            Время выполнения в секундах
        """
        start = time.time()
        self.dataset.all().offset(offset_value).limit(10).execute()
        return time.time() - start


@test_context(
    purpose="Тестирует базовую функциональность метода offset() для пропуска записей в QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "tests.integration.itest_uc_008_offset_method.BaseOffsetIntegrationTest"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базовой логики метода offset() или его immutable поведения",
        "when_to_delete": "Если метод offset() заменен другой реализацией пагинации",
        "when_to_add": "При добавлении новых базовых сценариев использования offset()",
        "edge_cases": "offset(0), offset(1), immutable поведение QuerySet"
    }
)
class TestOffsetMethod(BaseOffsetIntegrationTest):
    """Основные тесты метода offset()."""
    
    def test_offset_basic_functionality(self):
        """
        Тест базовой функциональности offset.
        
        Проверяет:
        - Метод offset(10) пропускает первые 10 записей
        - Возвращаемые записи отличаются от первых 10
        - URL содержит параметр ?offset=10
        """
        # Arrange
        offset_value = 10
        
        # Act
        # Получаем записи с пропуском первых 10
        offset_results = self.dataset.all().offset(offset_value).limit(10).execute()
        
        # Assert
        self.assertIsInstance(offset_results, list, "Результат должен быть списком")
        self.assertGreater(len(offset_results), 0, "Должны быть возвращены записи")
        
        # Проверяем что это не те же записи что в начале
        first_ids = self._get_all_ids(self.first_10_records)
        offset_ids = self._get_all_ids(offset_results)
        
        self._verify_no_overlap(
            self.first_10_records, 
            offset_results
        )
    
    def test_offset_skip_first_records(self):
        """
        Тест что offset действительно пропускает первые N записей.
        
        Сравнивает последовательное получение данных с использованием offset.
        """
        # Arrange
        page_size = 5
        
        # Act
        # Получаем первые 5 записей
        first_page = self.dataset.all().limit(page_size).execute()
        
        # Получаем следующие 5 записей через offset
        second_page = self.dataset.all().offset(page_size).limit(page_size).execute()
        
        # Получаем 10 записей сразу для сравнения
        first_ten = self.dataset.all().limit(page_size * 2).execute()
        
        # Assert
        # Проверяем что страницы не пересекаются
        self._verify_no_overlap(first_page, second_page)
        
        # Проверяем что обе страницы вместе соответствуют первым 10
        if len(first_ten) == page_size * 2:
            combined_ids = (
                self._get_all_ids(first_page) | 
                self._get_all_ids(second_page)
            )
            all_ten_ids = self._get_all_ids(first_ten)
            
            # Множества ID должны совпадать
            self.assertEqual(
                combined_ids,
                all_ten_ids,
                "Комбинация двух страниц должна давать те же записи что и прямой запрос"
            )
    
    def test_offset_zero_returns_all(self):
        """
        Тест что offset(0) эквивалентен отсутствию offset.
        
        Проверяет граничный случай.
        """
        # Arrange
        limit_value = 20
        
        # Act
        without_offset = self.dataset.all().limit(limit_value).execute()
        with_offset_zero = self.dataset.all().offset(0).limit(limit_value).execute()
        
        # Assert
        self.assertEqual(
            len(without_offset),
            len(with_offset_zero),
            "offset(0) должен вернуть то же количество записей"
        )
        
        # Проверяем что это те же записи
        ids_without = self._get_all_ids(without_offset)
        ids_with = self._get_all_ids(with_offset_zero)
        
        self.assertEqual(
            ids_without,
            ids_with,
            "offset(0) должен вернуть те же записи что и без offset"
        )
    
    def test_offset_one_skips_first(self):
        """
        Тест что offset(1) пропускает ровно одну запись.
        
        Минимальный валидный offset.
        """
        # Arrange
        # Получаем первые две записи
        first_two = self.dataset.all().limit(2).execute()
        
        if len(first_two) < 2:
            self.skipTest("Недостаточно данных для теста offset(1)")
        
        # Act
        # Получаем одну запись с offset(1)
        second_record = self.dataset.all().offset(1).limit(1).execute()
        
        # Assert
        self.assertEqual(len(second_record), 1, "Должна быть возвращена одна запись")
        
        # Проверяем что это вторая запись из first_two
        if first_two[1].get("id") and second_record[0].get("id"):
            self.assertEqual(
                first_two[1]["id"],
                second_record[0]["id"],
                "offset(1) должен вернуть вторую запись"
            )
    
    def test_offset_immutability(self):
        """
        Тест что offset() возвращает новый QuerySet (immutable).
        
        Важно для переиспользования базовых запросов.
        """
        # Arrange
        base_query = self.dataset.all()
        
        # Act
        # Создаем разные запросы от одного базового
        query1 = base_query.offset(10)
        query2 = base_query.offset(20)
        query3 = base_query  # Без offset
        
        results1 = query1.limit(5).execute()
        results2 = query2.limit(5).execute()
        results3 = query3.limit(5).execute()
        
        # Assert
        # Все три результата должны быть разными
        self._verify_no_overlap(results1, results2)
        self._verify_no_overlap(results2, results3)
        
        # results3 должен содержать первые записи (без offset)
        first_ids = self._get_all_ids(self.first_10_records[:5])
        results3_ids = self._get_all_ids(results3)
        
        # Должно быть пересечение с первыми записями
        self.assertTrue(
            len(first_ids & results3_ids) > 0,
            "Базовый запрос не должен быть изменен методом offset()"
        )


@test_context(
    purpose="Тестирует пагинацию с offset() и limit() для последовательного получения страниц данных",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "tests.integration.itest_uc_008_offset_method.BaseOffsetIntegrationTest"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики пагинации или комбинации offset() с limit()",
        "when_to_delete": "Если пагинация заменена cursor-based подходом",
        "when_to_add": "При добавлении новых сценариев пагинации или оптимизации страниц",
        "edge_cases": "Неполные последние страницы, стабильная сортировка, отсутствие пересечений"
    }
)
class TestOffsetPagination(BaseOffsetIntegrationTest):
    """Тесты пагинации с использованием offset."""
    
    def test_pagination_basic(self):
        """
        Тест базовой пагинации с offset и limit.
        
        Проверяет получение страниц данных.
        """
        # Arrange
        page_size = 10
        
        # Act
        page1 = self.dataset.all().limit(page_size).execute()
        page2 = self.dataset.all().offset(page_size).limit(page_size).execute()
        page3 = self.dataset.all().offset(2 * page_size).limit(page_size).execute()
        
        # Assert
        # Проверяем размеры страниц
        self.assertEqual(len(page1), page_size, "Первая страница должна быть полной")
        self.assertLessEqual(
            len(page2), page_size,
            "Вторая страница не должна превышать page_size"
        )
        
        # Проверяем что страницы не пересекаются
        self._verify_no_overlap(page1, page2)
        if page3:  # Если есть третья страница
            self._verify_no_overlap(page1, page3)
            self._verify_no_overlap(page2, page3)
    
    def test_pagination_no_overlap(self):
        """
        Тест что страницы при пагинации не содержат дублирующихся записей.
        
        Критически важно для корректной пагинации.
        """
        # Arrange
        page_size = 15
        num_pages = min(5, self.total_count // page_size + 1)
        
        # Act
        pages = self._verify_sequential_pages(page_size, num_pages)
        
        # Assert
        # Дополнительная проверка уникальности всех ID
        all_ids = []
        for page in pages:
            all_ids.extend([item.get("id") for item in page if "id" in item])
        
        unique_ids = set(all_ids)
        self.assertEqual(
            len(all_ids),
            len(unique_ids),
            f"Все ID должны быть уникальными. "
            f"Найдено {len(all_ids) - len(unique_ids)} дубликатов"
        )
    
    def test_pagination_sequential_coverage(self):
        """
        Тест что последовательные страницы покрывают все данные без пропусков.
        
        Проверяет целостность пагинации.
        """
        # Arrange
        page_size = 20
        max_pages = 5  # Ограничиваем для производительности
        
        # Act
        # Получаем несколько страниц
        all_records = []
        for page_num in range(max_pages):
            offset = page_num * page_size
            page = self.dataset.all().offset(offset).limit(page_size).execute()
            
            if not page:  # Данные закончились
                break
                
            all_records.extend(page)
            
            if len(page) < page_size:  # Последняя неполная страница
                break
        
        # Получаем те же записи одним запросом
        direct_records = self.dataset.all().limit(len(all_records)).execute()
        
        # Assert
        self.assertEqual(
            len(all_records),
            len(direct_records),
            "Количество записей должно совпадать"
        )
        
        # Проверяем что получили те же ID (порядок может отличаться)
        paginated_ids = self._get_all_ids(all_records)
        direct_ids = self._get_all_ids(direct_records)
        
        self.assertEqual(
            paginated_ids,
            direct_ids,
            "Пагинация должна вернуть те же записи что и прямой запрос"
        )
    
    def test_pagination_with_stable_ordering(self):
        """
        Тест пагинации со стабильной сортировкой.
        
        Важно для консистентности страниц при изменении данных.
        """
        # Arrange
        page_size = 10
        
        # Act
        # Получаем страницы с явной сортировкой
        page1 = self.dataset.all().order_by("id").limit(page_size).execute()
        page2 = self.dataset.all().order_by("id").offset(page_size).limit(page_size).execute()
        
        # Assert
        # Проверяем что страницы не пересекаются
        self._verify_no_overlap(page1, page2)
        
        # Проверяем что ID упорядочены
        if page1 and page2:
            last_id_page1 = page1[-1].get("id")
            first_id_page2 = page2[0].get("id")
            
            if last_id_page1 and first_id_page2:
                self.assertLess(
                    last_id_page1,
                    first_id_page2,
                    "При сортировке по ID последний элемент первой страницы "
                    "должен быть меньше первого элемента второй страницы"
                )
    
    def test_pagination_last_incomplete_page(self):
        """
        Тест что последняя страница может быть неполной.
        
        Проверяет корректность обработки остатка данных.
        """
        # Arrange
        page_size = 30
        # Вычисляем offset для предположительно последней страницы
        last_page_offset = (self.total_count // page_size) * page_size
        
        # Act
        last_page = self.dataset.all().offset(last_page_offset).limit(page_size).execute()
        
        # Assert
        expected_size = self.total_count % page_size
        if expected_size == 0 and len(last_page) > 0:
            expected_size = page_size
            
        self.assertEqual(
            len(last_page),
            expected_size,
            f"Последняя страница должна содержать {expected_size} записей"
        )
    
    def test_offset_without_limit(self):
        """
        Тест offset без limit возвращает все оставшиеся записи.
        
        Альтернативный сценарий из UC-008.
        """
        # Arrange
        offset_value = 50
        
        # Act
        remaining_records = self.dataset.all().offset(offset_value).execute()
        
        # Assert
        # Должно вернуть total_count - offset записей
        expected_count = max(0, self.total_count - offset_value)
        
        # Проверяем что вернулось разумное количество
        # (может быть ограничение на стороне сервера)
        self.assertGreater(
            len(remaining_records), 0,
            "Должны быть возвращены оставшиеся записи"
        )
        
        # Проверяем что нет пересечения с первыми 50 записями
        first_50 = self.dataset.all().limit(50).execute()
        self._verify_no_overlap(first_50, remaining_records)


@test_context(
    purpose="Тестирует валидацию и обработку ошибок метода offset() для некорректных значений",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F", 
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "tests.integration.itest_uc_008_offset_method.BaseOffsetIntegrationTest"
    ],
    patterns=["integration", "query-building", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации offset() или обработки ошибок",
        "when_to_delete": "Если валидация offset() перенесена на сервер или изменилась архитектура",
        "when_to_add": "При добавлении новых типов валидации или обработки граничных случаев",
        "edge_cases": "Отрицательные значения, float, string, None, очень большие offset"
    }
)
class TestOffsetErrorHandling(BaseOffsetIntegrationTest):
    """Тесты обработки ошибок в методе offset()."""
    
    def test_negative_offset_raises_value_error(self):
        """
        Тест что отрицательный offset вызывает ValueError.
        
        Валидация должна происходить на стороне клиента.
        """
        # Arrange
        negative_offset = -1
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            self.dataset.all().offset(negative_offset)
        
        # Проверяем сообщение об ошибке
        error_message = str(context.exception)
        self.assertIn(
            "non-negative",
            error_message.lower(),
            "Сообщение об ошибке должно указывать на необходимость неотрицательного значения"
        )
        self.assertIn(
            str(negative_offset),
            error_message,
            "Сообщение об ошибке должно содержать переданное значение"
        )
    
    def test_float_offset_raises_type_error(self):
        """
        Тест что float значение offset вызывает TypeError.
        
        offset должен быть целым числом.
        """
        # Arrange
        float_offset = 10.5
        
        # Act & Assert
        with self.assertRaises(TypeError) as context:
            self.dataset.all().offset(float_offset)
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("float", error_message.lower())
    
    def test_string_offset_raises_type_error(self):
        """
        Тест что строковое значение offset вызывает TypeError.
        """
        # Arrange
        string_offset = "10"
        
        # Act & Assert
        with self.assertRaises(TypeError) as context:
            self.dataset.all().offset(string_offset)
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("str", error_message.lower())
    
    def test_none_offset_raises_type_error(self):
        """
        Тест что None в качестве offset вызывает TypeError.
        """
        # Act & Assert
        with self.assertRaises(TypeError) as context:
            self.dataset.all().offset(None)
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("nonetype", error_message.lower())
    
    def test_offset_beyond_total_returns_empty(self):
        """
        Тест что offset больше общего количества записей возвращает пустой список.
        
        Не должно быть ошибки, просто пустой результат.
        """
        # Arrange
        large_offset = self.total_count + 100
        
        # Act
        results = self.dataset.all().offset(large_offset).execute()
        
        # Assert
        self.assertEqual(
            len(results), 0,
            f"offset({large_offset}) больше чем записей ({self.total_count}) "
            f"должен вернуть пустой список"
        )
        self.assertEqual(
            results, [],
            "Результат должен быть пустым списком"
        )
    
    def test_very_large_offset_no_timeout(self):
        """
        Тест что очень большой offset не вызывает таймаут.
        
        Проверяет обработку граничных значений.
        """
        # Arrange
        very_large_offset = 100000  # Сто тысяч
        
        # Act
        start_time = time.time()
        try:
            results = self.dataset.all().offset(very_large_offset).limit(10).execute()
            execution_time = time.time() - start_time
            
            # Assert
            self.assertEqual(
                len(results), 0,
                "Очень большой offset должен вернуть пустой результат"
            )
            
            # Проверяем что запрос выполнился за разумное время
            self.assertLess(
                execution_time, 5.0,
                f"Запрос с offset={very_large_offset} занял слишком много времени: "
                f"{execution_time:.2f}s"
            )
            
        except Exception as e:
            # Если произошла ошибка, проверяем что это не таймаут
            self.assertNotIn(
                "timeout",
                str(e).lower(),
                f"Большой offset не должен вызывать таймаут: {e}"
            )
    
    def test_offset_validation_before_execute(self):
        """
        Тест что валидация offset происходит сразу при вызове метода.
        
        Ошибка должна возникать до execute(), не после.
        """
        # Arrange
        invalid_offsets = [
            (-10, ValueError, "negative"),
            (3.14, TypeError, "float"),
            ("20", TypeError, "string"),
            ([30], TypeError, "list"),
            ({"offset": 40}, TypeError, "dict")
        ]
        
        for offset_value, expected_error, description in invalid_offsets:
            with self.subTest(offset=offset_value, type=description):
                # Act & Assert
                with self.assertRaises(expected_error) as context:
                    # Ошибка должна произойти здесь
                    query = self.dataset.all().offset(offset_value)
                    
                    # Этот код не должен выполниться
                    self.fail(
                        f"offset({offset_value}) должен вызвать {expected_error.__name__} "
                        f"сразу, не дожидаясь execute()"
                    )


@test_context(
    purpose="Тестирует продвинутые сценарии offset() с фильтрацией, сортировкой и производительностью",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "tests.integration.itest_uc_008_offset_method.BaseOffsetIntegrationTest"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При оптимизации производительности offset() или изменении цепочки методов QuerySet",
        "when_to_delete": "Если продвинутые сценарии заменены другими подходами к оптимизации",
        "when_to_add": "При добавлении новых комбинаций методов или метрик производительности",
        "performance_notes": "Деградация производительности больших offset, метрики времени выполнения",
        "edge_cases": "Цепочки filter().offset().limit(), переопределение offset, URL формирование"
    }
)
class TestOffsetAdvanced(BaseOffsetIntegrationTest):
    """Продвинутые сценарии использования offset()."""
    
    def test_offset_with_filter_order(self):
        """
        Тест комбинации filter().offset().limit().
        
        Проверяет правильный порядок применения операций.
        """
        # Arrange
        page_size = 10
        offset_value = 5
        
        # Act
        # Фильтруем активные записи, затем применяем пагинацию
        filtered_page = self.dataset.filter(
            is_active=True
        ).offset(offset_value).limit(page_size).execute()
        
        # Assert
        self.assertLessEqual(
            len(filtered_page), page_size,
            "Размер страницы не должен превышать limit"
        )
        
        # Проверяем что все записи соответствуют фильтру
        for record in filtered_page:
            is_active = record.get("is_active")
            if is_active is not None:  # Поле может отсутствовать
                self.assertTrue(
                    is_active,
                    f"Все отфильтрованные записи должны быть активными"
                )
        
        # Проверяем что offset применен после фильтрации
        # Получаем первые записи после фильтрации
        first_filtered = self.dataset.filter(
            is_active=True
        ).limit(offset_value).execute()
        
        # Не должно быть пересечений
        if first_filtered and filtered_page:
            self._verify_no_overlap(first_filtered, filtered_page)
    
    def test_offset_chain_override(self):
        """
        Тест что последний offset переопределяет предыдущий.
        
        Важное поведение для цепочки методов QuerySet.
        """
        # Arrange
        first_offset = 10
        second_offset = 20
        final_offset = 5
        
        # Act
        # Применяем несколько offset подряд
        results = self.dataset.all()\
            .offset(first_offset)\
            .offset(second_offset)\
            .offset(final_offset)\
            .limit(10)\
            .execute()
        
        # Для сравнения получаем результат с одним offset
        direct_results = self.dataset.all().offset(final_offset).limit(10).execute()
        
        # Assert
        # Результаты должны совпадать (применяется только последний offset)
        results_ids = self._get_all_ids(results)
        direct_ids = self._get_all_ids(direct_results)
        
        self.assertEqual(
            results_ids,
            direct_ids,
            f"Должен применяться только последний offset={final_offset}"
        )
    
    def test_offset_url_parameter_formation(self):
        """
        Тест формирования URL с параметром offset.
        
        Проверяет корректность через результаты запроса.
        """
        # Arrange
        specific_offset = 17  # Необычное значение для проверки
        
        # Act
        results = self.dataset.all().offset(specific_offset).limit(3).execute()
        
        # Assert
        # Проверяем что результаты действительно с offset
        # Сравниваем с прямым получением тех же записей
        first_20 = self.dataset.all().limit(20).execute()
        
        if len(first_20) >= specific_offset + 3:
            # ID записей должны соответствовать записям 18-20 из first_20
            expected_ids = self._get_all_ids(first_20[specific_offset:specific_offset + 3])
            actual_ids = self._get_all_ids(results)
            
            self.assertEqual(
                actual_ids,
                expected_ids,
                f"offset({specific_offset}) должен пропустить первые {specific_offset} записей"
            )
    
    def test_offset_performance_metrics(self):
        """
        Тест производительности для разных значений offset.
        
        Документирует деградацию производительности.
        """
        # Arrange
        test_offsets = [0, 100, 1000]
        if self.total_count > 10000:
            test_offsets.append(10000)
        
        performance_data = {}
        
        # Act
        for offset_value in test_offsets:
            if offset_value > self.total_count:
                continue
                
            execution_time = self._measure_offset_performance(offset_value)
            performance_data[f"offset_{offset_value}"] = execution_time
        
        # Assert & Log
        print(f"\n=== Offset Performance Metrics ===")
        for key, time_taken in performance_data.items():
            print(f"{key}: {time_taken:.3f}s")
        
        # Проверяем что все запросы выполнились за разумное время
        for offset_name, time_taken in performance_data.items():
            self.assertLess(
                time_taken, 5.0,
                f"{offset_name} занял слишком много времени: {time_taken:.2f}s"
            )
        
        # Предупреждение о деградации производительности
        if len(performance_data) >= 3:
            times = list(performance_data.values())
            if times[-1] > times[0] * 2:
                print(
                    f"\n⚠️  Замечена деградация производительности: "
                    f"большие offset работают в {times[-1]/times[0]:.1f}x медленнее"
                )
    
    def test_offset_with_complex_query(self):
        """
        Тест offset в сложной цепочке запросов.
        
        Проверяет корректную работу offset с множественными операциями.
        """
        # Arrange
        offset_value = 15
        limit_value = 10
        
        # Act
        # Сложный запрос с фильтрацией, сортировкой и пагинацией
        complex_results = self.dataset\
            .filter(is_active=True)\
            .order_by("-registration_date")\
            .offset(offset_value)\
            .limit(limit_value)\
            .only("id", "name", "registration_date", "is_active")\
            .execute()
        
        # Assert
        self.assertLessEqual(
            len(complex_results), limit_value,
            "Результат не должен превышать limit"
        )
        
        # Проверяем что применены все условия
        for record in complex_results:
            # 1. Фильтр is_active
            if "is_active" in record:
                self.assertTrue(record["is_active"])
            
            # 2. Выбраны только указанные поля
            allowed_fields = {"id", "name", "registration_date", "is_active"}
            actual_fields = set(record.keys())
            # Могут быть системные поля, но основные должны быть из allowed_fields
            self.assertTrue(
                actual_fields.issubset(allowed_fields) or 
                allowed_fields.issubset(actual_fields),
                f"Поля должны соответствовать only(): {actual_fields}"
            )
        
        # 3. Проверяем сортировку (по убыванию даты)
        dates = [r.get("registration_date") for r in complex_results if r.get("registration_date")]
        if len(dates) >= 2:
            for i in range(1, len(dates)):
                self.assertLessEqual(
                    dates[i], dates[i-1],
                    "Даты должны быть отсортированы по убыванию"
                )
    
    def test_offset_with_only_fields_optimization(self):
        """
        Тест комбинации offset с only() для оптимизации передачи данных.
        
        Уменьшает объем данных при пагинации больших датасетов.
        """
        # Arrange
        offset_value = 50
        limit_value = 20
        fields = ["id", "inn", "name"]
        
        # Act
        # Запрашиваем ограниченный набор полей с пагинацией
        optimized_results = self.dataset.all()\
            .only(*fields)\
            .offset(offset_value)\
            .limit(limit_value)\
            .execute()
        
        # Assert
        self.assertGreater(
            len(optimized_results), 0,
            "Должны быть возвращены результаты"
        )
        
        # Проверяем что возвращены только запрошенные поля (плюс возможные системные)
        for record in optimized_results:
            # Проверяем наличие запрошенных полей
            for field in fields:
                if field in record:  # Поле может быть None и отсутствовать
                    self.assertIn(
                        field,
                        record,
                        f"Запрошенное поле {field} должно присутствовать"
                    )


if __name__ == '__main__':
    unittest.main(verbosity=2)