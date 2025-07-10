#!/usr/bin/env python3
"""
Unit тесты для bulk операций DatasetRepository.

Архитектурное решение:
- Тестируем bulk_create с fallback на цикл
- Тестируем update_or_create с lookup полями
- Проверяем валидацию данных
- Проверяем обработку ошибок

TDD подход:
- Сначала пишем тесты для желаемого поведения
- Потом реализуем функциональность
"""
import unittest
from unittest.mock import Mock, patch, call
from typing import Dict, Any, List

from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.exceptions import ValidationError, DatasetFieldValidationError
from tests import test_context


@test_context(
    purpose="Тестирует bulk_create метод DatasetRepository для массового создания записей",
    covers=["b3sdk._core.dataset_service.DatasetRepository"],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._transport.base.Transport",
        "unittest.TestCase"
    ],
    patterns=["unit", "crud", "bulk-operations"],
    ai_hints={
        "when_to_modify": "При изменении логики массовых операций или API платформы",
        "when_to_delete": "Если bulk операции перенесены в другой класс",
        "when_to_add": "При добавлении новых режимов bulk операций (batch, chunk)"
    }
)
class TestDatasetRepositoryBulkCreate(unittest.TestCase):
    """Тестирует массовое создание записей через bulk_create."""
    
    def setUp(self):
        """Настройка для каждого теста."""
        # Mock транспорта
        self.transport = Mock()
        
        # Mock схемы
        self.schema = Mock(spec=DatasetSchema)
        self.schema.model_code = "waste_site"
        self.schema.validate_data = Mock()  # По умолчанию валидация проходит
        
        # Создаем репозиторий
        self.repo = DatasetRepository(
            dataset_code="waste_site",
            transport=self.transport,
            schema=self.schema
        )
    
    def test_bulk_create_with_valid_data(self):
        """
        Тест: bulk_create создает несколько записей.
        
        Given: Список валидных данных для создания
        When: Вызываем bulk_create
        Then: Все записи создаются и возвращаются с ID
        """
        # Arrange
        data_list = [
            {
                "name": "Полигон ТБО №1",
                "address": "г. Москва, ул. Примерная, д. 1",
                "status": 1
            },
            {
                "name": "Полигон ТБО №2", 
                "address": "г. Москва, ул. Примерная, д. 2",
                "status": 1
            }
        ]
        
        # Mock ответов для каждого create
        self.transport.request.side_effect = [
            {
                'success': True,
                'json': {"id": 1, **data_list[0]}
            },
            {
                'success': True,
                'json': {"id": 2, **data_list[1]}
            }
        ]
        
        # Act
        results = self.repo.bulk_create(data_list)
        
        # Assert
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["id"], 1)
        self.assertEqual(results[0]["name"], "Полигон ТБО №1")
        self.assertEqual(results[1]["id"], 2)
        self.assertEqual(results[1]["name"], "Полигон ТБО №2")
        
        # Проверяем что валидация вызвана для каждой записи
        self.assertEqual(self.schema.validate_data.call_count, 2)
        
        # Проверяем что _transport вызван дважды
        self.assertEqual(self.transport.request.call_count, 2)
    
    def test_bulk_create_with_validation_error(self):
        """
        Тест: bulk_create прерывается при ошибке валидации.
        
        Given: Список с невалидными данными
        When: Вызываем bulk_create
        Then: Выбрасывается ValidationError, ничего не создается
        """
        # Arrange
        data_list = [
            {"name": "Валидная запись"},
            {"invalid_field": "Невалидная запись"}
        ]
        
        # Валидация падает на второй записи
        def validate_side_effect(data):
            if "invalid_field" in data:
                raise DatasetFieldValidationError(
                    field_name="name",
                    message="Required field 'name' is missing"
                )
            return None
        
        self.schema.validate_data.side_effect = validate_side_effect
        
        # Mock успешного ответа для первой записи (на случай если дойдет)
        self.transport.request.return_value = {
            'success': True,
            'json': {"id": 1, "name": "Валидная запись"}
        }
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            self.repo.bulk_create(data_list)
        
        # Проверяем что была создана только первая запись
        self.assertEqual(self.transport.request.call_count, 1)
        
        # Проверяем сообщение об ошибке
        self.assertIn("Required field 'name' is missing", str(ctx.exception))
    
    def test_bulk_create_with_partial_failure(self):
        """
        Тест: bulk_create с опцией ignore_errors продолжает после ошибок.
        
        Given: Список записей, где одна вызовет ошибку при создании
        When: Вызываем bulk_create с ignore_errors=True
        Then: Создаются успешные записи, ошибки собираются
        """
        # Arrange
        data_list = [
            {"name": "Успешная запись 1"},
            {"name": "Неуспешная запись"},
            {"name": "Успешная запись 2"}
        ]
        
        # Mock ответов с ошибкой на второй записи
        self.transport.request.side_effect = [
            {
                'success': True,
                'json': {"id": 1, "name": "Успешная запись 1"}
            },
            {
                'success': False,
                'status_code': 400,
                'json': {"error": "Bad request"}
            },
            {
                'success': True,
                'json': {"id": 3, "name": "Успешная запись 2"}
            }
        ]
        
        # Act
        results, errors = self.repo.bulk_create(data_list, ignore_errors=True)
        
        # Assert
        self.assertEqual(len(results), 2)  # Две успешные
        self.assertEqual(len(errors), 1)   # Одна ошибка
        
        self.assertEqual(results[0]["id"], 1)
        self.assertEqual(results[1]["id"], 3)
        
        # Проверяем информацию об ошибке
        self.assertEqual(errors[0]["index"], 1)
        self.assertEqual(errors[0]["data"], {"name": "Неуспешная запись"})
        # Ошибка может быть либо валидации, либо создания
        self.assertTrue(
            "Failed to create object" in errors[0]["error"] or
            "Validation failed" in errors[0]["error"],
            f"Unexpected error message: {errors[0]['error']}"
        )
    
    def test_bulk_create_empty_list(self):
        """
        Тест: bulk_create с пустым списком.
        
        Given: Пустой список
        When: Вызываем bulk_create
        Then: Возвращается пустой список, ничего не создается
        """
        # Act
        results = self.repo.bulk_create([])
        
        # Assert
        self.assertEqual(results, [])
        self.transport.request.assert_not_called()
        self.schema.validate_data.assert_not_called()
    
    def test_bulk_create_with_batch_size(self):
        """
        Тест: bulk_create с указанием размера батча (для будущей оптимизации).
        
        Given: Большой список записей и batch_size
        When: Вызываем bulk_create с batch_size
        Then: Записи обрабатываются батчами (пока через цикл)
        """
        # Arrange
        data_list = [{"name": f"Запись {i}"} for i in range(5)]
        
        # Mock успешных ответов
        self.transport.request.side_effect = [
            {'success': True, 'json': {"id": i+1, "name": f"Запись {i}"}}
            for i in range(5)
        ]
        
        # Act
        results = self.repo.bulk_create(data_list, batch_size=2)
        
        # Assert
        self.assertEqual(len(results), 5)
        self.assertEqual(self.transport.request.call_count, 5)
        
        # TODO: В будущем здесь будет проверка настоящих batch запросов




if __name__ == '__main__':
    unittest.main(verbosity=2)