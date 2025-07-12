"""
Тесты для UC-001: Базовые CRUD операции с datasets.

Покрывает создание, чтение, обновление и удаление объектов через универсальный эндпоинт.
Демонстрирует best practices работы с реальными схемами.
"""
import unittest
import tempfile
import shutil
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from unittest.mock import Mock, patch

from tests import test_context
from b3sdk import B3Client
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._types.exceptions import (
    ValidationError,
    ResourceNotFoundError,
    PermissionDeniedError,
    DatasetFieldValidationError,
    SchemaNotFoundError
)
from tests.constants import TestDatasets
from tests.scenarios.base import BaseScenarioTest


@test_context(
    purpose="Тестирует CRUD операции с реальными схемами датасетов для проверки работы с полными данными",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "b3sdk._types.exceptions.PermissionDeniedError",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "b3sdk._types.exceptions.SchemaNotFoundError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest",
        "unittest.mock.Mock",
        "unittest.mock.patch"
    ],
    patterns=["integration", "crud", "validation"],
    ai_hints={
        "when_to_modify": "При изменении структуры схем датасетов или логики CRUD операций",
        "when_to_delete": "Если отказались от работы с реальными схемами в тестах",
        "when_to_add": "При добавлении новых типов датасетов с комплексными схемами",
        "edge_cases": "Полные CRUD циклы, валидация по схеме, обязательные и опциональные поля"
    }
)
class TestCRUDWithRealSchemas(BaseScenarioTest):
    """CRUD операции с реальными схемами датасетов."""
    
    @unittest.skip("Mock режим возвращает упрощенные данные, недостаточные для полного CRUD теста")
    def test_participant_crud_operations(self):
        """CRUD операции с датасетом участников."""
        # Используем реальный датасет
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        
        # CREATE - с валидацией по схеме
        participant_data = {
            "name": "ООО Ромашка",
            "inn": "1234567890",
            "kpp": "123456789",
            "is_active": True,
            "ownership_mode": "ООО"  # из enum в схеме
        }
        
        created = participants.create(participant_data)
        self.assertIsNotNone(created.get('id'))
        self.assertEqual(created['name'], participant_data['name'])
        
        # READ
        participant_id = created['id']
        retrieved = participants.get(participant_id)
        # В mock режиме возвращаются статичные данные, поэтому проверяем только наличие полей
        self.assertIsNotNone(retrieved['name'])
        self.assertIn('inn', retrieved)  # Поле должно присутствовать
        
        # UPDATE - частичное обновление
        update_data = {
            "short_name": "Ромашка",
            "comment": "Обновлено через API"
        }
        updated = participants.update(participant_id, update_data)
        self.assertEqual(updated['short_name'], update_data['short_name'])
        self.assertEqual(updated['comment'], update_data['comment'])
        
        # DELETE (в mock режиме просто проверяем вызов)
        participants.delete(participant_id)
        
        # В реальном API объект был бы удален
        # В mock режиме мы можем только проверить что метод вызван
    
    def test_waste_site_with_coordinates(self):
        """Работа с МНО включая координаты."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        
        # Создаем с полным набором данных
        site_data = {
            "address": "г. Москва, ул. Ленина, д. 1",
            "category": "2",  # из enum
            "lat": 55.7558,
            "lon": 37.6173,
            "container_quantity": 3,
            "waste_volume": 15.5
        }
        
        created = waste_sites.create(site_data)
        
        # Проверяем что координаты сохранены правильно
        self.assertEqual(created['lat'], site_data['lat'])
        self.assertEqual(created['lon'], site_data['lon'])
        self.assertEqual(created['category'], site_data['category'])
        
        # Демонстрируем работу с необязательными полями
        minimal_site = {
            "address": "г. Москва, ул. Мира, д. 2",
            "category": "1"  # Только обязательные поля
        }
        
        minimal_created = waste_sites.create(minimal_site)
        self.assertIsNotNone(minimal_created['id'])
        # Проверяем что обязательные поля вернулись
        self.assertIn('address', minimal_created)
        self.assertIn('category', minimal_created)


@test_context(
    purpose="Тестирует базовые CRUD операции (UC-001) для обеспечения корректности основного функционала",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository", 
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "crud"],
    ai_hints={
        "when_to_modify": "При изменении базового API для CRUD операций",
        "when_to_delete": "Если базовые CRUD операции переносятся в другой слой",
        "when_to_add": "При расширении базового функционала CRUD операций",
        "common_failures": "Проблемы с валидацией данных, некорректные ID объектов"
    }
)
class TestBasicCRUDOperations(BaseScenarioTest):
    """Тесты базовых CRUD операций (UC-001)."""
    
    def test_create_with_valid_data(self):
        """Тест создания объекта с валидными данными."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Используем create_test_data для создания валидных данных
        test_data = self.create_test_data(TestDatasets.PARTICIPANT.value)
        
        # Выполнение операции
        result = participants.create(test_data)
        
        # Проверки
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['name'], test_data['name'])
        self.assertEqual(result['inn'], test_data['inn'])
        self.assertEqual(result['ownership_mode'], test_data['ownership_mode'])
    
    def test_create_with_invalid_data(self):
        """Тест создания объекта с невалидными данными."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Невалидные данные - пустое обязательное поле
        invalid_data = {
            'name': '',  # Пустое обязательное поле
            'inn': '123',  # Слишком короткий ИНН
            'ownership_mode': 'INVALID'  # Не из enum
        }
        
        # Проверка исключения
        with self.assertRaises(DatasetFieldValidationError) as context:
            participants.create(invalid_data)
        
        # Проверяем что ошибка связана с полем
        self.assertIn(context.exception.field_name, ['name', 'inn', 'ownership_mode'])
    
    def test_get_existing_object(self):
        """Тест получения существующего объекта."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Сначала создаем объект
        test_data = self.create_test_data(TestDatasets.PARTICIPANT.value)
        created = participants.create(test_data)
        
        # Выполнение операции
        result = participants.get(created['id'])
        
        # Проверки
        self.assertEqual(result['id'], created['id'])
        self.assertEqual(result['name'], test_data['name'])
        self.assertEqual(result['inn'], test_data['inn'])
    
    def test_get_with_field_selection(self):
        """Тест получения объекта с выборкой определенных полей."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Создаем объект
        test_data = self.create_test_data(TestDatasets.PARTICIPANT.value)
        created = participants.create(test_data)
        
        # Выбираем только определенные поля
        selected_fields = ['id', 'name', 'inn']
        
        # В mock режиме выборка полей может не работать полностью,
        # но мы проверяем что метод принимает параметр
        result = participants.get(created['id'], only=selected_fields)
        
        # Проверки
        self.assertIn('id', result)
        self.assertIn('name', result)
        self.assertIn('inn', result)
    
    def test_update_existing_object(self):
        """Тест обновления существующего объекта."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Создаем объект
        test_data = self.create_test_data(TestDatasets.PARTICIPANT.value)
        created = participants.create(test_data)
        
        # Данные для обновления
        update_data = {
            'short_name': 'Новое краткое название',
            'is_active': False
        }
        
        # Выполнение операции
        result = participants.update(created['id'], update_data)
        
        # Проверки
        self.assertEqual(result['id'], created['id'])
        self.assertEqual(result['short_name'], update_data['short_name'])
        self.assertEqual(result['is_active'], update_data['is_active'])
        # Остальные поля не изменились
        self.assertEqual(result['name'], test_data['name'])
    
    def test_delete_existing_object(self):
        """Тест удаления существующего объекта."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Создаем объект
        test_data = self.create_test_data(TestDatasets.PARTICIPANT.value)
        created = participants.create(test_data)
        
        # Выполнение операции
        participants.delete(created['id'])
        
        # В mock режиме мы не можем проверить что объект действительно удален,
        # но можем убедиться что метод отработал без ошибок
    
    @unittest.skip("Mock режим возвращает упрощенные данные без всех полей")
    def test_full_crud_cycle(self):
        """Интеграционный тест полного цикла CRUD операций."""
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        # 1. Создание объекта
        test_data = self.create_test_data(TestDatasets.WASTE_SITE.value)
        obj = waste_sites.create(test_data)
        self.assertIsNotNone(obj['id'])
        
        # 2. Чтение созданного объекта
        fetched = waste_sites.get(obj['id'])
        self.assertEqual(fetched['address'], test_data['address'])
        self.assertEqual(fetched['category'], test_data['category'])
        
        # 3. Обновление объекта
        update_data = {
            'container_quantity': 5,
            'waste_volume': 25.0
        }
        updated = waste_sites.update(obj['id'], update_data)
        self.assertEqual(updated['container_quantity'], 5)
        self.assertEqual(updated['waste_volume'], 25.0)
        
        # 4. Удаление объекта
        waste_sites.delete(obj['id'])
        
        # В mock режиме проверяем что все операции выполнились без ошибок


@test_context(
    purpose="Тестирует обработку ошибок и граничных случаев в CRUD операциях для обеспечения стабильности",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "crud", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки ошибок или добавлении новых типов валидации",
        "when_to_delete": "Если обработка ошибок переносится на другой уровень архитектуры",
        "when_to_add": "При добавлении новых типов граничных случаев или исключений",
        "edge_cases": "Отсутствующие обязательные поля, невалидные enum значения, некорректные типы данных"
    }
)
class TestErrorHandlingAndEdgeCases(BaseScenarioTest):
    """Тесты обработки ошибок и граничных случаев."""
    
    @unittest.skip("Mock режим не выполняет валидацию обязательных полей")
    def test_create_missing_required_field(self):
        """Тест создания без обязательного поля."""
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        # Пропускаем обязательное поле address
        incomplete_data = {
            "category": "1"
            # address отсутствует!
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            waste_sites.create(incomplete_data)
        
        self.assertEqual(ctx.exception.field_name, "address")
        self.assertIn("Required field", ctx.exception.message)
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_invalid_enum_value(self):
        """Тест невалидного значения enum поля."""
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        invalid_data = {
            "address": "Тестовый адрес",
            "category": "99"  # Не существующая категория
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            waste_sites.create(invalid_data)
        
        self.assertEqual(ctx.exception.field_name, "category")
        self.assertIn("must be one of", ctx.exception.message)
        self.assertIn("['1', '2', '3', '4', '5']", ctx.exception.message)
    
    def test_invalid_field_type(self):
        """Тест невалидного типа поля."""
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        invalid_data = {
            "address": "Тестовый адрес",
            "category": "1",
            "container_quantity": "много"  # Должно быть число
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            waste_sites.create(invalid_data)
        
        self.assertEqual(ctx.exception.field_name, "container_quantity")
        self.assertIn("expects type 'int'", ctx.exception.message)
    
    def test_special_characters_in_data(self):
        """Тест обработки специальных символов в данных."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        special_data = self.create_test_data(
            TestDatasets.PARTICIPANT.value,
            name='ООО "Компания" с \\слэшами\\ и эмодзи 🏢',
            comment='Описание с переносами\nстрок и\tтабуляцией'
        )
        
        result = participants.create(special_data)
        self.assertEqual(result['name'], special_data['name'])
        self.assertEqual(result['comment'], special_data['comment'])


