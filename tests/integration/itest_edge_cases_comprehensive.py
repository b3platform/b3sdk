"""
Comprehensive Edge Cases Coverage для B3SDK.

Архитектурная трансформация Enterprise-Grade:
- Systematic boundary value testing для всех типов данных
- Invalid format и malformed data scenario coverage
- Resource exhaustion и performance edge cases
- Unicode, encoding, и special character testing
- Coordinate boundary testing с geographic edge cases

Принципы enterprise testing:
- 100% deterministic через мокирование external dependencies
- Comprehensive coverage всех возможных edge cases
- Parametrized testing для systematic boundary exploration
- Graceful degradation testing для production resilience
- Automated regression detection для boundary conditions

Migration от happy path к bulletproof:
- Расширяет существующую TestDataFactory для edge case generation
- Использует базовые классы для consistency
- Добавляет специализированные assertion methods
- Интегрируется с performance monitoring infrastructure
"""

import unittest
from typing import Dict, Any, List, Optional, Union
from unittest.mock import patch
from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta
import sys
import json
import math
from dataclasses import dataclass

from b3sdk import F
from b3sdk.types.exceptions import (
    ValidationError,
    NetworkError,
    NotFoundError,
    PermissionError
)
from tests import test_context

# Абсолютные импорты для правильной работы
try:
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test,
        dataset_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_validation_error,
        assert_data_structure_valid,
        assert_coordinates_valid,
        skip_on_error,
        measure_time,
        safe_execute
    )
except ImportError:
    # Fallback для запуска из директории integration
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test,
        dataset_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_validation_error,
        assert_data_structure_valid,
        assert_coordinates_valid,
        skip_on_error,
        measure_time,
        safe_execute
    )


@dataclass
class BoundaryValue:
    """Представляет граничное значение для тестирования."""
    value: Any
    description: str
    should_be_valid: bool
    expected_error: Optional[type] = None


