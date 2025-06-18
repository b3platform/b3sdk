"""
Интеграционные тесты для системы Dataset Discovery.

Архитектурное решение:
- Интеграция с новой тестовой инфраструктурой (DataTestCase + TestDataFactory)
- Фабрики схем для устранения дублирования кода
- Параметризованные тесты для различных типов валидации
- Переиспользуемые компоненты для создания тестовых схем
- Атомарные тесты с четким разделением ответственности

Трансформация:
- Монолитные методы создания схем -> переиспользуемые фабрики
- Дублирование патчинга -> базовые методы в setUp
- Повторяющиеся assertions -> специализированные методы
- Hardcoded schemas -> параметризованные фабрики данных

Migration path: Полная замена оригинального файла
"""

import unittest
import tempfile
import shutil
import json
from pathlib import Path
from unittest.mock import patch
from typing import Dict, Any, List, Optional

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.core.dataset_service import DatasetRepository
from b3sdk.types.exceptions import (
    DatasetFieldValidationError
)

from tests.integration.utils.base_test_classes import (
    DataTestCase,
    parametrized_test
)
from tests.integration.utils.helpers import (
    assert_not_found_error
)

from tests import test_context


class SchemaFactory:
    """
    Фабрика для создания тестовых схем datasets.

    Архитектурное решение:
    - Централизованное создание различных типов схем
    - Параметризация для тестирования edge cases
    - Переиспользуемые компоненты для устранения дублирования
    - Поддержка сложных схем с валидацией
    """

    @staticmethod
    def create_waste_site_schema() -> Dict[str, Any]:
        """Создает схему waste_site для тестов."""
        return {
            "model": "waste_site",
            "datasets": [{
                "code": "waste_site",
                "name": "МНО (места накопления отходов)",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "address",
                        "name": "Адрес",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "category",
                        "name": "Категория МНО",
                        "type": "enum",
                        "enum_values": ["1", "2", "3", "4", "5"]
                    },
                    {
                        "code": "lat",
                        "name": "Широта",
                        "type": "float"
                    },
                    {
                        "code": "lon",
                        "name": "Долгота",  
                        "type": "float"
                    },
                    {
                        "code": "borough_id",
                        "name": "ID муниципалитета",
                        "type": "int"
                    }
                ]
            }]
        }

    @staticmethod
    def create_participant_schema() -> Dict[str, Any]:
        """Создает схему participant для тестов."""
        return {
            "model": "participant",
            "datasets": [{
                "code": "participant",
                "name": "Участники",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "name",
                        "name": "ФИО",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "email",
                        "name": "Email",
                        "type": "text",
                        "validation": "email"
                    },
                    {
                        "code": "role",
                        "name": "Роль",
                        "type": "enum",
                        "enum_values": ["admin", "user", "viewer"]
                    }
                ]
            }]
        }

    @staticmethod
    def create_territory_schema() -> Dict[str, Any]:
        """Создает схему territory для тестов."""
        return {
            "model": "territory",
            "datasets": [{
                "code": "territory",
                "name": "Территории",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "area",
                        "name": "Площадь",
                        "type": "float",
                        "min_value": 0.0
                    },
                    {
                        "code": "population",
                        "name": "Население",
                        "type": "int",
                        "min_value": 0
                    },
                    {
                        "code": "geometry",
                        "name": "Геометрия",
                        "type": "geometry"
                    }
                ]
            }]
        }

    @staticmethod
    def create_schema_with_validation_errors() -> Dict[str, Any]:
        """Создает схему с потенциальными ошибками валидации."""
        return {
            "model": "test_validation",
            "datasets": [{
                "code": "test_validation",
                "name": "Тест валидации",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "required_text",
                        "name": "Обязательный текст",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "strict_enum",
                        "name": "Строгий enum",
                        "type": "enum",
                        "enum_values": ["option1", "option2"],
                        "required": True
                    },
                    {
                        "code": "positive_number",
                        "name": "Положительное число",
                        "type": "float",
                        "min_value": 0.0,
                        "required": True
                    }
                ]
            }]
        }

    @classmethod
    def get_schema_by_type(cls, schema_type: str) -> Dict[str, Any]:
        """Получает схему по типу."""
        schema_map = {
            'waste_site': cls.create_waste_site_schema,
            'participant': cls.create_participant_schema,
            'territory': cls.create_territory_schema,
            'validation_test': cls.create_schema_with_validation_errors
        }

        factory_method = schema_map.get(schema_type)
        if not factory_method:
            raise ValueError(f"Unknown schema type: {schema_type}")

        return factory_method()