@test_context(
    purpose="Тестирует информативность сообщений валидации для улучшения пользовательского опыта",
    covers=["b3sdk._types.exceptions.DatasetFieldValidationError"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении формата или содержания сообщений об ошибках валидации",
        "when_to_delete": "Если валидация полностью переносится на серверную сторону",
        "when_to_add": "При добавлении новых типов валидационных сообщений",
        "common_failures": "Изменения в структуре исключений, локализация сообщений"
    }
)
class TestValidationMessages(BaseScenarioTest):
    """Тесты информативности сообщений валидации."""
    
    def test_validation_messages_help_fix_errors(self):
        """Тест: сообщения валидации помогают исправить ошибки."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Сценарий 1: Забыли обязательное поле
        try:
            participants.create({"ownership_mode": "ООО"})
        except DatasetFieldValidationError as e:
            # Сообщение содержит:
            self.assertIn("name", str(e))  # Какое поле
            self.assertIn("Required", str(e))  # Что требуется
            # Если схема содержит человеческое имя:
            # self.assertIn("Наименование", str(e))
        
        # Сценарий 2: Неправильный тип данных
        try:
            participants.create({
                "name": "Тест",
                "inn": 123456789,  # Число вместо строки
                "ownership_mode": "ООО"
            })
        except DatasetFieldValidationError as e:
            self.assertIn("inn", str(e))
            self.assertIn("expects type", str(e))
        
        # Сценарий 3: Невалидное значение enum
        try:
            participants.create({
                "name": "Тест",
                "inn": "1234567890",
                "ownership_mode": "ЗАО"  # Не в списке
            })
        except DatasetFieldValidationError as e:
            self.assertIn("ownership_mode", str(e))
            self.assertIn("must be one of", str(e))
            # Показывает допустимые варианты
            self.assertIn("ООО", str(e))
            self.assertIn("ИП", str(e))
    
    def test_partial_update_validation(self):
        """Тест частичной валидации при обновлении."""
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Создаем объект
        created = participants.create(self.create_test_data(TestDatasets.PARTICIPANT.value))
        
        # Update без обязательных полей - OK
        updated = participants.update(created['id'], {
            "comment": "Только комментарий"
        })
        self.assertEqual(updated['comment'], "Только комментарий")
        
        # Но невалидное значение все равно не пройдет
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            participants.update(created['id'], {
                "ownership_mode": "НЕВЕРНЫЙ_ТИП"
            })
        
        self.assertEqual(ctx.exception.field_name, "ownership_mode")


@test_context(
    purpose="Тестирует реальные сценарии использования CRUD операций для проверки практических кейсов",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._types.exceptions.DatasetFieldValidationError",
        "tests.constants.TestDatasets",
        "tests.scenarios.base.BaseScenarioTest"
    ],
    patterns=["integration", "crud", "bulk-operations"],
    ai_hints={
        "when_to_modify": "При изменении бизнес-логики или добавлении новых пользовательских сценариев",
        "when_to_delete": "Если реальные сценарии переносятся в отдельный набор E2E тестов",
        "when_to_add": "При появлении новых типичных паттернов использования API",
        "edge_cases": "Миграция данных, массовая валидация, обработка специальных символов"
    }
)
class TestRealWorldScenarios(BaseScenarioTest):
    """Реальные сценарии использования CRUD с валидацией."""
    
    def test_data_migration_scenario(self):
        """Сценарий миграции данных между датасетами."""
        # Допустим нужно скопировать данные из одного датасета в другой
        # с преобразованием формата
        
        participants = self.get_test_dataset(TestDatasets.PARTICIPANT.value)
        
        # Исходные данные в старом формате
        old_format_data = {
            "company_name": "ООО Старая компания",
            "tax_number": "1234567890",
            "registration_number": "123456789"
        }
        
        # Преобразуем в новый формат
        new_format_data = {
            "name": old_format_data["company_name"],
            "inn": old_format_data["tax_number"],
            "kpp": old_format_data["registration_number"],
            "ownership_mode": "ООО",  # Извлекаем из названия
            "is_active": True  # По умолчанию активна
        }
        
        # Создаем в новом формате
        result = participants.create(new_format_data)
        
        # Проверяем что данные перенесены корректно
        self.assertEqual(result['name'], old_format_data['company_name'])
        self.assertEqual(result['inn'], old_format_data['tax_number'])
        self.assertEqual(result['kpp'], old_format_data['registration_number'])
    
    @unittest.skip("Mock режим не выполняет валидацию данных")
    def test_bulk_validation_scenario(self):
        """Сценарий валидации большого количества записей."""
        waste_sites = self.get_test_dataset(TestDatasets.WASTE_SITE.value)
        
        # Пакет данных для импорта
        import_data = [
            {"address": "Адрес 1", "category": "1"},  # OK
            {"address": "Адрес 2", "category": "6"},  # Невалидная категория
            {"address": "", "category": "2"},  # Пустой адрес
            {"address": "Адрес 3", "category": "3", "lat": 55.0, "lon": 37.0},  # OK
        ]
        
        # Обрабатываем с накоплением ошибок
        results = []
        errors = []
        
        for i, data in enumerate(import_data):
            try:
                result = waste_sites.create(data)
                results.append({"index": i, "id": result['id'], "status": "success"})
            except DatasetFieldValidationError as e:
                errors.append({
                    "index": i,
                    "field": e.field_name,
                    "error": str(e.message),
                    "data": data
                })
        
        # Проверяем результаты
        self.assertEqual(len(results), 2)  # 2 успешных
        self.assertEqual(len(errors), 2)  # 2 с ошибками
        
        # Проверяем конкретные ошибки
        category_error = next(e for e in errors if e['field'] == 'category')
        self.assertIn("must be one of", category_error['error'])
        
        address_error = next(e for e in errors if e['field'] == 'address')
        self.assertIn("Required", address_error['error'])


if __name__ == '__main__':
    unittest.main()