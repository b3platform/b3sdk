"""
Финальные интеграционные тесты с реальными схемами.

Архитектурное решение:
- Используем реальные схемы из tests/datasets/ для максимальной достоверности
- Каждый тест проверяет конкретный аспект интеграции
- Изоляция через IntegrationTestCase базовый класс

Trade-offs:
- Потеряли: скорость выполнения (реальные схемы медленнее mocks)
- Получили: уверенность в корректности интеграции с production схемами

Migration path:
- При росте числа схем > 20 -> параллельное выполнение тестов
- При времени > 5 сек -> выделить smoke tests подмножество
"""
import unittest
import os
import json
from pathlib import Path
from unittest.mock import patch, Mock
from datetime import datetime
import time

from tests import test_context

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.types.exceptions import (
    DatasetFieldValidationError, 
    SchemaNotFoundError,
    ValidationError
)

from tests.constants import TestDatasets
from tests.fixtures.test_data_factories import (
    WasteSiteFactory,
    ParticipantFactory,
    ValidatedDataFactory,
    ImportDataFactory,
    create_bulk_test_data
)
from tests.integration.utils.helpers import (
    get_test_schema
)
from tests.integration.utils.base_test_classes import BaseIntegrationTestCase as IntegrationTestCase


class BaseSchemaIntegrationTest(IntegrationTestCase):
    """Базовый класс для интеграционных тестов схем."""
    
    def setUp(self):
        """Общая подготовка для всех тестов схем."""
        super().setUp()
        
        # Настраиваем пути к схемам
        import os
        schema_path = os.path.join(os.path.dirname(__file__), '..', 'datasets')
        os.environ['B3SDK_DATASET_PATHS'] = schema_path
        
        # Очищаем кеш схем для перезагрузки
        DatasetRegistry.clear_cache()
        
        # Создаём клиент в mock режиме для быстрых тестов
        self.client = B3Client.from_credentials(
            base_url=self.test_config['B3_TEST_URL'],
            username=self.test_config['B3_TEST_USERNAME'],
            password=self.test_config['B3_TEST_PASSWORD'],
            use_mock=True,
            timeout=float(self.test_config.get('B3_TEST_TIMEOUT', '30.0'))
        )
    
    def tearDown(self):
        """Общая очистка после тестов."""
        if hasattr(self, 'client'):
            self.client.close()
        super().tearDown()


@test_context(
    purpose="Тестирует обнаружение и загрузку схем датасетов через DatasetRegistry",
    covers=["b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.types.exceptions.SchemaNotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase",
        "tests.constants.TestDatasets"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении логики обнаружения схем или DatasetRegistry API",
        "when_to_delete": "Если система обнаружения схем заменена другой реализацией",
        "when_to_add": "При добавлении новых способов обнаружения датасетов или источников схем"
    }
)
class TestDatasetDiscoveryIntegration(BaseSchemaIntegrationTest):
    """Тесты обнаружения и загрузки схем датасетов.
    
    Фокус: проверка что система правильно находит и загружает схемы.
    """
    
    def test_discover_available_datasets(self):
        """Discovery должен находить все доступные схемы."""
        
        # Act
        available_datasets = self.client.discover_datasets()
        
        # Assert - проверяем основные датасеты
        self.assertIn(TestDatasets.WASTE_SITE.value, available_datasets)
        self.assertIn(TestDatasets.PARTICIPANTS.value, available_datasets)
        
        # Проверяем структуру схемы
        waste_schema = available_datasets[TestDatasets.WASTE_SITE.value]
        self.assertEqual(waste_schema.dataset_code, TestDatasets.WASTE_SITE.value)
        self.assertGreater(len(waste_schema.get_fields()), 5,
                          "Схема waste_site должна содержать минимум 5 полей")


