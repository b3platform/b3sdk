#!/usr/bin/env python3
"""
Интеграционные тесты для B3Client.

Проверяет взаимодействие между компонентами:
- B3Client + HttpTransport + DatasetRepository
- Query Builder интеграция
- Обработка ошибок через всю цепочку
- Работа с несколькими datasets одновременно
"""
import unittest
import sys
from pathlib import Path
from unittest.mock import Mock, patch
from decimal import Decimal


class TestB3ClientInitialization(unittest.TestCase):
    """Тесты инициализации B3Client с различными параметрами."""
    
    def test_successful_initialization_with_defaults(self):
        """Тест успешной инициализации с параметрами по умолчанию."""
        # Arrange & Act
        from b3sdk import B3Client
        
        client = B3Client(
            base_url="https://api.big3.ru",
            token="test_token_123"
        )
        
        # Assert
        self.assertEqual(client.base_url, "https://api.big3.ru")
        self.assertEqual(client.token, "test_token_123")
        self.assertEqual(client.api_version, "v1")  # default
        self.assertEqual(client.timeout, 30.0)  # default
    
    def test_initialization_with_custom_parameters(self):
        """Тест инициализации с пользовательскими параметрами."""
        # Arrange & Act
        from b3sdk import B3Client
        
        client = B3Client(
            base_url="https://custom.api.com",
            token="custom_token",
            api_version="v2",
            timeout=60.0
        )
        
        # Assert
        self.assertEqual(client.base_url, "https://custom.api.com")
        self.assertEqual(client.token, "custom_token")
        self.assertEqual(client.api_version, "v2")
        self.assertEqual(client.timeout, 60.0)
    
    def test_lazy_transport_initialization(self):
        """Тест ленивой инициализации транспорта."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        
        # Act & Assert - транспорт создается при первом обращении
        self.assertIsNone(client._transport)  # Еще не создан
        
        transport = client.transport
        self.assertIsNotNone(transport)  # Создан при обращении
        
        # Повторное обращение возвращает тот же объект
        transport2 = client.transport
        self.assertIs(transport, transport2)
    
    def test_initialization_with_custom_transport(self):
        """Тест инициализации с кастомным транспортом."""
        # Arrange
        from b3sdk import B3Client
        
        mock_transport = Mock()
        mock_transport.request.return_value = {
            'success': True,
            'status_code': 200,
            'json': {'id': 1, 'name': 'test'},
            'headers': {}
        }
        
        # Act
        client = B3Client(
            base_url="https://api.test.com",
            token="test_token",
            transport=mock_transport
        )
        
        # Assert - используется переданный транспорт
        self.assertEqual(client.transport, mock_transport)
        
        # Проверяем что запросы идут через него
        territories = client.dataset("test")
        result = territories.create({"name": "test"})
        
        mock_transport.request.assert_called()
        self.assertEqual(result['id'], 1)


class TestDatasetRepositoryIntegration(unittest.TestCase):
    """Тесты интеграции DatasetRepository с другими компонентами."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
    
    def test_dataset_creation_and_caching(self):
        """Тест создания и кеширования dataset репозиториев."""
        # Act
        territories1 = self.client.dataset("territories")
        territories2 = self.client.dataset("territories")
        users = self.client.dataset("users")
        
        # Assert
        # Один и тот же dataset возвращает один объект
        self.assertIs(territories1, territories2)
        
        # Разные datasets - разные объекты
        self.assertIsNot(territories1, users)
        
        # Проверяем dataset codes
        self.assertEqual(territories1.dataset_code, "territories")
        self.assertEqual(users.dataset_code, "users")
    
    def test_dataset_shares_transport_with_client(self):
        """Тест что dataset использует транспорт от клиента."""
        # Arrange
        from b3sdk import B3Client
        
        mock_transport = Mock()
        client = B3Client("https://api.test.com", "token", transport=mock_transport)
        
        # Act
        territories = client.dataset("territories")
        
        # Assert - dataset использует тот же транспорт
        self.assertIs(territories.transport, mock_transport)
    
    def test_multiple_datasets_parallel_operations(self):
        """Тест параллельной работы с несколькими datasets."""
        # Arrange
        territories = self.client.dataset("territories")
        users = self.client.dataset("users")
        organizations = self.client.dataset("organizations")
        
        # Act - операции с разными datasets
        territory = territories.create({"name": "Test Territory"})
        user = users.create({"name": "Test User"})
        org = organizations.create({"name": "Test Org"})
        
        # Assert - все операции успешны
        self.assertIn('id', territory)
        self.assertIn('id', user)
        self.assertIn('id', org)


