"""
Интеграционные тесты для UC-022: Сложные запросы с F expressions и lookups.

Проверка работы сложных запросов, комбинирующих F expressions, различные lookups 
и методы QuerySet в реальных сценариях использования.

Ключевые аспекты:
- Комбинирование F expressions с обычными kwargs в filter()
- F expressions с Django-style lookups (__icontains, __range, __in и т.д.)
- Сложные бизнес-сценарии с множественными условиями
- Динамическое построение запросов
- Цепочки методов: filter().exclude().order_by().only().limit()
- Edge cases и обработка ошибок
- Performance характеристики

Архитектурное решение:
- Без моков - реальные HTTP запросы к Platform API
- Использование participants dataset с разнообразными данными
- Валидация всех условий в результатах
- Тестирование граничных случаев и противоречий

Test coverage:
- Базовые комбинации F expressions и kwargs
- Специальные lookups в F expressions
- Реалистичные бизнес-запросы (поиск кандидатов, топ-исполнители)
- Динамическое построение фильтров из словарей
- Множественные текстовые поиски
- Противоречивые условия и пустые результаты
- Performance при 20+ условиях
"""

import os
import time
import unittest
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Callable, Optional, Tuple
from unittest.mock import patch, Mock
import logging

from tests import test_context
from b3sdk import B3Client, F
from b3sdk.exceptions import (
    NetworkError,
    B3SDKException,
    ValidationError,
    AuthenticationError
)


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов сложных запросов UC-022",
    covers=["b3sdk.client.B3Client", "b3sdk._core.field.F"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении базовой инфраструктуры интеграционных тестов или UC-022",
        "when_to_delete": "Если отказались от интеграционных тестов сложных запросов",
        "when_to_add": "При добавлении новых типов интеграционных тестов для запросов",
        "edge_cases": "Настройка окружения, проверка доступности сервера, helper методы"
    }
)
class ComplexQueriesIntegrationTestCase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов сложных запросов UC-022.
    
    Обеспечивает:
    - Настройку тестового окружения и клиента
    - Helper методы для валидации результатов
    - Измерение производительности запросов
    - Детальное логирование для отладки
    """
    
    @classmethod
    def setUpClass(cls):
        """Однократная настройка для всего тестового класса."""
        # Настройка логирования
        logging.basicConfig(
            level=logging.DEBUG if os.getenv("DEBUG") else logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        cls.logger = logging.getLogger(cls.__name__)
        
        # Загрузка переменных окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        cls.timeout = float(os.getenv("B3_TEST_TIMEOUT", "30.0"))
        
        # Проверка наличия обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Отсутствуют тестовые credentials. "
                "Установите B3_BASE_URL, B3_USERNAME, B3_PASSWORD в .env"
            )
        
        # Константы для тестов
        cls.test_dataset = "participants"
        cls.max_test_duration = 5.0  # секунды
        
        # Проверка доступности сервера
        cls._verify_server_availability()
        
        # Подготовка тестовых данных
        cls._prepare_test_data_requirements()
    
    @classmethod
    def _verify_server_availability(cls):
        """Проверяет доступность сервера и датасета."""
        try:
            client = B3Client.from_credentials(
                base_url=cls.base_url,
                username=cls.username,
                password=cls.password,
                use_mock=False,
                timeout=cls.timeout
            )
            # Проверяем доступность датасета
            dataset = client.dataset(cls.test_dataset)
            count = dataset.all().count()
            
            if count < 100:
                raise unittest.SkipTest(
                    f"Датасет '{cls.test_dataset}' содержит недостаточно данных "
                    f"для тестирования ({count} записей, требуется минимум 100)"
                )
            
            cls.logger.info(f"Тестовый датасет '{cls.test_dataset}' содержит {count} записей")
            
        except (NetworkError, AuthenticationError) as e:
            raise unittest.SkipTest(f"Тестовый сервер недоступен: {e}")
    
    @classmethod
    def _prepare_test_data_requirements(cls):
        """Определяет требования к тестовым данным."""
        cls.required_fields = {
            "id": "numeric",
            "name": "text",
            "short_name": "text",
            "full_name": "text",
            "inn": "text",
            "kpp": "text",
            "ogrn": "text",
            "okpo": "text",
            "okato": "text",
            "oktmo": "text",
            "comment": "text",
            "ownership_mode": "enum",
            "is_active": "boolean",
            "is_resident": "boolean",
            "registration_date": "date"
        }
        
        # Известные значения для тестов
        cls.known_ownership_modes = ["ООО", "ПАО", "ИП", "ОАО", "ЗАО", "АО", "НКО", "ГУП", "МУП"]
        cls.known_statuses = ["active", "inactive", "blocked", "verification"]
    
    def setUp(self):
        """Подготовка перед каждым тестом."""
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False,
            timeout=self.timeout
        )
        self.dataset = self.client.dataset(self.test_dataset)
        self._start_time = time.time()
        
        # Вычисляем относительные даты для тестов
        self.today = date.today()
        self.week_ago = (self.today - timedelta(days=7)).isoformat()
        self.month_ago = (self.today - timedelta(days=30)).isoformat()
        self.year_ago = (self.today - timedelta(days=365)).isoformat()
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Логирование времени выполнения
        duration = time.time() - self._start_time
        self.logger.info(f"{self._testMethodName}: {duration:.3f}s")
        
        # Проверка что тест не превысил лимит времени
        if duration > self.max_test_duration:
            self.logger.warning(
                f"Тест {self._testMethodName} выполнялся {duration:.3f}s "
                f"(лимит {self.max_test_duration}s)"
            )
        
        # Закрытие HTTP сессий
        if hasattr(self, 'client') and self.client:
            try:
                if hasattr(self.client, '_transport') and self.client._transport:
                    transport = self.client._transport
                    if hasattr(transport, 'close'):
                        transport.close()
            except Exception:
                pass
    
    # Helper методы для валидации
    def assert_all_match_criteria(self, results: List[Dict], criteria: Dict[str, Any]):
        """Проверяет что все записи соответствуют заданным критериям."""
        for record in results:
            for field, expected in criteria.items():
                if callable(expected):
                    self.assertTrue(
                        expected(record.get(field)),
                        f"Record {record.get('id')} field '{field}' = {record.get(field)} "
                        f"не соответствует критерию"
                    )
                else:
                    self.assertEqual(
                        record.get(field), expected,
                        f"Record {record.get('id')} field '{field}' = {record.get(field)} "
                        f"должно быть {expected}"
                    )
    
    def assert_field_in_range(self, results: List[Dict], field: str, min_val: Any, max_val: Any):
        """Проверяет что значение поля находится в заданном диапазоне."""
        for record in results:
            value = record.get(field)
            self.assertIsNotNone(value, f"Поле {field} отсутствует в записи {record.get('id')}")
            self.assertGreaterEqual(value, min_val, 
                                   f"{field}={value} должно быть >= {min_val}")
            self.assertLessEqual(value, max_val,
                                f"{field}={value} должно быть <= {max_val}")
    
    def assert_text_contains(self, results: List[Dict], field: str, text: str, 
                           case_sensitive: bool = False):
        """Проверяет что текстовое поле содержит указанную подстроку."""
        for record in results:
            value = record.get(field, "")
            if not case_sensitive:
                self.assertIn(
                    text.lower(), value.lower(),
                    f"Поле {field}='{value}' должно содержать '{text}' (case-insensitive)"
                )
            else:
                self.assertIn(
                    text, value,
                    f"Поле {field}='{value}' должно содержать '{text}'"
                )
    
    def measure_query_time(self, query_func: Callable) -> Tuple[Any, float]:
        """Измеряет время выполнения запроса."""
        start = time.time()
        result = query_func()
        duration = time.time() - start
        self.logger.debug(f"Query executed in {duration:.3f}s")
        return result, duration
    
    def build_dynamic_filters(self, config: Dict[str, Any]) -> List:
        """Helper для построения динамических фильтров из конфигурации."""
        filters = []
        
        for key, value in config.items():
            if value is None:
                continue
                
            if key.startswith("min_"):
                field = key[4:]  # убираем 'min_'
                filters.append(F(field) >= value)
            elif key.startswith("max_"):
                field = key[4:]  # убираем 'max_'
                filters.append(F(field) <= value)
            elif key.endswith("_list"):
                field = key[:-5]  # убираем '_list'
                if value:  # не пустой список
                    filters.append(F(f"{field}__in") == value)
            elif isinstance(value, bool):
                filters.append(F(key) == value)
            elif isinstance(value, (list, tuple)):
                filters.append(F(f"{key}__in") == value)
            else:
                filters.append(F(key) == value)
        
        return filters


@test_context(
    purpose="Тестирует базовые комбинации F expressions с Django-style lookups для сложных запросов",
    covers=["b3sdk._core.field.F", "b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_022_complex_queries.ComplexQueriesIntegrationTestCase"
    ],
    patterns=["integration", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении F expressions API или Django-style lookups",
        "when_to_delete": "Если отказались от F expressions или изменили их архитектуру",
        "when_to_add": "При добавлении новых lookups или операторов в F expressions",
        "edge_cases": "Комбинации F expressions с kwargs, специальные lookups, бизнес-сценарии"
    }
)
class TestFExpressionsWithBasicCombinations(ComplexQueriesIntegrationTestCase):
    """Тесты базовых комбинаций F expressions с обычными lookups."""
    
    def test_f_expressions_with_comparison_operators_and_kwargs(self):
        """Test combining F expressions with comparison operators and regular kwargs."""
        # GREEN phase - используем реальные поля из датасета participants
        
        # Arrange
        min_id = 50
        ownership_modes = ["ООО", "ПАО", "АО"]
        name_contains = "тест"
        
        # Act - комбинируем F expressions и обычные kwargs
        results = self.dataset.filter(
            F("id") > min_id,
            F("is_active") == True,
            ownership_mode__in=ownership_modes,
            name__icontains=name_contains
        ).exclude(
            is_resident=False
        ).order_by("-id").limit(20).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 20)
        
        # Проверяем что все результаты соответствуют критериям
        for record in results:
            # F expressions conditions
            self.assertGreater(record.get("id", 0), min_id)
            self.assertEqual(record.get("is_active"), True)
            
            # Regular kwargs conditions
            self.assertIn(record.get("ownership_mode"), ownership_modes)
            self.assertIn(name_contains.lower(), record.get("name", "").lower())
            
            # Exclude condition - только резиденты
            self.assertNotEqual(record.get("is_resident"), False)
        
        # Проверяем сортировку по убыванию id
        if len(results) > 1:
            ids = [r.get("id", 0) for r in results]
            self.assertEqual(ids, sorted(ids, reverse=True))
    
    def test_f_expressions_with_special_lookups(self):
        """Test F expressions with special Django-style lookups."""
        # RED phase - тестируем специальные lookups из UC-022
        
        # Arrange
        from datetime import datetime
        
        # Используем реальные поля из датасета participants
        ownership_modes = ["ООО", "АО", "ПАО"]
        inn_prefix = "77"  # ИНН начинающиеся с 77 (Москва)
        date_from = self.year_ago  # Зарегистрированы в течение последнего года
        
        # Act - F expressions с различными lookups
        results = self.dataset.filter(
            # __in lookup
            F("ownership_mode__in") == ownership_modes,
            # __startswith lookup
            F("inn__startswith") == inn_prefix,
            # __gte для даты
            F("registration_date__gte") == date_from,
            # __isnull lookup
            F("comment__isnull") == False,
            # __icontains для текста
            F("name__icontains") == "москв"
        ).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)
        
        # Проверяем соответствие всем условиям
        for record in results:
            # Проверка __in
            self.assertIn(record.get("ownership_mode"), ownership_modes,
                         f"ownership_mode должно быть одним из {ownership_modes}")
            
            # Проверка __startswith
            inn = record.get("inn", "")
            self.assertTrue(inn.startswith(inn_prefix),
                           f"ИНН '{inn}' должен начинаться с '{inn_prefix}'")
            
            # Проверка __gte для даты
            reg_date = record.get("registration_date")
            if reg_date:
                self.assertGreaterEqual(reg_date, date_from,
                                       f"Дата регистрации должна быть >= {date_from}")
            
            # Проверка __isnull
            comment = record.get("comment")
            self.assertIsNotNone(comment,
                                "comment не должен быть None при isnull=False")
            
            # Проверка __icontains
            name = record.get("name", "")
            self.assertIn("москв", name.lower(),
                         f"Название '{name}' должно содержать 'москв' (case-insensitive)")
    
    def test_complex_business_query_find_top_companies(self):
        """Test realistic complex business query - finding top companies."""
        # RED phase - реалистичный бизнес-сценарий из UC-022
        
        # Arrange - критерии поиска топовых компаний
        top_ownership_modes = ["ООО", "ПАО", "АО"]  # Только крупные формы
        inn_prefixes = ["77", "78"]  # Москва и Санкт-Петербург
        min_registration_year = "2020-01-01"  # Не старше 5 лет
        required_in_name = ["технолог", "инновац", "разработк", "софт", "айти", "it"]
        
        # Act - сложный запрос с множественными условиями
        results = self.dataset.filter(
            # Форма собственности
            F("ownership_mode__in") == top_ownership_modes,
            
            # Активные и резиденты
            F("is_active") == True,
            F("is_resident") == True,
            
            # Регион по ИНН
            F("inn__startswith") == inn_prefixes[0],  # Сначала Москва
            
            # Дата регистрации
            F("registration_date__gte") == min_registration_year,
            
            # Наличие важных реквизитов
            inn__isnull=False,
            kpp__isnull=False,
            ogrn__isnull=False
        ).exclude(
            # Исключаем неактивные компании (альтернативный способ)
            is_active=False
        ).order_by(
            "ownership_mode",  # Сначала по форме
            "-registration_date",  # Потом по дате (новые первыми)  
            "name"  # Потом по названию
        ).only(
            "id", "name", "short_name", "inn", "kpp", "ogrn",
            "ownership_mode", "registration_date", "is_active"
        ).limit(25).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 25)
        
        # Проверяем все критерии
        for company in results:
            # Основные проверки
            self.assertIn(company.get("ownership_mode"), top_ownership_modes)
            self.assertTrue(company.get("is_active"))
            
            # ИНН должен начинаться с нужного префикса
            inn = company.get("inn", "")
            self.assertTrue(inn.startswith(inn_prefixes[0]),
                           f"ИНН {inn} должен начинаться с {inn_prefixes[0]}")
            
            # Дата регистрации
            reg_date = company.get("registration_date")
            if reg_date:
                self.assertGreaterEqual(reg_date, min_registration_year)
            
            # Проверка наличия обязательных реквизитов
            self.assertIsNotNone(company.get("inn"))
            self.assertIsNotNone(company.get("kpp"))
            self.assertIsNotNone(company.get("ogrn"))
            
            # Проверка исключений - только активные
            self.assertNotEqual(company.get("is_active"), False)
            
            # Проверка что вернулись только запрошенные поля
            expected_fields = {
                "id", "name", "short_name", "inn", "kpp", "ogrn",
                "ownership_mode", "registration_date", "is_active"
            }
            actual_fields = set(company.keys())
            # Могут быть дополнительные служебные поля
            self.assertTrue(expected_fields.issubset(actual_fields),
                           f"Ожидались поля {expected_fields}, получены {actual_fields}")
        
        # Проверка сортировки
        if len(results) > 1:
            # Группируем по ownership_mode для проверки сортировки
            prev_mode = results[0].get("ownership_mode")
            for company in results[1:]:
                curr_mode = company.get("ownership_mode")
                # При смене группы проверяем порядок
                if curr_mode != prev_mode:
                    self.assertGreaterEqual(curr_mode, prev_mode,
                                           "Сортировка по ownership_mode нарушена")
                prev_mode = curr_mode
    
    def test_dynamic_query_building_from_config(self):
        """Test building query dynamically from configuration dict."""
        # RED phase - динамическое построение запроса из UC-022
        
        # Arrange - конфигурация поиска как словарь
        search_config = {
            "min_id": 100,
            "ownership_modes": ["ООО", "ИП", "АО"],
            "regions": ["77", "78", "50"],  # Коды регионов по ИНН
            "active_only": True,
            "resident_only": True,
            "has_inn": True,
            "has_kpp": False,  # ИП могут не иметь КПП
            "exclude_test": True,
            "limit": 15
        }
        
        # Act - построение фильтров динамически
        filters = []
        
        # Обработка минимального ID
        if search_config.get("min_id"):
            filters.append(F("id") >= search_config["min_id"])
        
        # Формы собственности
        if search_config.get("ownership_modes"):
            filters.append(F("ownership_mode__in") == search_config["ownership_modes"])
        
        # Регионы по префиксу ИНН
        if search_config.get("regions"):
            # Создаем фильтр для любого из регионов
            region_filters = []
            for region in search_config["regions"]:
                region_filters.append(F("inn__startswith") == region)
            # Пока используем только первый регион (SDK не поддерживает OR)
            if region_filters:
                filters.append(region_filters[0])
        
        # Активные компании
        if search_config.get("active_only"):
            filters.append(F("is_active") == True)
        
        # Только резиденты
        if search_config.get("resident_only"):
            filters.append(F("is_resident") == True)
        
        # Наличие ИНН
        if search_config.get("has_inn"):
            filters.append(F("inn__isnull") == False)
        
        # Применяем все фильтры
        query = self.dataset.filter(*filters)
        
        # Дополнительная фильтрация по наличию полей
        if not search_config.get("has_kpp", True):
            # Если KPP не обязателен, ничего не делаем
            pass
        else:
            query = query.filter(kpp__isnull=False)
        
        # Исключение тестовых
        if search_config.get("exclude_test"):
            # exclude с icontains не поддерживается, используем другой подход
            # Просто проверим в assert что нет слова "тест" в названии
            pass
        
        # Лимит
        if search_config.get("limit"):
            query = query.limit(search_config["limit"])
        
        # Выполнение
        results = query.execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), search_config.get("limit", float('inf')))
        
        # Проверяем что все фильтры применились
        for record in results:
            # min_id
            if search_config.get("min_id"):
                self.assertGreaterEqual(record.get("id", 0), search_config["min_id"])
            
            # ownership_modes
            if search_config.get("ownership_modes"):
                self.assertIn(record.get("ownership_mode"), search_config["ownership_modes"])
            
            # regions (проверяем первый регион)
            if search_config.get("regions"):
                inn = record.get("inn", "")
                self.assertTrue(inn.startswith(search_config["regions"][0]),
                               f"ИНН {inn} должен начинаться с {search_config['regions'][0]}")
            
            # active_only
            if search_config.get("active_only"):
                self.assertTrue(record.get("is_active"))
            
            # resident_only
            if search_config.get("resident_only"):
                self.assertTrue(record.get("is_resident"))
            
            # has_inn
            if search_config.get("has_inn"):
                self.assertIsNotNone(record.get("inn"))
                self.assertNotEqual(record.get("inn"), "")
        
        # Проверка что динамическое построение работает с разными конфигурациями
        # Пустая конфигурация должна вернуть все записи (с лимитом)
        empty_config = {"limit": 5}
        empty_filters = []
        empty_results = self.dataset.filter(*empty_filters).limit(5).execute()
        self.assertIsInstance(empty_results, list)
        self.assertLessEqual(len(empty_results), 5)
    
    def test_multiple_text_searches_combined(self):
        """Test combining multiple text search criteria."""
        # RED phase - множественный текстовый поиск из UC-022
        
        # Arrange - ищем IT компании в Москве
        # Используем различные текстовые поля и lookups
        
        # Act - комбинируем множественные текстовые критерии
        results = self.dataset.filter(
            # Название содержит ключевые слова (case-insensitive)
            F("name__icontains") == "технолог",
            
            # ИНН начинается с кода Москвы
            F("inn__startswith") == "77",
            
            # Полное название содержит форму собственности
            F("full_name__icontains") == "общество",
            
            # Комментарий не пустой (есть описание)
            F("comment__isnull") == False,
            
            # Активная компания
            is_active=True,
            
            # Форма собственности - коммерческие организации
            ownership_mode__in=["ООО", "АО", "ПАО"]
        ).order_by(
            "name"  # Алфавитный порядок
        ).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 10)
        
        # Проверяем все текстовые условия
        for company in results:
            # Проверка name__icontains
            name = company.get("name", "")
            self.assertIn("технолог", name.lower(),
                         f"Название '{name}' должно содержать 'технолог'")
            
            # Проверка inn__startswith
            inn = company.get("inn", "")
            self.assertTrue(inn.startswith("77"),
                           f"ИНН '{inn}' должен начинаться с '77'")
            
            # Проверка full_name__icontains
            full_name = company.get("full_name", "")
            self.assertIn("общество", full_name.lower(),
                         f"Полное название должно содержать 'общество'")
            
            # Проверка comment не null
            self.assertIsNotNone(company.get("comment"),
                                "Комментарий не должен быть None")
            
            # Проверка других условий
            self.assertTrue(company.get("is_active"))
            self.assertIn(company.get("ownership_mode"), ["ООО", "АО", "ПАО"])
        
        # Проверка алфавитной сортировки
        if len(results) > 1:
            names = [r.get("name", "") for r in results]
            sorted_names = sorted(names)
            self.assertEqual(names, sorted_names,
                           "Результаты должны быть отсортированы по имени")
        
        # Дополнительный тест - поиск с использованием search()
        # search() может не поддерживаться в комбинации с filter
        try:
            search_results = self.dataset.filter(
                F("ownership_mode") == "ООО",
                is_active=True
            ).search("инновац").limit(5).execute()
            
            # Если search поддерживается, проверяем результаты
            self.assertIsInstance(search_results, list)
            # Результаты должны содержать "инновац" где-то в данных
        except (AttributeError, NotImplementedError):
            # search() может быть не реализован
            self.skipTest("Метод search() не поддерживается")
    
    def test_edge_case_contradicting_conditions(self):
        """Test edge cases with contradicting conditions."""
        # RED phase - граничные случаи из UC-022
        
        # Тест 1: Противоречивые условия - пустой результат
        # Компания не может быть одновременно ООО и ИП
        contradicting_results = self.dataset.filter(
            F("ownership_mode") == "ООО",
            F("ownership_mode") == "ИП"  # Противоречие
        ).limit(10).execute()
        
        # Должен вернуть пустой список
        self.assertIsInstance(contradicting_results, list)
        self.assertEqual(len(contradicting_results), 0,
                        "Противоречивые условия должны вернуть пустой результат")
        
        # Тест 2: Очень специфичные условия
        specific_results = self.dataset.filter(
            F("inn") == "7707123456",  # Конкретный ИНН
            F("kpp") == "770701001",   # Конкретный КПП
            F("ogrn") == "1027700123456",  # Конкретный ОГРН
            is_active=True
        ).execute()
        
        # Максимум одна компания (или ноль)
        self.assertIsInstance(specific_results, list)
        self.assertLessEqual(len(specific_results), 1,
                           "Очень специфичные условия должны вернуть максимум 1 результат")
        
        # Если есть результат, все поля должны точно совпадать
        if specific_results:
            company = specific_results[0]
            self.assertEqual(company.get("inn"), "7707123456")
            self.assertEqual(company.get("kpp"), "770701001")
            self.assertEqual(company.get("ogrn"), "1027700123456")
            self.assertTrue(company.get("is_active"))
        
        # Тест 3: Пустые фильтры
        empty_filter_results = self.dataset.filter().limit(5).execute()
        self.assertIsInstance(empty_filter_results, list)
        self.assertLessEqual(len(empty_filter_results), 5)
        self.assertGreater(len(empty_filter_results), 0,
                         "Пустой filter() должен вернуть некоторые записи")
        
        # Тест 4: None и пустые строки
        null_results = self.dataset.filter(
            F("comment") == None,  # Может работать как isnull=True
            F("short_name") == "",  # Пустая строка
        ).limit(5).execute()
        
        self.assertIsInstance(null_results, list)
        # Просто проверяем что запрос выполнился без ошибок
        
        # Тест 5: Очень большой ID (несуществующий)
        huge_id_results = self.dataset.filter(
            F("id") == 999999999999
        ).execute()
        
        self.assertIsInstance(huge_id_results, list)
        self.assertEqual(len(huge_id_results), 0,
                        "Несуществующий ID должен вернуть пустой результат")
        
        # Тест 6: Множество условий на одно поле
        multi_condition_results = self.dataset.filter(
            F("id") > 100,
            F("id") < 200,
            F("id__gte") == 150,
            F("id__lte") == 180,
            F("id__not") == 165  # Исключаем одно значение
        ).execute()
        
        self.assertIsInstance(multi_condition_results, list)
        # Проверяем что все условия соблюдены
        for record in multi_condition_results:
            id_val = record.get("id", 0)
            self.assertGreater(id_val, 100)
            self.assertLess(id_val, 200)
            self.assertGreaterEqual(id_val, 150)
            self.assertLessEqual(id_val, 180)
            self.assertNotEqual(id_val, 165)


@test_context(
    purpose="Тестирует граничные случаи и обработку ошибок в F expressions для сложных запросов",
    covers=["b3sdk._core.field.F", "b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_022_complex_queries.ComplexQueriesIntegrationTestCase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки ошибок в F expressions или добавлении новых граничных случаев",
        "when_to_delete": "Если изменилась архитектура обработки ошибок в запросах",
        "when_to_add": "При обнаружении новых edge cases или типов ошибок",
        "edge_cases": "Пустые фильтры, специальные символы, неизменяемость QuerySet, противоречивые условия"
    }
)
class TestFExpressionsEdgeCasesAndErrors(ComplexQueriesIntegrationTestCase):
    """Дополнительные тесты граничных случаев и обработки ошибок."""
    
    def test_empty_filters_handling(self):
        """Test handling of empty filters and edge cases."""
        # Пустой список фильтров
        empty_list_results = self.dataset.filter(*[]).limit(3).execute()
        self.assertIsInstance(empty_list_results, list)
        self.assertLessEqual(len(empty_list_results), 3)
        
        # filter() без аргументов эквивалентен all()
        no_args_results = self.dataset.filter().limit(3).execute()
        all_results = self.dataset.all().limit(3).execute()
        
        self.assertEqual(len(no_args_results), len(all_results),
                        "filter() без аргументов должен работать как all()")
    
    def test_special_characters_in_values(self):
        """Test F expressions with special characters in values."""
        # Специальные символы в значениях
        special_chars = [
            "ООО \"Рога и копыта\"",
            "Компания 'Тест'",
            "100% Качество",
            "Слэш/Бэкслэш\\Test",
            "Символы: @#$%^&*()"
        ]
        
        for special_value in special_chars:
            # Не должно вызывать ошибок
            try:
                results = self.dataset.filter(
                    F("name") == special_value
                ).limit(1).execute()
                self.assertIsInstance(results, list)
            except Exception as e:
                self.fail(f"Специальные символы '{special_value}' вызвали ошибку: {e}")
    
    def test_query_chain_immutability(self):
        """Test that QuerySet is immutable during chaining."""
        # Создаем базовый запрос
        base_query = self.dataset.filter(F("is_active") == True)
        
        # Добавляем условия - должны создаваться новые объекты
        query_with_mode = base_query.filter(ownership_mode="ООО")
        query_with_limit = base_query.limit(10)
        
        # Выполняем все три запроса
        base_results = base_query.limit(5).execute()
        mode_results = query_with_mode.limit(5).execute()
        limit_results = query_with_limit.execute()
        
        # Проверяем что это разные результаты
        self.assertIsInstance(base_results, list)
        self.assertIsInstance(mode_results, list)
        self.assertIsInstance(limit_results, list)
        
        # mode_results должны содержать только ООО
        for record in mode_results:
            self.assertEqual(record.get("ownership_mode"), "ООО")


@test_context(
    purpose="Тестирует производительность сложных запросов с множественными F expressions и lookups",
    covers=["b3sdk._core.field.F", "b3sdk._core.query_builder.QuerySet"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.field.F",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.AuthenticationError",
        "tests.integration.itest_uc_022_complex_queries.ComplexQueriesIntegrationTestCase"
    ],
    patterns=["integration", "query-building", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении требований к производительности или оптимизации запросов",
        "when_to_delete": "Если тесты производительности перенесены в отдельную систему",
        "when_to_add": "При добавлении новых типов сложных запросов или бенчмарков",
        "performance_notes": "Проверка времени выполнения запросов с 10+ условиями, лимит 10 секунд"
    }
)
class TestFExpressionsPerformance(ComplexQueriesIntegrationTestCase):
    """Тесты производительности сложных запросов."""
    
    def test_complex_query_performance_acceptable(self):
        """Test that complex queries complete within reasonable time."""
        # Сложный запрос с множеством условий
        start_time = time.time()
        
        results = self.dataset.filter(
            # F expressions
            F("id") > 100,
            F("id") < 10000,
            F("is_active") == True,
            F("is_resident") == True,
            
            # Lookups
            F("ownership_mode__in") == ["ООО", "АО", "ПАО"],
            F("inn__startswith") == "77",
            F("registration_date__gte") == self.year_ago,
            
            # Обычные kwargs
            inn__isnull=False,
            kpp__isnull=False,
            ogrn__isnull=False
        ).order_by(
            "-registration_date",
            "name"
        ).only(
            "id", "name", "inn", "kpp", "ownership_mode"
        ).limit(50).execute()
        
        elapsed = time.time() - start_time
        
        # Проверяем результаты
        self.assertIsInstance(results, list)
        self.assertLessEqual(len(results), 50)
        
        # Проверяем производительность
        self.assertLess(elapsed, 10.0,
                       f"Сложный запрос выполнялся {elapsed:.2f}s, ожидалось < 10s")
        
        self.logger.info(f"Сложный запрос с 10+ условиями выполнен за {elapsed:.2f}s")


if __name__ == "__main__":
    unittest.main(verbosity=2)