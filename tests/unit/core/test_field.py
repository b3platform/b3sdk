"""
Тесты для класса Field - представления поля датасета.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from typing import Any, Dict

# Импорт класса, который еще не существует (TDD RED phase)
from b3sdk.core.field import Field
from b3sdk.types.exceptions import DatasetFieldValidationError


class TestFieldBasics(unittest.TestCase):
    """Тесты базовой функциональности Field."""
    
    def test_field_creation(self):
        """Field должен создаваться с обязательными параметрами."""
        field = Field(
            code="name",
            name="Имя",
            field_type=str,
            type_string="text"
        )
        self.assertEqual(field.code, "name")
        self.assertEqual(field.name, "Имя")
        self.assertEqual(field.field_type, str)
        self.assertEqual(field.type_string, "text")
        self.assertFalse(field.required)
        self.assertEqual(field.metadata, {})
    
    def test_field_creation_with_required(self):
        """Field должен поддерживать флаг обязательности."""
        field = Field(
            code="email",
            name="Email",
            field_type=str,
            type_string="text",
            required=True
        )
        self.assertTrue(field.required)
    
    def test_field_immutability(self):
        """Field должен быть immutable."""
        field = Field(code="test", name="Test", field_type=str, type_string="text")
        with self.assertRaises(AttributeError):
            field.code = "changed"
        with self.assertRaises(AttributeError):
            field.required = True
    
    def test_field_with_metadata(self):
        """Field должен хранить произвольные метаданные."""
        metadata = {"max_length": 100, "pattern": "^[A-Z]"}
        field = Field(
            code="test",
            name="Test", 
            field_type=str,
            type_string="text",
            metadata=metadata
        )
        self.assertEqual(field.metadata["max_length"], 100)
        self.assertEqual(field.metadata["pattern"], "^[A-Z]")


class TestFieldRequiredValidation(unittest.TestCase):
    """Тесты валидации обязательных полей."""
    
    def test_required_field_validation_none(self):
        """Обязательное поле должно отклонять None."""
        field = Field(
            code="email",
            name="Email",
            field_type=str,
            type_string="text",
            required=True
        )
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate(None)
        
        error = ctx.exception
        self.assertIn("Required field", str(error))
        self.assertIn("Email", str(error))
        self.assertEqual(error.field_name, "email")
        self.assertIsNone(error.value)
    
    def test_required_field_validation_empty_string(self):
        """Обязательное поле должно отклонять пустую строку."""
        field = Field(
            code="email",
            name="Email", 
            field_type=str,
            type_string="text",
            required=True
        )
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate("")
        
        error = ctx.exception
        self.assertIn("Required field", str(error))
        self.assertEqual(error.value, "")
    
    def test_optional_field_accepts_none(self):
        """Необязательное поле должно принимать None."""
        field = Field(
            code="description",
            name="Описание",
            field_type=str,
            type_string="text",
            required=False
        )
        field.validate(None)  # Не должно вызвать исключение
    
    def test_optional_field_accepts_empty_string(self):
        """Необязательное поле должно принимать пустую строку."""
        field = Field(
            code="description",
            name="Описание",
            field_type=str,
            type_string="text",
            required=False
        )
        field.validate("")  # Не должно вызвать исключение
    
    def test_required_field_accepts_value(self):
        """Обязательное поле должно принимать непустое значение."""
        field = Field(
            code="name",
            name="Имя",
            field_type=str,
            type_string="text",
            required=True
        )
        field.validate("John")  # Не должно вызвать исключение


class TestFieldTypeValidation(unittest.TestCase):
    """Тесты валидации типов."""
    
    def test_type_validation_string(self):
        """Поле типа text должно принимать строки и отклонять другие типы."""
        field = Field(code="name", name="Имя", field_type=str, type_string="text")
        
        # Должно принять строку
        field.validate("John")
        
        # Должно отклонить число
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate(123)
        
        error = ctx.exception
        self.assertIn("expects type 'text'", str(error))
        self.assertIn("got 'int'", str(error))
        self.assertEqual(error.field_name, "name")
        self.assertEqual(error.value, 123)
    
    def test_type_validation_numbers_interchangeable(self):
        """Числовые типы должны быть взаимозаменяемы (int/float)."""
        # Поле типа int должно принимать и int, и float
        int_field = Field(code="age", name="Возраст", field_type=int, type_string="int")
        int_field.validate(25)    # int OK
        int_field.validate(25.0)  # float тоже OK
        
        # Поле типа float должно принимать и float, и int
        float_field = Field(code="price", name="Цена", field_type=float, type_string="float")
        float_field.validate(100.5)  # float OK
        float_field.validate(100)    # int тоже OK
    
    def test_type_validation_with_none(self):
        """Валидация типа должна пропускать None для необязательных полей."""
        field = Field(
            code="optional_number",
            name="Необязательное число",
            field_type=int,
            type_string="int",
            required=False
        )
        field.validate(None)  # Не должно проверять тип для None
    
    def test_type_validation_boolean(self):
        """Поле типа boolean должно принимать только bool."""
        field = Field(code="is_active", name="Активен", field_type=bool, type_string="boolean")
        
        field.validate(True)
        field.validate(False)
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate(1)  # Числа не должны приниматься как bool
        
        self.assertIn("expects type 'boolean'", str(ctx.exception))


class TestFieldEnumValidation(unittest.TestCase):
    """Тесты валидации enum полей."""
    
    def test_enum_validation(self):
        """Поле типа enum должно проверять допустимые значения."""
        field = Field(
            code="status",
            name="Статус",
            field_type=str,
            type_string="enum",
            metadata={"enum_values": ["active", "inactive", "pending"]}
        )
        
        # Должно принять допустимые значения
        field.validate("active")
        field.validate("inactive")
        field.validate("pending")
        
        # Должно отклонить недопустимое значение
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate("unknown")
        
        error = ctx.exception
        self.assertIn("must be one of", str(error))
        self.assertIn("['active', 'inactive', 'pending']", str(error))
        self.assertEqual(error.field_name, "status")
        self.assertEqual(error.value, "unknown")
    
    def test_enum_without_values_in_metadata(self):
        """Enum поле без значений в metadata должно пропускать валидацию enum."""
        field = Field(
            code="status",
            name="Статус",
            field_type=str,
            type_string="enum",
            metadata={}  # Нет enum_values
        )
        
        # Должно принять любое строковое значение
        field.validate("anything")
        field.validate("unknown")
    
    def test_enum_validation_with_none(self):
        """Enum поле должно принимать None для необязательных полей."""
        field = Field(
            code="status",
            name="Статус",
            field_type=str,
            type_string="enum",
            required=False,
            metadata={"enum_values": ["active", "inactive"]}
        )
        
        field.validate(None)  # Не должно проверять enum для None


if __name__ == '__main__':
    unittest.main()