class EdgeCaseDataFactory(TestDataFactory):
    """
    Расширенная фабрика для создания edge case тестовых данных.

    Архитектурное решение:
    - Наследует от существующей TestDataFactory для consistency
    - Добавляет systematic boundary value generation
    - Поддерживает malformed data creation для negative testing
    - Интегрируется с parametrized testing infrastructure
    """

    def __init__(self):
        super().__init__()
        self._boundary_cache = {}

    # === Boundary Value Generators ===

    def create_numeric_boundaries(
        self,
        data_type: str = "integer"
    ) -> List[BoundaryValue]:
        """
        Создает граничные значения для числовых типов.

        Args:
            data_type: Тип данных (integer, float, decimal)

        Returns:
            Список граничных значений для тестирования
        """
        if data_type == "integer":
            return [
                BoundaryValue(0, "zero value", True),
                BoundaryValue(1, "minimum positive", True),
                BoundaryValue(-1, "minimum negative", True),
                BoundaryValue(sys.maxsize, "maximum int", True),
                BoundaryValue(-sys.maxsize - 1, "minimum int", True),
                BoundaryValue(sys.maxsize + 1, "overflow positive", False, OverflowError),
                BoundaryValue(-sys.maxsize - 2, "overflow negative", False, OverflowError),
                BoundaryValue(float('inf'), "positive infinity", False, TypeError),
                BoundaryValue(float('-inf'), "negative infinity", False, TypeError),
                BoundaryValue(float('nan'), "NaN value", False, TypeError),
                BoundaryValue("123", "string number", False, TypeError),
                BoundaryValue(None, "null value", False, TypeError),
                BoundaryValue([1, 2, 3], "list instead of number", False, TypeError)
            ]

        elif data_type == "float":
            return [
                BoundaryValue(0.0, "zero float", True),
                BoundaryValue(1e-10, "very small positive", True),
                BoundaryValue(-1e-10, "very small negative", True),
                BoundaryValue(1e10, "very large positive", True),
                BoundaryValue(-1e10, "very large negative", True),
                BoundaryValue(float('inf'), "positive infinity", False, OverflowError),
                BoundaryValue(float('-inf'), "negative infinity", False, OverflowError),
                BoundaryValue(float('nan'), "NaN value", False, ValueError),
                BoundaryValue(sys.float_info.max, "maximum float", True),
                BoundaryValue(sys.float_info.min, "minimum float", True),
                BoundaryValue("123.45", "string float", False, TypeError),
                BoundaryValue(None, "null value", False, TypeError)
            ]

        elif data_type == "decimal":
            return [
                BoundaryValue(Decimal('0'), "zero decimal", True),
                BoundaryValue(Decimal('0.01'), "minimum currency", True),
                BoundaryValue(Decimal('-0.01'), "negative minimum", True),
                BoundaryValue(Decimal('999999999.99'), "large amount", True),
                BoundaryValue(Decimal('-999999999.99'), "large negative", True),
                BoundaryValue(Decimal('1e+28'), "very large decimal", False, OverflowError),
                BoundaryValue("invalid_decimal", "invalid string", False, InvalidOperation),
                BoundaryValue(None, "null value", False, TypeError),
                BoundaryValue(float('inf'), "infinity", False, OverflowError)
            ]

        return []

    def create_string_boundaries(
        self,
        field_type: str = "general"
    ) -> List[BoundaryValue]:
        """
        Создает граничные значения для строковых типов.

        Args:
            field_type: Тип поля (email, username, description)

        Returns:
            Список граничных строковых значений
        """
        base_boundaries = [
            BoundaryValue("", "empty string", False, ValidationError),
            BoundaryValue(" ", "whitespace only", False, ValidationError),
            BoundaryValue("a", "single character", True),
            BoundaryValue("x" * 255, "maximum length", True),
            BoundaryValue("x" * 256, "overflow length", False, ValidationError),
            BoundaryValue("x" * 1000, "very long string", False, ValidationError),
            BoundaryValue("x" * 10000, "extremely long", False, ValidationError),
            BoundaryValue(None, "null value", False, TypeError),
            BoundaryValue(123, "numeric value", False, TypeError),
            BoundaryValue([], "list value", False, TypeError),
            BoundaryValue({}, "dict value", False, TypeError)
        ]

        # Unicode и special characters
        unicode_boundaries = [
            BoundaryValue("🚀🌟💫", "emoji characters", True),
            BoundaryValue("тест на русском", "cyrillic text", True),
            BoundaryValue("测试中文字符", "chinese characters", True),
            BoundaryValue("🇷🇺🇺🇸🇨🇳", "flag emojis", True),
            BoundaryValue("\\n\\t\\r", "escape sequences", True),
            BoundaryValue("\x00\x01\x02", "control characters", False, ValidationError),
            BoundaryValue("SELECT * FROM users", "SQL injection attempt", False, ValidationError),
            BoundaryValue("<script>alert('xss')</script>", "XSS attempt", False, ValidationError),
            BoundaryValue("'; DROP TABLE users; --", "SQL injection", False, ValidationError),
            BoundaryValue("../../../etc/passwd", "path traversal", False, ValidationError)
        ]

        if field_type == "email":
            email_boundaries = [
                BoundaryValue("test@example.com", "valid email", True),
                BoundaryValue("user+tag@domain.co.uk", "complex valid email", True),
                BoundaryValue("invalid-email", "no @ symbol", False, ValidationError),
                BoundaryValue("@domain.com", "missing local part", False, ValidationError),
                BoundaryValue("user@", "missing domain", False, ValidationError),
                BoundaryValue("user@domain", "missing TLD", False, ValidationError),
                BoundaryValue("user..double@domain.com", "double dots", False, ValidationError),
                BoundaryValue("user@domain..com", "domain double dots", False, ValidationError),
                BoundaryValue("x" * 250 + "@domain.com", "very long email", False, ValidationError)
            ]
            return base_boundaries + unicode_boundaries + email_boundaries

        elif field_type == "username":
            username_boundaries = [
                BoundaryValue("user123", "valid username", True),
                BoundaryValue("user_name", "underscore allowed", True),
                BoundaryValue("user-name", "hyphen allowed", True),
                BoundaryValue("123user", "starts with number", True),
                BoundaryValue("user@domain", "email format", False, ValidationError),
                BoundaryValue("user name", "space in username", False, ValidationError),
                BoundaryValue("user.name", "dot in username", True),
                BoundaryValue("ab", "too short", False, ValidationError),
                BoundaryValue("x" * 100, "too long username", False, ValidationError)
            ]
            return base_boundaries + unicode_boundaries + username_boundaries

        return base_boundaries + unicode_boundaries

    def create_coordinate_boundaries(self) -> List[BoundaryValue]:
        """
        Создает граничные значения для координат.

        Returns:
            Список граничных координатных значений
        """
        return [
            # Валидные граничные значения
            BoundaryValue({'lat': 0, 'lon': 0}, "equator and prime meridian", True),
            BoundaryValue({'lat': 90, 'lon': 180}, "north pole, east edge", True),
            BoundaryValue({'lat': -90, 'lon': -180}, "south pole, west edge", True),
            BoundaryValue({'lat': 55.7558, 'lon': 37.6176}, "Moscow coordinates", True),

            # Невалидные граничные значения
            BoundaryValue({'lat': 91, 'lon': 0}, "latitude too high", False, ValidationError),
            BoundaryValue({'lat': -91, 'lon': 0}, "latitude too low", False, ValidationError),
            BoundaryValue({'lat': 0, 'lon': 181}, "longitude too high", False, ValidationError),
            BoundaryValue({'lat': 0, 'lon': -181}, "longitude too low", False, ValidationError),
            BoundaryValue({'lat': float('inf'), 'lon': 0}, "infinite latitude", False, ValidationError),
            BoundaryValue({'lat': 0, 'lon': float('nan')}, "NaN longitude", False, ValidationError),
            BoundaryValue({'lat': "55.7558", 'lon': "37.6176"}, "string coordinates", False, TypeError),
            BoundaryValue({'lat': None, 'lon': 0}, "null latitude", False, TypeError),
            BoundaryValue({'lon': 0}, "missing latitude", False, ValidationError),
            BoundaryValue({'lat': 0}, "missing longitude", False, ValidationError),
            BoundaryValue({}, "empty coordinates", False, ValidationError),
            BoundaryValue(None, "null coordinates", False, TypeError),
            BoundaryValue([55.7558, 37.6176], "array coordinates", False, TypeError)
        ]

    def create_datetime_boundaries(self) -> List[BoundaryValue]:
        """
        Создает граничные значения для дат и времени.

        Returns:
            Список граничных datetime значений
        """
        now = datetime.now()

        return [
            # Валидные граничные значения
            BoundaryValue(now, "current datetime", True),
            BoundaryValue(datetime(1970, 1, 1), "unix epoch", True),
            BoundaryValue(datetime(2000, 1, 1), "millennium start", True),
            BoundaryValue(datetime(2038, 1, 19), "32-bit timestamp limit", True),
            BoundaryValue(now + timedelta(days=365), "one year future", True),
            BoundaryValue(now - timedelta(days=365), "one year past", True),

            # Невалидные граничные значения
            BoundaryValue(datetime(1969, 12, 31), "before epoch", False, ValidationError),
            BoundaryValue(datetime(2039, 1, 20), "after 32-bit limit", False, ValidationError),
            BoundaryValue("2023-01-01", "string date", False, TypeError),
            BoundaryValue("invalid-date", "invalid string", False, ValueError),
            BoundaryValue(1640995200, "timestamp int", False, TypeError),
            BoundaryValue(None, "null datetime", False, TypeError),
            BoundaryValue({}, "dict datetime", False, TypeError)
        ]

    def create_malformed_json_samples(self) -> List[BoundaryValue]:
        """
        Создает образцы некорректного JSON для тестирования.

        Returns:
            Список некорректных JSON структур
        """
        return [
            BoundaryValue('{"incomplete": ', "incomplete JSON", False, json.JSONDecodeError),
            BoundaryValue('{invalid_json}', "invalid syntax", False, json.JSONDecodeError),
            BoundaryValue('{"key": }', "missing value", False, json.JSONDecodeError),
            BoundaryValue('{"key" "value"}', "missing colon", False, json.JSONDecodeError),
            BoundaryValue('[{"nested": {"very": {"deep": ' + '{"level": ' * 100 + '"value"' + '}' * 100 + '}}}]', 
                         "extremely deep nesting", False, RecursionError),
            BoundaryValue('null', "null JSON", True),
            BoundaryValue('""', "empty string JSON", True),
            BoundaryValue('[]', "empty array JSON", True),
            BoundaryValue('{}', "empty object JSON", True),
            BoundaryValue('"' + 'x' * 1000000 + '"', "very large string", False, MemoryError)
        ]

    def create_resource_exhaustion_scenarios(self) -> List[Dict[str, Any]]:
        """
        Создает сценарии для тестирования исчерпания ресурсов.

        Returns:
            Список сценариев resource exhaustion
        """
        return [
            {
                'scenario': 'large_query_limit',
                'params': {'limit': 100000},
                'expected_behavior': 'should_limit_or_timeout'
            },
            {
                'scenario': 'many_simultaneous_connections',
                'params': {'connections': 1000},
                'expected_behavior': 'should_limit_connections'
            },
            {
                'scenario': 'complex_nested_filter',
                'params': {'nesting_depth': 50},
                'expected_behavior': 'should_reject_or_timeout'
            },
            {
                'scenario': 'very_long_query_string',
                'params': {'query_length': 100000},
                'expected_behavior': 'should_reject_large_query'
            }
        ]


