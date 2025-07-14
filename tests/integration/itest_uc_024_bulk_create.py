#!/usr/bin/env python3
"""
UC-024: Интеграционные тесты для bulk_create операций.

Тестируем массовое создание записей в датасете через универсальный эндпоинт.

Цель: Проверить работу bulk_create с реальным API платформы.

Архитектурное решение:
- Используем camera датасет для тестирования
- Проверяем создание нескольких записей
- Проверяем обработку ошибок
- Проверяем валидацию данных

Pragmatic подход:
- Минимальное количество создаваемых записей (2-3)
- Очистка созданных данных после тестов
- Проверка только критичной функциональности
"""
import os
import unittest
import time
from typing import List, Dict, Any

from b3sdk import B3Client
from b3sdk.exceptions import ValidationError, DatasetFieldValidationError
from tests import test_context


@test_context(
    purpose="Интеграционные тесты для bulk_create операций DatasetRepository",
    covers=["b3sdk._core.dataset_service.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository",
        "unittest.TestCase"
    ],
    patterns=["integration", "crud", "bulk-operations"],
    ai_hints={
        "when_to_modify": "При изменении логики bulk операций или API платформы",
        "when_to_delete": "Если bulk операции больше не поддерживаются",
        "when_to_add": "При добавлении новых режимов bulk операций"
    }
)
class TestBulkCreateIntegration(unittest.TestCase):
    """Интеграционные тесты для массового создания записей."""
    
    created_ids: List[int] = []  # Для очистки после тестов
    
    @classmethod
    def setUpClass(cls):
        """Настройка тестового окружения."""
        # Получаем параметры подключения
        cls.base_url = os.environ.get('B3_TEST_URL') or os.environ.get('B3_BASE_URL')
        cls.username = os.environ.get('B3_TEST_USERNAME') or os.environ.get('B3_USERNAME')
        cls.password = os.environ.get('B3_TEST_PASSWORD') or os.environ.get('B3_PASSWORD')
        
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Тестовые credentials не предоставлены. "
                "Установите B3_TEST_URL, B3_TEST_USERNAME, B3_TEST_PASSWORD"
            )
        
        # Создаем клиент
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False
        )
        
        # Получаем датасет
        cls.dataset = cls.client.dataset("camera")
        
        # Список ID для очистки
        cls.created_ids = []
    
    @classmethod
    def tearDownClass(cls):
        """Очистка созданных данных."""
        if cls.created_ids:
            print(f"\nОчистка {len(cls.created_ids)} созданных записей...")
            for obj_id in cls.created_ids:
                try:
                    cls.dataset.delete(obj_id)
                    print(f"  Удалена запись {obj_id}")
                except Exception as e:
                    print(f"  Ошибка при удалении {obj_id}: {e}")
    
    def test_bulk_create_simple(self):
        """
        Тест: простое массовое создание записей.
        
        Given: Список валидных данных для камер
        When: Вызываем bulk_create
        Then: Все записи успешно создаются
        """
        # Arrange
        test_cameras = [
            {
                "matrix": "APS-C CMOS",
                "kit": True
            },
            {
                "matrix": "Full Frame CMOS", 
                "kit": False
            }
        ]
        
        # Act
        try:
            created = self.dataset.bulk_create(test_cameras)
            
            # Сохраняем ID для очистки
            for obj in created:
                if 'id' in obj:
                    self.created_ids.append(obj['id'])
            
            # Assert
            self.assertEqual(len(created), 2, "Должно быть создано 2 записи")
            
            # Проверяем что у обоих объектов есть id
            self.assertIn('id', created[0], "Первый объект должен иметь id")
            self.assertIn('id', created[1], "Второй объект должен иметь id")
            self.assertIsInstance(created[0]['id'], int, "ID должен быть числом")
            self.assertIsInstance(created[1]['id'], int, "ID должен быть числом")
            
            # Если нужно проверить содержимое, можно сделать дополнительный запрос
            # Но для интеграционного теста достаточно проверить, что объекты созданы
            
            print(f"\nУспешно создано {len(created)} камер с ID: {[obj['id'] for obj in created]}")
            
        except Exception as e:
            self.fail(f"Ошибка при bulk_create: {type(e).__name__}: {e}")
    
    def test_bulk_create_with_validation_error(self):
        """
        Тест: bulk_create с невалидными данными.
        
        Given: Список с невалидной записью
        When: Вызываем bulk_create
        Then: Выбрасывается исключение валидации
        """
        # Arrange
        invalid_cameras = [
            {
                "matrix": "Valid CMOS",
                "kit": True
            },
            {
                # Невалидное поле - такого поля нет в схеме
                "unknown_field": "invalid_data",
                "kit": True
            }
        ]
        
        # Act & Assert
        with self.assertRaises((ValidationError, DatasetFieldValidationError)) as ctx:
            self.dataset.bulk_create(invalid_cameras)
        
        print(f"\nОжидаемая ошибка валидации: {ctx.exception}")
        
        # Примечание: bulk_create НЕ транзакционный в текущей реализации
        # Записи создаются последовательно, и при ошибке предыдущие остаются
        # Это документированное поведение - для транзакционности используйте ignore_errors=True
        
        # Очистим созданную первую запись
        created = self.dataset.filter(matrix="Valid CMOS").execute()
        for obj in created[:1]:  # Берем только первую, чтобы не удалить старые
            if 'id' in obj:
                self.created_ids.append(obj['id'])
    
    def test_bulk_create_with_ignore_errors(self):
        """
        Тест: bulk_create с игнорированием ошибок.
        
        Given: Список с валидными и невалидными записями
        When: Вызываем bulk_create с ignore_errors=True
        Then: Создаются только валидные записи
        """
        # Arrange
        mixed_cameras = [
            {
                "matrix": "Micro 4/3 CMOS",
                "kit": True
            },
            {
                # Невалидные данные
                "invalid_field": "bad data"
            },
            {
                "matrix": "1 inch CMOS",
                "kit": False
            }
        ]
        
        # Act
        success, errors = self.dataset.bulk_create(mixed_cameras, ignore_errors=True)
        
        # Сохраняем ID успешных для очистки
        for obj in success:
            if 'id' in obj:
                self.created_ids.append(obj['id'])
        
        # Assert
        self.assertEqual(len(success), 2, "Должно быть создано 2 успешные записи")
        self.assertEqual(len(errors), 1, "Должна быть 1 ошибка")
        
        # Проверяем успешные - должны иметь id
        self.assertIn('id', success[0], "Первый успешный объект должен иметь id")
        self.assertIn('id', success[1], "Второй успешный объект должен иметь id")
        
        # Проверяем ошибку
        self.assertEqual(errors[0]['index'], 1)
        self.assertIn("invalid_field", errors[0]['data'])
        
        print(f"\nСоздано успешно: {len(success)}")
        print(f"Ошибок: {len(errors)}")
        print(f"Детали ошибки: {errors[0]['error'][:100]}...")
    
    def test_bulk_create_empty_list(self):
        """
        Тест: bulk_create с пустым списком.
        
        Given: Пустой список
        When: Вызываем bulk_create
        Then: Возвращается пустой список без ошибок
        """
        # Act
        result = self.dataset.bulk_create([])
        
        # Assert
        self.assertEqual(result, [])
        self.assertIsInstance(result, list)
        
        print("\nbulk_create с пустым списком работает корректно")
    
    def test_bulk_create_performance(self):
        """
        Тест: производительность bulk_create.
        
        Given: Список из 5 записей
        When: Измеряем время выполнения
        Then: Проверяем что создание происходит за разумное время
        """
        # Arrange
        batch_size = 5
        cameras = []
        base_time = int(time.time())
        
        for i in range(batch_size):
            cameras.append({
                "matrix": f"Test Sensor {i+1}",
                "kit": i % 2 == 0  # Чередуем True/False
            })
        
        # Act
        start_time = time.time()
        created = self.dataset.bulk_create(cameras)
        duration = time.time() - start_time
        
        # Сохраняем для очистки
        for obj in created:
            if 'id' in obj:
                self.created_ids.append(obj['id'])
        
        # Assert
        self.assertEqual(len(created), batch_size)
        
        # Проверяем производительность (не более 5 сек на запись для интеграционного теста)
        # В реальном окружении сетевые задержки могут быть значительными
        max_duration = batch_size * 5.0
        self.assertLess(
            duration, max_duration,
            f"bulk_create слишком медленный: {duration:.2f}с для {batch_size} записей"
        )
        
        print(f"\nСоздано {batch_size} записей за {duration:.2f}с")
        print(f"Среднее время на запись: {duration/batch_size:.2f}с")


if __name__ == '__main__':
    unittest.main(verbosity=2)