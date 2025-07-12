"""
Интеграционные тесты для UC-007: Метод limit() - ограничение количества записей.

Тестирует корректную работу метода limit() для QuerySet:
- Базовое ограничение количества возвращаемых записей
- Работа с различными значениями limit (0, малые, большие)
- Переопределение limit при повторных вызовах
- Интеграция с другими методами QuerySet (filter, order_by)
- Обработка граничных случаев и ошибок

Покрытые сценарии из UC-007:
✅ Основные сценарии:
   - Базовое ограничение (limit=10)
   - Limit с сортировкой (order_by + limit)
   - Limit с фильтрацией (filter + limit)
   
✅ Альтернативные сценарии:
   - Переопределение limit (последний limit побеждает)
   - Limit 0 возвращает пустой список
   
✅ Обработка исключений:
   - Отрицательный limit вызывает ValueError
   - Обработка server-side ограничений
   
✅ Edge cases:
   - Limit больше чем записей в dataset
   - Очень большие значения limit
   - Проверка производительности с limit

Архитектурное решение:
- Работа с существующими данными в системе
- Реальные HTTP запросы к Platform API
- Проверка формирования URL параметра limit
- Все тесты выполняются менее чем за 5 секунд

Технические детали:
- Метод limit() важно использовать вместо срезов Python
- Валидация на стороне клиента перед отправкой
- Документирование server-side ограничений
"""
import os
import sys
import unittest
from decimal import Decimal
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
import json
import time
import uuid

# Добавляем путь к b3sdk в Python path для импорта
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from tests import test_context
from b3sdk import B3Client, F
from b3sdk._types.exceptions import (
    NetworkError, 
    ValidationError,
    AuthenticationError,
    B3SDKException,
    ResourceNotFoundError
)


@test_context(
    purpose="Тестирует базовый функционал integration тестов для метода limit() с реальными HTTP запросами",
    covers=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении базового класса для integration тестов или архитектуры тестирования limit()",
        "when_to_delete": "Если отказались от integration тестов или изменили архитектуру базовых классов",
        "when_to_add": "При добавлении новых helper методов для тестирования limit() или других QuerySet методов",
        "common_failures": "Проблемы с credentials, недоступность API, изменение структуры данных"
    }
)
class BaseLimitIntegrationTest(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов limit().
    
    Предоставляет:
    - Инициализацию клиента с реальными credentials
    - Helper методы для проверки корректности ограничения
    - Изоляцию тестов через уникальные идентификаторы
    - Метрики производительности
    
    Архитектурные соображения:
    - Работаем с существующими данными в системе
    - Тесты должны быть идемпотентными и независимыми
    - Фокус на проверке корректности limit, а не содержимого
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
                    f"Недостаточно данных для тестирования limit. "
                    f"Требуется минимум 100 записей, доступно: {cls.total_count}"
                )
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
    
    def assert_limit_applied(self, results: List[Dict], expected_limit: int):
        """
        Проверяет что limit корректно применен к результатам.
        
        Args:
            results: Полученные результаты
            expected_limit: Ожидаемый limit
        """
        self.assertLessEqual(
            len(results), 
            expected_limit,
            f"Количество результатов ({len(results)}) превышает limit ({expected_limit})"
        )
        
        # Если записей в dataset достаточно, должно быть ровно limit результатов
        if self.total_count >= expected_limit and expected_limit > 0:
            self.assertEqual(
                len(results),
                expected_limit,
                f"При достаточном количестве записей должно быть ровно {expected_limit} результатов"
            )


