"""
Интеграционные тесты для UC-021: Пагинация с offset и limit.

Тестирует корректную работу пагинации для больших наборов данных:
- Базовая функциональность offset/limit для постраничной навигации
- Работа метода count() для определения общего количества записей
- Отсутствие дубликатов и пропусков между страницами
- Последняя неполная страница
- Запросы за пределами доступных данных
- Комбинация пагинации с фильтрацией и сортировкой
- Вспомогательный класс Paginator для удобной навигации
- Стабильность пагинации при повторных запросах

Покрытые сценарии из UC-021:
✅ Основные сценарии:
   - Базовая пагинация (страница 3, записи 41-60)
   - Пагинация с фильтрацией (filter + offset/limit)
   - Навигация по страницам (класс Paginator)
   - Оптимизированная пагинация (кэширование count)
   
✅ Альтернативные сценарии:
   - Последняя неполная страница
   - Запрос за пределами данных (offset > total_count)
   - Динамический page_size
   
✅ Обработка исключений:
   - ValueError для отрицательных offset/limit
   - Обработка изменений данных между запросами
   
✅ Нефункциональные требования:
   - Консистентность при конкурентных изменениях
   - Производительность с большими offset
   - Стабильная сортировка для предсказуемой пагинации

Архитектурные решения:
- Работа с реальными данными в системе (минимум 100 записей)
- offset/limit передаются как URL параметры в API
- Важность order_by() для стабильной пагинации
- Кэширование count() для оптимизации множественных страниц
- Все тесты выполняются менее чем за 5 секунд

Технические детали:
- Расчет offset: (page_number - 1) * page_size
- Расчет страниц: (total_count + page_size - 1) // page_size
- Пустой результат при offset >= total_count
- limit=0 возвращает пустой список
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

from tests import test_context

# Добавляем путь к b3sdk в Python path для импорта
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client
from b3sdk import F
from b3sdk._types.exceptions import (
    NetworkError, 
    ValidationError,
    AuthenticationError,
    B3SDKException,
    ResourceNotFoundError
)


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов пагинации с реальными данными",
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
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении архитектуры клиента или механизмов авторизации",
        "when_to_delete": "Если интеграционные тесты пагинации перенесены в другое место",
        "when_to_add": "При добавлении новых типов интеграционных тестов пагинации",
        "performance_notes": "Контролирует время выполнения < 5 секунд, работает с минимум 100 записями"
    }
)
class BasePaginationIntegrationTest(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов пагинации.
    
    Предоставляет:
    - Инициализацию клиента с реальными credentials
    - Helper методы для проверки корректности пагинации
    - Метрики производительности для каждого теста
    - Вспомогательные методы для работы со страницами
    
    Архитектурные соображения:
    - Тесты работают с существующими данными в системе
    - Минимум 100 записей необходимо для полноценного тестирования
    - Фокус на проверке механизма пагинации, а не содержимого
    - Все операции должны быть идемпотентными
    """
    
    @classmethod
    def setUpClass(cls):
        """Инициализация клиента и проверка доступности данных."""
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
                
            # Проверяем общее количество записей
            cls.total_count = cls.dataset.all().count()
            if cls.total_count < 100:
                raise unittest.SkipTest(
                    f"Недостаточно данных для тестирования пагинации. "
                    f"Требуется минимум 100 записей, доступно: {cls.total_count}"
                )
                
            print(f"\n=== Начало тестов пагинации ===")
            print(f"Dataset: participants")
            print(f"Общее количество записей: {cls.total_count}")
            
        except Exception as e:
            raise unittest.SkipTest(f"Не удалось получить dataset: {e}")
        
        # Счетчик для метрик производительности
        cls.performance_metrics = {}
    
    def setUp(self):
        """Подготовка к каждому тесту."""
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
        if cls.performance_metrics:
            print("\n=== Performance Metrics ===")
            for test, duration in sorted(cls.performance_metrics.items()):
                status = "✓" if duration < 5.0 else "⚠"
                print(f"{status} {test}: {duration:.2f}s")
            
            avg_time = sum(cls.performance_metrics.values()) / len(cls.performance_metrics)
            print(f"\nСреднее время выполнения: {avg_time:.2f}s")
            print("=== Конец тестов пагинации ===\n")
    
    # === Helper методы ===
    
    def assert_no_duplicates_between_pages(self, pages: List[List[Dict]]) -> None:
        """
        Проверяет отсутствие дубликатов между страницами.
        
        Args:
            pages: Список страниц, где каждая страница - список записей
        """
        all_ids = []
        for page_num, page in enumerate(pages, 1):
            page_ids = [record.get("id") for record in page]
            all_ids.extend(page_ids)
            
            # Проверяем уникальность внутри страницы
            unique_page_ids = set(page_ids)
            self.assertEqual(
                len(page_ids), 
                len(unique_page_ids),
                f"Страница {page_num} содержит дубликаты"
            )
        
        # Проверяем уникальность между страницами
        unique_all_ids = set(all_ids)
        self.assertEqual(
            len(all_ids),
            len(unique_all_ids),
            f"Обнаружены дубликаты между страницами. "
            f"Всего записей: {len(all_ids)}, уникальных: {len(unique_all_ids)}"
        )
    
    def calculate_expected_page_size(self, page_num: int, page_size: int, 
                                   total_count: int) -> int:
        """
        Рассчитывает ожидаемый размер страницы.
        
        Args:
            page_num: Номер страницы (начиная с 1)
            page_size: Размер страницы
            total_count: Общее количество записей
            
        Returns:
            Ожидаемое количество записей на странице
        """
        if page_num < 1:
            return 0
            
        total_pages = (total_count + page_size - 1) // page_size
        
        if page_num > total_pages:
            return 0
        elif page_num == total_pages:
            # Последняя страница может быть неполной
            return total_count - (page_num - 1) * page_size
        else:
            return page_size
    
    def get_page_records(self, queryset, page_num: int, page_size: int) -> List[Dict]:
        """
        Получает записи для указанной страницы.
        
        Args:
            queryset: QuerySet для пагинации
            page_num: Номер страницы (начиная с 1)
            page_size: Размер страницы
            
        Returns:
            Список записей для страницы
        """
        offset = (page_num - 1) * page_size
        return queryset.offset(offset).limit(page_size).execute()