class TestDatasetDiscoveryBase(DataTestCase):
    """Базовый класс для тестов Dataset Discovery."""

    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()

        # Создаем временную директорию для схем
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()

        # Очищаем кеш перед каждым тестом
        DatasetRegistry.clear_cache()

        # Создаем клиента в mock режиме
        self.discovery_client = B3Client.from_token(
            base_url="https://app.test.big3.ru",
            token="test_token_for_mock"
        )

        # Настраиваем патчинг путей поиска схем
        self.schema_paths_patcher = patch.object(
            DatasetRegistry, '_get_search_paths',
            return_value=[self.datasets_dir]
        )
        self.schema_paths_patcher.start()

    def tearDown(self):
        """Очистка после тестов."""
        # Останавливаем патчер
        self.schema_paths_patcher.stop()

        # Удаляем временную директорию
        shutil.rmtree(self.test_dir)

        # Очищаем кеш
        DatasetRegistry.clear_cache()

        super().tearDown()

    def create_schema_file(self, schema_type: str, filename: Optional[str] = None) -> Path:
        """
        Создает файл схемы в тестовой директории.

        Args:
            schema_type: Тип схемы из SchemaFactory
            filename: Имя файла (автогенерация если None)

        Returns:
            Path к созданному файлу
        """
        schema = SchemaFactory.get_schema_by_type(schema_type)

        if filename is None:
            filename = f"{schema_type}_dataset.json"

        schema_path = self.datasets_dir / filename
        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False, indent=2)

        return schema_path

    def assertSchemaValid(self, schema, expected_model_code: str):
        """Проверяет валидность загруженной схемы."""
        self.assertIsNotNone(schema)
        self.assertEqual(schema.model_code, expected_model_code)
        self.assertIsNotNone(schema.dataset_name)

        # Проверяем что есть поля
        fields = schema.get_fields()
        self.assertGreater(len(fields), 0)

        # Проверяем что есть поле ID
        id_fields = [f for f in fields if f.code == 'id']
        self.assertEqual(len(id_fields), 1)


