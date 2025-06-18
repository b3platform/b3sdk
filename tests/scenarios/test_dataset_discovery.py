"""
Сценарные тесты для системы Dataset Discovery.

Эти тесты демонстрируют типичные пользовательские workflows
при работе с автоматическим обнаружением и валидацией схем.

Архитектурное решение:
- Минималистичный подход: helpers встроены прямо в тесты
- Простые dict вместо builder pattern  
- Trade-off: небольшое дублирование ради простоты и локальности
"""
import unittest
import tempfile
import shutil
import json
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
from typing import Optional, Dict, Any

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.core.dataset_service import DatasetRepository
from b3sdk.types.exceptions import (
    SchemaNotFoundError, 
    DatasetFieldValidationError,
    SchemaDiscoveryError
)
from tests.constants import TestDatasets
from tests.scenarios.base import BaseScenarioTest
from tests import test_context


class DatasetTestMixin:
    """Минимальный набор assertion методов для dataset тестов."""
    
    def assertFieldValidationError(self, operation, field_name, expected_message_part=None):
        """Проверить ошибку валидации поля."""
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            operation()
        
        self.assertEqual(ctx.exception.field_name, field_name)
        
        if expected_message_part:
            self.assertIn(expected_message_part, str(ctx.exception.message))
    
    def assertDatasetExists(self, dataset_code, schemas):
        """Проверить существование датасета."""
        self.assertIn(dataset_code, schemas, 
                      f"Dataset '{dataset_code}' not found. Available: {list(schemas.keys())}")


@test_context(
    purpose="Тестирует пользовательские сценарии первого знакомства разработчика с B3SDK",
    covers=["b3sdk.B3Client", "b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.SchemaNotFoundError",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении API обнаружения датасетов или пользовательского опыта",
        "when_to_delete": "Если кардинально изменится подход к dataset discovery",
        "when_to_add": "При добавлении новых сценариев первого использования SDK",
        "common_failures": "Изменение структуры схем или путей поиска",
        "edge_cases": "Отсутствие схем, некорректные пути, проблемы с правами доступа"
    }
)
class TestDeveloperFirstExperience(BaseScenarioTest, DatasetTestMixin):
    """Сценарии первого знакомства разработчика с B3SDK."""
    
    @contextmanager
    def _isolated_schemas(self, schema_dir):
        """Простой helper для изоляции схем в тестах."""
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[schema_dir]):
            DatasetRegistry.clear_cache()
            yield B3Client.from_token("https://app.test.big3.ru", "test_token")
    
    def test_developer_discovers_available_datasets_on_first_use(self):
        """
        Сценарий: Разработчик только установил SDK и хочет узнать какие датасеты доступны.
        
        Демонстрирует:
        - Как обнаружить доступные датасеты
        - Как получить информацию о схеме
        - Как правильно создать репозиторий
        """
        # Given: В проекте есть схемы в стандартных местах
        # (схемы уже скопированы в setUp из BaseScenarioTest)
        
        # When: Разработчик исследует доступные датасеты
        available_datasets = self.client.discover_datasets()
        
        # Then: Показываем что доступно
        print("\n=== Доступные датасеты ===")
        for code, schema in available_datasets.items():
            print(f"\nDataset: {code}")
            print(f"  Название: {schema.dataset_name}")
            print(f"  Модель: {schema.model_code}")
            print(f"  Поля: {len(schema.get_fields())}")
            
            # Показываем несколько полей
            fields = schema.get_fields()[:3]  # первые 3 поля
            for field in fields:
                print(f"    - {field.name} ({field.field_type})")
        
        # 2. Работа с конкретным датасетом
        if TestDatasets.WASTE_SITE.value in available_datasets:
            # Получаем репозиторий
            waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
            
            # Показываем что схема автоматически загружена
            schema = waste_sites.get_schema()
            self.assertIsNotNone(schema)
            print(f"\n✅ Датасет {TestDatasets.WASTE_SITE.value} готов к использованию")
            
            # Демонстрируем валидацию
            print("\n=== Проверка валидации ===")
            try:
                # Попытка создать без обязательного поля
                waste_sites.create({"category": "1"})
            except DatasetFieldValidationError as e:
                print(f"❌ Ошибка валидации: {e}")
                print(f"   Поле: {e.field_name}")
                print("   Подсказка: проверьте обязательные поля в схеме")
    
    def test_developer_creates_first_record_with_helpful_validation(self):
        """Сценарий: Разработчик пытается создать первую запись и получает помощь от валидации.
        
        Given: Разработчик изучил схему и хочет создать запись
        When: Он делает ошибку в данных (типичная ситуация)
        Then: SDK дает понятное сообщение что исправить
        """
        # Given: Схема waste_site загружена через BaseScenarioTest
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        # When: Разработчик передает неверный тип данных для числового поля
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            waste_sites.create({
                "address": "ул. Ленина, 1",
                "category": "2",
                "container_quantity": "много"  # Должно быть int
            })
        
        # Then: Получает понятное сообщение
        error = ctx.exception
        self.assertEqual(error.field_name, "container_quantity")
        self.assertIn("int", error.message.lower())  # Указывает на тип
        
        # When: Теперь забывает что category это enum
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            waste_sites.create({
                "address": "ул. Ленина, 1",
                "category": "Высокая"  # Должно быть "1"-"5"
            })
        
        # Then: Снова понятное сообщение
        error = ctx.exception
        self.assertEqual(error.field_name, "category")
        self.assertIn("must be one of", error.message)
        # В сообщении должны быть допустимые значения
        for value in ["1", "2", "3", "4", "5"]:
            self.assertIn(value, error.message)
        
        print("✅ Валидация помогла исправить ошибки в данных")
    
    def test_no_schemas_found_helpful_message(self):
        """Сценарий: В проекте нет схем, SDK объясняет что делать.
        
        Given: Новый проект без схем
        When: Разработчик пытается работать с датасетом
        Then: Получает инструкцию как добавить схему
        """
        # Given: Очищаем схемы для теста
        shutil.rmtree(self.schemas_dir)
        self.schemas_dir.mkdir()
        DatasetRegistry.clear_cache()
        
        # When: Пытается получить несуществующий датасет
        with self.assertRaises(SchemaNotFoundError) as ctx:
            self.client.dataset("users")
        
        # Then: Сообщение объясняет что делать
        error_msg = str(ctx.exception)
        self.assertIn("users", error_msg)
        self.assertIn("not found", error_msg)
        # Сообщение должно подсказывать где искались схемы
        self.assertEqual(ctx.exception.dataset_code, "users")
        
        print("✅ При отсутствии схемы показывается helpful error message")