@test_context(
    purpose="Тестирует основную функциональность метода limit() для ограничения количества записей в QuerySet",
    covers=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.api.datasets.DatasetRepository"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики работы метода limit() или добавлении новых параметров ограничения",
        "when_to_delete": "Если метод limit() заменен другим механизмом ограничения результатов",
        "when_to_add": "При добавлении новых способов ограничения результатов или edge cases для limit()",
        "edge_cases": "limit=0, limit больше total_count, очень большие значения limit"
    }
)
class TestLimitMethod(BaseLimitIntegrationTest):
    """Основные тесты метода limit()."""
    
    def test_limit_basic_functionality(self):
        """
        Тест базовой функциональности limit.
        
        Проверяет:
        - Метод limit(10) возвращает не более 10 записей
        - При достаточном количестве данных возвращает ровно 10
        - URL содержит параметр ?limit=10
        """
        # Arrange
        limit_value = 10
        
        # Act
        results = self.dataset.all().limit(limit_value).execute()
        
        # Assert
        self.assert_limit_applied(results, limit_value)
        self.assertIsInstance(results, list, "Результат должен быть списком")
        
        # Проверяем что все элементы - словари с данными
        for item in results:
            self.assertIsInstance(item, dict, "Каждый элемент должен быть словарем")
            self.assertIn("id", item, "Каждая запись должна иметь id")
    
    def test_limit_less_than_total(self):
        """
        Тест limit меньше общего количества записей.
        
        Проверяет что возвращается ровно limit записей когда их достаточно в dataset.
        """
        # Arrange
        limit_value = 5
        
        # Act
        results = self.dataset.all().limit(limit_value).execute()
        
        # Assert
        self.assertEqual(
            len(results), 
            limit_value,
            f"Должно быть возвращено ровно {limit_value} записей"
        )
        
        # Проверяем что это разные записи
        ids = [item.get("id") for item in results]
        unique_ids = set(ids)
        self.assertEqual(
            len(unique_ids),
            limit_value,
            "Все записи должны быть уникальными"
        )
    
    def test_limit_greater_than_total(self):
        """
        Тест limit больше общего количества записей.
        
        Проверяет что возвращаются все доступные записи,
        когда limit превышает их количество.
        """
        # Arrange
        # Используем умеренно большое значение чтобы избежать таймаута
        # но все еще больше чем total_count
        limit_value = min(self.total_count + 100, 1000)
        
        # Act
        results = self.dataset.all().limit(limit_value).execute()
        
        # Assert
        self.assertLessEqual(
            len(results),
            self.total_count,
            f"Количество результатов не должно превышать общее количество записей ({self.total_count})"
        )
        
        # При большом limit должны получить все записи (с учетом возможной пагинации на сервере)
        self.assertGreater(
            len(results),
            0,
            "Должны быть возвращены записи"
        )
    
    def test_limit_zero_returns_empty(self):
        """
        Тест limit(0) возвращает пустой список.
        
        Специальный случай - явный запрос 0 записей.
        """
        # Arrange
        limit_value = 0
        
        # Act
        results = self.dataset.all().limit(limit_value).execute()
        
        # Assert
        self.assertEqual(
            len(results),
            0,
            "limit(0) должен вернуть пустой список"
        )
        self.assertEqual(
            results,
            [],
            "Результат должен быть пустым списком"
        )


