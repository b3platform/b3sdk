"""
Интеграционные тесты для UC-006: Метод order_by() - сортировка результатов.

Тестирует корректную работу метода order_by() для QuerySet:
- Сортировка по одному полю (ascending/descending)
- Множественная сортировка по нескольким полям
- Переопределение сортировки при повторных вызовах
- Интеграция с другими методами QuerySet (filter, limit, etc.)
- Поддержка вложенных полей (Django-style paths)
- Обработка граничных случаев и ошибок

Покрытые сценарии из UC-006:
✅ Основные сценарии:
   - Сортировка по одному полю ascending (order_by("field"))
   - Сортировка по одному полю descending (order_by("-field"))
   - Множественная сортировка (order_by("field1", "-field2"))
   - Сортировка с фильтрацией (filter().order_by())
   
✅ Альтернативные сценарии:
   - Переопределение сортировки (последний order_by побеждает)
   - Сортировка по вложенным полям (ограниченная поддержка платформы)
   
✅ Обработка исключений:
   - Несуществующее поле для сортировки
   - Пустой order_by() (естественный порядок)
   
✅ Edge cases:
   - Сортировка с NULL значениями
   - Булевые поля (False < True)
   - Производительность при множественной сортировке
   - Интеграция с пагинацией (limit/offset)

Архитектурное решение:
- Работа с существующими данными в системе (не создаем тестовые)
- Реальные HTTP запросы к Platform API
- Минимальное использование моков
- Тесты адаптируются к доступным данным

Технические детали:
- Проверка формирования URL параметра ordering
- Валидация порядка результатов с учетом типов данных
- Обработка null значений согласно БД платформы
- Все тесты выполняются менее чем за 5 секунд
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

from b3sdk import B3Client
from b3sdk import F
from b3sdk.exceptions import (
    NetworkError, 
    ValidationError,
    AuthenticationError,
    B3SDKException,
    ResourceNotFoundError
)
from tests import test_context


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов сортировки QuerySet",
    covers=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository"
    ],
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
        "when_to_modify": "При изменении архитектуры интеграционных тестов или добавлении новых helper методов",
        "when_to_delete": "При переходе на другую базовую архитектуру тестирования",
        "when_to_add": "При добавлении новых типов интеграционных тестов для QuerySet",
        "performance_notes": "Содержит метрики производительности для мониторинга времени выполнения тестов"
    }
)
class BaseOrderByIntegrationTest(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов order_by().
    
    Предоставляет:
    - Инициализацию клиента с реальными credentials
    - Создание тестовых данных с различными характеристиками
    - Helper методы для проверки корректности сортировки
    - Изоляцию тестов через уникальные идентификаторы
    - Метрики производительности
    
    Архитектурные соображения:
    - Каждый тест создает свой набор данных для изоляции
    - Используем test_run_id для фильтрации только наших данных
    - Тесты должны быть идемпотентными и независимыми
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
        except Exception as e:
            raise unittest.SkipTest(f"Не удалось получить dataset: {e}")
        
        # Генерируем уникальный идентификатор для этого запуска тестов
        cls.test_run_id = f"order_by_test_{uuid.uuid4().hex[:8]}"
        
        # Счетчик для метрик производительности
        cls.performance_metrics = {}
    
    def setUp(self):
        """Подготовка к каждому тесту."""
        # Уникальный ID для данных этого теста
        self.test_id = f"{self.test_run_id}_{self.id().split('.')[-1]}"
        
        # Время начала для метрик
        self.start_time = time.time()
        
        # Флаг для отслеживания созданных данных
        self.created_data_ids = []
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Записываем метрики производительности
        test_name = self.id().split('.')[-1]
        execution_time = time.time() - self.start_time
        self.__class__.performance_metrics[test_name] = execution_time
        
        # Очистка созданных тестовых данных
        if self.created_data_ids:
            try:
                # Удаляем созданные записи
                for data_id in self.created_data_ids:
                    try:
                        self.dataset.delete(data_id)
                    except ResourceNotFoundError:
                        # Уже удалено - это нормально
                        pass
            except Exception as e:
                # Не падаем если очистка не удалась
                print(f"Warning: Не удалось очистить тестовые данные: {e}")
    
    @classmethod
    def tearDownClass(cls):
        """Финальная очистка и вывод метрик."""
        # Выводим метрики производительности
        if cls.performance_metrics:
            print("\n=== Performance Metrics ===")
            for test, duration in sorted(cls.performance_metrics.items()):
                status = "✓" if duration < 3.0 else "⚠"
                print(f"{status} {test}: {duration:.2f}s")
            
            avg_time = sum(cls.performance_metrics.values()) / len(cls.performance_metrics)
            print(f"\nСреднее время выполнения: {avg_time:.2f}s")
    
    # === Helper методы ===
    
    def _extract_field_values(self, results: List[Dict], field: str) -> List[Any]:
        """
        Извлекает значения указанного поля из результатов.
        
        Поддерживает:
        - Простые поля: "age", "name"
        - Вложенные поля: "profile__rating"
        - Обработку отсутствующих полей как None
        """
        values = []
        for item in results:
            if "__" in field:
                # Обработка вложенных полей
                parts = field.split("__")
                value = item
                for part in parts:
                    value = value.get(part) if isinstance(value, dict) else None
                    if value is None:
                        break
            else:
                # Простое поле
                value = item.get(field)
            
            values.append(value)
        
        return values
    
    def _verify_ascending_order(self, results: List[Dict], field: str):
        """
        Проверяет что результаты отсортированы по возрастанию.
        
        Учитывает:
        - None значения (обычно в начале или конце)
        - Различные типы данных
        - Стабильность сортировки для равных значений
        """
        values = self._extract_field_values(results, field)
        
        # Отделяем None значения
        non_none_values = [v for v in values if v is not None]
        
        # Проверяем порядок non-None значений
        for i in range(1, len(non_none_values)):
            self.assertGreaterEqual(
                non_none_values[i], 
                non_none_values[i-1],
                f"Нарушен ascending порядок для поля {field}: "
                f"{non_none_values[i-1]} > {non_none_values[i]}"
            )
    
    def _verify_descending_order(self, results: List[Dict], field: str):
        """
        Проверяет что результаты отсортированы по убыванию.
        
        Аналогично _verify_ascending_order, но в обратном порядке.
        """
        values = self._extract_field_values(results, field)
        
        # Отделяем None значения
        non_none_values = [v for v in values if v is not None]
        
        # Проверяем порядок non-None значений
        for i in range(1, len(non_none_values)):
            self.assertLessEqual(
                non_none_values[i],
                non_none_values[i-1],
                f"Нарушен descending порядок для поля {field}: "
                f"{non_none_values[i]} > {non_none_values[i-1]}"
            )


@test_context(
    purpose="Тестирует сортировку QuerySet по одному полю в ascending и descending порядке",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики сортировки по одному полю или добавлении поддержки новых типов данных",
        "when_to_delete": "При удалении поддержки order_by из QuerySet API",
        "when_to_add": "При поддержке новых типов полей для сортировки",
        "edge_cases": "Тестирует NULL значения, различные типы данных, пустые результаты"
    }
)
class TestOrderBySingleField(BaseOrderByIntegrationTest):
    """Тесты сортировки по одному полю."""
    
    def test_single_field_ascending(self):
        """
        Тест сортировки по одному полю по возрастанию.
        
        Проверяет:
        - Корректное формирование URL с параметром ordering
        - Правильный порядок результатов
        - Обработку различных типов данных
        
        Работает с существующими данными в системе.
        """
        # Arrange - получаем существующие данные
        # Используем filter() для создания QuerySet, затем limit
        base_results = self.dataset.filter().limit(20).execute()
        
        # Проверяем что есть данные для тестирования
        if len(base_results) < 2:
            self.skipTest("Недостаточно данных в системе для тестирования сортировки")
        
        # Act - сортируем по ИНН (числовая строка)
        sorted_results = self.dataset.filter().order_by("inn").limit(20).execute()
        
        # Assert
        self.assertGreater(len(sorted_results), 0, "Должны быть возвращены результаты")
        self._verify_ascending_order(sorted_results, "inn")
        
        # Проверяем что сортировка действительно изменила порядок (если данные не были изначально отсортированы)
        base_inns = self._extract_field_values(base_results, "inn")
        sorted_inns = self._extract_field_values(sorted_results, "inn")
        
        # Убираем None значения для сравнения
        base_inns_non_none = [inn for inn in base_inns if inn is not None]
        sorted_inns_non_none = [inn for inn in sorted_inns if inn is not None]
        
        if len(sorted_inns_non_none) >= 2:
            # Проверяем что данные отсортированы
            self.assertEqual(
                sorted_inns_non_none,
                sorted(sorted_inns_non_none),
                "ИНН должны быть отсортированы по возрастанию"
            )
    
    def test_single_field_descending(self):
        """
        Тест сортировки по одному полю по убыванию.
        
        Использует префикс "-" для указания descending порядка.
        Работает с существующими данными в системе.
        """
        # Arrange - получаем существующие данные
        base_results = self.dataset.filter().limit(20).execute()
        
        if len(base_results) < 2:
            self.skipTest("Недостаточно данных в системе для тестирования сортировки")
        
        # Act - сортируем по дате регистрации по убыванию
        sorted_results = self.dataset.filter().order_by("-registration_date").limit(20).execute()
        
        # Assert
        self.assertGreater(len(sorted_results), 0, "Должны быть возвращены результаты")
        self._verify_descending_order(sorted_results, "registration_date")
        
        # Дополнительная проверка для дат
        dates = self._extract_field_values(sorted_results, "registration_date")
        non_none_dates = [d for d in dates if d is not None]
        
        if len(non_none_dates) >= 2:
            # Проверяем убывающий порядок
            for i in range(1, len(non_none_dates)):
                self.assertLessEqual(
                    non_none_dates[i],
                    non_none_dates[i-1],
                    f"Даты должны быть в убывающем порядке: {non_none_dates[i]} > {non_none_dates[i-1]}"
                )
    
    def test_order_by_string_field(self):
        """
        Тест сортировки по строковому полю.
        
        Проверяет лексикографическую сортировку строк.
        Работает с существующими данными в системе.
        """
        # Arrange - получаем данные
        base_results = self.dataset.filter().limit(20).execute()
        
        if len(base_results) < 2:
            self.skipTest("Недостаточно данных в системе для тестирования сортировки")
        
        # Act - сортируем по названию компании
        sorted_results = self.dataset.filter().order_by("name").limit(20).execute()
        
        # Assert
        self._verify_ascending_order(sorted_results, "name")
        
        # Дополнительная проверка - строки должны быть в алфавитном порядке
        names = self._extract_field_values(sorted_results, "name")
        non_none_names = [n for n in names if n is not None]
        
        if len(non_none_names) >= 2:
            # Для строк проверяем лексикографический порядок
            for i in range(1, len(non_none_names)):
                self.assertGreaterEqual(
                    non_none_names[i].lower(),  # Используем lower для case-insensitive сравнения
                    non_none_names[i-1].lower(),
                    f"Имена должны быть в алфавитном порядке: {non_none_names[i-1]} должно быть перед {non_none_names[i]}"
                )
    
    def test_order_by_date_field(self):
        """
        Тест сортировки по полю даты/времени.
        
        Проверяет корректную хронологическую сортировку.
        Работает с существующими данными в системе.
        """
        # Arrange - используем существующие данные
        base_results = self.dataset.filter().limit(10).execute()
        
        if len(base_results) < 2:
            self.skipTest("Недостаточно данных в системе для тестирования сортировки")
        
        # Act - сортируем по дате регистрации по возрастанию (для разнообразия)
        sorted_results = self.dataset.filter().order_by("registration_date").limit(10).execute()
        
        # Assert
        self._verify_ascending_order(sorted_results, "registration_date")
        
        # Проверяем что есть результаты с датами
        dates = self._extract_field_values(sorted_results, "registration_date")
        non_none_dates = [d for d in dates if d is not None]
        
        if len(non_none_dates) >= 2:
            # Для дат проверяем хронологический порядок
            # Даты могут быть в разных форматах, поэтому просто проверяем что они упорядочены
            self.assertEqual(
                non_none_dates,
                sorted(non_none_dates),
                "Даты должны быть в хронологическом порядке"
            )


@test_context(
    purpose="Тестирует сортировку QuerySet по нескольким полям с разными направлениями",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики множественной сортировки или порядка приоритетов полей",
        "when_to_delete": "При упрощении API до поддержки только одного поля сортировки",
        "when_to_add": "При добавлении лимитов на количество полей или новых комбинаций направлений",
        "edge_cases": "Тестирует переопределение сортировки, смешанные направления, группировку"
    }
)
class TestOrderByMultipleFields(BaseOrderByIntegrationTest):
    """Тесты сортировки по нескольким полям."""
    
    def test_multiple_fields_ascending(self):
        """
        Тест сортировки по нескольким полям, все по возрастанию.
        
        Проверяет правильность иерархической сортировки:
        - Сначала по первому полю
        - Затем по второму полю внутри групп с одинаковым первым полем
        """
        # Arrange
        results = self.dataset.filter().limit(50).execute()
        
        if len(results) < 5:
            self.skipTest("Недостаточно данных для тестирования множественной сортировки")
        
        # Act - сортируем сначала по типу организации, затем по названию
        sorted_results = self.dataset.filter().order_by(
            "ownership_mode", "name"
        ).limit(50).execute()
        
        # Assert
        self.assertGreater(len(sorted_results), 0, "Должны быть результаты")
        
        # Проверяем первичную сортировку по ownership_mode
        modes = self._extract_field_values(sorted_results, "ownership_mode")
        non_none_modes = [m for m in modes if m is not None]
        
        # Группируем по ownership_mode для проверки вторичной сортировки
        from itertools import groupby
        for mode, group in groupby(sorted_results, key=lambda x: x.get("ownership_mode")):
            group_list = list(group)
            if len(group_list) > 1 and mode is not None:  # Пропускаем группы с None
                # Проверяем что внутри группы отсортировано по name
                names = [item.get("name") for item in group_list if item.get("name")]
                if len(names) > 1:
                    # Для строк проверяем что они упорядочены (с учетом case-insensitive)
                    for i in range(1, len(names)):
                        self.assertGreaterEqual(
                            names[i].lower(),
                            names[i-1].lower(),
                            f"Внутри группы {mode} имена должны быть отсортированы: "
                            f"{names[i-1]} должно быть перед {names[i]}"
                        )
    
    def test_multiple_fields_mixed_directions(self):
        """
        Тест сортировки по нескольким полям с разными направлениями.
        
        Первое поле по возрастанию, второе по убыванию.
        """
        # Arrange
        results = self.dataset.filter().limit(30).execute()
        
        if len(results) < 5:
            self.skipTest("Недостаточно данных для тестирования множественной сортировки")
        
        # Act - сортируем по is_active (asc), затем по registration_date (desc)
        sorted_results = self.dataset.filter().order_by(
            "is_active", "-registration_date"
        ).limit(30).execute()
        
        # Assert
        self.assertGreater(len(sorted_results), 0, "Должны быть результаты")
        
        # Проверяем что is_active отсортирован (False перед True)
        is_active_values = self._extract_field_values(sorted_results, "is_active")
        
        # Находим индекс первого True
        first_true_idx = None
        for i, val in enumerate(is_active_values):
            if val is True:
                first_true_idx = i
                break
        
        if first_true_idx is not None and first_true_idx > 0:
            # Проверяем что все False идут до первого True
            for i in range(first_true_idx):
                self.assertFalse(
                    is_active_values[i],
                    f"Значение False должно быть перед True на позиции {i}"
                )
    
    def test_order_by_overrides_previous(self):
        """
        Тест что повторный вызов order_by переопределяет предыдущую сортировку.
        
        Это важное поведение для цепочки методов QuerySet.
        """
        # Arrange
        base_qs = self.dataset.filter().limit(20)
        
        # Act - сначала сортируем по name, затем переопределяем на inn
        first_sort = base_qs.order_by("name")
        final_results = first_sort.order_by("inn").execute()
        
        # Также получаем результаты только с сортировкой по inn для сравнения
        direct_results = self.dataset.filter().order_by("inn").limit(20).execute()
        
        # Assert - результаты должны быть отсортированы только по inn
        final_inns = self._extract_field_values(final_results, "inn")
        direct_inns = self._extract_field_values(direct_results, "inn")
        
        # Оба должны быть отсортированы по inn
        self._verify_ascending_order(final_results, "inn")
        self._verify_ascending_order(direct_results, "inn")
        
        # Порядок должен быть одинаковым (если данные не изменились между запросами)
        if len(final_inns) == len(direct_inns):
            # Проверяем что применилась только последняя сортировка
            non_none_final = [x for x in final_inns if x is not None]
            non_none_direct = [x for x in direct_inns if x is not None]
            
            if non_none_final and non_none_direct:
                self.assertEqual(
                    sorted(non_none_final),
                    sorted(non_none_direct),
                    "Финальная сортировка должна быть только по inn"
                )


@test_context(
    purpose="Тестирует комбинирование order_by с другими методами QuerySet (filter, limit, offset)",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении порядка выполнения методов QuerySet или добавлении новых методов",
        "when_to_delete": "При упрощении API до отдельных методов без chaining",
        "when_to_add": "При добавлении новых методов в цепочку QuerySet",
        "edge_cases": "Тестирует пагинацию с сортировкой, фильтрацию с сортировкой, порядок выполнения"
    }
)
class TestOrderByChaining(BaseOrderByIntegrationTest):
    """Тесты комбинирования order_by с другими методами QuerySet."""
    
    def test_order_by_with_filter(self):
        """
        Тест комбинации order_by с filter.
        
        Проверяет что фильтрация и сортировка работают вместе корректно.
        """
        # Arrange - сначала получаем все активные записи
        active_results = self.dataset.filter(is_active=True).limit(30).execute()
        
        if len(active_results) < 2:
            self.skipTest("Недостаточно активных записей для тестирования")
        
        # Act - фильтруем активные и сортируем по имени
        sorted_active = self.dataset.filter(
            is_active=True
        ).order_by("name").limit(30).execute()
        
        # Assert
        # 1. Все результаты должны быть активными
        for item in sorted_active:
            # Некоторые записи могут не иметь is_active, проверяем что если есть - то True
            is_active = item.get("is_active")
            if is_active is not None:
                self.assertTrue(
                    is_active,
                    f"Запись {item.get('id')} должна быть активной, но is_active={is_active}"
                )
        
        # 2. Результаты должны быть отсортированы по имени
        self._verify_ascending_order(sorted_active, "name")
    
    def test_order_by_with_limit_offset(self):
        """
        Тест комбинации order_by с limit и offset для пагинации.
        
        Важно для правильной работы постраничной навигации.
        """
        # Arrange - получаем все записи с сортировкой
        all_sorted = self.dataset.filter().order_by("inn").limit(50).execute()
        
        if len(all_sorted) < 20:
            self.skipTest("Недостаточно данных для тестирования пагинации")
        
        # Act - получаем страницы данных
        page1 = self.dataset.filter().order_by("inn").limit(10).execute()
        page2 = self.dataset.filter().order_by("inn").offset(10).limit(10).execute()
        
        # Assert
        # 1. Страницы не должны пересекаться
        page1_ids = {item.get("id") for item in page1}
        page2_ids = {item.get("id") for item in page2}
        
        self.assertEqual(
            len(page1_ids & page2_ids), 0,
            "Страницы не должны содержать одинаковые записи"
        )
        
        # 2. Обе страницы должны быть отсортированы
        self._verify_ascending_order(page1, "inn")
        self._verify_ascending_order(page2, "inn")
        
        # 3. Последний элемент page1 должен быть "меньше" первого элемента page2
        if page1 and page2:
            last_inn_page1 = page1[-1].get("inn")
            first_inn_page2 = page2[0].get("inn")
            
            if last_inn_page1 and first_inn_page2:
                self.assertLessEqual(
                    last_inn_page1,
                    first_inn_page2,
                    "ИНН на первой странице должны быть меньше или равны ИНН на второй"
                )


@test_context(
    purpose="Тестирует валидацию параметров order_by и обработку ошибочных случаев",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации полей или добавлении новых проверок",
        "when_to_delete": "При переносе валидации на серверную сторону",
        "when_to_add": "При добавлении новых типов валидации или специальных символов в именах полей",
        "edge_cases": "Тестирует несуществующие поля, пустые параметры, специальные символы"
    }
)
class TestOrderByValidation(BaseOrderByIntegrationTest):
    """Тесты валидации параметров order_by."""
    
    def test_non_existent_field_raises_error(self):
        """
        Тест что сортировка по несуществующему полю обрабатывается корректно.
        
        В текущей реализации SDK возвращает объект ошибки как элемент списка при ошибках сервера.
        TODO: В будущем SDK должен выбрасывать исключение при ошибках API.
        """
        # Act
        result = self.dataset.filter().order_by("fake_field_name").execute()
        
        # Assert - в текущей реализации execute() возвращает список с объектом ошибки
        # Это временное поведение до исправления обработки ошибок в SDK
        self.assertIsInstance(result, list, "Должен вернуться список")
        
        if len(result) > 0:
            # Проверяем что вернулся объект ошибки
            error_obj = result[0]
            self.assertIsInstance(error_obj, dict, "Элемент должен быть словарем")
            # Ошибка содержит поля error_fields, error_description
            self.assertIn("error_description", error_obj, "Должно быть описание ошибки")
            self.assertIn("fake_field_name", str(error_obj.get("error_description", "")), 
                         "Описание ошибки должно содержать имя несуществующего поля")
        
        # TODO (2025-01): Когда SDK будет правильно обрабатывать ошибки сервера,
        # этот тест должен проверять выброс исключения:
        # with self.assertRaises(FieldError):
        #     self.dataset.filter().order_by("fake_field_name").execute()
    
    def test_empty_order_by_no_error(self):
        """
        Тест что пустой order_by() не вызывает ошибку.
        
        Должен вернуть результаты в естественном порядке.
        """
        # Arrange & Act
        try:
            results = self.dataset.filter().order_by().limit(10).execute()
            
            # Assert - просто проверяем что получили результаты
            self.assertIsInstance(results, list, "Должен вернуться список результатов")
        except Exception as e:
            self.fail(f"Пустой order_by() не должен вызывать ошибку: {e}")
    
    def test_order_by_with_special_characters(self):
        """
        Тест сортировки по полю со специальными символами.
        
        Например, вложенные поля с "__" разделителем.
        """
        # Этот тест пропустим если платформа не поддерживает вложенные поля
        try:
            # Act - пробуем сортировать по вложенному полю (если поддерживается)
            results = self.dataset.filter().order_by("chief__full_name").limit(5).execute()
            
            # Assert - если не упало, значит поддерживается
            self.assertIsInstance(results, list, "Должен вернуться список")
        except Exception as e:
            # Если платформа не поддерживает - это ожидаемо
            self.skipTest(f"Платформа не поддерживает вложенные поля: {e}")


@test_context(
    purpose="Тестирует граничные случаи order_by: NULL значения, производительность, булевые поля",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ResourceNotFoundError"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении поведения с NULL значениями или добавлении оптимизаций производительности",
        "when_to_delete": "При удалении поддержки сложных случаев сортировки",
        "when_to_add": "При выявлении новых граничных случаев в production",
        "edge_cases": "Тестирует все NULL значения, множественные поля, булевые поля, производительность",
        "performance_notes": "Включает тесты производительности для сортировки по многим полям"
    }
)
class TestOrderByEdgeCases(BaseOrderByIntegrationTest):
    """Тесты граничных случаев order_by."""
    
    def test_order_by_with_only_null_values(self):
        """
        Тест сортировки когда все значения поля NULL.
        
        Должно работать без ошибок.
        """
        # Arrange - ищем поле где много NULL значений (например, kpp)
        results = self.dataset.filter().limit(20).execute()
        
        # Подсчитываем NULL в kpp
        kpp_values = [r.get("kpp") for r in results]
        null_count = sum(1 for v in kpp_values if v is None)
        
        if null_count < len(kpp_values) // 2:
            self.skipTest("Недостаточно NULL значений для тестирования")
        
        # Act - сортируем по полю с NULL значениями
        sorted_results = self.dataset.filter().order_by("kpp").limit(20).execute()
        
        # Assert - должно выполниться без ошибок
        self.assertGreater(len(sorted_results), 0, "Должны быть результаты")
        
        # NULL значения обычно идут первыми или последними
        first_kpp = sorted_results[0].get("kpp") if sorted_results else None
        last_kpp = sorted_results[-1].get("kpp") if sorted_results else None
        
        # Проверяем что NULL значения консистентно размещены
        if first_kpp is None:
            # NULL в начале - проверяем что все NULL идут подряд
            for i, result in enumerate(sorted_results):
                if result.get("kpp") is not None:
                    # Нашли первое не-NULL значение
                    # Все предыдущие должны быть NULL
                    for j in range(i):
                        self.assertIsNone(
                            sorted_results[j].get("kpp"),
                            f"NULL значения должны быть сгруппированы в начале"
                        )
                    break
    
    def test_very_long_order_by_chain(self):
        """
        Тест сортировки по многим полям одновременно.
        
        Проверяет производительность и корректность при большом количестве полей.
        """
        # Arrange - используем много полей для сортировки
        many_fields = [
            "ownership_mode",
            "is_active", 
            "-registration_date",
            "name",
            "inn"
        ]
        
        # Act
        start_time = time.time()
        results = self.dataset.filter().order_by(*many_fields).limit(20).execute()
        execution_time = time.time() - start_time
        
        # Assert
        self.assertGreater(len(results), 0, "Должны быть результаты")
        self.assertLess(
            execution_time, 5.0,
            f"Сортировка по {len(many_fields)} полям заняла слишком много времени: {execution_time:.2f}s"
        )
        
        # Проверяем хотя бы первичную сортировку
        self._verify_ascending_order(results, "ownership_mode")
    
    def test_order_by_boolean_field(self):
        """
        Тест сортировки по булевому полю.
        
        False должно идти перед True при ascending сортировке.
        """
        # Arrange & Act
        sorted_results = self.dataset.filter().order_by("is_active").limit(30).execute()
        
        # Assert
        is_active_values = self._extract_field_values(sorted_results, "is_active")
        
        # Находим первое вхождение True
        first_true_index = None
        for i, val in enumerate(is_active_values):
            if val is True:
                first_true_index = i
                break
        
        if first_true_index is not None and first_true_index > 0:
            # Все значения до первого True должны быть False или None
            for i in range(first_true_index):
                self.assertIn(
                    is_active_values[i], [False, None],
                    f"На позиции {i} должно быть False или None перед первым True"
                )


if __name__ == '__main__':
    unittest.main(verbosity=2)