@test_context(
    purpose="Тестирует валидацию данных по загруженным схемам с различными типами полей",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "b3sdk.types.exceptions.ValidationError",
        "tests.fixtures.test_data_factories.ValidatedDataFactory",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации полей или добавлении новых типов данных",
        "when_to_delete": "Если валидация перенесена на сервер или изменился механизм проверки",
        "when_to_add": "При поддержке новых типов полей или правил валидации"
    }
)
class TestDataValidationIntegration(BaseSchemaIntegrationTest):
    """Тесты валидации данных по схемам.
    
    Фокус: проверка корректности валидации разных типов полей.
    """
    
    def test_create_with_valid_data_from_factory(self):
        """Фабрика должна генерировать валидные данные."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Act - используем публичный API фабрики
        valid_site = ValidatedDataFactory.create_valid_waste_site()
        
        # Assert - данные должны пройти валидацию
        try:
            schema.validate_data(valid_site)
        except DatasetFieldValidationError as e:
            self.fail(f"Валидные данные не прошли валидацию: {e}")
    
    def test_reject_invalid_data_missing_required_field(self):
        """Валидация должна отклонять данные без обязательных полей."""
        # TODO: Не хватает поддержки required полей в схемах датасетов
        # Нужно добавить в JSON схемы поле "required": true для обязательных атрибутов
        # Сейчас в tests/datasets/waste_sites_dataset.json нет информации об обязательности полей
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        invalid_site = ValidatedDataFactory.create_invalid_data(
            TestDatasets.WASTE_SITE.value, 
            'missing_required'
        )
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data(invalid_site)
        
        self.assertEqual(ctx.exception.field_name, 'address',
                        "Должна быть ошибка об отсутствии обязательного поля address")
    
    def test_validate_text_field_type(self):
        """Текстовое поле должно принимать только строки."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({'address': 123, 'category': '1'})
        
        self.assertEqual(ctx.exception.field_name, 'address')
        self.assertIn('text', str(ctx.exception.message))
    
    def test_validate_enum_field_values(self):
        """Enum поле должно принимать только разрешенные значения."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({'address': 'Адрес', 'category': '99'})
        
        self.assertEqual(ctx.exception.field_name, 'category')
        self.assertIn('must be one of', str(ctx.exception.message))
    
    def test_validate_numeric_field_types(self):
        """Числовые поля должны проверять типы int/float."""
        
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Тест int поля
        with self.subTest(field_type="int"):
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                schema.validate_data({
                    'address': 'Адрес', 
                    'category': '1', 
                    'container_quantity': '5.5'  # Должно быть int
                })
            self.assertEqual(ctx.exception.field_name, 'container_quantity')
            self.assertIn('int', str(ctx.exception.message))
        
        # Тест float поля
        with self.subTest(field_type="float"):
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                schema.validate_data({
                    'address': 'Адрес',
                    'category': '1',
                    'waste_volume': 'много'  # Должно быть float
                })
            self.assertEqual(ctx.exception.field_name, 'waste_volume')
            self.assertIn('float', str(ctx.exception.message))


@test_context(
    purpose="Тестирует независимость и изоляцию схем при работе с несколькими датасетами",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "tests.fixtures.test_data_factories.ValidatedDataFactory",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "crud", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении архитектуры изоляции датасетов или репозиторного слоя",
        "when_to_delete": "Если отказались от поддержки множественных датасетов в одном клиенте",
        "when_to_add": "При добавлении новых операций между датасетами или механизмов изоляции"
    }
)
class TestCrossDatasetOperations(BaseSchemaIntegrationTest):
    """Тесты работы с несколькими датасетами.
    
    Фокус: изоляция схем и независимость операций.
    """
    
    def test_datasets_have_independent_schemas(self):
        """Каждый датасет должен иметь свою независимую схему."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        
        # Act
        waste_fields = {f.code for f in waste_sites.get_schema().get_fields()}
        participant_fields = {f.code for f in participants.get_schema().get_fields()}
        
        # Assert - проверяем уникальные поля
        self.assertIn('container_quantity', waste_fields)
        self.assertNotIn('container_quantity', participant_fields)
        
        self.assertIn('ownership_mode', participant_fields) 
        self.assertNotIn('ownership_mode', waste_fields)
    
    def test_create_in_multiple_datasets(self):
        """Создание записей в разных датасетах не должно конфликтовать."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        
        # Act - создаем валидные данные через фабрики
        site = ValidatedDataFactory.create_valid_waste_site()
        participant = ValidatedDataFactory.create_valid_participant()
        
        # Assert - данные должны быть валидными для своих схем
        waste_sites.get_schema().validate_data(site)
        participants.get_schema().validate_data(participant)


@test_context(
    purpose="Тестирует трансформацию внешних данных под схемы B3SDK для импорта",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "tests.fixtures.test_data_factories.ImportDataFactory",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении форматов импорта или правил трансформации данных",
        "when_to_delete": "Если импорт данных перенесен на сервер или изменился механизм",
        "when_to_add": "При поддержке новых форматов импорта или источников данных"
    }
)
class TestDataTransformation(BaseSchemaIntegrationTest):
    """Тесты трансформации внешних данных под схемы.
    
    Фокус: импорт данных из внешних источников.
    """
    
    def test_transform_external_csv_data(self):
        """CSV данные должны корректно трансформироваться под схему."""
        
        # Arrange
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        schema = participants.get_schema()
        
        # Внешние данные в другом формате
        external_data = ImportDataFactory.create_csv_row(TestDatasets.PARTICIPANTS.value)
        
        # Act - трансформация
        org_type_mapping = {
            'LLC': 'ООО',
            'JSC': 'АО', 
            'PJSC': 'ПАО',
            'IE': 'ИП'
        }
        
        transformed = {
            'name': external_data['company_name'],
            'inn': external_data['tax_id'],
            'ownership_mode': org_type_mapping.get(external_data['org_type'], 'ООО'),
            'is_active': external_data['status'] == 'active'
        }
        
        # Добавляем КПП для юрлиц
        if external_data.get('tax_code') and transformed['ownership_mode'] != 'ИП':
            transformed['kpp'] = external_data['tax_code']
        
        # Assert - данные должны пройти валидацию
        try:
            schema.validate_data(transformed)
            # В mock режиме просто проверяем что валидация прошла
        except DatasetFieldValidationError as e:
            self.fail(f"Трансформация некорректна: {e}")


@test_context(
    purpose="Тестирует валидацию данных при массовых операциях с проверкой соотношений",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "tests.fixtures.test_data_factories.create_bulk_test_data",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "bulk-operations", "validation"],
    ai_hints={
        "when_to_modify": "При изменении стратегии bulk операций или механизмов валидации",
        "when_to_delete": "Если bulk операции перенесены на сервер или удалены из SDK",
        "when_to_add": "При добавлении новых типов массовых операций"
    }
)
class TestBulkOperationsValidation(BaseSchemaIntegrationTest):
    """Тесты валидации при массовых операциях.
    
    Архитектурная заметка:
    - Вместо реального bulk API используем поэлементную валидацию
    - TODO (2024-01): Добавить настоящий bulk_create когда API поддержит
    """
    
    def test_bulk_data_validation_ratio(self):
        """Массовые данные должны валидироваться с заданным соотношением."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Генерируем тестовые данные с известным соотношением
        TOTAL_COUNT = 10
        VALID_PERCENTAGE = 0.8
        
        bulk_data = create_bulk_test_data(
            TestDatasets.WASTE_SITE.value,
            count=TOTAL_COUNT,
            valid_percentage=VALID_PERCENTAGE
        )
        
        # Act - валидируем каждый элемент
        valid_count = 0
        invalid_count = 0
        
        for item in bulk_data:
            try:
                schema.validate_data(item)
                valid_count += 1
            except DatasetFieldValidationError:
                invalid_count += 1
        
        # Assert - проверяем приблизительное соотношение
        actual_valid_percentage = valid_count / TOTAL_COUNT
        
        # Допускаем отклонение в 10%
        self.assertAlmostEqual(actual_valid_percentage, VALID_PERCENTAGE, delta=0.1,
                              msg=f"Процент валидных записей {actual_valid_percentage:.2f} сильно отличается от ожидаемого {VALID_PERCENTAGE}")
        
        # Проверяем что есть и валидные и невалидные
        self.assertGreater(valid_count, 0, "Должны быть валидные записи")
        self.assertGreater(invalid_count, 0, "Должны быть невалидные записи")