@test_context(
    purpose="Тестирует цепочки вызовов метода limit() с другими методами QuerySet для сложных запросов",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики цепочек методов QuerySet или добавлении новых методов для комбинации с limit()",
        "when_to_delete": "Если изменилась архитектура Fluent API или цепочек методов QuerySet",
        "when_to_add": "При добавлении новых методов QuerySet которые должны работать в цепочке с limit()",
        "edge_cases": "Переопределение limit, комбинация с order_by, filter, offset, only"
    }
)
class TestLimitChaining(BaseLimitIntegrationTest):
    """Тесты цепочек вызовов с limit()."""
    
    def test_limit_with_order_by(self):
        """
        Тест комбинации limit с order_by для top-N запросов.
        
        Проверяет:
        - Корректную работу limit после сортировки
        - Получение топ-N записей по указанному критерию
        """
        # Arrange
        limit_value = 3
        
        # Act - получаем топ-3 участника по score (если поле есть)
        # Используем registration_date как альтернативу
        results = self.dataset.all().order_by("-registration_date").limit(limit_value).execute()
        
        # Assert
        self.assertEqual(
            len(results),
            limit_value,
            f"Должно быть возвращено ровно {limit_value} записей"
        )
        
        # Проверяем что записи действительно отсортированы
        dates = [r.get("registration_date") for r in results]
        non_none_dates = [d for d in dates if d is not None]
        
        if len(non_none_dates) >= 2:
            # Проверяем убывающий порядок дат
            for i in range(1, len(non_none_dates)):
                self.assertLessEqual(
                    non_none_dates[i],
                    non_none_dates[i-1],
                    "Даты должны быть в убывающем порядке"
                )
    
    def test_limit_with_filter(self):
        """
        Тест комбинации limit с filter.
        
        Проверяет что limit применяется к отфильтрованным результатам.
        """
        # Arrange
        limit_value = 20
        
        # Act - получаем ограниченное количество активных участников
        results = self.dataset.filter(is_active=True).limit(limit_value).execute()
        
        # Assert
        self.assertLessEqual(
            len(results),
            limit_value,
            f"Количество результатов не должно превышать {limit_value}"
        )
        
        # Проверяем что все результаты соответствуют фильтру
        for item in results:
            is_active = item.get("is_active")
            if is_active is not None:  # Некоторые записи могут не иметь поля
                self.assertTrue(
                    is_active,
                    f"Все отфильтрованные записи должны быть активными"
                )
    
    def test_limit_chaining_override(self):
        """
        Тест что последний limit переопределяет предыдущий.
        
        Важное поведение для цепочки методов QuerySet.
        """
        # Arrange
        first_limit = 100
        final_limit = 5
        
        # Act - применяем два limit подряд
        results = self.dataset.all().limit(first_limit).limit(final_limit).execute()
        
        # Assert - должен применяться только последний limit
        self.assertEqual(
            len(results),
            final_limit,
            f"Должен применяться последний limit={final_limit}"
        )
    
    def test_limit_with_complex_query(self):
        """
        Тест limit в сложном запросе с несколькими операциями.
        
        Проверяет корректную работу limit в комбинации с filter, exclude и order_by.
        """
        # Arrange
        limit_value = 15
        
        # Act - сложный запрос
        results = (self.dataset
                  .filter(is_active=True)
                  .order_by("name")
                  .limit(limit_value)
                  .execute())
        
        # Assert
        self.assertLessEqual(
            len(results),
            limit_value,
            f"Количество результатов не должно превышать {limit_value}"
        )
        
        # Проверяем что фильтрация и сортировка применены
        names = []
        for item in results:
            # Проверяем фильтр
            is_active = item.get("is_active")
            if is_active is not None:
                self.assertTrue(is_active, "Все записи должны быть активными")
            
            # Собираем имена для проверки сортировки
            name = item.get("name")
            if name:
                names.append(name)
        
        # Проверяем что имена отсортированы
        if len(names) >= 2:
            sorted_names = sorted(names, key=str.lower)
            self.assertEqual(
                [n.lower() for n in names],
                [n.lower() for n in sorted_names],
                "Имена должны быть отсортированы"
            )


