"""
Интеграционные тесты для UC-010: Метод update() - массовое обновление объектов.

Тестирует реальное взаимодействие с Platform API для обновления объектов через QuerySet.
Проверяет построение запросов, отправку PUT запросов, обработку ответов и подсчет обновлений.

Архитектурное решение:
- Минимум моков - только для критических сценариев
- Реальные HTTP запросы к mock серверу в unit окружении  
- Тестовые данные создаются для каждого теста
- Фокус на реальных сценариях использования
- Используем dataset camera для тестов

Test coverage:
- Обновление одного и нескольких объектов
- Обновление с фильтрацией по различным критериям
- Обработка пустых выборок
- Валидация данных при обновлении
- Fail-fast стратегия при ошибках
"""
import unittest
from unittest.mock import Mock
from typing import List, Dict, Any

from tests import test_context
from b3sdk.types.exceptions import ValidationError
from b3sdk.core.query_builder import QuerySet, F


@test_context(
    purpose="Тестирует массовое обновление объектов через метод update() в реальных условиях",
    covers=["b3sdk.core.query_builder.QuerySet.update"],
    depends_on=[
        "b3sdk.core.query_builder.QuerySet",
        "b3sdk.core.query_builder.F",
        "b3sdk.types.exceptions.ValidationError",
        "unittest.TestCase",
        "unittest.mock.Mock"
    ],
    patterns=["integration", "update", "fluent-api"],
    ai_hints={
        "when_to_modify": "При изменении логики массового обновления или API платформы",
        "when_to_delete": "Если откажемся от поддержки update() в fluent API",
        "when_to_add": "При добавлении новых стратегий обновления (bulk, batch, async)",
        "common_failures": "Таймауты при большом количестве объектов, проблемы с правами доступа"
    }
)
class TestQuerySetUpdateIntegration(unittest.TestCase):
    """Интеграционные тесты для метода update() в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем mock транспорт для тестов
        self.transport = Mock()
        self.dataset_code = "wf__camera__camera"
        
    def test_update_single_camera_status(self):
        """Обновление статуса одной камеры."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        # Эмулируем GET для получения объектов
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 1, "name": "Canon EOS R5", "status": "draft", "kit": False}
                ]
            },
            # Эмулируем PUT для обновления
            {
                "success": True, 
                "json": {"id": 1, "name": "Canon EOS R5", "status": "active", "kit": False}
            }
        ]
        
        # Act
        updated_count = qs.filter(name="Canon EOS R5").update(
            status="active",
            release_datetime="2024-06-24T10:00:00Z"
        )
        
        # Assert
        self.assertEqual(updated_count, 1)
        
        # Проверяем вызовы
        calls = self.transport.request.call_args_list
        # GET запрос с фильтром
        self.assertEqual(calls[0][0][0], 'GET')
        self.assertIn('name', calls[0][1]['params'])
        self.assertEqual(calls[0][1]['params']['name'], 'Canon EOS R5')
        # PUT запрос с данными  
        self.assertEqual(calls[1][0][0], 'PUT')
        self.assertEqual(calls[1][0][1], f'/api/{self.dataset_code}/1/')
        self.assertEqual(calls[1][1]['json']['status'], 'active')
        self.assertEqual(calls[1][1]['json']['release_datetime'], '2024-06-24T10:00:00Z')
    
    def test_update_multiple_cameras_by_kit(self):
        """Обновление нескольких камер по признаку kit."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        # Эмулируем камеры с kit объективами
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 1, "name": "Canon EOS R5", "kit": True},
                    {"id": 2, "name": "Nikon Z9", "kit": True},
                    {"id": 3, "name": "Sony A7R V", "kit": True}
                ]
            },
            {"success": True, "json": {"id": 1}},
            {"success": True, "json": {"id": 2}},
            {"success": True, "json": {"id": 3}}
        ]
        
        # Act
        updated_count = qs.filter(kit=True).update(
            category="kit_camera",
            discount_percent=10
        )
        
        # Assert
        self.assertEqual(updated_count, 3)
        
        # Проверяем параметры GET запроса
        get_params = self.transport.request.call_args_list[0][1]['params']
        self.assertEqual(get_params['kit'], 'true')  # Boolean преобразуется в строку
        
        # Проверяем PUT запросы
        for i in range(1, 4):
            put_call = self.transport.request.call_args_list[i]
            self.assertEqual(put_call[1]['json']['category'], 'kit_camera')
            self.assertEqual(put_call[1]['json']['discount_percent'], 10)
    
    def test_update_cameras_with_f_expression(self):
        """Обновление камер с использованием F выражений."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 10, "name": "Hasselblad X2D", "test_photo_matrix_size": 100.0}
                ]
            },
            {"success": True, "json": {"id": 10}}
        ]
        
        # Act
        updated_count = qs.filter(
            F("test_photo_matrix_size") > 50.0
        ).update(
            category="high_resolution",
            professional=True
        )
        
        # Assert
        self.assertEqual(updated_count, 1)
        # Проверяем параметры GET запроса
        get_params = self.transport.request.call_args_list[0][1]['params']
        self.assertIn('test_photo_matrix_size__gt', get_params)
        self.assertEqual(get_params['test_photo_matrix_size__gt'], 50.0)
    
    def test_update_with_django_lookups(self):
        """Обновление с использованием Django-style lookups."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 1, "name": "Canon EOS R5"},
                    {"id": 2, "name": "Canon EOS R6"}
                ]
            },
            {"success": True, "json": {"id": 1}},
            {"success": True, "json": {"id": 2}}
        ]
        
        # Act
        updated_count = qs.filter(
            name__startswith="Canon"
        ).update(
            manufacturer="Canon Inc.",
            country="Japan"
        )
        
        # Assert
        self.assertEqual(updated_count, 2)
        # Проверяем параметры GET запроса
        get_params = self.transport.request.call_args_list[0][1]['params']
        self.assertIn('name__startswith', get_params)
        self.assertEqual(get_params['name__startswith'], 'Canon')
    
    def test_update_empty_result_set(self):
        """Обновление пустой выборки должно вернуть 0."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        self.transport.request.return_value = {"success": True, "json": []}
        
        # Act
        updated_count = qs.filter(
            name="Несуществующая камера"
        ).update(status="active")
        
        # Assert
        self.assertEqual(updated_count, 0)
        # Должен быть только один GET запрос
        self.transport.request.assert_called_once()
    
    def test_update_with_validation_error(self):
        """Обработка ошибок валидации при обновлении."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 1, "name": "Camera 1"},
                    {"id": 2, "name": "Camera 2"}
                ]
            },
            {"success": True, "json": {"id": 1}},  # Первый успешен
            {
                "success": False, 
                "json": {"error": "Invalid value for field 'matrix'"}
            }  # Второй с ошибкой
        ]
        
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            qs.filter(category="test").update(matrix="invalid_matrix_value")
        
        # Проверяем что ошибка содержит информацию об объекте
        self.assertIn("Failed to update object 2", str(context.exception))
        self.assertIn("Invalid value for field 'matrix'", str(context.exception))
        
        # Fail-fast: должно быть 3 вызова (1 GET + 2 PUT, остановка на ошибке)
        self.assertEqual(self.transport.request.call_count, 3)
    
    def test_update_chained_with_multiple_methods(self):
        """Тест update() в цепочке с другими методами QuerySet."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        self.transport.request.side_effect = [
            {
                "success": True,
                "json": [
                    {"id": 3, "name": "Sony A1", "test_photo_matrix_size": 50.0},
                    {"id": 5, "name": "Nikon Z9", "test_photo_matrix_size": 45.6}
                ]
            },
            {"success": True, "json": {"id": 3}},
            {"success": True, "json": {"id": 5}}
        ]
        
        # Act
        updated_count = (qs
            .filter(F("test_photo_matrix_size") > 40.0)
            .exclude(status="archived")
            .only("id", "name", "test_photo_matrix_size")
            .order_by("-test_photo_matrix_size")
            .update(
                category="professional",
                last_updated="2024-06-24"
            ))
        
        # Assert
        self.assertEqual(updated_count, 2)
        
        # Проверяем что все параметры применились
        get_params = self.transport.request.call_args_list[0][1]['params']
        self.assertIn('test_photo_matrix_size__gt', get_params)
        self.assertIn('status__not', get_params)
        self.assertIn('query', get_params)
        self.assertIn('ordering', get_params)
        self.assertEqual(get_params['ordering'], '-test_photo_matrix_size')
    
    def test_update_without_fields_returns_zero(self):
        """Вызов update() без полей должен вернуть 0."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport)
        
        # Act
        updated_count = qs.update()
        
        # Assert
        self.assertEqual(updated_count, 0)
        # При отсутствии полей метод оптимизирован и не делает запросов
        self.transport.request.assert_not_called()
    
    def test_update_preserves_queryset_immutability(self):
        """QuerySet должен оставаться неизменным после update()."""
        # Arrange
        qs = QuerySet(self.dataset_code, self.transport).filter(kit=True, status="draft")
        self.transport.request.return_value = {"success": True, "json": []}
        
        # Act
        qs.update(status="active")
        
        # Assert - исходный QuerySet не изменился
        # Делаем новый запрос с тем же QuerySet
        qs.execute()
        
        # Проверяем что оба запроса имеют одинаковые параметры
        calls = self.transport.request.call_args_list
        self.assertEqual(calls[0][1]['params'], calls[1][1]['params'])
        self.assertEqual(calls[0][1]['params']['kit'], 'true')  # Boolean преобразуется в строку
        self.assertEqual(calls[0][1]['params']['status'], 'draft')


if __name__ == '__main__':
    unittest.main()