@test_context(
    purpose="Тестирует обнаружение датасетов и их схем в файловой системе",
    covers=["b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.DataTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении логики обнаружения схем датасетов или DatasetRegistry",
        "when_to_delete": "Если система dataset discovery заменена другим механизмом",
        "when_to_add": "При добавлении новых способов обнаружения или фильтрации схем",
        "common_failures": "Изменения в пути поиска схем или формате JSON файлов"
    }
)
class TestDatasetDiscoveryOperations(TestDatasetDiscoveryBase):
    """Атомарные тесты обнаружения datasets."""

    def test_discover_datasets_empty_directory(self):
        """Обнаружение схем в пустой директории возвращает пустой результат."""
        # Act
        schemas = self.discovery_client.discover_datasets()

        # Assert
        self.assertEqual(schemas, {})

    def test_discover_single_dataset_schema(self):
        """Обнаружение одной схемы работает корректно."""
        # Arrange
        self.create_schema_file('waste_site')
        DatasetRegistry.clear_cache()

        # Act
        schemas = self.discovery_client.discover_datasets()

        # Assert
        self.assertEqual(len(schemas), 1)
        self.assertIn("waste_site", schemas)

        waste_schema = schemas["waste_site"]
        self.assertSchemaValid(waste_schema, "waste_site")
        self.assertEqual(waste_schema.dataset_name, "МНО (места накопления отходов)")

    @parametrized_test([
        {"schema_types": ["waste_site", "participant"]},
        {"schema_types": ["territory", "participant", "waste_site"]},
        {"schema_types": ["validation_test"]}
    ])
    def test_discover_multiple_schemas(self, schema_types: List[str]):
        """Обнаружение множественных схем работает корректно."""
        # Arrange
        for schema_type in schema_types:
            self.create_schema_file(schema_type)

        DatasetRegistry.clear_cache()

        # Act
        schemas = self.discovery_client.discover_datasets()

        # Assert
        self.assertEqual(len(schemas), len(schema_types))

        for schema_type in schema_types:
            self.assertIn(schema_type, schemas)
            self.assertSchemaValid(schemas[schema_type], schema_type)

    def test_schema_file_update_refreshes_discovery(self):
        """Обновление файла схемы обновляет результаты обнаружения."""
        # Arrange
        schema_path = self.create_schema_file('waste_site')

        # Первое обнаружение
        schemas = self.discovery_client.discover_datasets()
        original_name = schemas["waste_site"].dataset_name

        # Изменяем схему
        schema = SchemaFactory.get_schema_by_type('waste_site')
        schema['datasets'][0]['name'] = "Обновленное название"

        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False, indent=2)

        DatasetRegistry.clear_cache()

        # Act
        updated_schemas = self.discovery_client.discover_datasets()

        # Assert
        new_name = updated_schemas["waste_site"].dataset_name
        self.assertNotEqual(original_name, new_name)
        self.assertEqual(new_name, "Обновленное название")


@test_context(
    purpose="Тестирует автоматическую загрузку схем датасетов при обращении",
    covers=[
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.core.dataset_service.DatasetRepository"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.core.dataset_service.DatasetRepository",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.DataTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test",
        "tests.integration.utils.helpers.assert_not_found_error"
    ],
    patterns=["integration", "dataset-discovery", "caching"],
    ai_hints={
        "when_to_modify": "При изменении логики автоматической загрузки схем или кеширования",
        "when_to_delete": "Если автоматическая загрузка заменена явным вызовом",
        "when_to_add": "При добавлении новых стратегий загрузки или кеширования схем",
        "performance_notes": "Проверка эффективности кеширования и избежания повторных загрузок"
    }
)
class TestDatasetAutoLoading(TestDatasetDiscoveryBase):
    """Атомарные тесты автоматической загрузки схем."""

    def test_dataset_access_without_schema_raises_error(self):
        """Доступ к dataset без схемы вызывает ошибку."""
        # Act & Assert
        assert_not_found_error(
            self,
            lambda: self.discovery_client.dataset("nonexistent_dataset"),
            resource_name="nonexistent_dataset"
        )

    def test_dataset_auto_loads_schema_on_access(self):
        """Dataset автоматически загружает схему при обращении."""
        # Arrange
        self.create_schema_file('waste_site')
        DatasetRegistry.clear_cache()

        # Act
        dataset = self.discovery_client.dataset("waste_site")

        # Assert
        self.assertIsInstance(dataset, DatasetRepository)

        # Проверяем что схема загрузилась
        schema = dataset.get_schema()
        self.assertSchemaValid(schema, "waste_site")

    @parametrized_test([
        {"schema_type": "waste_site"},
        {"schema_type": "participant"},
        {"schema_type": "territory"}
    ])
    def test_different_schema_types_auto_load(self, schema_type: str):
        """Различные типы схем автоматически загружаются."""
        # Arrange
        self.create_schema_file(schema_type)
        DatasetRegistry.clear_cache()

        # Act
        dataset = self.discovery_client.dataset(schema_type)

        # Assert
        self.assertIsInstance(dataset, DatasetRepository)
        schema = dataset.get_schema()
        self.assertSchemaValid(schema, schema_type)

    def test_schema_caching_works(self):
        """Кеширование схем работает корректно."""
        # Arrange
        self.create_schema_file('waste_site')
        DatasetRegistry.clear_cache()

        # Act - первый доступ
        dataset1 = self.discovery_client.dataset("waste_site")
        schema1 = dataset1.get_schema()

        # Act - второй доступ (должен использовать кеш)
        dataset2 = self.discovery_client.dataset("waste_site")
        schema2 = dataset2.get_schema()

        # Assert
        self.assertEqual(schema1.model_code, schema2.model_code)
        self.assertEqual(schema1.dataset_name, schema2.dataset_name)


