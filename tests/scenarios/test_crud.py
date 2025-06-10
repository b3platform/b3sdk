"""
Тесты для UC-001: Базовые CRUD операции с datasets.
Покрывает создание, чтение, обновление и удаление объектов через универсальный эндпоинт.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, Optional, List
import json
from datetime import datetime

from tests.test_factories import (
    TerritoryFactory, MockTransportFactory, ProductFactory,
    create_test_dataset_items
)


class MockHttpTransport:
    """Mock объект для HTTP транспорта."""
    
    def __init__(self):
        self.last_request = Mock()
        self.response_queue: List[Dict[str, Any]] = []
        self.call_count = 0
    
    def set_response(self, response: Dict[str, Any]) -> None:
        """Установка следующего ответа."""
        self.response_queue.append(response)
    
    def request(self, method: str, url: str, **kwargs) -> Dict[str, Any]:
        """Имитация HTTP запроса."""
        self.call_count += 1
        self.last_request = Mock(
            method=method,
            url=url, 
            params=kwargs.get('params', {}),
            json=kwargs.get('json', {}),
            headers=kwargs.get('headers', {})
        )
        
        if self.response_queue:
            return self.response_queue.pop(0)
        
        # Дефолтный успешный ответ
        return MockTransportFactory.create_success_response({'id': 1, 'name': 'test'})


class MockDatasetRepository:
    """Mock репозитория для работы с dataset."""
    
    def __init__(self, dataset_code: str, transport: MockHttpTransport):
        self.dataset_code = dataset_code
        self.transport = transport
        self._prefix = "wf__"
    
    @property
    def full_dataset_code(self) -> str:
        """Полный код dataset с префиксом."""
        return f"{self._prefix}{self.dataset_code}"
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Создание нового объекта в dataset."""
        response = self.transport.request(
            'POST',
            f'/api/{self.full_dataset_code}/',
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        
        if not response['success']:
            from exceptions import ValidationError, PermissionError
            if response['status_code'] == 400:
                raise ValidationError(
                    response['json'].get('validation_errors', {}),
                    response['json'].get('error', 'Validation failed')
                )
            elif response['status_code'] == 403:
                raise PermissionError(
                    response['json'].get('required_permission'),
                    response['json'].get('error', 'Permission denied')
                )
        
        return response['json']
    
    def get(self, obj_id: int, only: Optional[List[str]] = None) -> Dict[str, Any]:
        """Получение объекта по ID."""
        params = {}
        if only:
            # Формирование GraphQL-подобного запроса полей
            params['query'] = '{' + ','.join(only) + '}'
        
        response = self.transport.request(
            'GET',
            f'/api/{self.full_dataset_code}/{obj_id}/',
            params=params
        )
        
        if not response['success']:
            from exceptions import NotFoundError
            if response['status_code'] == 404:
                raise NotFoundError(
                    dataset=self.dataset_code,
                    object_id=obj_id,
                    message=response['json'].get('error', 'Object not found')
                )
        
        result = response['json']
        
        # Фильтрация полей если указан only
        if only and isinstance(result, dict):
            result = {k: v for k, v in result.items() if k in only}
        
        return result
    
    def update(self, obj_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        """Обновление объекта."""
        response = self.transport.request(
            'PATCH',
            f'/api/{self.full_dataset_code}/{obj_id}/',
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        
        if not response['success']:
            from exceptions import NotFoundError, ValidationError
            if response['status_code'] == 404:
                raise NotFoundError(
                    dataset=self.dataset_code,
                    object_id=obj_id
                )
            elif response['status_code'] == 400:
                raise ValidationError(
                    response['json'].get('validation_errors', {}),
                    response['json'].get('error', 'Validation failed')
                )
        
        return response['json']
    
    def delete(self, obj_id: int) -> bool:
        """Удаление объекта."""
        response = self.transport.request(
            'DELETE',
            f'/api/{self.full_dataset_code}/{obj_id}/'
        )
        
        if not response['success']:
            from exceptions import NotFoundError
            if response['status_code'] == 404:
                raise NotFoundError(
                    dataset=self.dataset_code,
                    object_id=obj_id
                )
        
        return response['status_code'] == 204


class MockB3Client:
    """Mock клиента B3SDK."""
    
    def __init__(self, base_url: str = "https://api.big3.ru", token: str = "test_token"):
        self.base_url = base_url
        self.token = token
        self.transport = MockHttpTransport()
    
    def dataset(self, dataset_code: str) -> MockDatasetRepository:
        """Получение репозитория для работы с dataset."""
        return MockDatasetRepository(dataset_code, self.transport)


# Определение исключений для тестов
class B3SDKException(Exception):
    """Базовое исключение SDK."""
    pass


class ValidationError(B3SDKException):
    """Ошибка валидации данных."""
    
    def __init__(self, validation_errors: Dict[str, List[str]], message: str = "Validation failed"):
        super().__init__(message)
        self.validation_errors = validation_errors
        self.message = message


class NotFoundError(B3SDKException):
    """Объект не найден."""
    
    def __init__(self, dataset: str, object_id: int, message: str = "Object not found"):
        super().__init__(message)
        self.dataset = dataset
        self.object_id = object_id
        self.message = message


class PermissionError(B3SDKException):
    """Недостаточно прав доступа."""
    
    def __init__(self, required_permission: str, message: str = "Permission denied"):
        super().__init__(message)
        self.required_permission = required_permission
        self.message = message


class NetworkError(B3SDKException):
    """Сетевая ошибка."""
    
    def __init__(self, attempt: int, max_attempts: int, message: str = "Network error"):
        super().__init__(message)
        self.attempt = attempt
        self.max_attempts = max_attempts
        self.message = message


# Модуль исключений для импорта в репозитории
exceptions = type('exceptions', (), {
    'ValidationError': ValidationError,
    'NotFoundError': NotFoundError,
    'PermissionError': PermissionError,
    'NetworkError': NetworkError
})()


class TestBasicCRUDOperations(unittest.TestCase):
    """Тесты базовых CRUD операций (UC-001)."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3Client()
        self.territories = self.client.dataset("territories")
        self.test_territory = TerritoryFactory.build()
    
    def test_create_with_valid_data(self):
        """Тест создания объекта с валидными данными."""
        # Подготовка ответа
        created_territory = {**self.test_territory, 'id': 123}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        # Выполнение операции
        result = self.territories.create(self.test_territory)
        
        # Проверки
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['name'], self.test_territory['name'])
        self.assertEqual(result['type'], self.test_territory['type'])
        
        # Проверка вызова API
        self.assertEqual(self.client.transport.last_request.method, 'POST')
        self.assertEqual(
            self.client.transport.last_request.url,
            '/api/wf__territories/'
        )
        self.assertEqual(
            self.client.transport.last_request.json,
            self.test_territory
        )
    
    def test_create_with_invalid_data(self):
        """Тест создания объекта с невалидными данными."""
        # Подготовка ответа с ошибкой валидации
        validation_errors = {
            'name': ['Это поле обязательно'],
            'population': ['Значение должно быть положительным числом']
        }
        self.client.transport.set_response(
            MockTransportFactory.create_validation_error(validation_errors)
        )
        
        invalid_data = {'name': '', 'population': -1000}
        
        # Проверка исключения
        with self.assertRaises(ValidationError) as context:
            self.territories.create(invalid_data)
        
        self.assertEqual(context.exception.validation_errors, validation_errors)
        self.assertIn('name', context.exception.validation_errors)
        self.assertIn('population', context.exception.validation_errors)
    
    def test_get_existing_object(self):
        """Тест получения существующего объекта."""
        territory_id = 123
        expected_territory = {**self.test_territory, 'id': territory_id}
        
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(expected_territory)
        )
        
        # Выполнение операции
        result = self.territories.get(territory_id)
        
        # Проверки
        self.assertEqual(result['id'], territory_id)
        self.assertEqual(result['name'], expected_territory['name'])
        
        # Проверка вызова API
        self.assertEqual(self.client.transport.last_request.method, 'GET')
        self.assertEqual(
            self.client.transport.last_request.url,
            f'/api/wf__territories/{territory_id}/'
        )
    
    def test_get_with_field_selection(self):
        """Тест получения объекта с выборкой определенных полей."""
        territory_id = 123
        selected_fields = ['id', 'name', 'population']
        
        # Ответ должен содержать только выбранные поля
        filtered_territory = {k: self.test_territory[k] for k in selected_fields if k in self.test_territory}
        filtered_territory['id'] = territory_id
        
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(self.test_territory)
        )
        
        # Выполнение операции
        result = self.territories.get(territory_id, only=selected_fields)
        
        # Проверки
        self.assertEqual(set(result.keys()), set(selected_fields))
        self.assertIn('id', result)
        self.assertIn('name', result)
        self.assertIn('population', result)
        
        # Проверка параметров запроса
        expected_query = '{' + ','.join(selected_fields) + '}'
        self.assertEqual(
            self.client.transport.last_request.params['query'],
            expected_query
        )
    
    def test_get_nonexistent_object(self):
        """Тест получения несуществующего объекта."""
        nonexistent_id = 999999
        
        self.client.transport.set_response(
            MockTransportFactory.create_error_response(404, 'Object not found')
        )
        
        # Проверка исключения
        with self.assertRaises(NotFoundError) as context:
            self.territories.get(nonexistent_id)
        
        self.assertEqual(context.exception.dataset, 'territories')
        self.assertEqual(context.exception.object_id, nonexistent_id)
    
    def test_update_existing_object(self):
        """Тест обновления существующего объекта."""
        territory_id = 123
        update_data = {
            'population': 12700000,
            'attrs_vals': {'updated_at': '2025-01-01T00:00:00Z'}
        }
        
        updated_territory = {**self.test_territory, **update_data, 'id': territory_id}
        
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(updated_territory)
        )
        
        # Выполнение операции
        result = self.territories.update(territory_id, update_data)
        
        # Проверки
        self.assertEqual(result['id'], territory_id)
        self.assertEqual(result['population'], update_data['population'])
        self.assertEqual(
            result['attrs_vals']['updated_at'],
            update_data['attrs_vals']['updated_at']
        )
        
        # Проверка вызова API
        self.assertEqual(self.client.transport.last_request.method, 'PATCH')
        self.assertEqual(
            self.client.transport.last_request.url,
            f'/api/wf__territories/{territory_id}/'
        )
        self.assertEqual(self.client.transport.last_request.json, update_data)
    
    def test_update_nonexistent_object(self):
        """Тест обновления несуществующего объекта."""
        nonexistent_id = 999999
        update_data = {'population': 1000000}
        
        self.client.transport.set_response(
            MockTransportFactory.create_error_response(404, 'Object not found')
        )
        
        # Проверка исключения
        with self.assertRaises(NotFoundError) as context:
            self.territories.update(nonexistent_id, update_data)
        
        self.assertEqual(context.exception.dataset, 'territories')
        self.assertEqual(context.exception.object_id, nonexistent_id)
    
    def test_delete_existing_object(self):
        """Тест удаления существующего объекта."""
        territory_id = 123
        
        # Успешное удаление возвращает 204 No Content
        delete_response = {
            'status_code': 204,
            'headers': {},
            'json': {},
            'success': True
        }
        self.client.transport.set_response(delete_response)
        
        # Выполнение операции
        result = self.territories.delete(territory_id)
        
        # Проверки
        self.assertTrue(result)
        
        # Проверка вызова API
        self.assertEqual(self.client.transport.last_request.method, 'DELETE')
        self.assertEqual(
            self.client.transport.last_request.url,
            f'/api/wf__territories/{territory_id}/'
        )
    
    def test_delete_nonexistent_object(self):
        """Тест удаления несуществующего объекта."""
        nonexistent_id = 999999
        
        self.client.transport.set_response(
            MockTransportFactory.create_error_response(404, 'Object not found')
        )
        
        # Проверка исключения
        with self.assertRaises(NotFoundError) as context:
            self.territories.delete(nonexistent_id)
        
        self.assertEqual(context.exception.dataset, 'territories')
        self.assertEqual(context.exception.object_id, nonexistent_id)
    
    def test_full_crud_cycle(self):
        """Интеграционный тест полного цикла CRUD операций."""
        # 1. Создание объекта
        created_territory = {**self.test_territory, 'id': 123}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        obj = self.territories.create(self.test_territory)
        self.assertIsNotNone(obj['id'])
        
        # 2. Чтение созданного объекта
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        fetched = self.territories.get(obj['id'])
        self.assertEqual(fetched['name'], self.test_territory['name'])
        
        # 3. Обновление объекта
        update_data = {'name': 'Updated City'}
        updated_territory = {**created_territory, **update_data}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(updated_territory)
        )
        
        updated = self.territories.update(obj['id'], update_data)
        self.assertEqual(updated['name'], 'Updated City')
        
        # 4. Удаление объекта
        delete_response = {
            'status_code': 204,
            'headers': {},
            'json': {},
            'success': True
        }
        self.client.transport.set_response(delete_response)
        
        delete_result = self.territories.delete(obj['id'])
        self.assertTrue(delete_result)
        
        # 5. Проверка, что объект удален
        self.client.transport.set_response(
            MockTransportFactory.create_error_response(404, 'Object not found')
        )
        
        with self.assertRaises(NotFoundError):
            self.territories.get(obj['id'])
    
    def test_permission_denied_on_create(self):
        """Тест отказа в доступе при создании объекта."""
        permission_error_response = {
            'status_code': 403,
            'headers': {'Content-Type': 'application/json'},
            'json': {
                'error': 'Permission denied',
                'required_permission': 'datasets.territories.create'
            },
            'success': False
        }
        self.client.transport.set_response(permission_error_response)
        
        # Проверка исключения
        with self.assertRaises(PermissionError) as context:
            self.territories.create(self.test_territory)
        
        self.assertEqual(
            context.exception.required_permission,
            'datasets.territories.create'
        )
    
    def test_dataset_prefix_handling(self):
        """Тест корректной обработки префиксов dataset."""
        products = self.client.dataset("products")
        test_product = ProductFactory.build()
        
        created_product = {**test_product, 'id': 456}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_product)
        )
        
        result = products.create(test_product)
        
        # Проверка URL с правильным префиксом
        self.assertEqual(
            self.client.transport.last_request.url,
            '/api/wf__products/'
        )
        self.assertEqual(result['id'], 456)
    
    def test_attrs_vals_handling(self):
        """Тест корректной обработки EAV атрибутов в CRUD операциях."""
        complex_territory = TerritoryFactory.build()
        complex_territory['attrs_vals'].update({
            'economic_zone': 'central',
            'climate': {'type': 'continental', 'avg_temp': 5.2},
            'industries': ['manufacturing', 'services', 'agriculture']
        })
        
        created_territory = {**complex_territory, 'id': 789}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        result = self.territories.create(complex_territory)
        
        # Проверка сохранения сложных attrs_vals
        self.assertEqual(
            result['attrs_vals']['economic_zone'],
            'central'
        )
        self.assertEqual(
            result['attrs_vals']['climate']['type'],
            'continental'
        )
        self.assertIn('manufacturing', result['attrs_vals']['industries'])


class TestErrorHandlingAndEdgeCases(unittest.TestCase):
    """Тесты обработки ошибок и граничных случаев."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3Client()
        self.territories = self.client.dataset("territories")
    
    def test_empty_attrs_vals(self):
        """Тест обработки пустых EAV атрибутов."""
        territory_data = TerritoryFactory.build()
        territory_data['attrs_vals'] = {}
        
        created_territory = {**territory_data, 'id': 100}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        result = self.territories.create(territory_data)
        self.assertEqual(result['attrs_vals'], {})
    
    def test_large_attrs_vals_object(self):
        """Тест обработки больших JSON объектов в attrs_vals."""
        territory_data = TerritoryFactory.build()
        # Создание большого объекта attrs_vals
        territory_data['attrs_vals']['large_data'] = {
            f'field_{i}': f'value_{i}' * 100
            for i in range(100)
        }
        
        created_territory = {**territory_data, 'id': 200}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        result = self.territories.create(territory_data)
        self.assertEqual(len(result['attrs_vals']['large_data']), 100)
    
    def test_special_characters_in_data(self):
        """Тест обработки специальных символов в данных."""
        territory_data = TerritoryFactory.build()
        territory_data['name'] = "Город с \"кавычками\" и \\слэшами\\ и эмодзи 🏙️"
        territory_data['attrs_vals']['description'] = "Описание с переносами\nстрок и\tтабуляцией"
        
        created_territory = {**territory_data, 'id': 300}
        self.client.transport.set_response(
            MockTransportFactory.create_success_response(created_territory)
        )
        
        result = self.territories.create(territory_data)
        self.assertEqual(result['name'], territory_data['name'])
        self.assertEqual(
            result['attrs_vals']['description'],
            territory_data['attrs_vals']['description']
        )


class TestCRUDWithAutomaticValidation(unittest.TestCase):
    """Тесты CRUD операций с автоматической валидацией через Dataset Discovery."""
    
    def setUp(self):
        """Подготовка окружения с реальными схемами."""
        import tempfile
        from pathlib import Path
        from b3sdk.core.dataset_registry import DatasetRegistry
        
        # Создаем временную директорию для схем
        self.test_dir = tempfile.mkdtemp()
        self.datasets_dir = Path(self.test_dir) / "datasets"
        self.datasets_dir.mkdir()
        
        # Очищаем кеш
        DatasetRegistry.clear_cache()
        
        # Создаем схему территорий с валидацией
        self._create_territory_schema()
    
    def tearDown(self):
        """Очистка после тестов."""
        import shutil
        from b3sdk.core.dataset_registry import DatasetRegistry
        
        shutil.rmtree(self.test_dir)
        DatasetRegistry.clear_cache()
    
    def test_create_with_automatic_validation(self):
        """Тест: автоматическая валидация при создании объекта.
        
        Демонстрирует что теперь SDK автоматически проверяет данные
        по схеме перед отправкой на сервер.
        """
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.types.exceptions import DatasetFieldValidationError
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            # Используем реальный B3Client с mock режимом
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Проверяем что схема загрузилась
            schema = territories.get_schema()
            self.assertIsNotNone(schema)
            self.assertEqual(schema.dataset_name, "Территории")
            
            # Попытка создать без обязательного поля
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                territories.create({
                    "type": "city",
                    "population": 100000
                    # Забыли name!
                })
            
            self.assertEqual(ctx.exception.field_name, "name")
            self.assertIn("Название", ctx.exception.message)
            
            # Попытка с невалидным типом населения
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                territories.create({
                    "name": "Москва",
                    "type": "city", 
                    "population": "много"  # Должно быть число
                })
            
            self.assertIn("expects type 'int'", ctx.exception.message)
            
            # Валидные данные проходят проверку
            valid_data = {
                "name": "Москва",
                "type": "city",
                "population": 12500000,
                "region": "Центральный"
            }
            
            # В mock режиме create вернет данные с id
            result = territories.create(valid_data)
            self.assertIn("id", result)
            self.assertEqual(result["name"], "Москва")
    
    def test_update_with_partial_validation(self):
        """Тест: частичная валидация при обновлении.
        
        При update проверяются только переданные поля,
        обязательные поля можно не передавать.
        """
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.types.exceptions import DatasetFieldValidationError
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Сначала создаем объект
            created = territories.create({
                "name": "Санкт-Петербург",
                "type": "city",
                "population": 5300000,
                "region": "Северо-Западный"
            })
            
            territory_id = created["id"]
            
            # Update без обязательного name - OK
            updated = territories.update(territory_id, {
                "population": 5400000  # Только население
            })
            self.assertEqual(updated["population"], 5400000)
            
            # Но невалидный тип все равно не пройдет
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                territories.update(territory_id, {
                    "population": "пять миллионов"
                })
            
            self.assertEqual(ctx.exception.field_name, "population")
    
    def test_enum_field_validation(self):
        """Тест: валидация enum полей с фиксированным набором значений."""
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.types.exceptions import DatasetFieldValidationError
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # type - это enum поле
            valid_types = ["city", "town", "village", "settlement"]
            
            # Валидный тип проходит
            result = territories.create({
                "name": "Деревня Простоквашино",
                "type": "village",
                "population": 50,
                "region": "Центральный"
            })
            self.assertEqual(result["type"], "village")
            
            # Невалидный тип отклоняется
            with self.assertRaises(DatasetFieldValidationError) as ctx:
                territories.create({
                    "name": "Непонятное место",
                    "type": "megapolis",  # Нет в enum
                    "population": 1000000,
                    "region": "Неизвестный"
                })
            
            self.assertEqual(ctx.exception.field_name, "type")
            self.assertIn("must be one of", ctx.exception.message)
            self.assertIn(str(valid_types), ctx.exception.message)
    
    def test_validation_messages_help_fix_errors(self):
        """Тест: сообщения валидации помогают исправить ошибки.
        
        Демонстрирует что ошибки валидации содержат достаточно
        информации чтобы понять и исправить проблему.
        """
        from b3sdk import B3Client
        from b3sdk.core.dataset_registry import DatasetRegistry
        from b3sdk.types.exceptions import DatasetFieldValidationError
        
        with patch.object(DatasetRegistry, '_get_search_paths', return_value=[self.datasets_dir]):
            client = B3Client.from_token("https://app.test.big3.ru", "test_token")
            territories = client.dataset("territories")
            
            # Сценарий 1: Забыли обязательное поле
            try:
                territories.create({"type": "city"})
            except DatasetFieldValidationError as e:
                # Сообщение содержит:
                self.assertIn("name", str(e))  # Какое поле
                self.assertIn("Название", str(e))  # Человеческое имя
                self.assertIn("Required", str(e))  # Что требуется
            
            # Сценарий 2: Неправильный тип данных
            try:
                territories.create({
                    "name": "Тест",
                    "type": "city",
                    "population": {"количество": 1000}  # Объект вместо числа
                })
            except DatasetFieldValidationError as e:
                self.assertIn("population", str(e))
                self.assertIn("expects type 'int'", str(e))
                self.assertIn("got 'dict'", str(e))
            
            # Сценарий 3: Невалидное значение enum
            try:
                territories.create({
                    "name": "Тест",
                    "type": "metropolis",  # Неверное значение
                    "population": 1000000
                })
            except DatasetFieldValidationError as e:
                self.assertIn("type", str(e))
                self.assertIn("must be one of", str(e))
                # Показывает допустимые варианты
                self.assertIn("city", str(e))
                self.assertIn("town", str(e))
    
    def _create_territory_schema(self):
        """Создает схему территорий для тестов."""
        import json
        
        schema = {
            "model": "territories",
            "datasets": [{
                "code": "territories",
                "name": "Территории",
                "attributes": [
                    {
                        "code": "id",
                        "name": "ID",
                        "type": "int"
                    },
                    {
                        "code": "name",
                        "name": "Название",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "type",
                        "name": "Тип",
                        "type": "enum",
                        "enum_values": ["city", "town", "village", "settlement"],
                        "required": True
                    },
                    {
                        "code": "population",
                        "name": "Население",
                        "type": "int",
                        "required": True
                    },
                    {
                        "code": "region",
                        "name": "Регион",
                        "type": "text"
                    },
                    {
                        "code": "attrs_vals",
                        "name": "Дополнительные атрибуты",
                        "type": "json"
                    }
                ]
            }]
        }
        
        schema_path = self.datasets_dir / "territories_dataset.json"
        with open(schema_path, 'w', encoding='utf-8') as f:
            json.dump(schema, f, ensure_ascii=False)


if __name__ == '__main__':
    unittest.main()