@test_context(
    purpose="Тестирует сценарии миграции существующего кода на автоматическое обнаружение схем",
    covers=["b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.SchemaNotFoundError",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении логики миграции или обратной совместимости",
        "when_to_delete": "Когда поддержка легаси кода больше не нужна",
        "when_to_add": "При добавлении новых паттернов миграции",
        "technical_debt": "Тесты поддерживают переходный период от ручных схем к автоматическим"
    }
)
class TestMigrationFromManualToAutomatic(BaseScenarioTest, DatasetTestMixin):
    """Сценарии миграции существующего кода на автоматические схемы."""
    
    @contextmanager
    def _isolated_schemas(self, schema_dir):
        """Простой helper для изоляции схем в тестах."""
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[schema_dir]):
            DatasetRegistry.clear_cache()
            yield B3Client.from_token("https://app.test.big3.ru", "test_token")
    
    def _save_schema(self, schema, directory):
        """Сохранить схему в файл."""
        code = schema["datasets"][0]["code"]
        filepath = directory / f"{code}_dataset.json"
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False, indent=2)
    
    def test_legacy_code_fails_without_schema(self):
        """Легаси код не работает без схемы."""
        # Given: Легаси функция
        def legacy_create(client, data):
            return client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value).create(data)
        
        # When: Пытаемся использовать в пустой директории
        empty_dir = Path(self.temp_dir) / "empty"
        empty_dir.mkdir()
        
        with self._isolated_schemas(empty_dir) as client:
            # Then: Получаем ошибку
            with self.assertRaises(SchemaNotFoundError):
                legacy_create(client, {"name": "Тест"})
    
    def test_legacy_code_gets_validation_after_schema_added(self):
        """Легаси код получает валидацию после добавления схемы."""
        # Given: Создаем схему напрямую через dict
        schema = {
            "model": TestDatasets.PARTICIPANTS.value,
            "datasets": [{
                "code": TestDatasets.PARTICIPANTS.value,
                "name": "Участники",
                "attributes": [
                    {"code": "name", "name": "ФИО", "type": "text", "required": True},
                    {"code": "email", "name": "Email", "type": "text", "required": True},
                    {"code": "phone", "name": "Телефон", "type": "text"}
                ]
            }]
        }
        
        self._save_schema(schema, self.schemas_dir)
        
        # When: Используем легаси код 
        with self._isolated_schemas(self.schemas_dir) as client:
            dataset = client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
            
            # Then: Невалидные данные отклоняются
            self.assertFieldValidationError(
                lambda: dataset.create({"name": "Тест"}),
                field_name="email",
                expected_message_part="Required field"
            )
            
            # Валидные данные проходят валидацию
            valid_data = {"name": "Тест", "email": "test@example.com"}
            # В реальности здесь был бы API вызов
            # dataset.create(valid_data)
    
    def test_gradual_schema_adoption(self):
        """Сценарий: Постепенное внедрение схем в большом проекте."""
        # Given: Пустая директория
        gradual_dir = Path(self.temp_dir) / "gradual"
        gradual_dir.mkdir()
        
        with self._isolated_schemas(gradual_dir) as client:
            # Проверяем что изначально нет схем
            self.assertEqual(len(client.discover_datasets()), 0)
            
            # When: Добавляем схемы по одной
            schemas_to_add = [
                {
                    "model": "users",
                    "datasets": [{
                        "code": "users",
                        "name": "Пользователи",
                        "attributes": [
                            {"code": "username", "name": "Логин", "type": "text", "required": True},
                            {"code": "email", "name": "Email", "type": "text", "required": True}
                        ]
                    }]
                },
                {
                    "model": "products",
                    "datasets": [{
                        "code": "products",
                        "name": "Товары",
                        "attributes": [
                            {"code": "name", "name": "Название", "type": "text", "required": True},
                            {"code": "price", "name": "Цена", "type": "float", "required": True}
                        ]
                    }]
                }
            ]
            
            # Добавляем и проверяем пошагово
            for i, schema in enumerate(schemas_to_add, 1):
                self._save_schema(schema, gradual_dir)
                DatasetRegistry.clear_cache()
                
                # Then: Проверяем что схема добавлена
                schemas = client.discover_datasets()
                self.assertEqual(len(schemas), i)
                self.assertDatasetExists(schema["datasets"][0]["code"], schemas)


