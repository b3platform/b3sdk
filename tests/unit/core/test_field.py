"""
Comprehensive unit тесты для класса Field.

Тестируем:
- Immutability через frozen dataclass
- Валидацию required/optional полей
- Проверку типов с учетом взаимозаменяемости int/float
- Валидацию enum значений
- Edge cases и corner cases
"""
import unittest
from dataclasses import FrozenInstanceError
from typing import Dict, Any

from b3sdk.core.field import Field
from b3sdk.types.exceptions import DatasetFieldValidationError
from tests import test_context


@test_context(
    purpose="Тестирует создание Field объектов с минимальными и полными параметрами",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении конструктора Field или добавлении новых параметров",
        "when_to_delete": "Если Field заменен другой реализацией",
        "when_to_add": "При добавлении новых способов создания Field объектов",
        "edge_cases": "Тестирует minimal и full параметры создания"
    }
)
class TestFieldCreation(unittest.TestCase):
    """Тесты создания Field объектов и базовых свойств."""
    
    def test_create_field_with_minimal_parameters(self):
        """Field создается с минимальным набором параметров."""
        # Act
        field = Field(
            code="name",
            name="Название",
            field_type=str,
            type_string="text"
        )
        
        # Assert
        self.assertEqual(field.code, "name")
        self.assertEqual(field.name, "Название")
        self.assertEqual(field.field_type, str)
        self.assertEqual(field.type_string, "text")
        self.assertEqual(field.required, False)  # Default
        self.assertEqual(field.metadata, {})  # Default
    
    def test_create_field_with_all_parameters(self):
        """Field создается со всеми параметрами."""
        # Arrange
        metadata = {"max_length": 100, "pattern": "[A-Z]+"}
        
        # Act
        field = Field(
            code="status",
            name="Статус",
            field_type=str,
            type_string="enum",
            required=True,
            metadata=metadata
        )
        
        # Assert
        self.assertEqual(field.code, "status")
        self.assertEqual(field.name, "Статус")
        self.assertEqual(field.field_type, str)
        self.assertEqual(field.type_string, "enum")
        self.assertEqual(field.required, True)
        self.assertEqual(field.metadata, metadata)
    
    def test_field_str_representation(self):
        """Field имеет читаемое строковое представление."""
        # Arrange
        field = Field(
            code="email",
            name="Email",
            field_type=str,
            type_string="text",
            required=True
        )
        
        # Act
        string_repr = str(field)
        
        # Assert - dataclass автоматически генерирует repr
        self.assertIn("code='email'", string_repr)
        self.assertIn("name='Email'", string_repr)
        self.assertIn("required=True", string_repr)


