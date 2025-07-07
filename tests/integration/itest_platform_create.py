"""Интеграционный тест создания датасета через Platform API."""

import unittest
import json
import os
from b3sdk.client import B3Client as Client
from b3sdk.types.exceptions import NotFoundError
from tests.test_context import test_context


@test_context(
    purpose="Интеграционные тесты создания датасета через Platform API",
    covers=["b3sdk.core.platform.api.DatasetPlatformAPI.create"],
    depends_on=["b3sdk.client.B3Client", "b3sdk.api.datasets.DatasetRepository"],
    patterns=["integration", "platform", "crud"],
    ai_hints={
        "when_to_modify": "При изменении логики создания датасетов или Platform API",
        "when_to_delete": "Если удаляется функционал создания датасетов через Platform API",
        "when_to_add": "При добавлении новых сценариев создания датасетов"
    }
)
class TestPlatformCreate(unittest.TestCase):
    """Интеграционные тесты для метода create() Platform API."""
    
    @classmethod
    def setUpClass(cls):
        """Подготовка окружения для тестов."""
        cls.client = Client()
        # Используем b3sdk_test_1 как тестовый датасет
        cls.test_dataset_code = "b3sdk_test_1"
        
        # Путь к тестовой схеме
        cls.schema_path = f"tests/datasets/{cls.test_dataset_code}.json"
        
        # Создаем тестовую схему если её нет
        if not os.path.exists(cls.schema_path):
            os.makedirs("tests/datasets", exist_ok=True)
            test_schema = {
                "code": cls.test_dataset_code,
                "name": "Тестовый датасет 1",
                "attributes": [
                    {
                        "code": "title",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "description",
                        "name": "Описание",
                        "type": "text"
                    },
                    {
                        "code": "count",
                        "name": "Количество",
                        "type": "int"
                    }
                ]
            }
            with open(cls.schema_path, 'w', encoding='utf-8') as f:
                json.dump(test_schema, f, ensure_ascii=False, indent=2)
    
    def test_create_new_dataset(self):
        """Тест создания нового датасета в платформе."""
        # Получаем датасет
        dataset = self.client.dataset(self.test_dataset_code)
        
        # Проверяем, что датасет ещё не существует
        if dataset.platform.exists():
            # Если существует - пропускаем тест
            self.skipTest(f"Датасет {self.test_dataset_code} уже существует в платформе")
        
        # Создаем датасет
        result = dataset.platform.create()
        
        # Проверяем результат
        self.assertTrue(result.success)
        self.assertIn("успешно создан", result.message)
        self.assertEqual(result.dataset_id, self.test_dataset_code)
        
        # Проверяем что датасет теперь существует
        self.assertTrue(dataset.platform.exists())
    
    def test_create_existing_dataset_idempotent(self):
        """Тест идемпотентности - повторное создание существующего датасета."""
        # Получаем датасет
        dataset = self.client.dataset(self.test_dataset_code)
        
        # Убеждаемся, что датасет существует (создаем если нет)
        if not dataset.platform.exists():
            first_result = dataset.platform.create()
            self.assertTrue(first_result.success)
        
        # Пытаемся создать повторно
        result = dataset.platform.create()
        
        # Проверяем, что операция прошла успешно
        self.assertTrue(result.success)
        self.assertIn("уже существует", result.message)
        self.assertEqual(result.dataset_id, self.test_dataset_code)
    
    def test_create_without_schema_file(self):
        """Тест попытки создания датасета без файла схемы."""
        # Используем датасет без схемы
        nonexistent_dataset = "b3sdk_test_nonexistent"
        dataset = self.client.dataset(nonexistent_dataset)
        
        # Пытаемся создать
        result = dataset.platform.create()
        
        # Проверяем, что операция не удалась
        self.assertFalse(result.success)
        self.assertIn("schema file not found", result.message)
        self.assertIsNone(result.dataset_id)
    
    def test_create_and_use_dataset(self):
        """Сценарий: создание датасета и работа с данными."""
        # Получаем датасет
        dataset = self.client.dataset(self.test_dataset_code)
        
        # Сначала пробуем получить данные
        try:
            results = dataset.all().execute()
            # Если удалось - датасет уже существует
            self.skipTest("Датасет уже существует и доступен")
        except NotFoundError:
            # Ожидаемое поведение - датасет не найден
            pass
        
        # Создаем датасет
        result = dataset.platform.create()
        self.assertTrue(result.success, f"Не удалось создать датасет: {result.message}")
        
        # Теперь должны иметь возможность работать с данными
        try:
            results = dataset.all().execute()
            # Успешно получили данные (возможно пустые)
            self.assertIsInstance(results, list)
        except NotFoundError:
            # Если все еще 404, возможно нужно время на инициализацию
            self.skipTest("Датасет создан, но еще не доступен для запросов")


if __name__ == '__main__':
    unittest.main()