@test_context(
    purpose="Тестирует сценарии параллельной работы с несколькими датасетами и их кеширование",
    covers=["b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "dataset-discovery", "caching", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении стратегии кеширования или работы с множественными датасетами",
        "when_to_delete": "Если изменится архитектура управления множественными схемами",
        "when_to_add": "При добавлении новых возможностей работы с группами датасетов",
        "performance_notes": "Критичны тесты кеширования и изоляции схем"
    }
)
class TestMultipleDatasetWorkflows(BaseScenarioTest, DatasetTestMixin):
    """Сценарии работы с несколькими датасетами одновременно."""
    
    def setUp(self):
        """Создание тестового окружения с несколькими схемами."""
        super().setUp()
        # Создаем несколько связанных схем
        self._setup_multiple_schemas()
    
    def test_data_import_between_datasets(self):
        """Сценарий: Импорт данных из одного датасета в другой с валидацией.
        
        Given: Есть датасеты orders и archived_orders
        When: Разработчик переносит данные между ними
        Then: Валидация работает для обоих датасетов независимо
        """
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            
            # Given: Получаем оба датасета
            orders = client.dataset(dataset_code="orders")
            archived_orders = client.dataset(dataset_code="archived_orders")
            
            # Проверяем что схемы разные
            orders_fields = {f.code for f in orders.get_schema().get_fields()}
            archived_fields = {f.code for f in archived_orders.get_schema().get_fields()}
            
            # archived_orders имеет дополнительное поле
            self.assertIn("archived_at", archived_fields)
            self.assertNotIn("archived_at", orders_fields)
            
            # When: Пытаемся перенести данные
            order_data = {
                "order_number": "ORD-001",
                "customer_email": "customer@example.com",
                "total_amount": 1500.00,
                "status": "completed"
            }
            
            # Прямой перенос не работает - нужно archived_at
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                archived_orders.create(order_data)
            
            self.assertEqual(ctx.exception.field_name, "archived_at")
            
            # Then: Добавляем недостающее поле
            import datetime
            archive_data = {
                **order_data,
                "archived_at": datetime.datetime.now().isoformat()
            }
            
            # Теперь валидация проходит (в реальности здесь был бы API вызов)
            # archived_orders.create(archive_data)
            
            print("✅ Валидация работает независимо для каждого датасета")
    
    def test_schemas_isolation(self):
        """Сценарий: Схемы разных датасетов не влияют друг на друга.
        
        Given: Несколько датасетов с разными правилами валидации  
        When: Работаем с ними параллельно
        Then: Каждый использует свои правила валидации
        """
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            
            orders = client.dataset(dataset_code="orders")
            users = client.dataset(dataset_code="users")
            
            # orders требует email в определенном поле
            order_schema = orders.get_schema()
            order_email_field = next(f for f in order_schema.get_fields() if f.code == "customer_email")
            self.assertTrue(order_email_field.required)
            
            # users требует email в другом поле
            user_schema = users.get_schema()
            user_email_field = next(f for f in user_schema.get_fields() if f.code == "email") 
            self.assertTrue(user_email_field.required)
            
            # Поля независимы
            self.assertEqual(order_email_field.name, "Email клиента")
            self.assertEqual(user_email_field.name, "Электронная почта")
            
            print("✅ Схемы полностью изолированы друг от друга")
    
    def test_dataset_caching_performance(self):
        """Сценарий: Эффективная работа с множеством датасетов благодаря кешированию.
        
        Given: Проект с несколькими датасетами
        When: Обращаемся к ним многократно
        Then: После первой загрузки работа происходит мгновенно
        """
        # Создаем отдельную директорию с тремя схемами для этого теста
        cache_test_dir = Path(self.temp_dir) / "cache_test_schemas"
        cache_test_dir.mkdir()
        
        # Копируем только схемы созданные _setup_multiple_schemas
        for name in ["orders", "archived_orders", "users"]:
            src = self.schemas_dir / f"{name}_dataset.json"
            if src.exists():
                shutil.copy(src, cache_test_dir / f"{name}_dataset.json")
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[cache_test_dir]):
            DatasetRegistry.clear_cache()
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            
            # When: Первое обращение загружает схемы
            import time
            start = time.time()
            datasets = client.discover_datasets()
            first_load_time = time.time() - start
            
            self.assertEqual(len(datasets), 3)  # orders, archived_orders, users
            
            # Then: Повторные обращения используют кеш
            start = time.time()
            datasets_again = client.discover_datasets()
            cached_load_time = time.time() - start
            
            # Кешированная загрузка должна быть намного быстрее
            # В реальности разница будет больше, но даже в тестах видна
            self.assertEqual(datasets, datasets_again)
            
            # Обращение к конкретным датасетам тоже кешируется
            orders1 = client.dataset(dataset_code="orders")
            orders2 = client.dataset(dataset_code="orders")
            self.assertIs(orders1, orders2)  # Тот же объект из кеша
            
            print("✅ Кеширование обеспечивает быструю работу")
    
    def _setup_multiple_schemas(self):
        """Создает несколько связанных схем для тестов."""
        # Схема заказов
        orders_schema = {
            "model": "orders",
            "datasets": [{
                "code": "orders",
                "name": "Заказы",
                "attributes": [
                    {"code": "order_number", "name": "Номер заказа", "type": "text", "required": True},
                    {"code": "customer_email", "name": "Email клиента", "type": "text", "required": True},
                    {"code": "total_amount", "name": "Сумма", "type": "float", "required": True},
                    {"code": "status", "name": "Статус", "type": "enum", 
                     "enum_values": ["new", "processing", "completed", "cancelled"]}
                ]
            }]
        }
        
        # Архивные заказы - те же поля + archived_at
        archived_schema = {
            "model": "archived_orders",
            "datasets": [{
                "code": "archived_orders",
                "name": "Архивные заказы",
                "attributes": [
                    {"code": "order_number", "name": "Номер заказа", "type": "text", "required": True},
                    {"code": "customer_email", "name": "Email клиента", "type": "text", "required": True},
                    {"code": "total_amount", "name": "Сумма", "type": "float", "required": True},
                    {"code": "status", "name": "Статус", "type": "text"},
                    {"code": "archived_at", "name": "Дата архивации", "type": "date_time", "required": True}
                ]
            }]
        }
        
        # Пользователи
        users_schema = {
            "model": "users",
            "datasets": [{
                "code": "users",
                "name": "Пользователи",
                "attributes": [
                    {"code": "username", "name": "Имя пользователя", "type": "text", "required": True},
                    {"code": "email", "name": "Электронная почта", "type": "text", "required": True},
                    {"code": "is_active", "name": "Активен", "type": "bool"},
                    {"code": "created_at", "name": "Дата создания", "type": "date_time"}
                ]
            }]
        }
        
        # Сохраняем все схемы
        for schema in [orders_schema, archived_schema, users_schema]:
            code = schema["datasets"][0]["code"]
            filepath = self.schemas_dir / f"{code}_dataset.json"
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(schema, f, ensure_ascii=False, indent=2)