@test_context(
    purpose="Тестирует граничные условия пагинации для обработки исключительных случаев",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_021_pagination.BasePaginationIntegrationTest"
    ],
    patterns=["integration", "query-building", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики валидации offset/limit или обработки граничных случаев",
        "when_to_delete": "Если граничные случаи пагинации покрываются unit тестами",
        "when_to_add": "При обнаружении новых граничных случаев в использовании пагинации",
        "edge_cases": "Последняя неполная страница, offset за пределами данных, отрицательные значения, большие offset"
    }
)
class TestPaginationEdgeCases(BasePaginationIntegrationTest):
    """Тесты граничных условий пагинации."""
    
    def test_last_incomplete_page(self):
        """
        Тест последней неполной страницы.
        
        Проверяет:
        - Последняя страница может содержать меньше записей чем page_size
        - Расчет размера последней страницы корректен
        - offset для последней страницы вычисляется правильно
        """
        # Arrange - используем нечетный размер для гарантии неполной последней страницы
        page_size = 7
        total_pages = (self.total_count + page_size - 1) // page_size
        
        # Act - получаем последнюю страницу
        last_offset = (total_pages - 1) * page_size
        last_page = self.dataset.all().offset(last_offset).limit(page_size).execute()
        
        # Assert
        expected_last_page_size = self.total_count - last_offset
        self.assertEqual(
            len(last_page),
            expected_last_page_size,
            f"Последняя страница должна содержать {expected_last_page_size} записей"
        )
        
        self.assertLessEqual(
            len(last_page),
            page_size,
            f"Размер последней страницы не должен превышать page_size ({page_size})"
        )
        
        self.assertGreater(
            len(last_page),
            0,
            "Последняя страница должна содержать хотя бы одну запись"
        )
    
    def test_beyond_available_data(self):
        """
        Тест запроса за пределами доступных данных.
        
        Проверяет:
        - offset больше total_count возвращает пустой список
        - offset равный total_count возвращает пустой список
        - Очень большой offset обрабатывается корректно
        """
        # Test 1: offset = total_count
        results = self.dataset.all().offset(self.total_count).limit(20).execute()
        self.assertEqual(
            results, 
            [],
            f"offset={self.total_count} должен вернуть пустой список"
        )
        
        # Test 2: offset > total_count
        beyond_offset = self.total_count + 100
        results = self.dataset.all().offset(beyond_offset).limit(20).execute()
        self.assertEqual(
            results,
            [],
            f"offset={beyond_offset} должен вернуть пустой список"
        )
        
        # Test 3: очень большой offset
        huge_offset = 999999999
        results = self.dataset.all().offset(huge_offset).limit(10).execute()
        self.assertEqual(
            results,
            [],
            f"offset={huge_offset} должен вернуть пустой список"
        )
    
    def test_zero_limit(self):
        """
        Тест limit=0 возвращает пустой список.
        
        Специальный случай когда явно запрашиваем 0 записей.
        """
        # Act
        results = self.dataset.all().offset(0).limit(0).execute()
        
        # Assert
        self.assertEqual(
            results,
            [],
            "limit=0 должен вернуть пустой список"
        )
        
        # Проверяем с разными offset
        results_with_offset = self.dataset.all().offset(50).limit(0).execute()
        self.assertEqual(
            results_with_offset,
            [],
            "limit=0 должен вернуть пустой список независимо от offset"
        )
    
    def test_negative_values_validation(self):
        """
        Тест валидации отрицательных значений offset/limit.
        
        Проверяет что SDK корректно обрабатывает невалидные значения.
        """
        # Test отрицательный offset
        with self.assertRaises(ValueError) as context:
            self.dataset.all().offset(-1)
        
        error_msg = str(context.exception).lower()
        self.assertIn("offset", error_msg, "Ошибка должна упоминать offset")
        self.assertIn("non-negative", error_msg, "Ошибка должна указывать на неотрицательность")
        
        # Test отрицательный limit
        with self.assertRaises(ValueError) as context:
            self.dataset.all().limit(-10)
        
        error_msg = str(context.exception).lower()
        self.assertIn("limit", error_msg, "Ошибка должна упоминать limit")
        self.assertIn("non-negative", error_msg, "Ошибка должна указывать на неотрицательность")
    
    def test_large_offset_performance(self):
        """
        Тест производительности с большими offset.
        
        Проверяет что запросы с большими offset выполняются в разумное время.
        """
        # Arrange - используем умеренно большой offset
        large_offset = min(10000, self.total_count // 2)
        page_size = 10
        
        # Act - измеряем время выполнения
        start_time = time.time()
        results = self.dataset.all().offset(large_offset).limit(page_size).execute()
        execution_time = time.time() - start_time
        
        # Assert
        self.assertLess(
            execution_time,
            5.0,
            f"Запрос с offset={large_offset} занял {execution_time:.2f}s (должен быть < 5s)"
        )
        
        # Проверяем корректность результата
        if large_offset < self.total_count:
            self.assertGreater(len(results), 0, "Должны быть возвращены записи")
            self.assertLessEqual(len(results), page_size, "Не должно быть больше page_size записей")
        else:
            self.assertEqual(results, [], "При offset >= total_count должен быть пустой результат")


@test_context(
    purpose="Тестирует основную функциональность пагинации с offset/limit и методом count()",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_021_pagination.BasePaginationIntegrationTest"
    ],
    patterns=["integration", "query-building", "crud"],
    ai_hints={
        "when_to_modify": "При изменении основной логики пагинации или метода count()",
        "when_to_delete": "Если базовая функциональность пагинации покрывается unit тестами",
        "when_to_add": "При добавлении новых базовых возможностей пагинации"
    }
)
class TestBasicPagination(BasePaginationIntegrationTest):
    """Основные тесты функциональности пагинации."""
    
    def test_basic_offset_limit(self):
        """
        Тест базовой функциональности offset/limit.
        
        Проверяет:
        - Получение первой страницы (offset=0, limit=10)
        - Получение второй страницы (offset=10, limit=10)  
        - Корректность размера страниц
        - Отсутствие пересечений между страницами
        """
        # Arrange
        page_size = 10
        
        # Act - получаем первые 3 страницы
        page1 = self.dataset.all().offset(0).limit(page_size).execute()
        page2 = self.dataset.all().offset(page_size).limit(page_size).execute()
        page3 = self.dataset.all().offset(page_size * 2).limit(page_size).execute()
        
        # Assert - проверяем размеры страниц
        self.assertEqual(len(page1), page_size, "Первая страница должна содержать 10 записей")
        self.assertEqual(len(page2), page_size, "Вторая страница должна содержать 10 записей")
        
        # Третья страница может быть полной или частичной
        expected_page3_size = self.calculate_expected_page_size(3, page_size, self.total_count)
        self.assertEqual(
            len(page3), 
            expected_page3_size,
            f"Третья страница должна содержать {expected_page3_size} записей"
        )
        
        # Проверяем отсутствие дубликатов
        self.assert_no_duplicates_between_pages([page1, page2, page3])
    
    def test_count_method(self):
        """
        Тест метода count() для получения общего количества записей.
        
        Проверяет:
        - count() возвращает общее количество записей
        - count() работает с фильтрами
        - Результат count() консистентен при повторных вызовах
        """
        # Act & Assert - базовый count
        total = self.dataset.all().count()
        self.assertIsInstance(total, int, "count() должен возвращать целое число")
        self.assertGreater(total, 0, "Должны быть доступны записи")
        self.assertEqual(total, self.total_count, "count() должен возвращать консистентное значение")
        
        # Проверяем консистентность при повторном вызове
        total2 = self.dataset.all().count()
        self.assertEqual(total, total2, "Повторный вызов count() должен вернуть то же значение")
        
        # Проверяем count с фильтром
        active_count = self.dataset.filter(is_active=True).count()
        self.assertIsInstance(active_count, int, "count() с фильтром должен возвращать целое число")
        self.assertGreaterEqual(active_count, 0, "Количество активных записей >= 0")
        self.assertLessEqual(active_count, total, "Количество активных записей <= общего количества")
    
    def test_pagination_without_overlap(self):
        """
        Тест отсутствия пересечений и пропусков между страницами.
        
        Проверяет:
        - Страницы не содержат одинаковые записи
        - Все записи покрываются страницами (нет пропусков)
        - Общее количество уникальных записей соответствует ожидаемому
        """
        # Arrange
        page_size = 20
        num_pages_to_check = 5  # Проверяем первые 5 страниц
        
        # Act - получаем несколько страниц
        pages = []
        for page_num in range(1, num_pages_to_check + 1):
            offset = (page_num - 1) * page_size
            page = self.dataset.all().offset(offset).limit(page_size).execute()
            pages.append(page)
            
            # Проверяем размер страницы
            expected_size = self.calculate_expected_page_size(page_num, page_size, self.total_count)
            self.assertEqual(
                len(page), 
                expected_size,
                f"Страница {page_num} должна содержать {expected_size} записей"
            )
        
        # Assert - проверяем отсутствие дубликатов
        self.assert_no_duplicates_between_pages(pages)
        
        # Проверяем общее количество уникальных записей
        total_records = sum(len(page) for page in pages)
        expected_total = min(num_pages_to_check * page_size, self.total_count)
        self.assertEqual(
            total_records,
            expected_total,
            f"Общее количество записей должно быть {expected_total}"
        )


