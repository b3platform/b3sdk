"""
Тесты для класса DatasetSchema - парсинг и валидация схем Big3.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from typing import Dict, Any, List

# Импорт классов, которые еще не существуют (TDD RED phase)
from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.core.field import Field
from b3sdk.types.exceptions import DatasetFieldValidationError


class TestDatasetSchemaBasics(unittest.TestCase):
    """Тесты базовой функциональности парсинга схемы."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        self.valid_schema = {
            "model": "test_model",
            "datasets": [
                {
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
                            "type": "text",
                            "required": True
                        },
                        {
                            "code": "description",
                            "name": "Описание",
                            "type": "text",
                            "required": False
                        }
                    ]
                }
            ]
        }
    
    def test_create_schema_from_dict(self):
        """DatasetSchema должен создаваться из валидного словаря."""
        schema = DatasetSchema(self.valid_schema)
        self.assertIsInstance(schema, DatasetSchema)
    
    def test_model_code_property(self):
        """Свойство model_code должно возвращать код модели."""
        schema = DatasetSchema(self.valid_schema)
        self.assertEqual(schema.model_code, "test_model")
    
    def test_model_code_default_docitem(self):
        """Если model не указан, должен использоваться docitem по умолчанию."""
        schema_without_model = {
            "datasets": [
                {
                    "code": "docitem",
                    "name": "Документ",
                    "attributes": []
                }
            ]
        }
        schema = DatasetSchema(schema_without_model)
        self.assertEqual(schema.model_code, "docitem")
    
    def test_dataset_code_property(self):
        """Свойство dataset_code должно возвращать код основного датасета."""
        schema = DatasetSchema(self.valid_schema)
        self.assertEqual(schema.dataset_code, "test_model")
    
    def test_dataset_name_property(self):
        """Свойство dataset_name должно возвращать название основного датасета."""
        schema = DatasetSchema(self.valid_schema)
        self.assertEqual(schema.dataset_name, "Тестовая модель")
    
    def test_main_dataset_not_found(self):
        """Должна быть ошибка если основной датасет не найден."""
        schema_wrong_dataset = {
            "model": "test_model",
            "datasets": [
                {
                    "code": "other_model",
                    "name": "Другая модель",
                    "attributes": []
                }
            ]
        }
        schema = DatasetSchema(schema_wrong_dataset)
        with self.assertRaises(ValueError) as ctx:
            _ = schema.dataset_code
        
        self.assertIn("test_model", str(ctx.exception))
        self.assertIn("not found", str(ctx.exception))


