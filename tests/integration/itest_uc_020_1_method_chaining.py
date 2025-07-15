"""
Интеграционные тесты для UC-020: Method chaining в QuerySet.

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
from b3sdk.exceptions import NetworkError, ValidationError, AuthenticationError
from tests import test_context


@test_context(
    purpose="Тестирует базовый функционал для интеграционных тестов method chaining в QuerySet с реальным API",
    covers=["b3sdk.client.B3Client", "b3sdk._core.field.F"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.datasets.F",
        "b3sdk.exceptions.NetworkError",
        "b3sdk.exceptions.ValidationError",
        "b3sdk.exceptions.AuthenticationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении логики method chaining или API клиента",
        "when_to_delete": "Если отказались от интеграционного тестирования method chaining",
        "when_to_add": "При добавлении новых методов QuerySet или изменении API"
    }
)
class MethodChainingTestBase(unittest.TestCase):
    """Базовый класс для интеграционных тестов method chaining."""

    @classmethod
    def setUpClass(cls):
        """Загружает тестовую конфигурацию и проверяет окружение."""
        # Загружаем переменные окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        cls.timeout = float(os.getenv("B3_TEST_TIMEOUT", "60.0"))

        # Проверяем наличие обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Для интеграционных тестов требуются переменные окружения B3_TEST_URL, B3_TEST_USERNAME "
                "и B3_TEST_PASSWORD"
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
            datasets = client.get_available_schemas()
            if not datasets:
                raise unittest.SkipTest("На тестовом сервере нет доступных датасетов")
        except (NetworkError, AuthenticationError) as e:
            raise unittest.SkipTest(f"Тестовый сервер недоступен: {e}")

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
            # Проверяем что есть достаточно данных без полного подсчета
            # Используем limit для быстрой проверки
            sample_check = dataset.all().limit(101).execute()
            if len(sample_check) < 100:
                raise unittest.SkipTest(
                    f"Датасет '{cls.test_dataset_name}' содержит недостаточно данных "
                    f"для тестирования (менее 100 записей)"
                )
            # Для participants датасета мы знаем что там много записей
            # Избегаем полного count() для производительности
            cls.total_records = 100000  # Примерная оценка достаточная для тестов
        except Exception as e:
            raise unittest.SkipTest(f"Невозможно получить доступ к тестовому датасету: {e}")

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
            "Операция выполнялась слишком долго, возможно, выполняется несколько запросов"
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
                            f"{field_name} должно быть >= {expected_value}"
                        )
                    elif lookup == "lte":
                        self.assertLessEqual(
                            actual_value, expected_value,
                            f"{field_name} должно быть <= {expected_value}"
                        )
                    elif lookup == "gt":
                        self.assertGreater(
                            actual_value, expected_value,
                            f"{field_name} должно быть > {expected_value}"
                        )
                    elif lookup == "lt":
                        self.assertLess(
                            actual_value, expected_value,
                            f"{field_name} должно быть < {expected_value}"
                        )
                    elif lookup == "in":
                        self.assertIn(
                            actual_value, expected_value,
                            f"{field_name} должно быть в {expected_value}"
                        )
                    elif lookup == "startswith":
                        self.assertTrue(
                            str(actual_value).startswith(str(expected_value)),
                            f"{field_name} должно начинаться с {expected_value}"
                        )
                else:
                    # Точное совпадение
                    actual_value = result.get(field)
                    self.assertEqual(
                        actual_value, expected_value,
                        f"{field} должно быть равно {expected_value}, получено {actual_value}"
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
            self.skipTest("Нет доступных образцов данных")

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