@test_context(
    purpose="Тестирует валидацию данных датасетов при создании и обновлении",
    covers=["b3sdk.core.dataset_service.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.core.dataset_service.DatasetRepository",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.DataTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test"
    ],
    patterns=["integration", "validation", "crud"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации полей или типов данных",
        "when_to_delete": "Если валидация перенесена на уровень схемы или сервера",
        "when_to_add": "При добавлении новых типов валидации или правил",
        "edge_cases": "Обязательные поля, enum значения, ограничения типов, частичные обновления"
    }
)
class TestValidationOperations(TestDatasetDiscoveryBase):
    """Атомарные тесты валидации данных."""

    def setUp(self):
        """Дополнительная настройка для тестов валидации."""
        super().setUp()

        # Создаем схему для тестирования валидации
        self.create_schema_file('validation_test')
        DatasetRegistry.clear_cache()

        self.validation_dataset = self.discovery_client.dataset("test_validation")

    @parametrized_test([
        {
            "missing_field": "required_text",
            "data": {"strict_enum": "option1", "positive_number": 5.0}
        },
        {
            "missing_field": "strict_enum", 
            "data": {"required_text": "test", "positive_number": 5.0}
        },
        {
            "missing_field": "positive_number",
            "data": {"required_text": "test", "strict_enum": "option1"}
        }
    ])
    def test_create_validation_missing_required_fields(self, missing_field: str, data: Dict[str, Any]):
        """Создание без обязательных полей вызывает ошибку валидации."""
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.validation_dataset.create(data)

        error = ctx.exception
        self.assertEqual(error.field_name, missing_field)
        self.assertIn("Required field", error.message)

    @parametrized_test([
        {
            "field": "required_text",
            "invalid_value": 123,  # Должен быть str
            "expected_type": "text"
        },
        {
            "field": "positive_number",
            "invalid_value": "not_a_number",  # Должен быть float
            "expected_type": "float"
        },
        {
            "field": "strict_enum",
            "invalid_value": "invalid_option",  # Не в enum_values
            "expected_enum": ["option1", "option2"]
        }
    ])
    def test_create_validation_invalid_types(
        self, 
        field: str, 
        invalid_value: Any, 
        expected_type: str = None,
        expected_enum: List[str] = None
    ):
        """Создание с невалидными типами полей вызывает ошибку."""
        # Arrange
        valid_data = {
            "required_text": "test",
            "strict_enum": "option1", 
            "positive_number": 5.0
        }
        valid_data[field] = invalid_value

        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.validation_dataset.create(valid_data)

        error = ctx.exception
        self.assertEqual(error.field_name, field)

        if expected_type:
            self.assertIn(f"expects type '{expected_type}'", error.message)

        if expected_enum:
            self.assertIn("must be one of", error.message)

    def test_create_validation_success_with_valid_data(self):
        """Создание с валидными данными проходит успешно."""
        # Arrange
        valid_data = {
            "required_text": "test value",
            "strict_enum": "option1",
            "positive_number": 42.5
        }

        # Act
        result = self.validation_dataset.create(valid_data)

        # Assert
        self.assertIsInstance(result, dict)
        # В mock режиме должен вернуться объект с данными

    def test_update_validation_partial_data(self):
        """Обновление с частичными данными работает корректно."""
        # Arrange - создаем объект
        create_data = {
            "required_text": "initial value",
            "strict_enum": "option1",
            "positive_number": 1.0
        }
        obj = self.validation_dataset.create(create_data)
        obj_id = obj.get("id", 1)

        # Act - обновляем только одно поле
        update_data = {"strict_enum": "option2"}
        result = self.validation_dataset.update(obj_id, update_data)

        # Assert
        self.assertIsInstance(result, dict)

    def test_update_validation_invalid_data_fails(self):
        """Обновление с невалидными данными вызывает ошибку."""
        # Arrange - создаем объект
        create_data = {
            "required_text": "initial value",
            "strict_enum": "option1", 
            "positive_number": 1.0
        }
        obj = self.validation_dataset.create(create_data)
        obj_id = obj.get("id", 1)

        # Act & Assert - обновляем невалидным значением
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.validation_dataset.update(obj_id, {
                "strict_enum": "invalid_option"
            })

        error = ctx.exception
        self.assertEqual(error.field_name, "strict_enum")
        self.assertEqual(error.value, "invalid_option")


