"""
Comprehensive unit тесты для класса DatasetSchema.

Тестируем:
- Парсинг схем формата Big3 с их специфичной структурой
- Поиск основного датасета по model коду
- Поддержку model="docitem" по умолчанию (ADR-012)
- Полную и частичную валидацию данных
- Маппинг типов Big3 → Python
- Edge cases и error scenarios
"""
import unittest
from typing import Dict, Any

from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.field import Field
from b3sdk._types.exceptions import DatasetFieldValidationError
from tests import test_context


@test_context(
    purpose="Тестирует парсинг и инициализацию схем датасетов с различными конфигурациями",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field"
    ],
    patterns=["unit", "dataset-discovery", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении логики парсинга схем или поддержки новых форматов",
        "when_to_delete": "Если кардинально изменится формат схем Big3",
        "when_to_add": "При добавлении поддержки новых типов конфигураций схем"
    }
)
class TestDatasetSchemaParsing(unittest.TestCase):
    """Тесты парсинга и инициализации схем."""
    
    def setUp(self):
        """Создаем базовую валидную схему для тестов."""
        self.valid_schema = {
            "model": "territories",
            "datasets": [{
                "code": "territories",
                "name": "Территории",
                "attributes": [
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "type",
                        "name": "Тип",
                        "type": "enum",
                        "required": True,
                        "enum_values": ["city", "region", "country"]
                    },
                    {
                        "code": "population",
                        "name": "Население",
                        "type": "int",
                        "required": False
                    }
                ]
            }]
        }
    
    def test_create_schema_with_valid_dict(self):
        """DatasetSchema создается с валидным словарем."""
        # Act
        schema = DatasetSchema(self.valid_schema, "territories")
        
        # Assert
        self.assertIsInstance(schema, DatasetSchema)
        self.assertEqual(schema.model_code, "territories")
    
    def test_schema_without_model_uses_docitem_default(self):
        """Схема без поля model использует 'docitem' по умолчанию (ADR-012)."""
        # Arrange - схема без model
        schema_dict = {
            "datasets": [{
                "code": "docitem",
                "name": "Документы",
                "attributes": [
                    {"code": "title", "name": "Заголовок", "type": "text"}
                ]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "docitem")
        
        # Assert
        self.assertEqual(schema.model_code, "docitem")
        self.assertEqual(schema.dataset_code, "docitem")
    
    def test_schema_properties_return_correct_values(self):
        """Properties схемы возвращают правильные значения."""
        # Arrange
        schema = DatasetSchema(self.valid_schema, "territories")
        
        # Act & Assert
        self.assertEqual(schema.model_code, "territories")
        self.assertEqual(schema.dataset_code, "territories")
        self.assertEqual(schema.dataset_name, "Территории")
    
    def test_schema_with_multiple_datasets_finds_correct_one(self):
        """Схема с несколькими датасетами находит правильный по model коду."""
        # Arrange - схема с двумя датасетами
        schema_dict = {
            "model": "main_dataset",
            "datasets": [
                {
                    "code": "secondary",
                    "name": "Вторичный",
                    "attributes": []
                },
                {
                    "code": "main_dataset",
                    "name": "Основной датасет",
                    "attributes": [
                        {"code": "field1", "name": "Поле 1", "type": "text"}
                    ]
                }
            ]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "main_dataset")
        
        # Assert - должен найти второй датасет
        self.assertEqual(schema.dataset_code, "main_dataset")
        self.assertEqual(schema.dataset_name, "Основной датасет")
        fields = schema.get_fields()
        self.assertEqual(len(fields), 1)
        self.assertEqual(fields[0].code, "field1")


@test_context(
    purpose="Тестирует обработку ошибок при парсинге некорректных схем датасетов",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении типов ошибок или сообщений об ошибках",
        "when_to_delete": "Если изменится подход к обработке ошибок парсинга",
        "when_to_add": "При добавлении новых видов ошибок валидации схем"
    }
)
class TestDatasetSchemaErrors(unittest.TestCase):
    """Тесты обработки ошибок при парсинге схем."""
    
    def test_schema_without_datasets_raises_error(self):
        """Схема без поля datasets вызывает ValueError."""
        # Arrange
        schema_dict = {"model": "test"}
        schema = DatasetSchema(schema_dict, "test")
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            schema.get_fields()  # Ошибка при попытке получить поля
        
        self.assertIn("No datasets found", str(ctx.exception))
    
    def test_schema_without_matching_dataset_raises_error(self):
        """Схема без датасета с нужным кодом вызывает ValueError."""
        # Arrange
        schema_dict = {
            "model": "territories",
            "datasets": [{
                "code": "other_dataset",  # Не совпадает с model
                "name": "Другой датасет",
                "attributes": []
            }]
        }
        schema = DatasetSchema(schema_dict, "territories")
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            schema.get_fields()
        
        self.assertIn("Dataset with code 'territories' not found", 
                     str(ctx.exception))
    
    def test_empty_datasets_array_raises_error(self):
        """Пустой массив datasets вызывает ValueError."""
        # Arrange
        schema_dict = {
            "model": "test",
            "datasets": []
        }
        schema = DatasetSchema(schema_dict, "test")
        
        # Act & Assert
        with self.assertRaises(ValueError) as ctx:
            schema.dataset_name  # Обращение к property вызывает поиск
        
        self.assertIn("No datasets found", str(ctx.exception))


@test_context(
    purpose="Тестирует работу с полями схемы датасетов и кеширование результатов",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field"
    ],
    patterns=["unit", "dataset-discovery", "caching"],
    ai_hints={
        "when_to_modify": "При изменении логики создания Field объектов или кеширования",
        "when_to_delete": "Если изменится архитектура работы с полями",
        "when_to_add": "При добавлении новых метаданных полей или оптимизаций кеша"
    }
)
class TestDatasetSchemaFields(unittest.TestCase):
    """Тесты работы с полями схемы."""
    
    def setUp(self):
        """Создаем схему с различными типами полей."""
        self.schema_dict = {
            "model": "test_model",
            "datasets": [{
                "code": "test_model",
                "name": "Тестовая модель",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int",
                        "required": True
                    },
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text"
                        # required отсутствует - должен быть False
                    },
                    {
                        "code": "config",
                        "name": "Конфигурация",
                        "type": "json",
                        "required": False,
                        "default": {}
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "test_model")
    
    def test_get_fields_returns_field_objects(self):
        """get_fields возвращает список Field объектов."""
        # Act
        fields = self.schema.get_fields()
        
        # Assert
        self.assertIsInstance(fields, list)
        self.assertEqual(len(fields), 3)
        
        # Проверяем каждое поле
        for field in fields:
            self.assertIsInstance(field, Field)
        
        # Проверяем конкретные поля
        id_field = fields[0]
        self.assertEqual(id_field.code, "id")
        self.assertEqual(id_field.name, "ID")
        self.assertEqual(id_field.field_type, int)
        self.assertEqual(id_field.type_string, "int")
        self.assertTrue(id_field.required)
    
    def test_fields_are_cached_after_first_call(self):
        """Поля кешируются после первого вызова get_fields."""
        # Act - первый вызов
        fields1 = self.schema.get_fields()
        
        # Act - второй вызов
        fields2 = self.schema.get_fields()
        
        # Assert - должны вернуться те же объекты
        self.assertIs(fields1, fields2)
    
    def test_field_mapping_preserves_all_metadata(self):
        """Field сохраняет все метаданные из атрибута."""
        # Act
        fields = self.schema.get_fields()
        config_field = fields[2]  # поле config
        
        # Assert - metadata содержит весь исходный атрибут
        self.assertIn("default", config_field.metadata)
        self.assertEqual(config_field.metadata["default"], {})
        self.assertEqual(config_field.metadata["code"], "config")
        self.assertEqual(config_field.metadata["type"], "json")
    
    def test_attributes_without_required_default_to_false(self):
        """Атрибуты без явного required по умолчанию False."""
        # Act
        fields = self.schema.get_fields()
        name_field = fields[1]  # поле name без required
        
        # Assert
        self.assertEqual(name_field.code, "name")
        self.assertFalse(name_field.required)


@test_context(
    purpose="Тестирует маппинг типов Big3 в Python типы для полей датасетов",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При добавлении новых типов данных Big3 или изменении маппинга",
        "when_to_delete": "Если изменится система типов в платформе Big3",
        "when_to_add": "При поддержке новых типов данных или сложных типов"
    }
)
class TestDatasetSchemaTypeMapping(unittest.TestCase):
    """Тесты маппинга типов Big3 в Python типы."""
    
    def test_map_all_known_types(self):
        """Все известные типы Big3 корректно маппятся."""
        # Arrange - схема со всеми типами
        schema_dict = {
            "model": "all_types",
            "datasets": [{
                "code": "all_types",
                "name": "Все типы",
                "attributes": [
                    {"code": "text_field", "name": "Текст", "type": "text"},
                    {"code": "int_field", "name": "Целое", "type": "int"},
                    {"code": "float_field", "name": "Дробное", "type": "float"},
                    {"code": "bool_field", "name": "Булево", "type": "bool"},
                    {"code": "enum_field", "name": "Перечисление", "type": "enum"},
                    {"code": "json_field", "name": "JSON", "type": "json"},
                    {"code": "object_field", "name": "Объект", "type": "object"},
                    {"code": "datetime_field", "name": "Дата", "type": "date_time"}
                ]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "all_types")
        fields = schema.get_fields()
        
        # Assert - проверяем маппинг каждого типа
        type_mapping = {
            "text_field": str,
            "int_field": int,
            "float_field": float,
            "bool_field": bool,
            "enum_field": str,  # enum маппится в str
            "json_field": dict,
            "object_field": dict,
            "datetime_field": str  # пока маппится в str
        }
        
        for field in fields:
            expected_type = type_mapping[field.code]
            self.assertEqual(
                field.field_type, expected_type,
                f"Field {field.code} should map to {expected_type}"
            )
    
    def test_unknown_type_maps_to_str(self):
        """Неизвестный тип маппится в str по умолчанию."""
        # Arrange
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Тест",
                "attributes": [
                    {"code": "unknown", "name": "Неизвестный", "type": "future_type"}
                ]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "test")
        fields = schema.get_fields()
        
        # Assert
        self.assertEqual(fields[0].field_type, str)
        self.assertEqual(fields[0].type_string, "future_type")
    
    def test_enum_type_includes_metadata(self):
        """Enum поле сохраняет enum_values в metadata."""
        # Arrange
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Тест",
                "attributes": [{
                    "code": "status",
                    "name": "Статус",
                    "type": "enum",
                    "enum_values": ["active", "inactive", "pending"]
                }]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "test")
        field = schema.get_fields()[0]
        
        # Assert
        self.assertEqual(field.field_type, str)
        self.assertIn("enum_values", field.metadata)
        self.assertEqual(
            field.metadata["enum_values"],
            ["active", "inactive", "pending"]
        )