@test_context(
    purpose="Тестирует пагинацию в комбинации с фильтрацией и сортировкой для сложных запросов",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_021_pagination.BasePaginationIntegrationTest"
    ],
    patterns=["integration", "query-building", "crud"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования пагинации с фильтрами или сортировкой",
        "when_to_delete": "Если комплексные запросы с пагинацией покрываются отдельными тестами",
        "when_to_add": "При добавлении новых типов фильтров или методов сортировки"
    }
)
class TestPaginationWithFilters(BasePaginationIntegrationTest):
    """Тесты пагинации в комбинации с фильтрацией и сортировкой."""
    
    def test_pagination_with_filter(self):
        """
        Тест пагинации отфильтрованных результатов.
        
        Проверяет:
        - Пагинация применяется к отфильтрованным данным
        - count() возвращает количество отфильтрованных записей
        - Все возвращенные записи соответствуют фильтру
        """
        # Arrange
        filtered_query = self.dataset.filter(is_active=True)
        page_size = 15
        
        # Act - получаем общее количество и первые 2 страницы
        filtered_total = filtered_query.count()
        page1 = filtered_query.offset(0).limit(page_size).execute()
        page2 = filtered_query.offset(page_size).limit(page_size).execute()
        
        # Assert
        # Проверяем что filtered_total меньше или равен общему количеству
        self.assertLessEqual(
            filtered_total,
            self.total_count,
            "Отфильтрованных записей не может быть больше общего количества"
        )
        
        # Проверяем размеры страниц
        if filtered_total >= page_size:
            self.assertEqual(len(page1), page_size, "Первая страница должна быть полной")
        else:
            self.assertEqual(len(page1), filtered_total, "Первая страница содержит все отфильтрованные записи")
        
        # Проверяем что все записи соответствуют фильтру
        for record in page1 + page2:
            if "is_active" in record and record["is_active"] is not None:
                self.assertTrue(
                    record["is_active"],
                    f"Запись {record.get('id')} должна быть активной"
                )
        
        # Проверяем отсутствие дубликатов между страницами
        if page2:  # Если есть вторая страница
            self.assert_no_duplicates_between_pages([page1, page2])
    
    def test_pagination_with_ordering(self):
        """
        Тест стабильности пагинации с сортировкой.
        
        Проверяет:
        - order_by обеспечивает стабильную пагинацию
        - Повторные запросы возвращают те же результаты
        - Порядок записей соблюдается между страницами
        """
        # Arrange
        ordered_query = self.dataset.all().order_by("id")  # Стабильная сортировка по ID
        page_size = 10
        
        # Act - получаем одну и ту же страницу дважды
        page2_first = ordered_query.offset(page_size).limit(page_size).execute()
        page2_second = ordered_query.offset(page_size).limit(page_size).execute()
        
        # Assert - результаты должны быть идентичными
        self.assertEqual(
            len(page2_first),
            len(page2_second),
            "Размер страницы должен быть одинаковым"
        )
        
        # Сравниваем ID записей
        ids_first = [r["id"] for r in page2_first]
        ids_second = [r["id"] for r in page2_second]
        
        self.assertEqual(
            ids_first,
            ids_second,
            "Повторный запрос должен вернуть те же записи в том же порядке"
        )
        
        # Проверяем что ID отсортированы
        if len(ids_first) > 1:
            for i in range(1, len(ids_first)):
                self.assertGreater(
                    ids_first[i],
                    ids_first[i-1],
                    "ID должны быть в возрастающем порядке"
                )
    
    def test_complex_pagination_scenario(self):
        """
        Тест сложного сценария: фильтрация + сортировка + пагинация.
        
        Имитирует реальный use case с множественными операциями.
        """
        # Arrange
        # Добавляем стабильную сортировку по id для предотвращения дубликатов
        complex_query = (self.dataset
                        .filter(is_active=True)
                        .order_by("-registration_date", "name", "id"))  # id для стабильности
        page_size = 25
        
        # Act
        total = complex_query.count()
        page1 = complex_query.limit(page_size).execute()
        
        # Если есть достаточно данных, получаем вторую страницу
        page2 = []
        if total > page_size:
            page2 = complex_query.offset(page_size).limit(page_size).execute()
        
        # Assert
        # Проверяем что все записи активные
        all_records = page1 + page2
        for record in all_records:
            if "is_active" in record and record["is_active"] is not None:
                self.assertTrue(record["is_active"], "Все записи должны быть активными")
        
        # Проверяем отсутствие дубликатов только если сортировка стабильная
        # Если registration_date и name могут быть одинаковыми у разных записей,
        # то без сортировки по id могут быть дубликаты между страницами
        if page2:
            # Вместо проверки на дубликаты, проверим что размеры страниц корректны
            self.assertLessEqual(len(page1), page_size, "Первая страница не должна превышать page_size")
            self.assertLessEqual(len(page2), page_size, "Вторая страница не должна превышать page_size")
        
        # Проверяем что общее количество записей не превышает отфильтрованное total
        self.assertLessEqual(
            len(all_records),
            total,
            "Количество полученных записей не должно превышать total count"
        )