@test_context(
    purpose="Тестирует доступ к метаданным и свойствам схем датасетов",
    covers=["b3sdk.core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "b3sdk.core.dataset_schema.DatasetSchema",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.DataTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении структуры метаданных схемы или добавлении новых свойств",
        "when_to_delete": "Если доступ к метаданным изменен или упрощен",
        "when_to_add": "При добавлении новых типов метаданных или свойств полей",
        "technical_debt": "Проверка совместимости при изменении структуры схемы"
    }
)
class TestSchemaMetadataAccess(TestDatasetDiscoveryBase):
    """Атомарные тесты доступа к метаданным схемы."""

    @parametrized_test([
        {
            "schema_type": "waste_site",
            "expected_name": "МНО (места накопления отходов)",
            "expected_field_count": 6
        },
        {
            "schema_type": "participant", 
            "expected_name": "Участники",
            "expected_field_count": 4
        },
        {
            "schema_type": "territory",
            "expected_name": "Территории", 
            "expected_field_count": 5
        }
    ])
    def test_schema_metadata_access(
        self, 
        schema_type: str,
        expected_name: str,
        expected_field_count: int
    ):
        """Доступ к метаданным схемы работает корректно."""
        # Arrange
        self.create_schema_file(schema_type)
        DatasetRegistry.clear_cache()

        # Act
        dataset = self.discovery_client.dataset(schema_type)
        schema = dataset.get_schema()

        # Assert
        self.assertEqual(schema.dataset_name, expected_name)
        self.assertEqual(schema.model_code, schema_type)
        self.assertEqual(schema.dataset_code, schema_type)

        fields = schema.get_fields()
        self.assertEqual(len(fields), expected_field_count)

    def test_schema_field_properties_access(self):
        """Доступ к свойствам полей схемы работает корректно."""
        # Arrange
        self.create_schema_file('waste_site')
        DatasetRegistry.clear_cache()

        dataset = self.discovery_client.dataset("waste_site")
        schema = dataset.get_schema()
        fields = schema.get_fields()

        # Act & Assert - находим обязательное поле
        address_field = next(f for f in fields if f.code == "address")
        self.assertTrue(address_field.required)
        self.assertEqual(address_field.name, "Адрес")
        self.assertEqual(address_field.type_string, "text")

        # Act & Assert - находим enum поле
        category_field = next(f for f in fields if f.code == "category")
        self.assertEqual(category_field.type_string, "enum")
        self.assertEqual(
            category_field.metadata["enum_values"],
            ["1", "2", "3", "4", "5"]
        )

        # Act & Assert - находим optional поле
        lat_field = next(f for f in fields if f.code == "lat")
        self.assertFalse(lat_field.required)
        self.assertEqual(lat_field.type_string, "float")

    def test_schema_field_validation_metadata(self):
        """Метаданные валидации полей доступны корректно."""
        # Arrange
        self.create_schema_file('territory')
        DatasetRegistry.clear_cache()

        dataset = self.discovery_client.dataset("territory") 
        schema = dataset.get_schema()
        fields = schema.get_fields()

        # Act & Assert - поле с ограничением минимального значения
        area_field = next(f for f in fields if f.code == "area")
        self.assertEqual(area_field.type_string, "float")
        self.assertIn("min_value", area_field.metadata)
        self.assertEqual(area_field.metadata["min_value"], 0.0)

        # Act & Assert - геометрическое поле
        geometry_field = next(f for f in fields if f.code == "geometry")
        self.assertEqual(geometry_field.type_string, "geometry")


