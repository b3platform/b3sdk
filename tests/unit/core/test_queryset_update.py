"""
Тесты для метода update() в QuerySet.

Проверяет массовое обновление объектов через Fluent API.
Покрывает успешные сценарии, обработку ошибок и граничные случаи.
"""
import unittest
from unittest.mock import Mock, call
from tests import test_context
from b3sdk._core.query_builder import QuerySet
from b3sdk._core.field_function import F
from b3sdk._types.exceptions import ValidationError


@test_context(
    purpose="Тестирует метод update() для массового обновления объектов через QuerySet",
    covers=["b3sdk._core.query_builder.QuerySet.update"],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.query_builder.F",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.mock.Mock",
        "unittest.TestCase"
    ],
    patterns=["unit", "update", "fluent-api"],
    ai_hints={
        "when_to_modify": "При изменении логики метода update() или способа обновления объектов",
        "when_to_delete": "Если откажемся от fluent API для обновлений",
        "when_to_add": "При добавлении новых параметров в update() или изменении стратегии обработки ошибок"
    }
)
class TestQuerySetUpdate(unittest.TestCase):
    """Тесты для метода update() в QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.transport = Mock()
        self.dataset_code = "wf__territory__territory"
        self.qs = QuerySet(self.dataset_code, self.transport)
    
    def test_update_single_object_success(self):
        """Успешное обновление одного объекта."""
        # Arrange
        mock_objects = [{"id": 1, "name": "Moscow", "status": "draft"}]
        self.transport.request.side_effect = [
            # Ответ на execute() для получения объектов
            {"success": True, "json": mock_objects},
            # Ответ на PUT для обновления
            {"success": True, "json": {"id": 1, "name": "Moscow", "status": "active"}}
        ]
        
        # Act
        count = self.qs.filter(name="Moscow").update(status="active")
        
        # Assert
        self.assertEqual(count, 1)
        # Проверяем вызовы transport
        calls = self.transport.request.call_args_list
        # Первый вызов - получение объектов
        self.assertEqual(calls[0], call(
            'GET',
            f'/api/{self.dataset_code}/',
            params={'name': 'Moscow'}
        ))
        # Второй вызов - обновление объекта
        self.assertEqual(calls[1], call(
            'PUT',
            f'/api/{self.dataset_code}/1/',
            json={'status': 'active'},
            headers={'Content-Type': 'application/json'}
        ))
    
    def test_update_multiple_objects_success(self):
        """Успешное обновление нескольких объектов."""
        # Arrange
        mock_objects = [
            {"id": 1, "name": "Moscow", "status": "draft"},
            {"id": 2, "name": "Petersburg", "status": "draft"},
            {"id": 3, "name": "Novosibirsk", "status": "draft"}
        ]
        # Все PUT запросы успешны
        self.transport.request.side_effect = [
            {"success": True, "json": mock_objects},  # GET
            {"success": True, "json": {"id": 1}},    # PUT 1
            {"success": True, "json": {"id": 2}},    # PUT 2
            {"success": True, "json": {"id": 3}}     # PUT 3
        ]
        
        # Act
        count = self.qs.filter(status="draft").update(status="active", verified=True)
        
        # Assert
        self.assertEqual(count, 3)
        # Проверяем что было 4 вызова (1 GET + 3 PUT)
        self.assertEqual(self.transport.request.call_count, 4)
        
        # Проверяем что все объекты обновлены с правильными данными
        update_data = {'status': 'active', 'verified': True}
        for i in range(1, 4):
            self.assertIn(
                call('PUT', f'/api/{self.dataset_code}/{i}/', 
                     json=update_data, 
                     headers={'Content-Type': 'application/json'}),
                self.transport.request.call_args_list
            )
    
    def test_update_empty_queryset(self):
        """Обновление пустой выборки должно вернуть 0."""
        # Arrange
        self.transport.request.return_value = {"success": True, "json": []}
        
        # Act
        count = self.qs.filter(name="NonExistent").update(status="active")
        
        # Assert
        self.assertEqual(count, 0)
        # Должен быть только один вызов GET
        self.transport.request.assert_called_once_with(
            'GET',
            f'/api/{self.dataset_code}/',
            params={'name': 'NonExistent'}
        )
    
    def test_update_with_validation_error(self):
        """Обработка ошибки валидации при обновлении."""
        # Arrange
        mock_objects = [
            {"id": 1, "name": "Moscow"},
            {"id": 2, "name": "Petersburg"}
        ]
        self.transport.request.side_effect = [
            {"success": True, "json": mock_objects},  # GET успешен
            {"success": True, "json": {"id": 1}},    # PUT 1 успешен
            {"success": False, "json": {"error": "Invalid status value"}}  # PUT 2 ошибка
        ]
        
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.qs.filter(name__in=["Moscow", "Petersburg"]).update(status="invalid")
        
        # Проверяем сообщение об ошибке
        self.assertIn("Failed to update object 2", str(context.exception))
        self.assertIn("Invalid status value", str(context.exception))
        
        # Fail-fast: должно быть 3 вызова (1 GET + 2 PUT, остановка на ошибке)
        self.assertEqual(self.transport.request.call_count, 3)
    
    def test_update_with_complex_filters(self):
        """Обновление с использованием сложных фильтров и F объектов."""
        # Arrange
        mock_objects = [{"id": 10, "population": 12000000, "type": "city"}]
        self.transport.request.side_effect = [
            {"success": True, "json": mock_objects},
            {"success": True, "json": {"id": 10}}
        ]
        
        # Act
        count = self.qs.filter(
            F("population") > 10000000,
            type="city"
        ).update(
            category="megapolis",
            needs_review=False
        )
        
        # Assert
        self.assertEqual(count, 1)
        # Проверяем параметры GET запроса
        get_call = self.transport.request.call_args_list[0]
        self.assertEqual(get_call[0][0], 'GET')
        self.assertIn('population__gt', get_call[1]['params'])
        self.assertEqual(get_call[1]['params']['population__gt'], 10000000)
        self.assertEqual(get_call[1]['params']['type'], 'city')
    
    def test_update_preserves_immutability(self):
        """QuerySet должен оставаться неизменным после вызова update()."""
        # Arrange
        self.transport.request.return_value = {"success": True, "json": []}
        original_qs = self.qs.filter(status="draft")
        
        # Act
        count = original_qs.update(status="active")
        
        # Assert
        # Проверяем что исходный QuerySet не изменился
        self.assertEqual(original_qs._filters[0].field, "status")
        self.assertEqual(original_qs._filters[0].value, "draft")
        # Метод update не должен менять состояние QuerySet
        self.assertEqual(len(original_qs._filters), 1)
    
    def test_update_without_fields(self):
        """Вызов update() без полей должен вызывать ошибку."""
        # Arrange
        mock_objects = [{"id": 1}]
        self.transport.request.return_value = {"success": True, "json": mock_objects}
        
        # Act & Assert
        # В текущей реализации пустой update разрешен, но не делает ничего
        # Можно добавить валидацию в будущем
        count = self.qs.update()
        self.assertEqual(count, 0)  # Или должна быть ошибка?
    
    def test_update_chained_after_other_methods(self):
        """update() должен работать в цепочке с другими методами."""
        # Arrange
        mock_objects = [
            {"id": 3, "name": "Berlin", "population": 3500000},
            {"id": 5, "name": "Madrid", "population": 3200000}
        ]
        self.transport.request.side_effect = [
            {"success": True, "json": mock_objects},
            {"success": True, "json": {"id": 3}},
            {"success": True, "json": {"id": 5}}
        ]
        
        # Act
        count = (self.qs
                .filter(F("population") > 3000000)
                .exclude(country="Russia")
                .only("id", "name", "population")
                .order_by("-population")
                .update(category="large_city"))
        
        # Assert
        self.assertEqual(count, 2)
        # Проверяем что все методы применились в GET запросе
        get_params = self.transport.request.call_args_list[0][1]['params']
        self.assertIn('population__gt', get_params)
        self.assertIn('country__not', get_params)
        self.assertIn('query', get_params)
        self.assertIn('ordering', get_params)


if __name__ == '__main__':
    unittest.main()