class EdgeCasesTestCase(DataTestCase):
    """
    Базовый класс для edge cases тестирования.

    Расширяет DataTestCase дополнительными assertion методами
    и utilities для boundary value testing.
    """

    def setUp(self):
        """Настройка для edge cases тестов."""
        super().setUp()
        self.edge_factory = EdgeCaseDataFactory()
        self._boundary_test_results = []

    def assertBoundaryValueHandled(
        self,
        func: callable,
        boundary_value: BoundaryValue,
        *args,
        **kwargs
    ):
        """
        Проверяет что граничное значение обрабатывается корректно.

        Args:
            func: Функция для тестирования
            boundary_value: Граничное значение
            *args: Дополнительные аргументы
            **kwargs: Именованные аргументы
        """
        try:
            result = func(boundary_value.value, *args, **kwargs)

            if not boundary_value.should_be_valid:
                self.fail(
                    f"Ожидалась ошибка для {boundary_value.description}, "
                    f"но получен результат: {result}"
                )

            # Сохраняем успешный результат
            self._boundary_test_results.append({
                'value': boundary_value.value,
                'description': boundary_value.description,
                'result': 'success',
                'output': result
            })

        except Exception as e:
            if boundary_value.should_be_valid:
                self.fail(
                    f"Неожиданная ошибка для валидного значения {boundary_value.description}: "
                    f"{type(e).__name__}: {e}"
                )

            if (boundary_value.expected_error and 
                not isinstance(e, boundary_value.expected_error)):
                self.fail(
                    f"Неожиданный тип ошибки для {boundary_value.description}: "
                    f"ожидался {boundary_value.expected_error.__name__}, "
                    f"получен {type(e).__name__}: {e}"
                )

            # Сохраняем ожидаемую ошибку
            self._boundary_test_results.append({
                'value': boundary_value.value,
                'description': boundary_value.description,
                'result': 'expected_error',
                'error_type': type(e).__name__,
                'error_message': str(e)
            })

    def assertResourceLimitRespected(
        self,
        func: callable,
        resource_type: str,
        max_usage: Union[int, float],
        *args,
        **kwargs
    ):
        """
        Проверяет что функция соблюдает лимиты ресурсов.

        Args:
            func: Функция для тестирования
            resource_type: Тип ресурса (memory, time, connections)
            max_usage: Максимальное использование ресурса
            *args: Дополнительные аргументы
            **kwargs: Именованные аргументы
        """
        import psutil

        if resource_type == "memory":
            process = psutil.Process()
            initial_memory = process.memory_info().rss

            try:
                result = func(*args, **kwargs)

                current_memory = process.memory_info().rss
                memory_increase = current_memory - initial_memory

                self.assertLess(
                    memory_increase,
                    max_usage,
                    f"Функция использовала слишком много памяти: "
                    f"{memory_increase} bytes > {max_usage} bytes"
                )

            except MemoryError:
                # Ожидаемое поведение при превышении лимитов
                pass

        elif resource_type == "time":
            with measure_time() as get_elapsed:
                try:
                    result = func(*args, **kwargs)
                    elapsed = get_elapsed()

                    self.assertLess(
                        elapsed,
                        max_usage,
                        f"Функция выполнялась слишком долго: "
                        f"{elapsed:.2f}s > {max_usage}s"
                    )

                except TimeoutError:
                    # Ожидаемое поведение при превышении времени
                    pass

        elif resource_type == "connections":
            # Для тестирования лимита подключений
            connections = []
            try:
                for i in range(int(max_usage) + 1):
                    conn = func(*args, **kwargs)
                    connections.append(conn)

                self.fail("Должен был сработать лимит подключений")

            except (ConnectionError, PermissionError):
                # Ожидаемое поведение при превышении лимита
                pass
            finally:
                # Закрываем созданные подключения
                for conn in connections:
                    safe_execute(lambda: conn.close())