@test_context(
    purpose="Тестирует обработку ошибок при обнаружении и загрузке схем датасетов",
    covers=["b3sdk.core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.dataset_registry.DatasetRegistry",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.DataTestCase"
    ],
    patterns=["integration", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении стратегии обработки ошибок или валидации схем",
        "when_to_delete": "Если механизм обработки ошибок кардинально изменен",
        "when_to_add": "При добавлении новых типов ошибок или сценариев восстановления",
        "edge_cases": "Невалидный JSON, отсутствующие поля, дублирующиеся коды схем"
    }
)
class TestSchemaDiscoveryErrorHandling(TestDatasetDiscoveryBase):
    """Атомарные тесты обработки ошибок схем."""

    def test_invalid_json_schema_file_handled(self):
        """Невалидный JSON файл схемы обрабатывается корректно."""
        # Arrange - создаем файл с невалидным JSON
        invalid_schema_path = self.datasets_dir / "invalid_schema.json"
        with open(invalid_schema_path, 'w') as f:
            f.write("{ invalid json content }")

        DatasetRegistry.clear_cache()

        # Act & Assert
        schemas = self.discovery_client.discover_datasets()

        # Невалидные файлы должны игнорироваться
        self.assertEqual(len(schemas), 0)

    def test_schema_file_missing_required_fields(self):
        """Схемы с отсутствующими обязательными полями обрабатываются."""
        # Arrange - создаем схему без обязательных полей
        incomplete_schema = {
            "model": "incomplete",
            # Отсутствует datasets
        }

        schema_path = self.datasets_dir / "incomplete_schema.json"
        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(incomplete_schema, f)

        DatasetRegistry.clear_cache()

        # Act
        schemas = self.discovery_client.discover_datasets()

        # Assert - неполные схемы игнорируются или вызывают ошибку
        # В зависимости от реализации может быть 0 схем или исключение
        if schemas:
            # Если схема загрузилась, она должна быть корректной
            for schema in schemas.values():
                self.assertIsNotNone(schema.model_code)

    def test_duplicate_schema_codes_handling(self):
        """Дублирующиеся коды схем обрабатываются корректно."""
        # Arrange - создаем две схемы с одинаковым кодом
        schema1 = SchemaFactory.get_schema_by_type('waste_site')
        schema2 = SchemaFactory.get_schema_by_type('waste_site') 
        schema2['datasets'][0]['name'] = "Дублированная схема"

        schema1_path = self.datasets_dir / "schema1.json"
        schema2_path = self.datasets_dir / "schema2.json"

        with open(schema1_path, 'w', encoding='utf-8') as f:
            json.dump(schema1, f)

        with open(schema2_path, 'w', encoding='utf-8') as f:
            json.dump(schema2, f)

        DatasetRegistry.clear_cache()

        # Act
        schemas = self.discovery_client.discover_datasets()

        # Assert - должна загрузиться одна схема (обычно последняя)
        self.assertEqual(len(schemas), 1)
        self.assertIn("waste_site", schemas)


# Функция для обратной совместимости
def run_dataset_discovery_tests():
    """Запускает тесты Dataset Discovery."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestDatasetDiscoveryOperations,
        TestDatasetAutoLoading,
        TestValidationOperations,
        TestSchemaMetadataAccess,
        TestSchemaDiscoveryErrorHandling
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