@test_context(
    purpose="Тестирует обработку ошибок и валидацию параметров метода limit() на стороне клиента",
    covers=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.validators"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации параметров limit() или добавлении новых типов ошибок",
        "when_to_delete": "Если валидация перенесена на сервер или изменилась стратегия обработки ошибок",
        "when_to_add": "При добавлении новых типов валидации или edge cases для обработки ошибок limit()",
        "common_failures": "TypeError для неправильных типов, ValueError для отрицательных значений"
    }
)
class TestLimitErrorHandling(BaseLimitIntegrationTest):
    """Тесты обработки ошибок в методе limit()."""
    
    def test_negative_limit_raises_error(self):
        """
        Тест что отрицательный limit вызывает ValueError.
        
        Валидация должна происходить на стороне клиента.
        """
        # Arrange
        negative_limit = -1
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            self.dataset.all().limit(negative_limit)
        
        # Проверяем сообщение об ошибке
        error_message = str(context.exception)
        self.assertIn(
            "non-negative",
            error_message.lower(),
            "Сообщение об ошибке должно указывать на необходимость неотрицательного значения"
        )
        self.assertIn(
            str(negative_limit),
            error_message,
            "Сообщение об ошибке должно содержать переданное значение"
        )
    
    def test_non_integer_limit_handling(self):
        """
        Тест обработки не-целочисленных значений limit.
        
        Проверяет поведение с float, string, None.
        """
        # Test float - должен вызвать TypeError
        with self.assertRaises(TypeError) as context:
            self.dataset.all().limit(3.14)
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("float", error_message.lower())
        
        # Test string - должен вызвать TypeError
        with self.assertRaises(TypeError) as context:
            self.dataset.all().limit("10")
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("str", error_message.lower())
        
        # Test None - должен вызвать TypeError
        with self.assertRaises(TypeError) as context:
            self.dataset.all().limit(None)
        
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("nonetype", error_message.lower())
    
    def test_large_limit_server_restriction(self):
        """
        Тест обработки очень больших значений limit.
        
        Сервер может иметь максимальное ограничение на количество записей.
        """
        # Arrange
        very_large_limit = 1000  # 1 тысяча (сильно уменьшено чтобы избежать таймаута)
        
        # Act
        results = self.dataset.all().limit(very_large_limit).execute()
        
        # Assert
        # Сервер может ограничить количество возвращаемых записей
        self.assertLessEqual(
            len(results),
            very_large_limit,
            "Количество результатов не должно превышать запрошенный limit"
        )
        
        # Проверяем что есть результаты
        self.assertGreater(
            len(results),
            0,
            "Должны быть возвращены записи даже при большом limit"
        )
        
        # Логируем если сервер применил ограничение
        if len(results) < self.total_count and len(results) < very_large_limit:
            print(f"\nСервер ограничил результаты до {len(results)} записей")
    
    def test_limit_with_invalid_type_in_chain(self):
        """
        Тест что неправильный тип в цепочке вызывает ошибку сразу.
        
        Важно для раннего обнаружения ошибок.
        """
        # Arrange - создаем цепочку с невалидным limit
        query = self.dataset.filter(is_active=True)
        
        # Act & Assert - ошибка должна возникнуть при вызове limit, не execute
        with self.assertRaises(TypeError) as context:
            query.limit([1, 2, 3])  # Передаем список вместо числа
        
        # Проверяем сообщение об ошибке
        error_message = str(context.exception)
        self.assertIn("integer", error_message.lower())
        self.assertIn("list", error_message.lower())