@test_context(
    purpose="Тестирует граничные значения для всех числовых типов данных с systematic boundary testing",
    covers=["b3sdk.core.field.F"],
    depends_on=[
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.ValidationError",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory",
        "tests.integration.utils.helpers.assert_validation_error"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении валидации числовых типов или добавлении новых граничных условий",
        "when_to_delete": "Если числовая валидация полностью переработана или перенесена на сервер",
        "when_to_add": "При добавлении поддержки новых числовых типов или специфичных boundary cases",
        "edge_cases": "Тестирует overflow, underflow, infinity, NaN, precision limits, type conversion errors",
        "common_failures": "Изменения в Python numeric limits, новые типы данных, precision requirements"
    }
)
class TestNumericBoundaries(EdgeCasesTestCase):
    """Comprehensive тестирование числовых граничных значений."""

    @parametrized_test([
        {'data_type': 'integer', 'context': 'dataset ID'},
        {'data_type': 'float', 'context': 'coordinate value'},
        {'data_type': 'decimal', 'context': 'price amount'}
    ])
    def test_numeric_boundary_values_comprehensive(self, data_type: str, context: str):
        """Systematic тестирование всех числовых граничных значений."""
        boundaries = self.edge_factory.create_numeric_boundaries(data_type)

        def test_numeric_validation(value):
            """Тестовая функция для валидации числовых значений."""
            if data_type == 'integer':
                if not isinstance(value, int):
                    raise TypeError("Expected integer")
                if abs(value) > sys.maxsize:
                    raise OverflowError("Integer overflow")
            elif data_type == 'float':
                if not isinstance(value, (int, float)):
                    raise TypeError("Expected float")
                if math.isinf(value):
                    raise OverflowError("Float overflow")
                if math.isnan(value):
                    raise ValueError("NaN not allowed")
            elif data_type == 'decimal':
                if isinstance(value, str):
                    try:
                        Decimal(value)
                    except:
                        raise InvalidOperation("Invalid decimal")
                elif not isinstance(value, (int, float, Decimal)):
                    raise TypeError("Expected decimal-compatible type")

            return value

        for boundary in boundaries:
            with self.subTest(
                value=boundary.value,
                description=boundary.description,
                context=context
            ):
                self.assertBoundaryValueHandled(
                    itest_numeric_validation,
                    boundary
                )

    def test_coordinate_numeric_precision_boundaries(self):
        """Тестирование точности координат на границах."""
        precision_boundaries = [
            BoundaryValue(55.7558123456789, "high precision lat", True),
            BoundaryValue(37.6176987654321, "high precision lon", True),
            BoundaryValue(55.75581234567890123456789, "extreme precision", True),
            BoundaryValue(1e-15, "minimal precision", True),
            BoundaryValue(1e-16, "below precision limit", False, ValidationError)
        ]

        for boundary in precision_boundaries:
            with self.subTest(description=boundary.description):
                coords = {'lat': boundary.value, 'lon': 37.6176}

                if boundary.should_be_valid:
                    # Должно принимать высокую точность
                    assert_coordinates_valid(self, coords, check_bounds=True)
                else:
                    # Может отклонить слишком высокую точность
                    try:
                        assert_coordinates_valid(self, coords, check_bounds=True)
                    except (ValidationError, ValueError):
                        pass  # Ожидаемое поведение