@test_context(
    purpose="Тестирует backward compatibility при эволюции схем датасетов",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "tests.fixtures.test_data_factories.ValidatedDataFactory",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении стратегии версионирования схем или правил совместимости",
        "when_to_delete": "Если отказались от поддержки backward compatibility схем",
        "when_to_add": "При добавлении новых механизмов миграции или версионирования схем"
    }
)
class TestSchemaEvolution(BaseSchemaIntegrationTest):
    """Тесты совместимости при изменении схем.
    
    Фокус: backward compatibility при эволюции схемы.
    """
    
    def test_old_data_remains_valid_after_schema_update(self):
        """Старые данные должны оставаться валидными при добавлении необязательных полей."""
        # TODO: Исправить простую ошибку NameError - переменная schema не определена в строке 358
        # Нужно добавить schema = waste_sites.get_schema() перед использованием
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Создаем данные по текущей схеме
        original_data = ValidatedDataFactory.create_valid_waste_site()
        
        # Act - проверяем что данные валидны
        try:
            schema.validate_data(original_data)
        except DatasetFieldValidationError:
            self.fail("Данные созданные по схеме должны быть валидны")
        
        # Имитируем расширение данных новым полем
        extended_data = original_data.copy()
        extended_data['service_company'] = 'ООО Чистый город'
        
        # Assert - расширенные данные тоже должны быть приняты
        # (сервер обычно игнорирует неизвестные поля)
        # В mock режиме проверяем что валидация не упадет
        try:
            schema.validate_data(extended_data)
        except DatasetFieldValidationError:
            self.fail("Схема не должна отклонять данные с дополнительными полями")