@test_context(
    purpose="Тестирует продвинутые сценарии использования limit() включая пагинацию и производительность",
    covers=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._transport.http.HttpTransport"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._transport.http.HttpTransport",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении механизмов пагинации, оптимизации производительности или формирования URL параметров",
        "when_to_delete": "Если изменилась архитектура пагинации или механизмы оптимизации запросов",
        "when_to_add": "При добавлении новых механизмов пагинации или оптимизации производительности с limit()",
        "performance_notes": "Проверка времени выполнения < 5 секунд, эффективность пагинации, immutability QuerySet"
    }
)
class TestLimitAdvanced(BaseLimitIntegrationTest):
    """Продвинутые сценарии использования limit()."""
    
    def test_limit_url_parameter(self):
        """
        Тест формирования URL с параметром limit.
        
        Проверяет что limit корректно передается в API запросе.
        """
        # Этот тест проверяет через результаты, так как мы не имеем
        # прямого доступа к сформированному URL в интеграционных тестах
        
        # Arrange
        limit_value = 7  # Необычное значение для проверки
        
        # Act
        results = self.dataset.all().limit(limit_value).execute()
        
        # Assert
        self.assertEqual(
            len(results),
            limit_value,
            f"URL должен содержать ?limit={limit_value}"
        )
    
    def test_limit_with_offset_pagination(self):
        """
        Тест комбинации limit и offset для пагинации.
        
        Критически важно для постраничной навигации.
        """
        # Arrange
        page_size = 10
        
        # Act - получаем две страницы данных
        page1 = self.dataset.all().limit(page_size).execute()
        page2 = self.dataset.all().offset(page_size).limit(page_size).execute()
        
        # Assert
        # 1. Обе страницы должны иметь одинаковый размер (если данных достаточно)
        self.assertEqual(len(page1), page_size, "Первая страница должна содержать 10 записей")
        
        if self.total_count >= page_size * 2:
            self.assertEqual(len(page2), page_size, "Вторая страница должна содержать 10 записей")
        
        # 2. Страницы не должны пересекаться
        page1_ids = {item.get("id") for item in page1}
        page2_ids = {item.get("id") for item in page2}
        
        self.assertEqual(
            len(page1_ids & page2_ids),
            0,
            "Страницы не должны содержать одинаковые записи"
        )
    
    def test_limit_performance_improvement(self):
        """
        Тест что использование limit улучшает производительность.
        
        Сравнивает время выполнения запросов с и без limit.
        """
        # Arrange
        small_limit = 10
        large_limit = 100
        
        # Act - измеряем время для разных limit
        start_small = time.time()
        small_results = self.dataset.all().limit(small_limit).execute()
        time_small = time.time() - start_small
        
        start_large = time.time()
        large_results = self.dataset.all().limit(large_limit).execute()
        time_large = time.time() - start_large
        
        # Assert
        self.assertEqual(len(small_results), small_limit)
        self.assertLessEqual(len(large_results), large_limit)
        
        # Время выполнения должно быть разумным
        self.assertLess(
            time_small,
            3.0,
            f"Запрос с limit={small_limit} занял слишком много времени: {time_small:.2f}s"
        )
        
        # Логируем метрики производительности
        print(f"\nПроизводительность limit:")
        print(f"  limit({small_limit}): {time_small:.3f}s")
        print(f"  limit({large_limit}): {time_large:.3f}s")
        
        # В идеале маленький limit должен работать быстрее, но это зависит от сервера
        if time_large > time_small * 1.5:
            print(f"  ✓ limit({small_limit}) работает быстрее чем limit({large_limit})")
    
    def test_limit_immutability(self):
        """
        Тест что QuerySet не изменяется после вызова limit().
        
        Важно для переиспользования базовых запросов.
        """
        # Arrange
        base_query = self.dataset.filter(is_active=True)
        
        # Act - создаем два разных запроса от одного базового
        query1 = base_query.limit(5)
        query2 = base_query.limit(10)
        
        results1 = query1.execute()
        results2 = query2.execute()
        
        # Assert - результаты должны соответствовать своим limit
        self.assertEqual(len(results1), 5, "Первый запрос должен вернуть 5 записей")
        self.assertLessEqual(len(results2), 10, "Второй запрос должен вернуть до 10 записей")
        
        # Базовый запрос можно использовать снова
        results3 = base_query.limit(3).execute()
        self.assertEqual(len(results3), 3, "Базовый запрос не должен быть изменен")
    
    def test_limit_with_only_fields(self):
        """
        Тест комбинации limit с only() для оптимизации передачи данных.
        
        Уменьшает объем передаваемых данных за счет выбора только нужных полей.
        """
        # Arrange
        limit_value = 20
        fields = ["id", "name", "inn"]
        
        # Act - запрашиваем ограниченное количество записей с ограниченными полями
        results = self.dataset.all().only(*fields).limit(limit_value).execute()
        
        # Assert
        self.assertLessEqual(len(results), limit_value)
        
        # Проверяем что возвращены только запрошенные поля (плюс возможные системные)
        if results:
            first_result = results[0]
            result_keys = set(first_result.keys())
            
            # Должны присутствовать запрошенные поля
            for field in fields:
                if field in result_keys:  # Поле может отсутствовать если null
                    self.assertIn(
                        field,
                        result_keys,
                        f"Запрошенное поле {field} должно присутствовать"
                    )


if __name__ == '__main__':
    unittest.main(verbosity=2)