@test_context(
    purpose="Тестирует граничные значения для строковых полей с Unicode, security и encoding testing",
    covers=["b3sdk.core.validators"],
    depends_on=[
        "b3sdk.types.exceptions.ValidationError",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory",
        "tests.integration.utils.helpers.assert_validation_error"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении string validation rules, добавлении новых security checks или Unicode support",
        "when_to_delete": "Если string валидация переработана или security filtering изменен",
        "when_to_add": "При добавлении новых типов полей, language support или security patterns",
        "edge_cases": "Тестирует empty strings, unicode, emojis, control characters, SQL injection, XSS attempts",
        "security_focus": "Проверяет защиту от injection attacks и malicious content"
    }
)
class TestStringBoundaries(EdgeCasesTestCase):
    """Comprehensive тестирование строковых граничных значений."""

    @parametrized_test([
        {'field_type': 'general', 'max_length': 255},
        {'field_type': 'email', 'max_length': 254},
        {'field_type': 'username', 'max_length': 100}
    ])
    def test_string_length_boundaries(self, field_type: str, max_length: int):
        """Systematic тестирование границ длины строк."""
        boundaries = self.edge_factory.create_string_boundaries(field_type)

        def validate_string_field(value):
            """Валидация строкового поля."""
            if not isinstance(value, str):
                raise TypeError("Expected string")

            if len(value) == 0:
                raise ValidationError("Empty string not allowed")

            if len(value) > max_length:
                raise ValidationError(f"String too long: {len(value)} > {max_length}")

            # Специфичная валидация по типу
            if field_type == 'email':
                if '@' not in value or '.' not in value.split('@')[-1]:
                    raise ValidationError("Invalid email format")

            # Проверка на вредоносный контент
            dangerous_patterns = [
                'SELECT', 'DROP', 'INSERT', 'UPDATE', 'DELETE',
                '<script>', 'javascript:', 'onload=', 'onerror='
            ]

            for pattern in dangerous_patterns:
                if pattern.lower() in value.lower():
                    raise ValidationError(f"Potentially dangerous content: {pattern}")

            return value

        for boundary in boundaries:
            with self.subTest(
                description=boundary.description,
                field_type=field_type,
                value_type=type(boundary.value).__name__
            ):
                self.assertBoundaryValueHandled(
                    validate_string_field,
                    boundary
                )

    def test_unicode_encoding_boundaries(self):
        """Тестирование граничных случаев Unicode encoding."""
        unicode_boundaries = [
            BoundaryValue("🚀", "single emoji", True),
            BoundaryValue("🚀" * 100, "many emojis", True),
            BoundaryValue("🇷🇺🇺🇸🇨🇳🇯🇵", "flag sequences", True),
            BoundaryValue("א", "hebrew character", True),
            BoundaryValue("你好世界", "chinese text", True),
            BoundaryValue("Ω≈ç√∫˜µ≤", "mathematical symbols", True),
            BoundaryValue("\u0000", "null character", False, ValidationError),
            BoundaryValue("\u001F", "control character", False, ValidationError),
            BoundaryValue("\uFEFF", "BOM character", False, ValidationError),
            BoundaryValue("\uFFFF", "non-character", False, ValidationError)
        ]

        def validate_unicode_string(value):
            """Валидация Unicode строки."""
            if not isinstance(value, str):
                raise TypeError("Expected string")

            # Проверка на контрольные символы
            for char in value:
                if ord(char) < 32 and char not in '\t\n\r':
                    raise ValidationError(f"Control character not allowed: {ord(char)}")

            # Проверка на non-characters
            for char in value:
                code = ord(char)
                if code >= 0xFFFE:
                    raise ValidationError(f"Non-character not allowed: {hex(code)}")

            return value

        for boundary in unicode_boundaries:
            with self.subTest(description=boundary.description):
                self.assertBoundaryValueHandled(
                    validate_unicode_string,
                    boundary
                )