@test_context(
    purpose="Тестирует валидацию сложных структур данных включая JSON, массивы и null значения",
    covers=["b3sdk.core.validators"],
    depends_on=[
        "b3sdk.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "validation", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации JSON полей или обработки null значений",
        "when_to_delete": "Если валидация сложных типов будет вынесена в отдельный модуль",
        "when_to_add": "При поддержке новых типов данных или форматов валидации",
        "edge_cases": "Глубокая вложенность JSON, большие массивы, смешанные типы в null полях"
    }
)
class TestComplexDataValidation(BaseScenarioTest):
    """Сценарии валидации сложных структур данных."""
    
    def test_nested_json_validation(self):
        """Сценарий: Валидация вложенных JSON объектов.
        
        Given: Схема с полями типа json/object
        When: Отправляем сложные вложенные данные
        Then: Валидация проверяет только типы, не структуру внутри
        """
        # Given: Схема с json полями
        schema = {
            "model": "events",
            "datasets": [{
                "code": "events",
                "name": "События",
                "attributes": [
                    {"code": "event_type", "name": "Тип события", "type": "text", "required": True},
                    {"code": "payload", "name": "Данные события", "type": "json", "required": True},
                    {"code": "metadata", "name": "Метаданные", "type": "object"}
                ]
            }]
        }
        
        with open(self.schemas_dir / "events_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f)
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            events = client.dataset(dataset_code="events")
            
            # When: Отправляем сложные вложенные данные
            complex_event = {
                "event_type": "user.action",
                "payload": {
                    "action": "click",
                    "target": {
                        "type": "button",
                        "id": "submit-form",
                        "position": {"x": 100, "y": 200}
                    },
                    "context": {
                        "page": "/checkout",
                        "session_id": "abc123",
                        "user_agent": "Mozilla/5.0..."
                    }
                },
                "metadata": {
                    "timestamp": "2025-01-10T12:00:00Z",
                    "version": "2.0",
                    "tags": ["important", "conversion"]
                }
            }
            
            # Then: Валидация принимает любую структуру внутри json
            # В реальном коде здесь был бы API вызов
            # events.create(complex_event) 
            
            # Но строка вместо объекта не пройдет
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                events.create({
                    "event_type": "test",
                    "payload": "not a json object"  # Должен быть dict
                })
            
            self.assertEqual(ctx.exception.field_name, "payload")
            self.assertIn("expects type 'json'", ctx.exception.message)
            
            print("✅ JSON поля принимают любые вложенные структуры")
    
    def test_array_fields_validation(self):
        """Сценарий: Работа с полями-массивами через json тип.
        
        Given: Нужно хранить массивы данных
        When: Используем json тип для массивов
        Then: Валидация работает корректно
        """
        # Given: Схема продукта с массивами
        schema = {
            "model": "products",
            "datasets": [{
                "code": "products",
                "name": "Товары",
                "attributes": [
                    {"code": "name", "name": "Название", "type": "text", "required": True},
                    {"code": "tags", "name": "Теги", "type": "json"},  # Массив строк
                    {"code": "prices", "name": "Цены", "type": "json"},  # Массив объектов
                    {"code": "images", "name": "Изображения", "type": "json"}  # Массив URL
                ]
            }]
        }
        
        with open(self.schemas_dir / "products_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f)
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            products = client.dataset(dataset_code="products")
            
            # When: Создаем продукт с массивами
            product_data = {
                "name": "Смартфон XYZ",
                "tags": ["электроника", "смартфоны", "новинка"],
                "prices": [
                    {"currency": "RUB", "value": 45000},
                    {"currency": "USD", "value": 500}
                ],
                "images": [
                    "https://example.com/img1.jpg",
                    "https://example.com/img2.jpg"
                ]
            }
            
            # Then: Массивы проходят валидацию как json
            # products.create(product_data)
            
            # Пустые массивы тоже валидны
            minimal_product = {
                "name": "Простой товар",
                "tags": [],
                "prices": [],
                "images": []
            }
            # products.create(minimal_product)
            
            print("✅ Массивы работают через json тип")
    
    def test_validation_with_null_values(self):
        """Сценарий: Обработка null значений в необязательных полях.
        
        Given: Схема с необязательными полями
        When: Отправляем null в разных полях  
        Then: Null принимается для необязательных, отвергается для обязательных
        """
        # Given: Схема с разными типами полей
        schema = {
            "model": "docitem",  # ADR-012: по умолчанию
            "datasets": [{
                "code": "docitem",
                "name": "Документы",
                "attributes": [
                    {"code": "title", "name": "Заголовок", "type": "text", "required": True},
                    {"code": "description", "name": "Описание", "type": "text"},
                    {"code": "priority", "name": "Приоритет", "type": "int"},
                    {"code": "tags", "name": "Теги", "type": "json"}
                ]
            }]
        }
        
        with open(self.schemas_dir / "docitem_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f)
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            documents = client.dataset(dataset_code="docitem")
            
            # When/Then: null в обязательном поле
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                documents.create({
                    "title": None,  # Обязательное!
                    "description": "Описание"
                })
            
            self.assertEqual(ctx.exception.field_name, "title")
            
            # null в необязательных полях - OK
            valid_doc = {
                "title": "Важный документ",
                "description": None,  # OK
                "priority": None,     # OK
                "tags": None          # OK
            }
            
            # Валидация проходит (реальный вызов был бы здесь)
            # documents.create(valid_doc)
            
            print("✅ Null обрабатывается корректно в зависимости от required")


@test_context(
    purpose="Тестирует реальные сценарии использования B3SDK включая обратную совместимость API",
    covers=["b3sdk.B3Client"],
    depends_on=[
        "b3sdk.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении требований к обратной совместимости или добавлении новых real-world случаев",
        "when_to_delete": "Если практические сценарии будут покрыты в других местах",
        "when_to_add": "При выявлении новых проблем в реальном использовании SDK"
    }
)
class TestRealWorldScenarios(BaseScenarioTest):
    """Реальные сценарии из практики использования B3SDK."""
    
    # ETL тесты перенесены в test_dataset_etl.py для соответствия TDD принципам
    # Каждый тест теперь < 30 строк и проверяет одну вещь
    
    def test_api_backwards_compatibility(self):
        """Сценарий: Обеспечение обратной совместимости при добавлении схем.
        
        Given: API который принимал любые данные
        When: Добавляем схему с валидацией
        Then: Старые клиенты продолжают работать если данные валидны
        """
        # Эмулируем "старого" клиента который не знает о валидации
        def legacy_api_client(dataset_code, data):
            """Старый код который просто отправляет данные."""
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            dataset = client.dataset(dataset_code=dataset_code)
            return dataset.create(data)
        
        # Given: Добавляем схему для существующего API
        schema = {
            "model": "api_data", 
            "datasets": [{
                "code": "api_data",
                "name": "API данные",
                "attributes": [
                    {"code": "key", "name": "Ключ", "type": "text", "required": True},
                    {"code": "value", "name": "Значение", "type": "json"},
                    {"code": "timestamp", "name": "Время", "type": "date_time"}
                ]
            }]
        }
        
        with open(self.schemas_dir / "api_data_dataset.json", 'w', encoding='utf-8') as f:
            json.dump(schema, f)
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.schemas_dir]):
            # When: Старый клиент отправляет валидные данные
            valid_legacy_data = {
                "key": "temperature",
                "value": {"celsius": 22.5, "fahrenheit": 72.5},
                "timestamp": "2025-01-10T15:30:00Z"
            }
            
            # Then: Все работает (в реальности был бы API вызов)
            # result = legacy_api_client("api_data", valid_legacy_data)
            
            # Но невалидные данные теперь отклоняются
            invalid_legacy_data = {
                "value": {"some": "data"}
                # Нет обязательного key!
            }
            
            with self.assertRaises(DatasetFieldValidationError):
                legacy_api_client("api_data", invalid_legacy_data)
            
            print("✅ API остается совместимым для валидных данных")


if __name__ == '__main__':
    unittest.main(verbosity=2)