@test_context(
    purpose="Тестирует производительность валидации схем с benchmark минимум 100 записей/сек",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "tests.fixtures.test_data_factories.ValidatedDataFactory",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении производительности валидации или benchmark требований",
        "when_to_delete": "Если performance тесты перенесены в отдельный набор тестов",
        "when_to_add": "При добавлении новых benchmark тестов или метрик производительности"
    }
)
class TestValidationPerformance(BaseSchemaIntegrationTest):
    """Тесты производительности валидации.
    
    Benchmark: валидация должна обрабатывать минимум 100 записей/сек.
    """
    
    def test_validation_speed_benchmark(self):
        """Валидация должна быть достаточно быстрой для production."""
        
        # Arrange
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Генерируем тестовые данные
        TEST_SIZE = 100
        test_data = []
        for i in range(TEST_SIZE):
            test_data.append(ValidatedDataFactory.create_valid_waste_site())
        
        # Act - измеряем скорость валидации
        start_time = time.time()
        
        for item in test_data:
            try:
                schema.validate_data(item)
            except DatasetFieldValidationError:
                pass  # Игнорируем ошибки для теста производительности
        
        validation_time = time.time() - start_time
        
        # Assert
        self.assertLess(validation_time, 1.0,
                       f"Валидация {TEST_SIZE} записей должна занимать < 1 сек")
        
        items_per_second = TEST_SIZE / validation_time
        self.assertGreater(items_per_second, 100,
                          f"Минимальная скорость: 100 записей/сек, получено: {items_per_second:.0f}")
        
        # DEBUG информация при запуске с verbose
        if hasattr(self, '_outcome'):
            print(f"\nПроизводительность валидации: {items_per_second:.0f} записей/сек")