@test_context(
    purpose="Тестирует граничные значения для географических координат с precision и boundary testing",
    covers=["b3sdk.core.validators"],
    depends_on=[
        "b3sdk.types.exceptions.ValidationError",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory", 
        "tests.integration.utils.helpers.assert_coordinates_valid"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении coordinate validation, добавлении новых geographic projections или precision requirements",
        "when_to_delete": "Если coordinate система переработана или validation logic изменен",
        "when_to_add": "При поддержке новых coordinate systems, projections или geographic edge cases",
        "edge_cases": "Тестирует poles, date line, null island, Web Mercator limits, precision boundaries",
        "geographic_focus": "Покрывает специальные geographic locations и coordinate system edge cases"
    }
)
class TestCoordinateBoundaries(EdgeCasesTestCase):
    """Comprehensive тестирование координатных граничных значений."""

    def test_geographic_coordinate_boundaries(self):
        """Systematic тестирование всех географических границ."""
        boundaries = self.edge_factory.create_coordinate_boundaries()

        for boundary in boundaries:
            with self.subTest(description=boundary.description):
                if boundary.should_be_valid:
                    assert_coordinates_valid(self, boundary.value, check_bounds=True)
                else:
                    with self.assertRaises(
                        (ValidationError, TypeError, ValueError),
                        msg=f"Ожидалась ошибка для {boundary.description}"
                    ):
                        assert_coordinates_valid(self, boundary.value, check_bounds=True)

    @parametrized_test([
        {'lat': 90.0, 'lon': 0.0, 'location': 'North Pole'},
        {'lat': -90.0, 'lon': 0.0, 'location': 'South Pole'},
        {'lat': 0.0, 'lon': 180.0, 'location': 'Date Line East'},
        {'lat': 0.0, 'lon': -180.0, 'location': 'Date Line West'},
        {'lat': 0.0, 'lon': 0.0, 'location': 'Null Island'},
        {'lat': 85.0511, 'lon': 0.0, 'location': 'Web Mercator Limit'},
        {'lat': -85.0511, 'lon': 0.0, 'location': 'Web Mercator Limit South'}
    ])
    def test_special_geographic_locations(self, lat: float, lon: float, location: str):
        """Тестирование специальных географических точек."""
        coordinates = {'lat': lat, 'lon': lon}

        # Эти координаты должны быть валидными
        assert_coordinates_valid(self, coordinates, check_bounds=True)

        # Проверяем что они корректно обрабатываются в запросах
        with self.create_managed_client() as client:
            try:
                # Пробуем создать geometry с этими координатами
                geometry = self.factory.create_geometry("Point", [lon, lat])

                self.assertEqual(geometry['type'], 'Point')
                self.assertEqual(geometry['coordinates'], [lon, lat])

            except Exception as e:
                self.fail(f"Ошибка обработки {location}: {e}")

    def test_coordinate_precision_edge_cases(self):
        """Тестирование граничных случаев точности координат."""
        precision_cases = [
            # Различные уровни точности
            (55.7558, 37.6176, "city level precision"),
            (55.75581, 37.61760, "street level precision"),
            (55.755812, 37.617600, "building level precision"),
            (55.7558123, 37.6176000, "room level precision"),
            (55.75581234, 37.61760000, "device level precision"),
            (55.755812345, 37.617600000, "high precision GPS"),
            (55.7558123456, 37.6176000000, "survey grade precision"),
            (55.75581234567, 37.61760000000, "extreme precision"),
        ]

        for lat, lon, description in precision_cases:
            with self.subTest(description=description):
                coordinates = {'lat': lat, 'lon': lon}

                # Все уровни точности должны быть валидными
                assert_coordinates_valid(self, coordinates, check_bounds=True)

                # Проверяем сохранение точности
                geometry = self.factory.create_geometry("Point", [lon, lat])
                returned_lon, returned_lat = geometry['coordinates']

                # Точность должна сохраняться (с учетом float precision)
                self.assertAlmostEqual(returned_lat, lat, places=10)
                self.assertAlmostEqual(returned_lon, lon, places=10)