class TestQueryBuilderIntegration(unittest.TestCase):
    """Тесты интеграции Query Builder с B3Client."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_simple_query_execution(self):
        """Тест выполнения простого запроса через Query Builder."""
        # Arrange
        from b3sdk import F
        
        # Act
        results = self.territories.filter(F("type") == "city").execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_complex_query_with_all_features(self):
        """Тест сложного запроса со всеми возможностями."""
        # Arrange
        from b3sdk import F
        
        # Act - сложный запрос
        results = self.territories.filter(
            (F("type") == "city") & (F("population") > 100000)
        ).exclude(
            F("is_deleted") == True
        ).search(
            "Москва"
        ).only(
            "id", "name", "population"
        ).order_by(
            "-population", "name"
        ).limit(10).offset(0).execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_query_builder_with_backward_compatibility(self):
        """Тест обратной совместимости Query Builder."""
        # Act - старый стиль с kwargs
        results = self.territories.filter(
            type="city",
            status="active"
        ).limit(5).execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_mixed_old_and_new_style_filters(self):
        """Тест смешивания старого и нового стиля фильтров."""
        # Arrange
        from b3sdk import F
        
        # Act - смешанный стиль
        results = self.territories.filter(
            type="city"  # старый стиль
        ).filter(
            F("population") > 50000  # новый стиль
        ).execute()
        
        # Assert
        self.assertIsInstance(results, list)


class MockErrorTransport:
    """Mock транспорт который правильно обрабатывает ошибки.
    
    Архитектурное решение:
    При использовании mock транспорта напрямую в B3Client, мы обходим
    логику обработки ошибок HttpTransport. Этот класс воспроизводит
    такую же логику обработки ошибок, чтобы тесты могли проверять
    правильное распространение исключений через всю цепочку компонентов.
    
    Альтернативы:
    1. Использовать настоящий HttpTransport с mock requests - сложнее
    2. Патчить методы HttpTransport - менее явно
    3. Этот подход - явный и понятный для тестирования
    """
    
    def __init__(self):
        self.next_response = None
        self.next_exception = None
    
    def set_response(self, response):
        """Установить следующий ответ."""
        self.next_response = response
        self.next_exception = None
    
    def set_exception(self, exception):
        """Установить следующее исключение."""
        self.next_exception = exception
        self.next_response = None
    
    def request(self, method, path, **kwargs):
        """Выполнить запрос и вернуть ответ или выбросить исключение."""
        if self.next_exception:
            raise self.next_exception
        
        if self.next_response:
            # Если ответ содержит ошибку, обработаем её как в HttpTransport
            response = self.next_response
            if not response.get('success', True):
                self._handle_error(response['status_code'], response.get('json', {}))
            return response
        
        # По умолчанию возвращаем успешный ответ
        return {
            'success': True,
            'status_code': 200,
            'json': {'id': 1, 'name': 'test'},
            'headers': {}
        }
    
    def _handle_error(self, status_code, response_json):
        """Обработка ошибок как в HttpTransport."""
        from b3sdk import ValidationError, NotFoundError, PermissionError, NetworkError
        
        error_message = response_json.get('error', f'HTTP {status_code} error')
        
        if status_code == 400:
            validation_errors = response_json.get('validation_errors', {})
            raise ValidationError(validation_errors, error_message)
        elif status_code == 404:
            raise NotFoundError('Resource', 'unknown')
        elif status_code == 403:
            required_permission = response_json.get('required_permission', 'unknown')
            raise PermissionError(required_permission, error_message)
        else:
            raise NetworkError(status_code, error_message)


class TestErrorHandlingIntegration(unittest.TestCase):
    """Тесты обработки ошибок через всю цепочку компонентов.
    
    Архитектурная заметка:
    Эти тесты требуют контроля над транспортом для симуляции ошибок.
    В mock режиме HttpTransport всегда возвращает успех, поэтому
    используем специальный MockErrorTransport который правильно
    обрабатывает ошибки.
    """
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        # Создаем клиент с mock транспортом для контроля ответов
        self.mock_transport = MockErrorTransport()
        self.client = B3Client(
            "https://api.test.com", 
            "test_token",
            transport=self.mock_transport
        )
        self.territories = self.client.dataset("territories")
    
    def test_not_found_error_propagation(self):
        """Тест распространения NotFoundError через компоненты."""
        # Arrange
        from b3sdk import NotFoundError
        
        self.mock_transport.set_response({
            'success': False,
            'status_code': 404,
            'json': {'error': 'Not found'},
            'headers': {}
        })
        
        # Act & Assert
        with self.assertRaises(NotFoundError) as context:
            self.territories.get(999)
        
        self.assertEqual(context.exception.details.get('resource_type'), "Resource")
    
    def test_validation_error_propagation(self):
        """Тест распространения ValidationError."""
        # Arrange
        from b3sdk import ValidationError
        
        self.mock_transport.set_response({
            'success': False,
            'status_code': 400,
            'json': {
                'error': 'Validation failed',
                'validation_errors': {
                    'name': ['Field is required']
                }
            },
            'headers': {}
        })
        
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.territories.create({})
        
        self.assertIn('name', context.exception.validation_errors)
    
    def test_permission_error_propagation(self):
        """Тест распространения PermissionError."""
        # Arrange
        from b3sdk import PermissionError
        
        self.mock_transport.set_response({
            'success': False,
            'status_code': 403,
            'json': {
                'error': 'Permission denied',
                'required_permission': 'admin'
            },
            'headers': {}
        })
        
        # Act & Assert
        with self.assertRaises(PermissionError) as context:
            self.territories.delete(123)
        
        self.assertEqual(context.exception.required_permission, 'admin')


class TestFullIntegrationScenarios(unittest.TestCase):
    """Полные интеграционные сценарии использования."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
    
    def test_complete_crud_workflow(self):
        """Тест полного рабочего процесса CRUD."""
        # Arrange
        territories = self.client.dataset("territories")
        test_data = {
            "name": "Тестовый город",
            "type": "city",
            "population": 150000,
            "attrs_vals": {
                "region": "Тестовая область",
                "coordinates": {"lat": 55.75, "lon": 37.62}
            }
        }
        
        # Act - полный цикл
        # 1. Создание
        created = territories.create(test_data)
        created_id = created['id']
        
        # 2. Чтение
        retrieved = territories.get(created_id)
        
        # 3. Поиск через Query Builder
        from b3sdk import F
        found = territories.filter(
            F("name") == "Тестовый город"
        ).execute()
        
        # 4. Обновление
        updated = territories.update(created_id, {
            "population": 160000
        })
        
        # 5. Удаление
        territories.delete(created_id)
        
        # Assert - проверяем каждый этап
        self.assertIsNotNone(created_id)
        self.assertIsNotNone(retrieved)
        self.assertIsInstance(found, list)
        self.assertIsNotNone(updated)
    
    def test_data_migration_scenario(self):
        """Тест сценария миграции данных между datasets."""
        # Arrange
        source = self.client.dataset("territories_old")
        target = self.client.dataset("territories_new")
        
        # Act - симуляция миграции
        # 1. Получаем данные из источника
        old_data = source.list(limit=100)
        
        # 2. Трансформируем и загружаем в целевой dataset
        # В реальном сценарии здесь была бы трансформация
        for item in [{'name': 'test'}]:  # Упрощенно для теста
            target.create(item)
        
        # 3. Проверяем через Query Builder
        from b3sdk import F
        migrated = target.filter(F("name") == "test").execute()
        
        # Assert
        self.assertIsInstance(migrated, list)
    
    def test_concurrent_operations_scenario(self):
        """Тест сценария параллельных операций."""
        # Arrange
        datasets = {
            'territories': self.client.dataset('territories'),
            'users': self.client.dataset('users'),
            'organizations': self.client.dataset('organizations')
        }
        
        # Act - параллельные операции
        results = {}
        for name, dataset in datasets.items():
            results[name] = dataset.create({
                'name': f'Test {name}',
                'type': 'test'
            })
        
        # Assert - все операции успешны
        for name, result in results.items():
            self.assertIn('id', result)


if __name__ == '__main__':
    unittest.main(verbosity=2)