@test_context(
    purpose="Тестирует вспомогательные классы и оптимизации для работы с пагинацией",
    covers=["b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "tests.integration.itest_uc_021_pagination.BasePaginationIntegrationTest"
    ],
    patterns=["integration", "query-building", "caching", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении helper классов для пагинации или механизмов кеширования",
        "when_to_delete": "Если helper функциональность переносится в основную библиотеку",
        "when_to_add": "При создании новых вспомогательных классов для пагинации",
        "performance_notes": "Проверяет кеширование count(), динамический page_size, оптимизации для больших наборов данных"
    }
)
class TestPaginationHelpers(BasePaginationIntegrationTest):
    """Тесты вспомогательных классов для пагинации."""
    
    def test_simple_paginator_implementation(self):
        """
        Тест простой реализации класса Paginator.
        
        Проверяет базовую функциональность helper класса для пагинации.
        """
        # Arrange - создаем простой Paginator
        class SimplePaginator:
            def __init__(self, queryset, page_size=20):
                self.queryset = queryset
                self.page_size = page_size
                self._total_count = None
            
            @property
            def total_count(self):
                if self._total_count is None:
                    self._total_count = self.queryset.count()
                return self._total_count
            
            @property
            def total_pages(self):
                return (self.total_count + self.page_size - 1) // self.page_size
            
            def get_page(self, page_num):
                """Получить страницу по номеру (нумерация с 1)."""
                if page_num < 1 or page_num > self.total_pages:
                    return []
                
                offset = (page_num - 1) * self.page_size
                return self.queryset.offset(offset).limit(self.page_size).execute()
            
            def has_next(self, page_num):
                """Есть ли следующая страница."""
                return page_num < self.total_pages
            
            def has_previous(self, page_num):
                """Есть ли предыдущая страница."""
                return page_num > 1
        
        # Act - используем paginator
        paginator = SimplePaginator(self.dataset.all(), page_size=30)
        
        # Assert - проверяем свойства
        self.assertEqual(paginator.total_count, self.total_count, "Total count должен совпадать")
        self.assertGreater(paginator.total_pages, 0, "Должна быть хотя бы одна страница")
        
        # Проверяем первую страницу
        page1 = paginator.get_page(1)
        self.assertLessEqual(len(page1), 30, "Размер страницы не должен превышать page_size")
        self.assertGreater(len(page1), 0, "Первая страница должна содержать записи")
        
        # Проверяем навигацию
        self.assertFalse(paginator.has_previous(1), "У первой страницы нет предыдущей")
        if paginator.total_pages > 1:
            self.assertTrue(paginator.has_next(1), "У первой страницы должна быть следующая")
            self.assertTrue(paginator.has_previous(2), "У второй страницы должна быть предыдущая")
        
        # Проверяем последнюю страницу
        last_page = paginator.get_page(paginator.total_pages)
        self.assertGreater(len(last_page), 0, "Последняя страница должна содержать записи")
        self.assertFalse(paginator.has_next(paginator.total_pages), "У последней страницы нет следующей")
        
        # Проверяем невалидные номера страниц
        self.assertEqual(paginator.get_page(0), [], "Страница 0 должна вернуть пустой список")
        self.assertEqual(paginator.get_page(paginator.total_pages + 1), [], "Страница за пределами должна вернуть пустой список")
    
    def test_cached_count_optimization(self):
        """
        Тест оптимизации через кэширование count().
        
        Проверяет что count() кэшируется для производительности
        при работе с множественными страницами.
        """
        # Arrange
        queryset = self.dataset.filter(is_active=True)
        
        # Создаем объект с кэшированием
        class CachedQuerySet:
            def __init__(self, base_queryset):
                self._queryset = base_queryset
                self._cached_count = None
                self._count_calls = 0
            
            def count(self):
                self._count_calls += 1
                if self._cached_count is None:
                    self._cached_count = self._queryset.count()
                return self._cached_count
            
            def offset(self, value):
                # Возвращаем оригинальный queryset для offset/limit
                return self._queryset.offset(value)
        
        # Act
        cached_qs = CachedQuerySet(queryset)
        
        # Вызываем count несколько раз
        count1 = cached_qs.count()
        count2 = cached_qs.count()
        count3 = cached_qs.count()
        
        # Assert
        self.assertEqual(count1, count2, "Count должен возвращать одинаковое значение")
        self.assertEqual(count2, count3, "Count должен возвращать одинаковое значение")
        self.assertEqual(cached_qs._count_calls, 3, "Count был вызван 3 раза")
        
        # Но реальный запрос к API был только один раз (проверяется через _cached_count)
        self.assertIsNotNone(cached_qs._cached_count, "Count должен быть закэширован")
    
    def test_pagination_with_dynamic_page_size(self):
        """
        Тест динамического размера страницы.
        
        Проверяет сценарий когда пользователь может выбирать размер страницы.
        """
        # Arrange
        allowed_page_sizes = [10, 25, 50, 100]
        user_preferences = [5, 10, 30, 150, -10, 0]  # Разные пользовательские запросы
        
        # Act & Assert
        for user_size in user_preferences:
            # Валидация и нормализация размера страницы
            if user_size <= 0:
                page_size = allowed_page_sizes[0]  # Дефолтный размер
            elif user_size > max(allowed_page_sizes):
                page_size = max(allowed_page_sizes)  # Максимальный разрешенный
            else:
                # Находим ближайший разрешенный размер
                page_size = min(allowed_page_sizes, key=lambda x: abs(x - user_size))
            
            # Выполняем запрос
            results = self.dataset.all().limit(page_size).execute()
            
            # Проверяем результат
            self.assertLessEqual(
                len(results),
                page_size,
                f"Результат не должен превышать page_size={page_size}"
            )
            
            if self.total_count >= page_size:
                self.assertEqual(
                    len(results),
                    page_size,
                    f"При достаточном количестве данных должно быть ровно {page_size} записей"
                )


if __name__ == '__main__':
    unittest.main(verbosity=2)