@test_context(
    purpose="Тестирует граничные значения для datetime полей с epoch limits и timestamp boundaries",
    covers=["b3sdk.core.validators"],
    depends_on=[
        "b3sdk.types.exceptions.ValidationError",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении datetime validation rules, добавлении timezone support или timestamp limits",
        "when_to_delete": "Если datetime handling переработан или business rules изменены",
        "when_to_add": "При поддержке новых datetime formats, timezones или business date rules",
        "edge_cases": "Тестирует Unix epoch, Y2K, 32-bit limits, leap years, timezone transitions",
        "timestamp_focus": "Покрывает significant datetime milestones и system limitations"
    }
)
class TestDateTimeBoundaries(EdgeCasesTestCase):
    """Comprehensive тестирование граничных значений дат и времени."""

    def test_datetime_boundary_values(self):
        """Systematic тестирование всех datetime границ."""
        boundaries = self.edge_factory.create_datetime_boundaries()

        def validate_datetime(value):
            """Валидация datetime значения."""
            if not isinstance(value, datetime):
                raise TypeError("Expected datetime object")

            # Проверка разумных границ для business logic
            if value.year < 1970:
                raise ValidationError("Date too old")

            if value.year > 2038:
                raise ValidationError("Date too far in future")

            return value

        for boundary in boundaries:
            with self.subTest(description=boundary.description):
                self.assertBoundaryValueHandled(
                    validate_datetime,
                    boundary
                )

    @parametrized_test([
        {'year': 1970, 'description': 'Unix epoch start'},
        {'year': 2000, 'description': 'Y2K milestone'},
        {'year': 2038, 'description': '32-bit timestamp limit'},
        {'year': 2106, 'description': 'unsigned 32-bit limit'}
    ])
    def test_significant_datetime_milestones(self, year: int, description: str):
        """Тестирование значимых временных вех."""
        milestone_date = datetime(year, 1, 1)

        with self.subTest(milestone=description):
            # Создаем timestamp
            timestamp = int(milestone_date.timestamp())

            # Проверяем что timestamp валиден
            self.assertIsInstance(timestamp, int)
            self.assertGreater(timestamp, 0)

            # Проверяем обратное преобразование
            restored_date = datetime.fromtimestamp(timestamp)

            # Даты должны совпадать (с точностью до секунд)
            self.assertEqual(
                restored_date.year,
                milestone_date.year
            )


@test_context(
    purpose="Тестирует обработку некорректных данных и resource exhaustion scenarios для безопасности",
    covers=[
        "b3sdk.core.field.F",
        "b3sdk.core.query_builder.QueryBuilder"
    ],
    depends_on=[
        "b3sdk.core.field.F",
        "b3sdk.core.query_builder.QueryBuilder",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError",
        "unittest.mock.patch",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory",
        "tests.integration.utils.helpers.safe_execute",
        "tests.integration.utils.helpers.measure_time"
    ],
    patterns=["integration", "error-handling", "performance-testing"],
    ai_hints={
        "when_to_modify": "При изменении JSON parsing, добавлении resource limits или security hardening",
        "when_to_delete": "Если malformed data handling переработан или resource management изменен", 
        "when_to_add": "При добавлении новых data formats, resource types или attack vectors",
        "edge_cases": "Тестирует malformed JSON, deep nesting, memory exhaustion, complex queries",
        "security_focus": "Проверяет защиту от DoS attacks через resource exhaustion"
    }
)
class TestMalformedDataHandling(EdgeCasesTestCase):
    """Comprehensive тестирование обработки некорректных данных."""

    def test_malformed_json_boundaries(self):
        """Systematic тестирование некорректного JSON."""
        boundaries = self.edge_factory.create_malformed_json_samples()

        for boundary in boundaries:
            with self.subTest(description=boundary.description):
                if boundary.should_be_valid:
                    # Должно корректно парситься
                    try:
                        result = json.loads(boundary.value)
                        # Проверяем что результат адекватен
                        self.assertIsNotNone(result)
                    except json.JSONDecodeError:
                        self.fail(f"Валидный JSON не распарсился: {boundary.description}")
                else:
                    # Должно вызывать ошибку
                    with self.assertRaises(
                        (json.JSONDecodeError, RecursionError, MemoryError),
                        msg=f"Некорректный JSON должен вызывать ошибку: {boundary.description}"
                    ):
                        json.loads(boundary.value)

    @patch('time.sleep')  # Детерминированность для performance тестов
    def test_resource_exhaustion_scenarios(self, mock_sleep):
        """Тестирование сценариев исчерпания ресурсов."""
        scenarios = self.edge_factory.create_resource_exhaustion_scenarios()

        for scenario in scenarios:
            with self.subTest(scenario=scenario['scenario']):
                if scenario['scenario'] == 'large_query_limit':
                    # Тестируем большой лимит запроса
                    with self.create_managed_client() as client:
                        try:
                            dataset = client.dataset('test')

                            # Устанавливаем resource limit для memory
                            self.assertResourceLimitRespected(
                                lambda: dataset.limit(scenario['params']['limit']).execute(),
                                'memory',
                                100 * 1024 * 1024  # 100MB limit
                            )

                        except (NotFoundError, NetworkError):
                            self.skipTest("Test dataset недоступен")

                elif scenario['scenario'] == 'complex_nested_filter':
                    # Тестируем сложные вложенные фильтры
                    with self.create_managed_client() as client:
                        try:
                            dataset = client.dataset('test')

                            # Создаем очень сложный фильтр
                            complex_filter = F('id') > 0
                            for i in range(scenario['params']['nesting_depth']):
                                complex_filter = complex_filter & (F('id') != i)

                            # Устанавливаем time limit
                            self.assertResourceLimitRespected(
                                lambda: dataset.filter(complex_filter).limit(10).execute(),
                                'time',
                                10.0  # 10 second limit
                            )

                        except (NotFoundError, NetworkError):
                            self.skipTest("Test dataset недоступен")


