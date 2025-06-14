"""
Кастомные assertion методы для Dataset тестов.

Архитектурное решение:
- Улучшаем диагностику при падении тестов
- Стандартизируем проверки
- Можно использовать как mixin или отдельно
"""
from typing import Dict, Any, List, Callable, Optional
from unittest import TestCase

from b3sdk.types.exceptions import DatasetFieldValidationError


class DatasetAssertionsMixin:
    """
    Mixin с assertion методами для dataset тестов.
    
    Использование:
        class MyTest(BaseScenarioTest, DatasetAssertionsMixin):
            def test_something(self):
                self.assertDatasetExists("users", schemas)
    """
    
    def assertDatasetExists(self, dataset_code: str, schemas: Dict[str, Any],
                           msg: Optional[str] = None):
        """
        Проверить существование датасета с улучшенной диагностикой.
        
        Args:
            dataset_code: Код искомого датасета  
            schemas: Словарь обнаруженных схем
            msg: Кастомное сообщение об ошибке
        """
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
            
        if msg is None:
            available = sorted(schemas.keys()) if schemas else []
            msg = (f"Dataset '{dataset_code}' not found. "
                   f"Available datasets: {available}")
        
        self.assertIn(dataset_code, schemas, msg)
    
    def assertDatasetNotExists(self, dataset_code: str, schemas: Dict[str, Any],
                              msg: Optional[str] = None):
        """Проверить отсутствие датасета."""
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
            
        if msg is None:
            msg = f"Dataset '{dataset_code}' should not exist but was found"
        
        self.assertNotIn(dataset_code, schemas, msg)
    
    def assertFieldValidationError(
        self,
        operation: Callable,
        field_name: str,
        expected_message_part: Optional[str] = None,
        msg: Optional[str] = None
    ):
        """
        Проверить ошибку валидации поля с контекстом.
        
        Args:
            operation: Функция которая должна вызвать ошибку
            field_name: Ожидаемое имя поля с ошибкой
            expected_message_part: Часть сообщения которая должна присутствовать
            msg: Кастомное сообщение об ошибке
        
        Example:
            self.assertFieldValidationError(
                lambda: dataset.create({"name": None}),
                field_name="name",
                expected_message_part="Required field"
            )
        """
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            operation()
        
        actual_field = ctx.exception.field_name
        if actual_field != field_name:
            if msg is None:
                msg = (f"Expected error for field '{field_name}', "
                       f"but got error for field '{actual_field}'")
            self.fail(msg)
        
        if expected_message_part:
            actual_message = str(ctx.exception.message)
            if expected_message_part not in actual_message:
                if msg is None:
                    msg = (f"Expected message to contain '{expected_message_part}', "
                           f"but got: {actual_message}")
                self.fail(msg)
    
    def assertValidationPasses(self, dataset, data: Dict[str, Any],
                              msg: Optional[str] = None):
        """
        Проверить что данные проходят валидацию.
        
        Args:
            dataset: Dataset или его схема
            data: Данные для валидации
            msg: Кастомное сообщение об ошибке
        """
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
        
        try:
            if hasattr(dataset, 'get_schema'):
                dataset.get_schema().validate_data(data)
            else:
                dataset.validate_data(data)
        except Exception as e:
            if msg is None:
                msg = f"Validation failed unexpectedly: {e}"
            self.fail(msg)
    
    def assertBatchValidationResults(
        self,
        valid_count: int,
        error_count: int,
        actual_valid: int,
        actual_errors: int,
        tolerance: float = 0.0
    ):
        """
        Проверить результаты батчевой валидации.
        
        Args:
            valid_count: Ожидаемое количество валидных
            error_count: Ожидаемое количество ошибок
            actual_valid: Фактическое количество валидных
            actual_errors: Фактическое количество ошибок  
            tolerance: Допустимое отклонение (0.0 - 1.0)
        """
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
        
        if tolerance > 0:
            # С допуском
            total = valid_count + error_count
            expected_ratio = valid_count / total if total > 0 else 0
            actual_total = actual_valid + actual_errors
            actual_ratio = actual_valid / actual_total if actual_total > 0 else 0
            
            self.assertAlmostEqual(
                actual_ratio, expected_ratio, delta=tolerance,
                msg=(f"Validation ratio {actual_ratio:.2f} differs from "
                     f"expected {expected_ratio:.2f} by more than {tolerance}")
            )
        else:
            # Точное совпадение
            self.assertEqual(
                actual_valid, valid_count,
                f"Expected {valid_count} valid records, got {actual_valid}"
            )
            self.assertEqual(
                actual_errors, error_count,
                f"Expected {error_count} errors, got {actual_errors}"
            )
    
    def assertSchemaHasFields(self, schema, expected_fields: List[str],
                             msg: Optional[str] = None):
        """Проверить наличие полей в схеме."""
        if not isinstance(self, TestCase):
            raise TypeError("DatasetAssertionsMixin must be used with unittest.TestCase")
        
        actual_fields = {f.code for f in schema.get_fields()}
        missing = set(expected_fields) - actual_fields
        
        if missing:
            if msg is None:
                msg = f"Schema missing fields: {sorted(missing)}"
            self.fail(msg)


def assert_validation_errors_contain(
    errors: List[Dict[str, Any]],
    expected_fields: List[str]
) -> bool:
    """
    Проверить что ошибки валидации содержат ожидаемые поля.
    
    Standalone функция для использования вне классов.
    
    Args:
        errors: Список ошибок валидации
        expected_fields: Ожидаемые поля с ошибками
        
    Returns:
        True если все ожидаемые поля найдены
    """
    error_fields = {e.get("field") for e in errors}
    return all(field in error_fields for field in expected_fields)