class TestDatasetSchemaFields(unittest.TestCase):
    """Тесты построения полей из схемы."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        self.schema_dict = {
            "model": "product",
            "datasets": [
                {
                    "code": "product",
                    "name": "Товары",
                    "attributes": [
                        {
                            "code": "name",
                            "name": "Название",
                            "type": "text",
                            "required": True
                        },
                        {
                            "code": "price",
                            "name": "Цена",
                            "type": "float",
                            "required": True
                        },
                        {
                            "code": "is_active",
                            "name": "Активен",
                            "type": "bool"
                        },
                        {
                            "code": "category",
                            "name": "Категория",
                            "type": "enum",
                            "enum_values": ["electronics", "clothing", "food"]
                        }
                    ]
                }
            ]
        }
    
    def test_get_fields_basic(self):
        """get_fields должен возвращать список Field объектов."""
        schema = DatasetSchema(self.schema_dict)
        fields = schema.get_fields()
        
        self.assertIsInstance(fields, list)
        self.assertEqual(len(fields), 4)
        
        # Проверяем что все элементы - Field
        for field in fields:
            self.assertIsInstance(field, Field)
    
    def test_get_fields_correct_data(self):
        """Поля должны содержать корректные данные из схемы."""
        schema = DatasetSchema(self.schema_dict)
        fields = schema.get_fields()
        
        # Находим поле name
        name_field = next(f for f in fields if f.code == "name")
        self.assertEqual(name_field.name, "Название")
        self.assertEqual(name_field.type_string, "text")
        self.assertEqual(name_field.field_type, str)
        self.assertTrue(name_field.required)
        
        # Находим поле price
        price_field = next(f for f in fields if f.code == "price")
        self.assertEqual(price_field.field_type, float)
        self.assertEqual(price_field.type_string, "float")
        
        # Находим поле is_active (не required)
        active_field = next(f for f in fields if f.code == "is_active")
        self.assertFalse(active_field.required)
    
    def test_fields_caching(self):
        """get_fields должен кешировать результат."""
        schema = DatasetSchema(self.schema_dict)
        
        # Первый вызов
        fields1 = schema.get_fields()
        # Второй вызов
        fields2 = schema.get_fields()
        
        # Должны вернуться те же объекты (не пересоздаваться)
        self.assertIs(fields1, fields2)
    
    def test_field_type_mapping(self):
        """Типы Big3 должны корректно мапиться в Python типы."""
        schema_with_types = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Test",
                "attributes": [
                    {"code": "f1", "name": "F1", "type": "int"},
                    {"code": "f2", "name": "F2", "type": "text"},
                    {"code": "f3", "name": "F3", "type": "float"},
                    {"code": "f4", "name": "F4", "type": "bool"},
                    {"code": "f5", "name": "F5", "type": "date_time"},
                    {"code": "f6", "name": "F6", "type": "json"},
                    {"code": "f7", "name": "F7", "type": "object"},
                    {"code": "f8", "name": "F8", "type": "enum"},
                    {"code": "f9", "name": "F9", "type": "unknown_type"}
                ]
            }]
        }
        
        schema = DatasetSchema(schema_with_types)
        fields = schema.get_fields()
        
        type_map = {f.code: f.field_type for f in fields}
        
        self.assertEqual(type_map["f1"], int)
        self.assertEqual(type_map["f2"], str)
        self.assertEqual(type_map["f3"], float)
        self.assertEqual(type_map["f4"], bool)
        self.assertEqual(type_map["f5"], str)  # date_time пока как str
        self.assertEqual(type_map["f6"], dict)
        self.assertEqual(type_map["f7"], dict)
        self.assertEqual(type_map["f8"], str)
        self.assertEqual(type_map["f9"], str)  # unknown по умолчанию str
    
    def test_field_metadata_preserved(self):
        """Метаданные поля должны сохраняться в Field.metadata."""
        schema = DatasetSchema(self.schema_dict)
        fields = schema.get_fields()
        
        # Находим enum поле
        category_field = next(f for f in fields if f.code == "category")
        
        # Проверяем что метаданные сохранены
        self.assertIn("enum_values", category_field.metadata)
        self.assertEqual(
            category_field.metadata["enum_values"],
            ["electronics", "clothing", "food"]
        )
        
        # Проверяем что все атрибуты сохранены
        self.assertEqual(category_field.metadata["code"], "category")
        self.assertEqual(category_field.metadata["name"], "Категория")
        self.assertEqual(category_field.metadata["type"], "enum")
    
    def test_empty_attributes(self):
        """Пустой список атрибутов должен возвращать пустой список полей."""
        schema_empty = {
            "model": "empty",
            "datasets": [{
                "code": "empty",
                "name": "Empty",
                "attributes": []
            }]
        }
        
        schema = DatasetSchema(schema_empty)
        fields = schema.get_fields()
        
        self.assertEqual(fields, [])


class TestDatasetSchemaValidationFull(unittest.TestCase):
    """Тесты полной валидации данных (full mode)."""
    
    def setUp(self):
        """Подготовка схемы для тестов валидации."""
        self.schema_dict = {
            "model": "user",
            "datasets": [{
                "code": "user",
                "name": "Пользователи",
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
                        "code": "bio",
                        "name": "О себе",
                        "type": "text",
                        "required": False
                    },
                    {
                        "code": "role",
                        "name": "Роль",
                        "type": "enum",
                        "enum_values": ["admin", "user", "guest"],
                        "required": True
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict)
    
    def test_validate_data_full_valid(self):
        """Валидные данные должны проходить полную валидацию."""
        valid_data = {
            "email": "test@example.com",
            "age": 25,
            "role": "user"
        }
        
        # Не должно быть исключений
        self.schema.validate_data(valid_data, partial=False)
    
    def test_validate_required_field_missing(self):
        """При отсутствии required поля должна быть ошибка."""
        data_missing_email = {
            "age": 25,
            "role": "user"
            # email отсутствует
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data_missing_email, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "email")
        self.assertIn("Required field", str(error))
        self.assertIn("Email", str(error))
    
    def test_validate_field_type_error(self):
        """При неверном типе поля должна быть ошибка."""
        data_wrong_type = {
            "email": "test@example.com",
            "age": "not a number",  # Должно быть int
            "role": "user"
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data_wrong_type, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "age")
        self.assertIn("expects type", str(error))
        self.assertIn("int", str(error))
    
    def test_validate_enum_invalid_value(self):
        """Enum поле должно отклонять недопустимые значения."""
        data_wrong_enum = {
            "email": "test@example.com",
            "age": 25,
            "role": "superadmin"  # Не в списке допустимых
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(data_wrong_enum, partial=False)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "role")
        self.assertIn("must be one of", str(error))
    
    def test_validate_unknown_fields_ignored(self):
        """Неизвестные поля должны игнорироваться."""
        data_with_extra = {
            "email": "test@example.com",
            "age": 25,
            "role": "user",
            "unknown_field": "some value",
            "another_unknown": 123
        }
        
        # Не должно быть исключений
        self.schema.validate_data(data_with_extra, partial=False)
    
    def test_validate_optional_field_none(self):
        """Необязательные поля могут быть None."""
        data_with_none = {
            "email": "test@example.com",
            "age": 25,
            "role": "user",
            "bio": None
        }
        
        # Не должно быть исключений
        self.schema.validate_data(data_with_none, partial=False)


class TestDatasetSchemaValidationPartial(unittest.TestCase):
    """Тесты частичной валидации данных (partial mode)."""
    
    def setUp(self):
        """Подготовка схемы для тестов."""
        self.schema_dict = {
            "model": "product",
            "datasets": [{
                "code": "product",
                "name": "Товары",
                "attributes": [
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "price",
                        "name": "Цена",
                        "type": "float",
                        "required": True
                    },
                    {
                        "code": "stock",
                        "name": "Остаток",
                        "type": "int",
                        "required": True
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict)
    
    def test_validate_data_partial_mode(self):
        """В partial режиме required поля не обязательны."""
        partial_data = {
            "name": "Новое название"
            # price и stock отсутствуют, но это OK в partial mode
        }
        
        # Не должно быть исключений
        self.schema.validate_data(partial_data, partial=True)
    
    def test_validate_partial_only_provided_fields(self):
        """В partial режиме валидируются только переданные поля."""
        partial_data = {
            "price": 99.99,
            "stock": 10
        }
        
        # Не должно быть исключений
        self.schema.validate_data(partial_data, partial=True)
    
    def test_validate_partial_with_errors(self):
        """В partial режиме ошибки в переданных полях все равно проверяются."""
        partial_data_with_error = {
            "price": "not a number"  # Неверный тип
        }
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.schema.validate_data(partial_data_with_error, partial=True)
        
        error = ctx.exception
        self.assertEqual(error.field_name, "price")
        self.assertIn("expects type", str(error))
    
    def test_validate_partial_empty_data(self):
        """Пустые данные должны проходить partial валидацию."""
        empty_data = {}
        
        # Не должно быть исключений
        self.schema.validate_data(empty_data, partial=True)


class TestDatasetSchemaEdgeCases(unittest.TestCase):
    """Тесты граничных случаев и ошибок."""
    
    def test_invalid_schema_structure_no_datasets(self):
        """Схема без поля datasets должна вызывать ошибку."""
        invalid_schema = {
            "model": "test"
            # Нет поля datasets
        }
        
        schema = DatasetSchema(invalid_schema)
        with self.assertRaises(ValueError):
            _ = schema.dataset_code
    
    def test_invalid_schema_structure_empty_datasets(self):
        """Схема с пустым массивом datasets должна вызывать ошибку."""
        empty_datasets = {
            "model": "test",
            "datasets": []
        }
        
        schema = DatasetSchema(empty_datasets)
        with self.assertRaises(ValueError):
            _ = schema.dataset_code
    
    def test_dataset_without_attributes(self):
        """Датасет без поля attributes должен возвращать пустой список полей."""
        schema_no_attrs = {
            "model": "test",
            "datasets": [{
                "code": "test",
                "name": "Test"
                # Нет поля attributes
            }]
        }
        
        schema = DatasetSchema(schema_no_attrs)
        fields = schema.get_fields()
        self.assertEqual(fields, [])
    
    def test_multiple_datasets_correct_selection(self):
        """При нескольких датасетах должен выбираться тот, где code == model."""
        multi_dataset = {
            "model": "target",
            "datasets": [
                {
                    "code": "other",
                    "name": "Другой",
                    "attributes": [
                        {"code": "f1", "name": "F1", "type": "text"}
                    ]
                },
                {
                    "code": "target",
                    "name": "Целевой",
                    "attributes": [
                        {"code": "f2", "name": "F2", "type": "int"}
                    ]
                }
            ]
        }
        
        schema = DatasetSchema(multi_dataset)
        self.assertEqual(schema.dataset_code, "target")
        self.assertEqual(schema.dataset_name, "Целевой")
        
        fields = schema.get_fields()
        self.assertEqual(len(fields), 1)
        self.assertEqual(fields[0].code, "f2")


if __name__ == '__main__':
    unittest.main()