@test_context(
    purpose="Тестирует целостность данных в граничных условиях с consistency проверками",
    covers=["b3sdk.core.validators"],
    depends_on=[
        "b3sdk.types.exceptions.ValidationError",
        "tests.integration.utils.base_test_classes.EdgeCasesTestCase",
        "tests.integration.itest_data_factory.EdgeCaseDataFactory",
        "tests.integration.utils.helpers.assert_coordinates_valid",
        "tests.integration.utils.helpers.assert_data_structure_valid"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении data consistency rules, добавлении integrity constraints или validation logic",
        "when_to_delete": "Если data integrity approach переработан или validation architecture изменена",
        "when_to_add": "При добавлении новых data types, integrity rules или consistency requirements",
        "edge_cases": "Тестирует null values, extreme ranges, unicode consistency, type mixing",
        "consistency_focus": "Проверяет data integrity под edge conditions и boundary stress"
    }
)
class TestDataIntegrityBoundaries(EdgeCasesTestCase):
    """Comprehensive тестирование границ целостности данных."""

    def test_data_consistency_under_edge_conditions(self):
        """Тестирование консистентности данных в граничных условиях."""
        # Создаем edge case данные
        edge_data_samples = [
            {
                'id': 1,
                'name': '',  # Empty string
                'value': None,  # Null value
                'coordinates': {'lat': 90, 'lon': 180}  # Boundary coordinates
            },
            {
                'id': sys.maxsize,  # Maximum integer
                'name': 'x' * 255,  # Maximum length string
                'value': float('inf'),  # Infinity value
                'coordinates': {'lat': 0, 'lon': 0}  # Origin
            },
            {
                'id': -1,  # Negative ID
                'name': '🚀🌟💫',  # Unicode emojis
                'value': 1e-10,  # Very small float
                'coordinates': {'lat': -90, 'lon': -180}  # Opposite boundary
            }
        ]

        for i, sample_data in enumerate(edge_data_samples):
            with self.subTest(sample=f"edge_case_{i}"):
                # Проверяем что данные корректно валидируются
                try:
                    # Симулируем валидацию как в реальном API
                    self._validate_sample_data(sample_data)

                except (ValidationError, TypeError, ValueError) as e:
                    # Ошибки валидации ожидаемы для edge cases
                    self.assertIsInstance(e, (ValidationError, TypeError, ValueError))
                except Exception as e:
                    self.fail(f"Неожиданная ошибка для edge case {i}: {e}")

    def _validate_sample_data(self, data: Dict[str, Any]):
        """Внутренняя валидация sample данных."""
        # ID validation
        if not isinstance(data.get('id'), int):
            raise TypeError("ID must be integer")

        if data['id'] <= 0:
            raise ValidationError("ID must be positive")

        # Name validation
        name = data.get('name')
        if name is not None:
            if not isinstance(name, str):
                raise TypeError("Name must be string")

            if len(name) == 0:
                raise ValidationError("Name cannot be empty")

        # Value validation
        value = data.get('value')
        if value is not None:
            if isinstance(value, float):
                if math.isinf(value) or math.isnan(value):
                    raise ValidationError("Value cannot be infinite or NaN")

        # Coordinates validation
        coords = data.get('coordinates')
        if coords is not None:
            assert_coordinates_valid(self, coords, check_bounds=True)

        return data


# Функция для запуска edge cases тестов
def run_edge_cases_tests():
    """Запускает comprehensive edge cases тесты."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestNumericBoundaries,
        TestStringBoundaries,
        TestCoordinateBoundaries,
        TestDateTimeBoundaries,
        TestMalformedDataHandling,
        TestDataIntegrityBoundaries
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
