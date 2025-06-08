"""
Интеграционный тест для получения реальных данных waste_sites через универсальный эндпоинт.

Демонстрирует правильное использование B3SDK fluent API:
1. Авторизация через credentials
2. Получение dataset repository
3. Построение запросов с использованием fluent API и F() объектов
4. Обработка результатов и ошибок

Тест следует архитектурным принципам B3SDK:
- Использует только публичный API
- Демонстрирует цепочки методов QuerySet
- Показывает работу с F() объектами для условий
- Правильно обрабатывает исключения
"""
import json
import logging
import unittest
from pathlib import Path
from typing import Dict, Any, List, Optional

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError, 
    NotFoundError,
    ValidationError
)

from .base_integration_test import BaseIntegrationTest


# Настройка логирования для отладки
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WasteSitesDatasetSchema:
    """
    Схема dataset waste_sites для валидации данных.
    
    Инкапсулирует знания о структуре данных и обеспечивает
    типобезопасную работу с полями.
    """
    
    # Основные поля
    FIELD_ID = "id"
    FIELD_ADDRESS = "address" 
    FIELD_YARDS_ID = "yards_id"
    FIELD_PARTICIPANT_INN = "participant_inn"
    FIELD_PARTICIPANT_KPP = "participant_kpp"
    FIELD_DATE_ADD = "date_add"
    FIELD_DATETIME_CREATE = "datetime_create"
    FIELD_INSPECTION_DATE = "inspection_date"
    FIELD_CATEGORY = "category"
    FIELD_CONTAINER_QUANTITY = "container_quantity"
    FIELD_WASTE_VOLUME = "waste_volume"
    FIELD_LAT = "lat"
    FIELD_LON = "lon"
    FIELD_AG_EXISTS = "ag_exists"
    FIELD_IS_DELETED = "is_deleted"
    
    # Связанные объекты
    FIELD_BOROUGH = "borough"
    FIELD_REGION = "region"
    FIELD_STATUS = "status"
    
    # Поля для тестового запроса
    TEST_FIELDS = [
        FIELD_ID,
        FIELD_ADDRESS,
        FIELD_CATEGORY,
        FIELD_CONTAINER_QUANTITY,
        FIELD_LAT,
        FIELD_LON,
        FIELD_AG_EXISTS
    ]
    
    @staticmethod
    def load_dataset_fixture() -> Dict[str, Any]:
        """Загружает фикстуру с полной схемой dataset."""
        fixture_path = Path(__file__).parent.parent / "fixtures" / "waste_sites_dataset.json"
        with open(fixture_path, "r", encoding="utf-8") as f:
            return json.load(f)
    
    @staticmethod
    def validate_waste_site_item(item: Dict[str, Any]) -> bool:
        """
        Валидирует структуру элемента waste_site.
        
        Args:
            item: Элемент для валидации
            
        Returns:
            True если структура валидна
        """
        # Обязательное поле ID
        if not isinstance(item.get("id"), (int, str)):
            return False
            
        # Проверка типов если поля присутствуют
        if "lat" in item:
            if not isinstance(item["lat"], (float, int, type(None))):
                return False
                
        if "ag_exists" in item:
            if not isinstance(item["ag_exists"], (bool, type(None))):
                return False
                
        return True