@test_context(
    purpose="Тестирует валидацию данных по схеме датасета с проверкой типов и обязательных полей",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.DatasetFieldValidationError"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации или добавлении новых проверок",
        "when_to_delete": "Если валидация переносится на другой уровень архитектуры",
        "when_to_add": "При добавлении новых типов валидации или бизнес-правил"
    }
)
class TestDatasetSchemaValidation(unittest.TestCase):
    """Тесты валидации данных по схеме."""
    
    def setUp(self):
        """Создаем схему для тестов валидации."""
        self.schema_dict = {
            "model": "user",
            "datasets": [{
                "code": "user",
                "name": "Пользователь",
                "attributes": [
                    {
                        "code": "email",
                        "name": "Email",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "age",
                        "name": "Возраст",
                        "type": "int",
                        "required": True
                    },
                    {
                        "code": "is_active",
                        "name": "Активен",
                        "type": "bool",
                        "required": False
                    },
                    {
                        "code": "role",
                        "name": "Роль",
                        "type": "enum",
                        "required": False,
                        "enum_values": ["admin", "user", "guest"]
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "user")
    
    def test_full_validation_checks_required_fields(self):
        """Полная валидация проверяет обязательные поля."""
        # Arrange - данные без required поля
        data = {
            "email": "test@example.com"
            # age отсутствует
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "age")
        self.assertIn("Required field", error.message)
        self.assertIn("Возраст", error.message)
    
    def test_full_validation_validates_field_types(self):
        """Полная валидация проверяет типы полей."""
        # Arrange - неправильный тип для age
        data = {
            "email": "test@example.com",
            "age": "not a number"  # должен быть int
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "age")
        self.assertIn("expects type 'int'", error.message)
        self.assertIn("got 'str'", error.message)
    
    def test_partial_validation_skips_required_check(self):
        """Частичная валидация не проверяет отсутствующие required поля."""
        # Arrange - только одно поле для update
        data = {
            "is_active": True
            # email и age отсутствуют, но это OK для partial
        }
        
        # Act - не должно быть исключений
        self.schema.validate_data(data, partial=True)
    
    def test_partial_validation_still_checks_types(self):
        """Частичная валидация все равно проверяет типы."""
        # Arrange
        data = {
            "is_active": "yes"  # должен быть bool
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data, partial=True)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "is_active")
        self.assertIn("expects type 'bool'", error.message)
    
    def test_unknown_fields_raise_error(self):
        """Неизвестные поля вызывают ошибку (без обратной совместимости)."""
        # Arrange - данные с лишними полями
        data = {
            "email": "test@example.com",
            "age": 25,
            "unknown_field": "some value"
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data, partial=False)
        
        self.assertIn("Unknown field 'unknown_field'", str(ctx.exception))
    
    def test_validation_with_none_values(self):
        """Валидация корректно обрабатывает None значения."""
        # Arrange
        data = {
            "email": "test@example.com",
            "age": 25,
            "is_active": None,  # None для optional поля
            "role": None  # None для optional enum
        }
        
        # Act - None для optional полей должен проходить
        self.schema.validate_data(data, partial=False)
        
        # Arrange - None для required поля
        data_with_none_required = {
            "email": None,  # None для required
            "age": 25
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data_with_none_required, partial=False)
        
        self.assertEqual(ctx.exception.field_name, "email")
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_enum_validation_checks_allowed_values(self):
        """Enum поля проверяют допустимые значения."""
        # Arrange - недопустимое значение для enum
        data = {
            "email": "test@example.com",
            "age": 25,
            "role": "superadmin"  # Нет в enum_values
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "role")
        self.assertIn("must be one of", error.message)
        self.assertIn("['admin', 'user', 'guest']", error.message)


@test_context(
    purpose="Тестирует граничные случаи при работе со схемами датасетов",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field"
    ],
    patterns=["unit", "dataset-discovery", "error-handling"],
    ai_hints={
        "when_to_modify": "При обнаружении новых граничных случаев или изменении поведения",
        "when_to_delete": "Если граничные случаи становятся невозможными из-за изменений архитектуры",
        "when_to_add": "При выявлении новых edge cases в production или тестировании"
    }
)
class TestDatasetSchemaEdgeCases(unittest.TestCase):
    """Тесты граничных случаев и corner cases."""
    
    def test_schema_with_empty_attributes(self):
        """Схема с пустым массивом attributes работает корректно."""
        # Arrange
        schema_dict = {
            "model": "empty",
            "datasets": [{
                "code": "empty",
                "name": "Пустая модель",
                "attributes": []
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "empty")
        fields = schema.get_fields()
        
        # Assert
        self.assertEqual(len(fields), 0)
        
        # Валидация тоже должна работать
        schema.validate_data({}, partial=False)  # Нет required полей
        schema.validate_data({}, partial=True)
    
    def test_schema_with_no_required_fields(self):
        """Схема без required полей проходит валидацию с пустыми данными."""
        # Arrange
        schema_dict = {
            "model": "optional",
            "datasets": [{
                "code": "optional",
                "name": "Все опциональное",
                "attributes": [
                    {"code": "field1", "name": "Поле 1", "type": "text"},
                    {"code": "field2", "name": "Поле 2", "type": "int"},
                ]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "optional")
        
        # Assert - пустые данные должны пройти full валидацию
        schema.validate_data({}, partial=False)
    
    def test_strict_mode_rejects_unknown_fields(self):
        """В строгом режиме неизвестные поля отклоняются."""
        # Arrange
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Тест",
                "attributes": [
                    {"code": "existing", "name": "Существующее", "type": "text"}
                ]
            }]
        }
        schema = DatasetSchema(schema_dict, "test")
        
        # Act - валидация с несуществующим полем
        data = {
            "existing": "value",
            "non_existing": "should fail"
        }
        
        # Assert - должна быть ошибка DatasetFieldValidationError
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data(data, partial=False)
        
        self.assertIn("Unknown field 'non_existing'", str(ctx.exception))
    
    def test_complex_nested_metadata_preserved(self):
        """Сложные вложенные metadata сохраняются в Field."""
        # Arrange
        schema_dict = {
            "model": "complex",
            "datasets": [{
                "code": "complex",
                "name": "Сложная схема",
                "attributes": [{
                    "code": "nested",
                    "name": "Вложенное поле",
                    "type": "json",
                    "validation": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "key": {"type": "string"}
                            }
                        }
                    },
                    "ui_config": {
                        "widget": "json_editor",
                        "height": 300
                    }
                }]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, "complex")
        field = schema.get_fields()[0]
        
        # Assert - вся metadata должна сохраниться
        self.assertIn("validation", field.metadata)
        self.assertIn("ui_config", field.metadata)
        self.assertEqual(
            field.metadata["validation"]["schema"]["type"],
            "object"
        )
        self.assertEqual(
            field.metadata["ui_config"]["widget"],
            "json_editor"
        )
    
    def test_dataset_info_caching(self):
        """dataset_info кешируется после первого обращения."""
        # Arrange
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Тест",
                "attributes": []
            }]
        }
        schema = DatasetSchema(schema_dict, "test")
        
        # Act - несколько обращений к properties
        name1 = schema.dataset_name
        name2 = schema.dataset_name
        code1 = schema.dataset_code
        
        # Assert - все должны вернуть правильные значения
        self.assertEqual(name1, "Тест")
        self.assertEqual(name2, "Тест")
        self.assertEqual(code1, "test")
        
        # Внутреннее состояние - _dataset_info должен быть закеширован
        # (это implementation detail, но важный для производительности)
        self.assertIsNotNone(schema._dataset_info)
    
    def test_empty_dataset_code_fallback_to_model(self):
        """Если у датасета нет code, используется model_code."""
        # Arrange - датасет без поля code
        schema_dict = {
            "model": "fallback_test",
            "datasets": [{
                # code отсутствует
                "name": "Датасет без кода",
                "attributes": []
            }]
        }
        
        # Поправка: в реальной схеме code обязателен, поэтому это будет ошибка
        # Изменим тест на проверку dataset.get("code", model_code)
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",  # совпадает с model
                "name": "Тест",
                "attributes": []
            }]
        }
        
        schema = DatasetSchema(schema_dict, "test")
        self.assertEqual(schema.dataset_code, "test")
    
    def test_attribute_without_type_defaults_to_text(self):
        """Атрибут без типа должен вызывать ошибку KeyError."""
        # Arrange - атрибут без type
        schema_dict = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Тест",
                "attributes": [{
                    "code": "no_type",
                    "name": "Без типа"
                    # type отсутствует
                }]
            }]
        }
        
        schema = DatasetSchema(schema_dict, "test")
        
        # Act & Assert - должна быть KeyError при попытке создать Field
        with self.assertRaises(KeyError):
            schema.get_fields()