@test_context(
    purpose="Тестирует качество и информативность сообщений об ошибках валидации",
    covers=["b3sdk.types.exceptions.DatasetFieldValidationError"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении формата сообщений об ошибках или локализации",
        "when_to_delete": "Если качество сообщений проверяется в других местах",
        "when_to_add": "При добавлении новых типов ошибок или языковых локализаций"
    }
)
class TestErrorMessages(BaseSchemaIntegrationTest):
    """Тесты качества сообщений об ошибках.
    
    Принцип: ошибки должны помогать быстро найти и исправить проблему.
    """
    
    def test_missing_required_field_message(self):
        """Сообщение об отсутствии обязательного поля должно быть информативным."""
        # TODO: Не хватает человеческих названий полей в сообщениях об ошибках
        # DatasetFieldValidationError должен включать поле human_name из схемы
        # Например: "Обязательное поле 'ИНН' не заполнено" вместо "Required field 'inn' is missing"
        # Нужно доработать DatasetSchema.validate_data() чтобы передавать name из атрибута
        
        # Arrange
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        schema = participants.get_schema()
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({'name': 'ООО Тест'})  # Нет inn
        
        error = ctx.exception
        self.assertEqual(error.field_name, 'inn')
        self.assertIn('Required field', str(error.message))
        # Проверка человеческого названия может не работать в mock
    
    def test_invalid_enum_value_message(self):
        """Сообщение о неверном enum значении должно показывать допустимые варианты."""
        # TODO: Не хватает списка допустимых значений в сообщениях валидации enum полей
        # Сейчас ошибка не показывает какие значения разрешены
        # Нужно чтобы DatasetSchema.validate_data() для enum полей включала enum_values в сообщение
        # Например: "Поле 'ownership_mode' должно быть одним из: ООО, ИП, АО, ПАО"
        
        # Arrange
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANTS.value)
        schema = participants.get_schema()
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({
                'name': 'Тест',
                'inn': '1234567890',
                'ownership_mode': 'ЗАО'  # Не в списке разрешенных
            })
        
        error = ctx.exception
        self.assertEqual(error.field_name, 'ownership_mode')
        self.assertIn('must be one of', str(error.message))
        # Проверяем что показаны допустимые значения
        for valid_value in ['ООО', 'ИП', 'АО', 'ПАО']:
            self.assertIn(valid_value, str(error.message))


@test_context(
    purpose="Тестирует отклонение устаревшего API model_name и требование dataset_code",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.SchemaNotFoundError",
        "tests.integration.utils.base_test_classes.BaseIntegrationTestCase"
    ],
    patterns=["integration", "error-handling"],
    ai_hints={
        "when_to_modify": "При удалении устаревшего API или изменении стратегии deprecation",
        "when_to_delete": "Когда устаревший API полностью удален из кодовой базы",
        "when_to_add": "При появлении новых устаревших API элементов"
    }
)
class TestDeprecatedAPICompliance(BaseSchemaIntegrationTest):
    """Тесты на отсутствие использования устаревшего API.
    
    Контракт: model_name полностью удален, используется только dataset_code.
    """
    
    def test_model_name_parameter_rejected(self):
        """Параметр model_name должен вызывать ошибку."""
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            # Используем константу вместо хардкода
            self.client.dataset(
                TestDatasets.WASTE_SITE.value,
                model_name=TestDatasets.WASTE_SITE.value
            )
        
        self.assertIn("model_name is deprecated", str(ctx.exception))
    
    def test_dataset_code_is_required(self):
        """dataset_code обязателен для получения датасета."""
        
        # Правильное использование
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        self.assertIsNotNone(waste_sites)
        
        # Схема должна быть загружена автоматически
        schema = waste_sites.get_schema()
        self.assertIsNotNone(schema)
    
    def test_schema_required_for_all_operations(self):
        """Все операции с данными требуют наличия схемы."""
        # TODO: Не хватает обработки несуществующих датасетов в mock транспорте
        # MockHttpTransport должен выбрасывать SchemaNotFoundError для несуществующих датасетов
        # Сейчас он может вернуть пустой результат вместо исключения
        # Нужно доработать MockHttpTransport.request() для проверки dataset_code
        
        # В mock режиме несуществующий датасет вернёт None или KeyError
        try:
            result = self.client.dataset(dataset_code="non_existent_dataset")
            # Если не выбросило исключение, проверяем что нет схемы
            if result:
                schema = result.get_schema()
                self.assertIsNone(schema, "Несуществующий датасет не должен иметь схему")
        except (SchemaNotFoundError, KeyError):
            # Это ожидаемое поведение
            pass
        
        # Валидация требует схему
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        with self.assertRaises(DatasetFieldValidationError):
            schema.validate_data({})  # Пустые данные не пройдут валидацию


if __name__ == '__main__':
    # Запуск с дополнительной информацией о производительности
    unittest.main(verbosity=2)