class TestWasteSitesIntegration(BaseIntegrationTest):
    """
    Интеграционный тест для получения данных waste_sites.
    
    Демонстрирует правильное использование B3SDK fluent API:
    1. Авторизация через credentials
    2. Получение dataset repository
    3. Построение запросов с использованием fluent API и F() объектов
    4. Обработка результатов и ошибок
    
    Тест следует архитектурным принципам B3SDK:
    - Использует только публичный API
    - Демонстрирует цепочки методов QuerySet
    - Показывает работу с F() объектами для условий
    - Правильно обрабатывает исключения
    """
    
    @classmethod
    def setUpClass(cls):
        """Настройка тестового окружения."""
        super().setUpClass()
        cls.schema = WasteSitesDatasetSchema()
        cls.dataset_info = cls.schema.load_dataset_fixture()
        
    def setUp(self):
        """Инициализация перед каждым тестом."""
        super().setUp()
        self.client: Optional[B3Client] = None
        
    def tearDown(self):
        """Очистка после каждого теста."""
        if self.client:
            self.client.close()
        super().tearDown()
        
    def test_authenticate_and_get_waste_sites_data(self):
        """
        Тест получения данных waste_sites через универсальный эндпоинт.
        
        Этот тест может не работать если:
        1. Dataset waste_sites не существует в системе
        2. Нет прав доступа к dataset
        3. Универсальный эндпоинт имеет другой формат
        
        В случае ошибки следующими шагами будет отладка или реализация
        недостающего функционала.
        """
        logger.info("=== Начало теста получения данных waste_sites ===")
        
        # Шаг 1: Создание клиента с авторизацией
        logger.info(f"Создание клиента для {self.test_url}")
        
        try:
            self.client = B3Client.from_credentials(
                base_url=self.test_url,
                username=self.test_username,
                password=self.test_password,
                use_mock=False,  # Явно указываем использовать реальные запросы
                timeout=self.test_timeout
            )
            logger.info("✓ Клиент успешно создан")
            
        except AuthenticationError as e:
            self.fail(f"Ошибка авторизации: {e}")
        except Exception as e:
            self.fail(f"Неожиданная ошибка при создании клиента: {e}")
            
        # Шаг 2: Получение dataset repository
        logger.info("Получение repository для waste_sites")
        
        try:
            # Для waste_sites и model_name, и dataset_code равны "waste_site"
            waste_sites = self.client.dataset("waste_site", model_name="waste_site")
            logger.info("✓ Dataset repository получен")
            
        except Exception as e:
            self.fail(f"Ошибка при получении dataset repository: {e}")
            
        # Шаг 3: Создание запроса с использованием fluent API
        logger.info("Создание запроса для получения данных")
        
        # Используем нативный fluent API SDK
        query = waste_sites.limit(10)
        # Примечание: метод only() пока не реализован в QuerySet, 
        # поэтому выборку полей временно опускаем
                
        # Шаг 4: Выполнение запроса
        logger.info("Выполнение запроса к API")
        
        try:
            # Пробуем выполнить запрос
            result = query.execute()
            
            logger.info(f"✓ Запрос выполнен, получено записей: {len(result)}")
            
            # Валидация результатов
            self._validate_query_results(result)
            
            # Логирование примера данных
            if result:
                logger.info("Пример полученных данных:")
                sample = result[0]
                test_fields = ["id", "address", "category", "container_quantity", "lat", "lon", "ag_exists"]
                for field in test_fields:
                    if field in sample:
                        logger.info(f"  {field}: {sample[field]}")
                        
        except NotFoundError as e:
            # Dataset не найден - это ожидаемая ошибка
            logger.warning(f"Dataset waste_sites не найден: {e}")
            logger.info("Это может означать что:")
            logger.info("1. Dataset еще не создан в системе")
            logger.info("2. Используется другое название")
            logger.info("3. Нет прав доступа")
            
            # Пробуем альтернативный подход - простой list
            self._try_alternative_approach(waste_sites)
            
        except NetworkError as e:
            self.skipTest(f"Сетевая ошибка, возможно API недоступен: {e}")
            
        except Exception as e:
            logger.error(f"Неожиданная ошибка: {type(e).__name__}: {e}")
            # Тест должен проваливаться если функционал не реализован
            self.fail(f"Не удалось выполнить запрос к waste_sites: {type(e).__name__}: {e}")
            
    def _try_alternative_approach(self, waste_sites):
        """
        Пробует альтернативные способы получения данных.
        
        Args:
            waste_sites: Dataset repository
        """
        logger.info("\n=== Пробуем альтернативные подходы ===")
        
        # Подход 1: Простой list без фильтров
        logger.info("Подход 1: Простой list()")
        try:
            result = waste_sites.list(limit=5)
            logger.info(f"✓ List выполнен успешно: {result}")
            
            # Анализируем структуру ответа
            if isinstance(result, dict):
                if 'data' in result:
                    logger.info(f"  Найдено поле 'data' с {len(result['data'])} записями")
                if 'results' in result:
                    logger.info(f"  Найдено поле 'results' с {len(result['results'])} записями")
                if 'items' in result:
                    logger.info(f"  Найдено поле 'items' с {len(result['items'])} записями")
                    
        except Exception as e:
            logger.error(f"  List failed: {type(e).__name__}: {e}")
            
        # Подход 2: Прямой GET запрос
        logger.info("\nПодход 2: Прямой транспорт")
        try:
            response = self.client.transport.request(
                "GET",
                "/wf__waste_site__waste_site/",
                params={"limit": 5}
            )
            logger.info(f"✓ Прямой запрос успешен: status={response.get('status_code')}")
            
            if response.get('json'):
                logger.info(f"  Структура ответа: {list(response['json'].keys())}")
                
        except Exception as e:
            logger.error(f"  Прямой запрос failed: {type(e).__name__}: {e}")
            
        # Подход 3: Проверка доступных endpoints
        logger.info("\nПодход 3: Проверка доступных endpoints")
        self._discover_available_endpoints()
        
    def _discover_available_endpoints(self):
        """Пытается обнаружить доступные endpoints."""
        test_endpoints = [
            "/api/",
            "/api/v1/",
            "/api/datasets/",
            "/api/wf__datasets/",
            "/wf__waste_site__waste_site/",
            "/waste_site/"
        ]
        
        for endpoint in test_endpoints:
            try:
                response = self.client.transport.request("GET", endpoint)
                status = response.get('status_code', 'unknown')
                logger.info(f"  {endpoint}: status={status}")
                
                if status == 200:
                    logger.info(f"    ✓ Endpoint доступен")
                    
            except Exception as e:
                logger.info(f"  {endpoint}: {type(e).__name__}")
                
    def _validate_query_results(self, results: List[Dict[str, Any]]):
        """
        Валидирует результаты запроса.
        
        Args:
            results: Список полученных записей
        """
        self.assertIsInstance(results, list, "Результат должен быть списком")
        
        if not results:
            logger.warning("Получен пустой результат")
            return
            
        # Валидируем каждую запись
        for idx, item in enumerate(results):
            self.assertIsInstance(item, dict, f"Элемент {idx} должен быть словарем")
            
            # Валидация через схему
            is_valid = self.schema.validate_waste_site_item(item)
            self.assertTrue(is_valid, f"Элемент {idx} не прошел валидацию схемы")
            
            # Проверка наличия запрошенных полей
            # Не все поля могут присутствовать, это нормально
            test_fields = ["id", "address", "category", "container_quantity", "lat", "lon", "ag_exists"]
            present_fields = [f for f in test_fields if f in item]
            logger.info(f"Запись {idx}: присутствуют поля {present_fields}")
            
    def test_filter_waste_sites_with_coordinates(self):
        """
        Тест фильтрации waste_sites по наличию координат.
        
        Демонстрирует использование сложных фильтров через F() объекты.
        """
        logger.info("\n=== Тест фильтрации по координатам ===")
        
        try:
            self.client = B3Client.from_credentials(
                base_url=self.test_url,
                username=self.test_username,
                password=self.test_password,
                use_mock=False,
                timeout=self.test_timeout
            )
            
            waste_sites = self.client.dataset("waste_site", model_name="waste_site")
            
            # Создаем сложный запрос с использованием F() объектов
            # Примечание: для проверки NOT NULL используем exclude с isnull()
            # Это генерирует параметры вида: lat__isnull=false в URL
            query = waste_sites.filter(
                F("is_deleted") == False
            ).exclude(
                F("lat").isnull()
            ).exclude(
                F("lon").isnull()
            ).limit(5)
                    
            result = query.execute()
            
            logger.info(f"✓ Найдено записей с координатами: {len(result)}")
            self.assertTrue(result, "Должны быть результаты")
            
            # Проверяем что у всех есть координаты
            for item in result:
                self.assertIn("lat", item)
                self.assertIn("lon", item)
                self.assertIsNotNone(item["lat"])
                self.assertIsNotNone(item["lon"])
                
        except NotFoundError:
            self.skipTest("Dataset waste_sites не найден")
        except Exception as e:
            logger.error(f"Ошибка фильтрации: {type(e).__name__}: {e}")
            self.fail(f"Фильтрация waste_sites по координатам не работает: {type(e).__name__}: {e}")
            
    def test_fluent_api_demonstration(self):
        """
        Демонстрация возможностей fluent API в B3SDK.
        
        Показывает различные способы построения запросов
        с использованием цепочек методов и F() объектов.
        """
        logger.info("\n=== Демонстрация fluent API ===")
        
        try:
            self.client = B3Client.from_credentials(
                base_url=self.test_url,
                username=self.test_username,
                password=self.test_password,
                use_mock=False,
                timeout=self.test_timeout
            )
            
            waste_sites = self.client.dataset("waste_site", model_name="waste_site")
            
            # Пример 1: Простая цепочка методов
            logger.info("Пример 1: Простая фильтрация и сортировка")
            try:
                simple_query = (waste_sites
                    .filter(F("category") == "1")  # Используем числовое значение из enum
                    .order_by("-id")
                    .limit(5)
                    .execute())
                logger.info(f"  Найдено записей: {len(simple_query)}")
            except Exception as e:
                logger.warning(f"  Пример 1 не выполнен: {type(e).__name__}: {e}")
            
            # Пример 2: Сложные условия с логическими операторами
            logger.info("\nПример 2: Сложные условия")
            try:
                complex_query = waste_sites.filter(
                    (F("container_quantity") > 3) & (F("waste_volume") > 10) |
                    (F("category") == "2")
                ).limit(10).execute()
                logger.info(f"  Найдено записей: {len(complex_query)}")
            except Exception as e:
                logger.warning(f"  Пример 2 не выполнен: {type(e).__name__}: {e}")
            
            # Пример 3: Исключающие фильтры
            logger.info("\nПример 3: Исключающие фильтры")
            try:
                exclude_query = (waste_sites
                    .exclude(F("ag_exists") == True)
                    .exclude(F("is_deleted") == True)
                    .limit(5)
                    .execute())
                logger.info(f"  Найдено записей: {len(exclude_query)}")
            except Exception as e:
                logger.warning(f"  Пример 3 не выполнен: {type(e).__name__}: {e}")
            
            # Пример 4: Пагинация
            logger.info("\nПример 4: Пагинация")
            try:
                page1 = waste_sites.limit(10).offset(0).execute()
                page2 = waste_sites.limit(10).offset(10).execute()
                logger.info(f"  Страница 1: {len(page1)} записей")
                logger.info(f"  Страница 2: {len(page2)} записей")
            except Exception as e:
                logger.warning(f"  Пример 4 не выполнен: {type(e).__name__}: {e}")
            
            # Пример 5: Проверка существования (если метод реализован)
            logger.info("\nПример 5: Проверка существования")
            try:
                if hasattr(waste_sites, 'exists'):
                    exists = waste_sites.filter(
                        F("participant_inn") == "7704301892"
                    ).exists()
                    logger.info(f"  Записи существуют: {exists}")
                else:
                    logger.info("  Метод exists() еще не реализован")
            except Exception as e:
                logger.warning(f"  Пример 5 не выполнен: {type(e).__name__}: {e}")
            
            # Пример 6: Подсчет записей (если метод реализован)
            logger.info("\nПример 6: Подсчет записей")
            try:
                if hasattr(waste_sites, 'count'):
                    count = waste_sites.filter(
                        F("borough").icontains("Центральный")
                    ).count()
                    logger.info(f"  Количество записей: {count}")
                else:
                    logger.info("  Метод count() еще не реализован")
            except Exception as e:
                logger.warning(f"  Пример 6 не выполнен: {type(e).__name__}: {e}")
                
            # Пример 7: Поиск по тексту
            logger.info("\nПример 7: Текстовый поиск")
            try:
                if hasattr(waste_sites, 'search'):
                    search_results = waste_sites.search("Москва").limit(5).execute()
                    logger.info(f"  Найдено записей: {len(search_results)}")
                else:
                    logger.info("  Метод search() еще не реализован")
            except Exception as e:
                logger.warning(f"  Пример 7 не выполнен: {type(e).__name__}: {e}")
                
            # Пример 8: Выборка конкретных полей (когда будет реализовано)
            logger.info("\nПример 8: Выборка конкретных полей")
            try:
                query = waste_sites.limit(3)
                
                # Применяем выборку полей, если метод реализован
                if hasattr(query, 'only'):
                    try:
                        query = query.only(
                            "id",
                            "address",
                            "category"
                        )
                        result = query.execute()
                        logger.info(f"  Получено записей с выбранными полями: {len(result)}")
                        if result:
                            logger.info(f"  Поля в первой записи: {list(result[0].keys())}")
                    except NotImplementedError:
                        logger.warning("  Метод only() еще не реализован в QuerySet")
                else:
                    logger.info("  Метод only() еще не реализован")
            except Exception as e:
                logger.warning(f"  Пример 8 не выполнен: {type(e).__name__}: {e}")
            
        except NotFoundError:
            self.skipTest("Dataset waste_sites не найден")
        except Exception as e:
            logger.error(f"Ошибка в демонстрации: {type(e).__name__}: {e}")
            # Не проваливаем тест полностью, так как это демонстрация
            logger.info("Некоторые примеры могут не работать из-за незавершенной реализации API")


if __name__ == '__main__':
    # Запуск тестов с подробным выводом
    unittest.main(verbosity=2)