@test_context(
    purpose="Тестирует immutability Field объектов через frozen dataclass",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "dataclasses.FrozenInstanceError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении immutability механизма или добавлении новых полей",
        "when_to_delete": "Если Field перестанет быть immutable",
        "when_to_add": "При добавлении новых полей в Field dataclass",
        "technical_debt": "Проверяет что metadata может изменяться внутри frozen объекта"
    }
)
class TestFieldImmutability(unittest.TestCase):
    """Тесты immutability Field через frozen dataclass."""
    
    def setUp(self):
        """Создаем тестовый Field для проверки immutability."""
        self.field = Field(
            code="test_field",
            name="Тестовое поле",
            field_type=str,
            type_string="text"
        )
    
    def test_immutability_attempt_to_change_code_raises_error(self):
        """Попытка изменить code вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.code = "new_code"
    
    def test_immutability_attempt_to_change_name_raises_error(self):
        """Попытка изменить name вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.name = "Новое имя"
    
    def test_immutability_attempt_to_change_field_type_raises_error(self):
        """Попытка изменить field_type вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.field_type = int
    
    def test_immutability_attempt_to_change_type_string_raises_error(self):
        """Попытка изменить type_string вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.type_string = "int"
    
    def test_immutability_attempt_to_change_required_raises_error(self):
        """Попытка изменить required вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.required = True
    
    def test_immutability_attempt_to_change_metadata_raises_error(self):
        """Попытка изменить metadata вызывает FrozenInstanceError."""
        # Act & Assert
        with self.assertRaises(FrozenInstanceError):
            self.field.metadata = {"new": "metadata"}
    
    def test_metadata_dict_is_mutable_but_reference_is_frozen(self):
        """Содержимое metadata можно менять, но не саму ссылку."""
        # Arrange
        metadata = {"key": "value"}
        field = Field(
            code="test",
            name="Test",
            field_type=str,
            type_string="text",
            metadata=metadata
        )
        
        # Act - изменение содержимого работает
        field.metadata["new_key"] = "new_value"
        
        # Assert
        self.assertEqual(field.metadata["new_key"], "new_value")
        
        # Act & Assert - замена ссылки не работает
        with self.assertRaises(FrozenInstanceError):
            field.metadata = {"completely": "new"}


@test_context(
    purpose="Тестирует валидацию обязательных полей с различными значениями",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики проверки required полей",
        "when_to_delete": "Если required валидация перенесена в другое место",
        "when_to_add": "При поддержке новых типов данных для required полей",
        "edge_cases": "None, пустая строка, zero значения для числовых и boolean типов"
    }
)
class TestFieldRequiredValidation(unittest.TestCase):
    """Тесты валидации обязательных полей."""
    
    def setUp(self):
        """Создаем required и optional поля для тестов."""
        self.required_field = Field(
            code="required_field",
            name="Обязательное поле",
            field_type=str,
            type_string="text",
            required=True
        )
        
        self.optional_field = Field(
            code="optional_field",
            name="Опциональное поле",
            field_type=str,
            type_string="text",
            required=False
        )
    
    def test_validate_required_field_with_none_raises_validation_error(self):
        """Required поле с None вызывает DatasetFieldValidationError."""
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.required_field.validate(None)
        
        # Проверяем детали исключения
        error = ctx.exception
        self.assertEqual(error.field_name, "required_field")
        self.assertIn("Required field", error.message)
        self.assertIn("Обязательное поле", error.message)
        self.assertIsNone(error.value)
    
    def test_validate_required_field_with_empty_string_raises_validation_error(self):
        """Required поле с пустой строкой вызывает DatasetFieldValidationError."""
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.required_field.validate("")
        
        # Проверяем детали исключения
        error = ctx.exception
        self.assertEqual(error.field_name, "required_field")
        self.assertIn("Required field", error.message)
        self.assertEqual(error.value, "")
    
    def test_validate_required_field_with_valid_value_passes(self):
        """Required поле с валидным значением проходит валидацию."""
        # Act - не должно быть исключений
        self.required_field.validate("valid value")
        self.required_field.validate("0")  # "0" - валидная строка
        self.required_field.validate(" ")  # Пробел - тоже валидная строка
    
    def test_validate_required_numeric_field_with_zero_passes(self):
        """Required числовое поле принимает 0 как валидное значение."""
        # Arrange
        numeric_field = Field(
            code="count",
            name="Количество",
            field_type=int,
            type_string="int",
            required=True
        )
        
        # Act - 0 должен быть валидным
        numeric_field.validate(0)
        numeric_field.validate(0.0)
    
    def test_validate_required_boolean_field_with_false_passes(self):
        """Required boolean поле принимает False как валидное значение."""
        # Arrange
        bool_field = Field(
            code="is_active",
            name="Активен",
            field_type=bool,
            type_string="bool",
            required=True
        )
        
        # Act - False должен быть валидным
        bool_field.validate(False)
        bool_field.validate(True)


@test_context(
    purpose="Тестирует валидацию опциональных полей включая None и пустые значения",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки None значений",
        "when_to_delete": "Если optional поля будут обрабатываться по-другому",
        "when_to_add": "При добавлении новых правил для optional полей",
        "edge_cases": "None, пустые строки и type checking для optional полей"
    }
)
class TestFieldOptionalValidation(unittest.TestCase):
    """Тесты валидации опциональных полей."""
    
    def setUp(self):
        """Создаем optional поле для тестов."""
        self.optional_field = Field(
            code="optional_field",
            name="Опциональное поле",
            field_type=str,
            type_string="text",
            required=False
        )
    
    def test_validate_optional_field_with_none_passes(self):
        """Optional поле принимает None без ошибок."""
        # Act - не должно быть исключений
        self.optional_field.validate(None)
    
    def test_validate_optional_field_with_empty_string_passes(self):
        """Optional поле принимает пустую строку."""
        # Act - не должно быть исключений
        self.optional_field.validate("")
    
    def test_validate_optional_field_with_valid_value_passes(self):
        """Optional поле принимает валидные значения."""
        # Act - не должно быть исключений
        self.optional_field.validate("valid value")
    
    def test_validate_optional_field_with_wrong_type_raises_error(self):
        """Optional поле проверяет тип даже для необязательных значений."""
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.optional_field.validate(123)  # int вместо str
        
        error = ctx.exception
        self.assertEqual(error.field_name, "optional_field")
        self.assertIn("expects type 'text'", error.message)
        self.assertIn("got 'int'", error.message)


@test_context(
    purpose="Тестирует валидацию типов данных с учетом взаимозаменяемости int/float",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил взаимозаменяемости типов",
        "when_to_delete": "Если type checking перенесен в другой компонент",
        "when_to_add": "При поддержке новых типов данных",
        "edge_cases": "int/float взаимозаменяемость, JSON принимает dict и list"
    }
)
class TestFieldTypeValidation(unittest.TestCase):
    """Тесты проверки типов с учетом взаимозаменяемости."""
    
    def test_validate_string_field_accepts_string(self):
        """Строковое поле принимает строки."""
        # Arrange
        field = Field(
            code="name",
            name="Имя",
            field_type=str,
            type_string="text"
        )
        
        # Act - все должно пройти
        field.validate("John Doe")
        field.validate("123")
        field.validate("Юникод тест 🎉")
    
    def test_validate_string_field_rejects_non_string(self):
        """Строковое поле отклоняет не-строки."""
        # Arrange
        field = Field(
            code="name",
            name="Имя",
            field_type=str,
            type_string="text"
        )
        
        # Act & Assert
        test_cases = [
            (123, "int"),
            (12.34, "float"),
            (True, "bool"),
            ([], "list"),
            ({}, "dict")
        ]
        
        for value, type_name in test_cases:
            with self.subTest(value=value):
                with self.assertRaises(DatasetFieldValidationError) as ctx:
                    field.validate(value)
                
                error = ctx.exception
                self.assertIn("expects type 'text'", error.message)
                self.assertIn(f"got '{type_name}'", error.message)
    
    def test_validate_numeric_type_accepts_int_for_float_field(self):
        """Float поле принимает int значения (взаимозаменяемость)."""
        # Arrange
        field = Field(
            code="price",
            name="Цена",
            field_type=float,
            type_string="float"
        )
        
        # Act - должны проходить и int и float
        field.validate(10)      # int
        field.validate(10.5)    # float
        field.validate(0)       # zero int
        field.validate(0.0)     # zero float
    
    def test_validate_numeric_type_accepts_float_for_int_field(self):
        """Int поле принимает float значения (взаимозаменяемость)."""
        # Arrange
        field = Field(
            code="count",
            name="Количество",
            field_type=int,
            type_string="int"
        )
        
        # Act - должны проходить и int и float
        field.validate(10)      # int
        field.validate(10.0)    # float (целое число)
        field.validate(10.5)    # float (дробное - тоже принимается в Big3)
    
    def test_validate_boolean_field(self):
        """Boolean поле принимает только bool значения."""
        # Arrange
        field = Field(
            code="is_active",
            name="Активен",
            field_type=bool,
            type_string="bool"
        )
        
        # Act - валидные значения
        field.validate(True)
        field.validate(False)
        
        # Act & Assert - невалидные значения
        invalid_values = [1, 0, "true", "false", "", None]
        for value in invalid_values:
            if value is not None:  # None пропускается для optional
                with self.subTest(value=value):
                    with self.assertRaises(DatasetFieldValidationError):
                        field.validate(value)
    
    def test_validate_json_field_accepts_dict_and_list(self):
        """JSON поле принимает и dict, и list."""
        # Arrange
        field = Field(
            code="data",
            name="Данные",
            field_type=dict,
            type_string="json"
        )
        
        # Act - должны проходить и dict и list
        field.validate({})  # Пустой dict
        field.validate({"key": "value"})  # Dict с данными
        field.validate([])  # Пустой list
        field.validate([1, 2, 3])  # List с данными
        field.validate([{"nested": "dict"}])  # Вложенные структуры
        
        # Act & Assert - другие типы не проходят
        invalid_values = ["string", 123, True]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(DatasetFieldValidationError):
                    field.validate(value)


@test_context(
    purpose="Тестирует валидацию enum полей с проверкой допустимых значений",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики enum валидации или metadata структуры",
        "when_to_delete": "Если enum поля будут обрабатываться другим способом",
        "when_to_add": "При добавлении новых enum возможностей",
        "edge_cases": "Пустой enum_values список, отсутствие metadata, case sensitivity"
    }
)
class TestFieldEnumValidation(unittest.TestCase):
    """Тесты валидации enum полей."""
    
    def setUp(self):
        """Создаем enum поле для тестов."""
        self.enum_field = Field(
            code="status",
            name="Статус",
            field_type=str,
            type_string="enum",
            metadata={"enum_values": ["active", "inactive", "pending"]}
        )
    
    def test_validate_enum_field_accepts_valid_values(self):
        """Enum поле принимает значения из списка допустимых."""
        # Act - все должно проходить
        self.enum_field.validate("active")
        self.enum_field.validate("inactive")
        self.enum_field.validate("pending")
    
    def test_validate_enum_field_rejects_invalid_values(self):
        """Enum поле отклоняет значения не из списка."""
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.enum_field.validate("unknown")
        
        error = ctx.exception
        self.assertEqual(error.field_name, "status")
        self.assertIn("must be one of", error.message)
        self.assertIn("['active', 'inactive', 'pending']", error.message)
        self.assertEqual(error.value, "unknown")
    
    def test_validate_enum_field_case_sensitive(self):
        """Enum валидация чувствительна к регистру."""
        # Act & Assert - "ACTIVE" != "active"
        with self.assertRaises(DatasetFieldValidationError):
            self.enum_field.validate("ACTIVE")
        
        with self.assertRaises(DatasetFieldValidationError):
            self.enum_field.validate("Active")
    
    def test_validate_enum_field_without_enum_values_metadata(self):
        """Enum поле без metadata['enum_values'] работает как обычное строковое."""
        # Arrange - enum поле без списка значений
        field = Field(
            code="type",
            name="Тип",
            field_type=str,
            type_string="enum",
            metadata={}  # Нет enum_values
        )
        
        # Act - должно работать как обычное строковое поле
        field.validate("any_value")
        field.validate("another_value")
    
    def test_validate_optional_enum_field_with_none(self):
        """Optional enum поле принимает None."""
        # Arrange
        optional_enum = Field(
            code="priority",
            name="Приоритет",
            field_type=str,
            type_string="enum",
            required=False,
            metadata={"enum_values": ["high", "medium", "low"]}
        )
        
        # Act - None должен проходить
        optional_enum.validate(None)


@test_context(
    purpose="Тестирует граничные случаи Field валидации включая Unicode и экстремальные значения",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении поддержки новых edge cases или изменении limits",
        "when_to_delete": "Если edge cases валидация перенесена в отдельный компонент",
        "when_to_add": "При обнаружении новых граничных случаев",
        "edge_cases": "Unicode символы, очень длинные строки, экстремальные числовые значения"
    }
)
class TestFieldEdgeCases(unittest.TestCase):
    """Тесты граничных случаев и corner cases."""
    
    def test_field_with_unicode_values(self):
        """Field корректно работает с Unicode символами."""
        # Arrange
        field = Field(
            code="description",
            name="Описание",
            field_type=str,
            type_string="text"
        )
        
        # Act - различные Unicode строки
        test_strings = [
            "Привет мир 🌍",
            "中文测试",
            "العربية",
            "🎉🎊🎈",
            "Ω≈ç√∫˜µ≤≥÷",
            "\n\t\r",  # Управляющие символы
        ]
        
        for test_str in test_strings:
            with self.subTest(string=test_str):
                field.validate(test_str)  # Не должно быть исключений
    
    def test_field_with_very_long_string(self):
        """Field принимает очень длинные строки."""
        # Arrange
        field = Field(
            code="content",
            name="Содержимое",
            field_type=str,
            type_string="text"
        )
        
        # Act
        very_long_string = "A" * 1000000  # 1 миллион символов
        field.validate(very_long_string)  # Не должно быть исключений
    
    def test_field_with_extreme_numeric_values(self):
        """Field работает с граничными числовыми значениями."""
        # Arrange
        int_field = Field(
            code="big_number",
            name="Большое число",
            field_type=int,
            type_string="int"
        )
        
        float_field = Field(
            code="precise_number",
            name="Точное число",
            field_type=float,
            type_string="float"
        )
        
        # Act - граничные значения
        int_field.validate(2**63 - 1)  # Max int64
        int_field.validate(-(2**63))   # Min int64
        
        float_field.validate(1.7976931348623157e+308)  # Near max float
        float_field.validate(-1.7976931348623157e+308) # Near min float
        float_field.validate(1e-308)  # Very small positive
    
    def test_field_validation_preserves_value_identity(self):
        """Валидация не изменяет переданное значение."""
        # Arrange
        field = Field(
            code="data",
            name="Данные",
            field_type=str,
            type_string="text"
        )
        
        original_value = "test value"
        
        # Act
        field.validate(original_value)
        
        # Assert - значение не изменилось
        self.assertEqual(original_value, "test value")
    
    def test_field_with_empty_enum_values_list(self):
        """Enum поле с пустым списком значений всегда fail."""
        # Arrange
        field = Field(
            code="category",
            name="Категория",
            field_type=str,
            type_string="enum",
            metadata={"enum_values": []}  # Пустой список
        )
        
        # Act & Assert - любое значение должно fail
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate("anything")
        
        self.assertIn("must be one of []", ctx.exception.message)
    
    def test_field_handles_complex_metadata(self):
        """Field корректно хранит сложную metadata."""
        # Arrange
        complex_metadata = {
            "enum_values": ["a", "b"],
            "min_length": 5,
            "max_length": 100,
            "pattern": r"^\w+$",
            "nested": {
                "key": "value",
                "list": [1, 2, 3]
            }
        }
        
        # Act
        field = Field(
            code="complex",
            name="Сложное поле",
            field_type=str,
            type_string="text",
            metadata=complex_metadata
        )
        
        # Assert - metadata сохранена полностью
        self.assertEqual(field.metadata, complex_metadata)
        self.assertEqual(field.metadata["nested"]["list"], [1, 2, 3])


@test_context(
    purpose="Тестирует информативность ошибок валидации для удобства отладки",
    covers=["b3sdk.core.field.Field"],
    depends_on=[
        "b3sdk.core.field.Field",
        "b3sdk.types.exceptions.DatasetFieldValidationError",
        "unittest.TestCase"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении формата ошибок или добавлении debug информации",
        "when_to_delete": "Если debug информация будет обрабатываться в другом месте",
        "when_to_add": "При добавлении новых типов debug-friendly ошибок",
        "common_failures": "Изменение структуры DatasetFieldValidationError"
    }
)
class TestFieldDebugFriendly(unittest.TestCase):
    """Тесты для удобства отладки."""
    
    def test_validation_error_contains_helpful_context(self):
        """DatasetFieldValidationError содержит полезный контекст для отладки."""
        # Arrange
        field = Field(
            code="email",
            name="Email адрес",
            field_type=str,
            type_string="text",
            required=True
        )
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate(None)
        
        error = ctx.exception
        error_str = str(error)
        
        # Проверяем что в сообщении есть вся нужная информация
        self.assertIn("email", error_str)  # field code
        self.assertIn("Email адрес", error_str)  # field name
        self.assertIn("Required", error_str)  # тип ошибки
        
        # Атрибуты для программного доступа
        self.assertEqual(error.field_name, "email")
        self.assertIsNone(error.value)
        self.assertIsNotNone(error.message)
    
    def test_type_mismatch_error_shows_expected_and_actual(self):
        """Ошибка типа показывает ожидаемый и фактический тип."""
        # Arrange
        field = Field(
            code="count",
            name="Количество",
            field_type=int,
            type_string="int"
        )
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            field.validate("not a number")
        
        error_msg = str(ctx.exception)
        self.assertIn("expects type 'int'", error_msg)
        self.assertIn("got 'str'", error_msg)


if __name__ == '__main__':
    unittest.main(verbosity=2)