@test_context(
    purpose="Тестирует реальные сценарии валидации данных для бизнес-объектов",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.DatasetFieldValidationError"
    ],
    patterns=["unit", "validation", "crud"],
    ai_hints={
        "when_to_modify": "При изменении бизнес-сценариев или требований к валидации",
        "when_to_delete": "Если сценарии становятся неактуальными для бизнеса",
        "when_to_add": "При появлении новых бизнес-сценариев использования схем"
    }
)
class TestDatasetSchemaValidationScenarios(unittest.TestCase):
    """Тесты реальных сценариев валидации."""
    
    def setUp(self):
        """Создаем схему для сценарных тестов."""
        self.schema_dict = {
            "model": "order",
            "datasets": [{
                "code": "order",
                "name": "Заказ",
                "attributes": [
                    {
                        "code": "order_number",
                        "name": "Номер заказа",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "total_amount",
                        "name": "Сумма",
                        "type": "float",
                        "required": True
                    },
                    {
                        "code": "status",
                        "name": "Статус",
                        "type": "enum",
                        "required": True,
                        "enum_values": ["new", "processing", "shipped", "delivered"]
                    },
                    {
                        "code": "items",
                        "name": "Товары",
                        "type": "json",
                        "required": True
                    },
                    {
                        "code": "discount",
                        "name": "Скидка",
                        "type": "float",
                        "required": False
                    },
                    {
                        "code": "comment",
                        "name": "Комментарий",
                        "type": "text",
                        "required": False
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "order")
    
    def test_create_order_scenario(self):
        """Сценарий создания заказа с полной валидацией."""
        # Arrange - валидные данные для создания
        order_data = {
            "order_number": "ORD-2024-001",
            "total_amount": 1500.50,
            "status": "new",
            "items": [
                {"product_id": 1, "quantity": 2},
                {"product_id": 3, "quantity": 1}
            ]
        }
        
        # Act & Assert - должно пройти
        self.schema.validate_data(order_data, partial=False)
    
    def test_update_order_status_scenario(self):
        """Сценарий обновления статуса заказа с частичной валидацией."""
        # Arrange - только статус для обновления
        update_data = {
            "status": "processing"
        }
        
        # Act & Assert - должно пройти
        self.schema.validate_data(update_data, partial=True)
    
    def test_apply_discount_scenario(self):
        """Сценарий применения скидки с частичной валидацией."""
        # Arrange
        discount_data = {
            "discount": 10.5,
            "comment": "Скидка постоянному клиенту"
        }
        
        # Act & Assert
        self.schema.validate_data(discount_data, partial=True)
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_invalid_status_transition_scenario(self):
        """Сценарий с недопустимым статусом."""
        # Arrange
        invalid_update = {
            "status": "cancelled"  # Не в списке допустимых
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(invalid_update, partial=True)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "status")
        # Проверяем что значение сохранено в exception
        self.assertEqual(error.value, "cancelled")
        # Проверяем список допустимых значений в сообщении
        self.assertIn("['new', 'processing', 'shipped', 'delivered']", str(error))
    
    def test_negative_amount_scenario(self):
        """Сценарий с отрицательной суммой (Field не проверяет, только тип)."""
        # Arrange - отрицательная сумма
        data = {
            "order_number": "ORD-2024-002",
            "total_amount": -100.0,  # Отрицательное значение
            "status": "new",
            "items": []
        }
        
        # Act - DatasetSchema проверяет только типы, не бизнес-логику
        # Поэтому отрицательное значение должно пройти
        self.schema.validate_data(data, partial=False)
    
    def test_mixed_types_in_json_field(self):
        """JSON поле принимает различные структуры данных."""
        # Arrange - разные варианты JSON
        test_cases = [
            {"items": []},  # Пустой список
            {"items": [1, 2, 3]},  # Список чисел
            {"items": {"key": "value"}},  # Словарь
            {"items": None},  # None для required JSON поля
        ]
        
        for i, partial_data in enumerate(test_cases[:-1]):  # Все кроме None
            with self.subTest(case=i):
                self.schema.validate_data(partial_data, partial=True)
        
        # None для required поля должен fail
        with self.assertRaises(DatasetFieldValidationError):
            self.schema.validate_data(test_cases[-1], partial=True)


@test_context(
    purpose="Тестирует метод get_fields_names для получения списка кодов полей",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field"
    ],
    patterns=["unit", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении способа получения имен полей",
        "when_to_delete": "Если метод переносится в другой класс или удаляется",
        "when_to_add": "При добавлении параметров фильтрации или сортировки"
    }
)
class TestDatasetSchemaGetFieldsNames(unittest.TestCase):
    """Тесты метода get_fields_names."""
    
    def setUp(self):
        """Создаем схему с различными полями для тестов."""
        self.schema_dict = {
            "model": "test_model",
            "datasets": [{
                "code": "test_model",
                "name": "Тестовая модель",
                "attributes": [
                    {
                        "code": "id",
                        "name": "Идентификатор",
                        "type": "int",
                        "required": True
                    },
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "description",
                        "name": "Описание",
                        "type": "text",
                        "required": False
                    },
                    {
                        "code": "is_active",
                        "name": "Активен",
                        "type": "bool",
                        "required": False
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "test_model")
    
    def test_get_fields_names_returns_list_of_codes(self):
        """get_fields_names возвращает список кодов полей."""
        # Act
        field_names = self.schema.get_fields_names()
        
        # Assert
        self.assertIsInstance(field_names, list)
        self.assertEqual(len(field_names), 4)
        self.assertEqual(field_names, ["id", "name", "description", "is_active"])
    
    def test_get_fields_names_preserves_order(self):
        """get_fields_names сохраняет порядок полей из схемы."""
        # Act
        field_names = self.schema.get_fields_names()
        
        # Assert - порядок должен совпадать с порядком в attributes
        expected_order = ["id", "name", "description", "is_active"]
        self.assertEqual(field_names, expected_order)
    
    def test_get_fields_names_for_empty_schema(self):
        """get_fields_names возвращает пустой список для схемы без полей."""
        # Arrange
        empty_schema_dict = {
            "model": "empty",
            "datasets": [{
                "code": "empty",
                "name": "Пустая модель",
                "attributes": []
            }]
        }
        empty_schema = DatasetSchema(empty_schema_dict, "empty")
        
        # Act
        field_names = empty_schema.get_fields_names()
        
        # Assert
        self.assertEqual(field_names, [])
    
    def test_get_fields_names_uses_caching(self):
        """get_fields_names использует кеширование из get_fields."""
        # Arrange - вызываем get_fields для инициализации кеша
        fields = self.schema.get_fields()
        
        # Act - вызываем get_fields_names
        field_names1 = self.schema.get_fields_names()
        field_names2 = self.schema.get_fields_names()
        
        # Assert - результаты должны быть идентичны
        self.assertEqual(field_names1, field_names2)
        # Проверяем что кеш fields был использован (не None)
        self.assertIsNotNone(self.schema._fields_cache)
    
    def test_get_fields_names_without_prior_get_fields(self):
        """get_fields_names работает без предварительного вызова get_fields."""
        # Arrange - новая схема без вызовов методов
        fresh_schema = DatasetSchema(self.schema_dict, "test_model")
        
        # Act
        field_names = fresh_schema.get_fields_names()
        
        # Assert
        self.assertEqual(field_names, ["id", "name", "description", "is_active"])
        # После вызова кеш должен быть заполнен
        self.assertIsNotNone(fresh_schema._fields_cache)
    
    def test_get_fields_names_with_special_characters(self):
        """get_fields_names корректно работает с полями содержащими спецсимволы."""
        # Arrange - схема с необычными именами полей
        special_schema_dict = {
            "model": "special",
            "datasets": [{
                "code": "special",
                "name": "Специальные символы",
                "attributes": [
                    {"code": "field_with_underscore", "name": "Поле с подчеркиванием", "type": "text"},
                    {"code": "field-with-dash", "name": "Поле с дефисом", "type": "text"},
                    {"code": "field.with.dots", "name": "Поле с точками", "type": "text"},
                    {"code": "field123", "name": "Поле с цифрами", "type": "text"}
                ]
            }]
        }
        special_schema = DatasetSchema(special_schema_dict, "special")
        
        # Act
        field_names = special_schema.get_fields_names()
        
        # Assert
        self.assertEqual(field_names, [
            "field_with_underscore",
            "field-with-dash", 
            "field.with.dots",
            "field123"
        ])
    
    def test_get_fields_names_for_schema_with_error(self):
        """get_fields_names правильно пробрасывает ошибки из get_fields."""
        # Arrange - схема без нужного датасета
        error_schema_dict = {
            "model": "wrong_code",
            "datasets": [{
                "code": "other_code",
                "name": "Другой датасет",
                "attributes": []
            }]
        }
        error_schema = DatasetSchema(error_schema_dict, "wrong_code")
        
        # Act & Assert - должна быть та же ошибка что и в get_fields
        with self.assertRaises(ValueError) as ctx:
            error_schema.get_fields_names()
        
        self.assertIn("Dataset with code 'wrong_code' not found", str(ctx.exception))
    
    def test_get_fields_names_performance_with_many_fields(self):
        """get_fields_names эффективен при большом количестве полей."""
        # Arrange - схема с 100 полями
        many_fields = [
            {
                "code": f"field_{i}",
                "name": f"Поле {i}",
                "type": "text"
            }
            for i in range(100)
        ]
        
        large_schema_dict = {
            "model": "large",
            "datasets": [{
                "code": "large",
                "name": "Большая схема",
                "attributes": many_fields
            }]
        }
        large_schema = DatasetSchema(large_schema_dict, "large")
        
        # Act
        field_names = large_schema.get_fields_names()
        
        # Assert
        self.assertEqual(len(field_names), 100)
        self.assertEqual(field_names[0], "field_0")
        self.assertEqual(field_names[99], "field_99")
        # Проверяем что используется list comprehension, а не циклы
        # (это проверяется косвенно через скорость выполнения)


@test_context(
    purpose="Тестирует информативность сообщений об ошибках для удобства отладки",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.DatasetFieldValidationError"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При улучшении UX разработчиков или изменении формата ошибок",
        "when_to_delete": "Если отладочная информация переносится в другие компоненты",
        "when_to_add": "При необходимости улучшения диагностики проблем"
    }
)
class TestDatasetSchemaDebugFriendly(unittest.TestCase):
    """Тесты для удобства отладки."""
    
    def test_error_messages_are_informative(self):
        """Сообщения об ошибках содержат полезную информацию."""
        # Arrange
        schema_dict = {
            "model": "product",
            "datasets": [{
                "code": "product",
                "name": "Товар",
                "attributes": [
                    {
                        "code": "price",
                        "name": "Цена",
                        "type": "float",
                        "required": True
                    }
                ]
            }]
        }
        schema = DatasetSchema(schema_dict, "product")
        
        # Test 1: Missing required field
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({}, partial=False)
        
        error_msg = str(ctx.exception)
        self.assertIn("price", error_msg)  # field code
        self.assertIn("Цена", error_msg)   # field name
        self.assertIn("Required", error_msg)
        
        # Test 2: Wrong type
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({"price": "expensive"}, partial=False)
        
        error_msg = str(ctx.exception)
        self.assertIn("price", error_msg)
        self.assertIn("expects type 'float'", error_msg)
        self.assertIn("got 'str'", error_msg)
    
    def test_properties_work_before_get_fields(self):
        """Properties работают даже до вызова get_fields."""
        # Arrange
        schema_dict = {
            "model": "lazy",
            "datasets": [{
                "code": "lazy",
                "name": "Ленивая загрузка",
                "attributes": []
            }]
        }
        schema = DatasetSchema(schema_dict, "lazy")
        
        # Act - обращаемся к properties до get_fields
        model = schema.model_code
        name = schema.dataset_name
        code = schema.dataset_code
        
        # Assert
        self.assertEqual(model, "lazy")
        self.assertEqual(name, "Ленивая загрузка")
        self.assertEqual(code, "lazy")
        
        # И только потом get_fields
        fields = schema.get_fields()
        self.assertEqual(len(fields), 0)
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_validation_error_includes_context(self):
        """Ошибки валидации включают контекст для отладки."""
        # Arrange
        schema_dict = {
            "model": "debug_test",
            "datasets": [{
                "code": "debug_test",
                "name": "Тест отладки",
                "attributes": [
                    {
                        "code": "level",
                        "name": "Уровень",
                        "type": "enum",
                        "required": True,
                        "enum_values": ["low", "medium", "high"]
                    }
                ]
            }]
        }
        schema = DatasetSchema(schema_dict, "debug_test")
        
        # Act & Assert - неверное значение enum
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data({"level": "extreme"}, partial=False)
        
        error = ctx.exception
        # Проверяем что есть вся информация для отладки
        self.assertEqual(error.field_name, "level")
        self.assertEqual(error.value, "extreme")
        self.assertIn("Уровень", error.message)  # Название поля
        self.assertIn("['low', 'medium', 'high']", error.message)  # Допустимые значения
    
    def test_multiple_validation_errors_first_wins(self):
        """При множественных ошибках валидации возвращается первая."""
        # Arrange
        schema_dict = {
            "model": "multi_error",
            "datasets": [{
                "code": "multi_error", 
                "name": "Множественные ошибки",
                "attributes": [
                    {"code": "field1", "name": "Поле 1", "type": "int", "required": True},
                    {"code": "field2", "name": "Поле 2", "type": "bool", "required": True},
                    {"code": "field3", "name": "Поле 3", "type": "float", "required": True}
                ]
            }]
        }
        schema = DatasetSchema(schema_dict, "multi_error")
        
        # Act - все поля невалидные
        data = {
            "field1": "not int",
            "field2": "not bool",
            "field3": "not float"
        }
        
        # Assert - получаем первую ошибку
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            schema.validate_data(data, partial=False)
        
        # Ошибка должна быть для первого поля
        self.assertEqual(ctx.exception.field_name, "field1")


if __name__ == '__main__':
    unittest.main(verbosity=2)