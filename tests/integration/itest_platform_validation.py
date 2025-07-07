"""Интеграционный тест валидации схем через Platform API."""

import unittest
import json
import os
from b3sdk.client import B3Client as Client
from b3sdk.core.dataset_schema import DatasetSchema
from tests.test_context import test_context


@test_context(
    purpose="Интеграционные тесты валидации схем через Platform API",
    covers=["b3sdk.core.platform.api.DatasetPlatformAPI.validate"],
    depends_on=["b3sdk.client.B3Client", "b3sdk.api.datasets.DatasetRepository", "b3sdk.core.dataset_schema.DatasetSchema"],
    patterns=["integration", "platform", "validation"],
    ai_hints={
        "when_to_modify": "При изменении логики валидации схем или Platform API",
        "when_to_delete": "Если удаляется функционал валидации через Platform API",
        "when_to_add": "При добавлении новых правил валидации или типов ошибок"
    }
)
class TestPlatformValidation(unittest.TestCase):
    """Интеграционные тесты для метода validate() Platform API."""
    
    @classmethod
    def setUpClass(cls):
        """Подготовка окружения для тестов."""
        cls.client = Client()
        # Используем b3sdk_test_2 для тестов валидации
        cls.test_dataset_code = "b3sdk_test_2"
        
        # Путь к тестовой схеме
        cls.schema_path = f"tests/datasets/{cls.test_dataset_code}.json"
        
        # Создаем валидную тестовую схему
        if not os.path.exists(cls.schema_path):
            os.makedirs("tests/datasets", exist_ok=True)
            valid_schema = {
                "code": cls.test_dataset_code,
                "name": "Тестовый датасет 2 для валидации",
                "attributes": [
                    {
                        "code": "id",
                        "name": "Идентификатор",
                        "type": "int",
                        "required": True
                    },
                    {
                        "code": "email",
                        "name": "Email",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "is_active",
                        "name": "Активен",
                        "type": "bool"
                    }
                ]
            }
            with open(cls.schema_path, 'w', encoding='utf-8') as f:
                json.dump(valid_schema, f, ensure_ascii=False, indent=2)
    
    def test_validate_valid_schema(self):
        """Тест валидации корректной схемы."""
        # Получаем датасет
        dataset = self.client.dataset(self.test_dataset_code)
        
        # Валидируем схему
        result = dataset.platform.validate()
        
        # Проверяем результат
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 0)
        # Могут быть предупреждения, но это нормально
        self.assertIsInstance(result.warnings, list)
        self.assertIsInstance(result.suggestions, list)
    
    def test_validate_invalid_schema(self):
        """Тест валидации некорректной схемы."""
        # Используем b3sdk_test_3 с невалидной схемой
        invalid_dataset_code = "b3sdk_test_3"
        invalid_schema_path = f"tests/datasets/{invalid_dataset_code}.json"
        
        # Создаем невалидную схему (без обязательных полей)
        if not os.path.exists(invalid_schema_path):
            invalid_schema = {
                "code": invalid_dataset_code,
                # Отсутствует name
                "attributes": [
                    {
                        # Отсутствует code
                        "name": "Поле без кода",
                        "type": "text"
                    }
                ]
            }
            with open(invalid_schema_path, 'w', encoding='utf-8') as f:
                json.dump(invalid_schema, f, ensure_ascii=False, indent=2)
        
        # Получаем датасет
        dataset = self.client.dataset(invalid_dataset_code)
        
        # Валидируем схему
        result = dataset.platform.validate()
        
        # Проверяем результат
        self.assertFalse(result.is_valid)
        self.assertGreater(len(result.errors), 0)
        # Должна быть ошибка о локальной валидации
        self.assertTrue(
            any("Локальная валидация" in error for error in result.errors),
            f"Ожидалась ошибка локальной валидации, получены: {result.errors}"
        )
    
    def test_validate_remote_validation(self):
        """Тест удаленной валидации схемы платформой."""
        # Используем существующий датасет камер для теста
        dataset = self.client.dataset("camera")
        
        # Валидируем схему
        result = dataset.platform.validate()
        
        # Проверяем, что валидация выполнена
        # Результат зависит от состояния платформы
        self.assertIsInstance(result.is_valid, bool)
        self.assertIsInstance(result.errors, list)
        self.assertIsInstance(result.warnings, list)
        
        # Если есть ошибки платформы - проверяем санитизацию
        if result.errors and any("платформы" in error for error in result.errors):
            # Проверяем, что ошибки не содержат технических деталей
            for error in result.errors:
                self.assertNotIn("/api/", error)
                self.assertNotIn("192.168", error)
                self.assertNotIn(":8080", error)
    
    def test_validate_nonexistent_dataset(self):
        """Тест валидации датасета без схемы."""
        # Используем датасет без файла схемы
        dataset = self.client.dataset("b3sdk_test_nonexistent_validation")
        
        # Пытаемся валидировать
        result = dataset.platform.validate()
        
        # Проверяем результат
        self.assertFalse(result.is_valid)
        self.assertGreater(len(result.errors), 0)
        # Должна быть ошибка о схеме
        self.assertTrue(
            any("валидация" in error.lower() for error in result.errors),
            f"Ожидалась ошибка валидации, получены: {result.errors}"
        )


if __name__ == '__main__':
    unittest.main()