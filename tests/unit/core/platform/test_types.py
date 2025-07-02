"""Unit тесты для типов результатов platform API."""

import unittest
from typing import List


class TestPlatformOperationResult(unittest.TestCase):
    """Тесты для PlatformOperationResult."""
    
    def test_create_success_result(self):
        """Тест создания успешного результата."""
        # RED: PlatformOperationResult не существует
        from b3sdk.core.platform.types import PlatformOperationResult
        
        result = PlatformOperationResult(
            success=True,
            message="Датасет успешно создан",
            dataset_id="test_dataset"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Датасет успешно создан")
        self.assertEqual(result.dataset_id, "test_dataset")
        self.assertEqual(result.warnings, [])
    
    def test_create_failure_result(self):
        """Тест создания результата с ошибкой."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        result = PlatformOperationResult(
            success=False,
            message="Ошибка создания датасета"
        )
        
        self.assertFalse(result.success)
        self.assertEqual(result.message, "Ошибка создания датасета")
        self.assertIsNone(result.dataset_id)
    
    def test_result_with_warnings(self):
        """Тест результата с предупреждениями."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        warnings = ["Поле description рекомендуется заполнить", "Индексы не заданы"]
        result = PlatformOperationResult(
            success=True,
            message="Датасет создан с предупреждениями",
            dataset_id="test_dataset",
            warnings=warnings
        )
        
        self.assertEqual(result.warnings, warnings)
    
    def test_bool_conversion(self):
        """Тест преобразования в bool."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        success_result = PlatformOperationResult(success=True, message="OK")
        failure_result = PlatformOperationResult(success=False, message="Error")
        
        # Можно использовать в if выражениях
        self.assertTrue(bool(success_result))
        self.assertFalse(bool(failure_result))
        
        # Прямое использование в if
        if success_result:
            pass  # Должно выполниться
        else:
            self.fail("Success result должен быть truthy")
    
    def test_immutability(self):
        """Тест неизменяемости результата."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        result = PlatformOperationResult(success=True, message="OK")
        
        # Попытка изменить атрибут должна вызвать ошибку
        with self.assertRaises(AttributeError):
            result.success = False
    
    def test_invariant_dataset_id_when_failed(self):
        """Тест инварианта: dataset_id должен быть None при success=False."""
        from b3sdk.core.platform.types import PlatformOperationResult
        
        # Попытка создать невалидный результат
        with self.assertRaises(ValueError) as cm:
            PlatformOperationResult(
                success=False,
                message="Error",
                dataset_id="should_not_be_here"
            )
        
        self.assertIn("dataset_id должен быть None при success=False", str(cm.exception))


class TestValidationResult(unittest.TestCase):
    """Тесты для ValidationResult."""
    
    def test_create_valid_result(self):
        """Тест создания успешного результата валидации."""
        from b3sdk.core.platform.types import ValidationResult
        
        result = ValidationResult(is_valid=True)
        
        self.assertTrue(result.is_valid)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.warnings, [])
        self.assertEqual(result.suggestions, [])
    
    def test_create_invalid_result(self):
        """Тест создания результата с ошибками валидации."""
        from b3sdk.core.platform.types import ValidationResult
        
        errors = [
            "Поле 'name' обязательно для заполнения",
            "Формат поля 'inn' некорректен"
        ]
        
        result = ValidationResult(
            is_valid=False,
            errors=errors
        )
        
        self.assertFalse(result.is_valid)
        self.assertEqual(result.errors, errors)
    
    def test_result_with_warnings_and_suggestions(self):
        """Тест результата с предупреждениями и рекомендациями."""
        from b3sdk.core.platform.types import ValidationResult
        
        result = ValidationResult(
            is_valid=True,
            warnings=["Поле description рекомендуется заполнить"],
            suggestions=["Добавьте индексы для улучшения производительности"]
        )
        
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.warnings), 1)
        self.assertEqual(len(result.suggestions), 1)
    
    def test_immutability(self):
        """Тест неизменяемости результата валидации."""
        from b3sdk.core.platform.types import ValidationResult
        
        result = ValidationResult(is_valid=True)
        
        with self.assertRaises(AttributeError):
            result.is_valid = False
        
        # Проверка что списки тоже защищены
        with self.assertRaises(AttributeError):
            result.errors = ["new error"]
    
    def test_invariant_no_errors_when_valid(self):
        """Тест инварианта: errors должны быть пусты при is_valid=True."""
        from b3sdk.core.platform.types import ValidationResult
        
        with self.assertRaises(ValueError) as cm:
            ValidationResult(
                is_valid=True,
                errors=["Не должно быть ошибок при is_valid=True"]
            )
        
        self.assertIn("errors должны быть пусты при is_valid=True", str(cm.exception))
    
    def test_default_values(self):
        """Тест значений по умолчанию."""
        from b3sdk.core.platform.types import ValidationResult
        
        # Минимальный валидный результат
        result = ValidationResult(is_valid=True)
        self.assertIsInstance(result.errors, list)
        self.assertIsInstance(result.warnings, list)
        self.assertIsInstance(result.suggestions, list)
        
        # Минимальный невалидный результат
        result = ValidationResult(is_valid=False, errors=["Error"])
        self.assertIsInstance(result.warnings, list)
        self.assertIsInstance(result.suggestions, list)


if __name__ == '__main__':
    unittest.main()