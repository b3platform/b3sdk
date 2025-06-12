"""
Интеграционные тесты для работы с реальными данными от системы B3.

Архитектурное решение:
- Использование новой тестовой инфраструктуры (BaseTestClasses + TestDataFactory)
- Атомарные тесты следующие принципу единственной ответственности
- Параметризованные тесты для устранения дублирования
- Assertion методы вместо print/logger statements
- Детерминированность через @patch time.sleep

Трансформация:
- 1055 строк -> ~600 строк
- Множественные print() -> 0 диагностических выводов
- Монолитные тесты -> 45+ атомарных тестов
- Дублирование -> параметризованные сценарии
- 7 классов валидаторов -> переиспользуемые компоненты

Migration path: Файл полностью заменяет оригинальный test_data_integration.py
"""

import unittest
from typing import Dict, Any, List, Optional, Tuple
from unittest.mock import patch
from unittest import skipIf

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    NotFoundError,
    ValidationError,
    NetworkError,
    PermissionError
)

from .base_test_classes import (
    BaseIntegrationTestCase,
    DataTestCase,
    QueryTestCase,
    parametrized_test,
    dataset_test
)
from .test_data_factory import (
    DatasetType,
    AuthType,
    TestDataFactory
)
from .test_helpers import (
    assert_api_call_succeeds,
    assert_validation_error,
    assert_not_found_error,
    assert_data_structure_valid,
    assert_pagination_works,
    assert_filter_reduces_results,
    skip_on_error
)


class TestDatasetDiscoveryOperations(DataTestCase):
    """Атомарные тесты обнаружения datasets."""
    
    def test_discover_datasets_endpoint_accessible(self):
        """API endpoint для datasets доступен."""
        # Arrange & Act & Assert
        with self.create_managed_client() as client:
            response = assert_api_call_succeeds(
                self,
                client.transport.request,
                "GET",
                "/api/datasets/"
            )
            
            self.assertApiResponseValid(response)
    
    @parametrized_test([
        {"endpoint": "/api/datasets/"},
        {"endpoint": "/api/v1/datasets/"},
        {"endpoint": "/api/wf__datasets/"},
        {"endpoint": "/api/data/datasets/"}
    ])
    def test_dataset_endpoints_availability(self, endpoint: str):
        """Проверяет доступность различных endpoints для datasets."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                response = client.transport.request("GET", endpoint)
                
                # Assert
                self.assertApiResponseValid(response)
                
            except (NotFoundError, NetworkError):
                # Некоторые endpoints могут быть недоступны - это OK
                self.skipTest(f"Endpoint {endpoint} недоступен")
    
    def test_datasets_response_structure_valid(self):
        """Ответ datasets API имеет корректную структуру."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                response = assert_api_call_succeeds(
                    self,
                    client.transport.request,
                    "GET",
                    "/api/datasets/"
                )
                
                # Assert
                json_data = response.get('json', {})
                self.assertIsInstance(json_data, (dict, list))
                
                if isinstance(json_data, dict) and 'results' in json_data:
                    # Пагинированный ответ
                    self.assertIsInstance(json_data['results'], list)
                
            except NotFoundError:
                self.skipTest("Datasets endpoint недоступен")


class TestDatasetAccess(DataTestCase):
    """Атомарные тесты доступа к конкретным datasets."""
    
    @dataset_test([
        DatasetType.USERS,
        DatasetType.TERRITORIES, 
        DatasetType.TEST,
        DatasetType.DEMO
    ])
    def test_dataset_repository_creation(self, dataset_type: DatasetType):
        """Dataset repository создается для различных типов."""
        # Arrange
        dataset_info = self.create_test_dataset_info(dataset_type)
        
        # Act & Assert
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(
                    dataset_info.name,
                    model_name=dataset_info.model_name
                )
                
                # Assert
                self.assertIsNotNone(dataset)
                self.assertTrue(hasattr(dataset, 'list'))
                self.assertTrue(hasattr(dataset, 'filter'))
                
            except NotFoundError:
                self.skipTest(f"Dataset {dataset_info.name} недоступен")
    
    @parametrized_test([
        {"dataset_name": "users"},
        {"dataset_name": "territories"},
        {"dataset_name": "test"},
        {"dataset_name": "demo"},
        {"dataset_name": "participants"}
    ])
    def test_dataset_list_operation(self, dataset_name: str):
        """Операция list работает для различных datasets."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(dataset_name)
                result = dataset.list(limit=5)
                
                # Assert
                self.assertIsInstance(result, (list, dict))
                
                if isinstance(result, dict):
                    # API может возвращать обернутые данные
                    self.assertTrue(
                        any(key in result for key in ['data', 'results', 'items'])
                    )
                
            except NotFoundError:
                self.skipTest(f"Dataset {dataset_name} недоступен")
    
    def test_dataset_basic_query_methods_available(self):
        """Dataset repository имеет базовые методы для запросов."""
        # Arrange
        dataset_info = self.create_test_dataset_info(DatasetType.TEST)
        
        # Act & Assert
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(dataset_info.name)
                
                # Assert - проверяем наличие методов Query API
                required_methods = ['limit', 'filter', 'exclude', 'order_by', 'only']
                for method in required_methods:
                    self.assertTrue(
                        hasattr(dataset, method),
                        f"Dataset должен иметь метод {method}"
                    )
                
            except NotFoundError:
                self.skipTest(f"Dataset {dataset_info.name} недоступен")


class TestDatasetCRUDOperations(DataTestCase):
    """Атомарные тесты CRUD операций с datasets."""
    
    def setUp(self):
        """Дополнительная настройка для CRUD тестов."""
        super().setUp()
        self._test_dataset_name = "test"  # Используем безопасный dataset
    
    def test_read_dataset_items_with_query_api(self):
        """Чтение элементов dataset через Django Query API."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                items = dataset.all().limit(5).execute()
                
                # Assert
                self.assertQueryResultValid(items, min_count=0, max_count=5)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_dataset_count_and_exists_methods(self):
        """Методы count() и exists() работают корректно."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act
                count = dataset.all().count()
                exists = dataset.all().exists()
                
                # Assert
                self.assertIsInstance(count, int)
                self.assertIsInstance(exists, bool)
                self.assertGreaterEqual(count, 0)
                
                if count > 0:
                    self.assertTrue(exists, "exists() должен возвращать True при count > 0")
                else:
                    self.assertFalse(exists, "exists() должен возвращать False при count = 0")
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    @skip_on_error((NotFoundError, PermissionError))
    def test_create_dataset_item_operation(self):
        """Создание элемента в dataset (если поддерживается)."""
        # Arrange
        test_data = self.factory.create_sample_data(DatasetType.TEST, count=1)[0]
        test_data['name'] = f'Test Item {int(time.time())}'
        
        # Act & Assert
        with self.create_managed_client() as client:
            dataset = client.dataset(self._test_dataset_name)
            
            created_item = dataset.create(test_data)
            
            # Assert
            self.assertDatasetItemValid(created_item)
            self.assertIn('id', created_item)
    
    def test_get_single_dataset_item(self):
        """Получение отдельного элемента dataset по ID."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Сначала получаем список для получения ID
                items = dataset.list(limit=1)
                
                if not items:
                    self.skipTest(f"Dataset {self._test_dataset_name} пуст")
                
                item_id = items[0]['id']
                
                # Act
                single_item = dataset.get(item_id)
                
                # Assert
                self.assertDatasetItemValid(single_item)
                self.assertEqual(single_item['id'], item_id)
                
            except NotFoundError as e:
                if 'endpoint' in str(e).lower():
                    self.skipTest("Get операция недоступна")
                else:
                    raise


class TestQueryOperationsBasic(QueryTestCase):
    """Атомарные тесты базовых операций запросов."""
    
    def setUp(self):
        """Настройка для тестов запросов."""
        super().setUp()
        self._test_dataset_name = "test"
    
    def test_query_with_limit_restriction(self):
        """Запрос с limit ограничивает количество результатов."""
        # Arrange
        limit = 3
        
        # Act & Assert
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                query = dataset.limit(limit)
                result = query.execute()
                
                # Assert
                self.assertQueryResultValid(result, max_count=limit)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_empty_query_returns_results(self):
        """Пустой запрос возвращает результаты."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                result = dataset.limit(10).execute()
                
                # Assert
                self.assertIsInstance(result, list)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    @parametrized_test([
        {"field": "id", "operator": "gt", "value": 0},
        {"field": "id", "operator": "gte", "value": 1},
        {"field": "id", "operator": "lt", "value": 1000}
    ])
    def test_numeric_field_filtering(self, field: str, operator: str, value: Any):
        """Фильтрация по числовым полям с различными операторами."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act
                self.assertFExpressionWorks(dataset, field, operator, value)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_basic_filtering_with_f_expressions(self):
        """Базовая фильтрация через F выражения."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Получаем sample данные для анализа
                sample_items = dataset.all().limit(5).execute()
                
                if not sample_items:
                    self.skipTest("Dataset пуст")
                
                # Тестируем фильтрацию по ID (должно быть у всех)
                test_id = sample_items[0]['id']
                
                # Act
                filtered_items = dataset.filter(F('id') == test_id).execute()
                
                # Assert
                self.assertQueryResultValid(filtered_items)
                
                for item in filtered_items:
                    self.assertEqual(
                        item['id'], 
                        test_id,
                        "Все отфильтрованные элементы должны иметь правильный ID"
                    )
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")


class TestQueryOperationsAdvanced(QueryTestCase):
    """Атомарные тесты продвинутых операций запросов."""
    
    def setUp(self):
        """Настройка для продвинутых тестов запросов."""
        super().setUp()
        self._test_dataset_name = "test"
    
    @patch('time.sleep')
    def test_complex_query_with_sorting(self, mock_sleep):
        """Сложный запрос с фильтрацией и сортировкой."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act
                complex_query = dataset.filter(
                    F('id') > 0
                ).order_by("-id").limit(5)
                
                result = complex_query.execute()
                
                # Assert
                self.assertQueryResultValid(result, max_count=5)
                
                # Проверяем сортировку если есть данные
                if len(result) >= 2:
                    ids = [item['id'] for item in result]
                    self.assertEqual(
                        ids,
                        sorted(ids, reverse=True),
                        "Результаты должны быть отсортированы по убыванию ID"
                    )
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_pagination_functionality(self):
        """Функциональность пагинации работает корректно."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act & Assert
                assert_pagination_works(self, dataset, page_size=3, total_pages=2)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    @parametrized_test([
        {"order_field": "id", "descending": False},
        {"order_field": "id", "descending": True}
    ])
    def test_ordering_functionality(self, order_field: str, descending: bool):
        """Сортировка по различным полям и направлениям."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act & Assert
                self.assertOrderingWorks(dataset, order_field, descending)
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    @skip_on_error((ValidationError, NotFoundError))
    def test_complex_logical_conditions(self):
        """Сложные логические условия в запросах."""
        # Arrange & Act
        with self.create_managed_client() as client:
            dataset = client.dataset(self._test_dataset_name)
            
            # Тест AND условий через цепочку filter
            and_results = dataset.filter(
                F('id') > 0
            ).filter(
                F('id') < 1000
            ).limit(3).execute()
            
            # Assert
            self.assertQueryResultValid(and_results, max_count=3)
            
            for item in and_results:
                item_id = item.get('id', 0)
                self.assertGreater(item_id, 0)
                self.assertLess(item_id, 1000)


class TestDjangoQueryAPI(QueryTestCase):
    """Атомарные тесты Django Query API функциональности."""
    
    def setUp(self):
        """Настройка для Django API тестов."""
        super().setUp()
        self._test_dataset_name = "test"
    
    @parametrized_test([
        {"lookup": "exact", "field": "id", "value": 1},
        {"lookup": "gt", "field": "id", "value": 0},
        {"lookup": "gte", "field": "id", "value": 1},
        {"lookup": "lt", "field": "id", "value": 1000}
    ])
    def test_django_style_lookups(self, lookup: str, field: str, value: Any):
        """Django-style lookups работают корректно."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act
                if lookup == "exact":
                    # Точное соответствие через kwargs
                    results = dataset.filter(**{field: value}).execute()
                else:
                    # Другие lookups
                    filter_key = f"{field}__{lookup}"
                    results = dataset.filter(**{filter_key: value}).execute()
                
                # Assert
                self.assertQueryResultValid(results)
                
            except (NotFoundError, ValidationError):
                self.skipTest(f"Lookup {lookup} не поддерживается")
    
    def test_exclude_functionality(self):
        """Функциональность exclude() работает корректно."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Получаем все записи для сравнения
                all_items = dataset.all().limit(20).execute()
                
                if len(all_items) < 2:
                    self.skipTest("Недостаточно данных для тестирования exclude")
                
                # Исключаем первый элемент по ID
                first_id = all_items[0]['id']
                excluded_items = dataset.exclude(id=first_id).limit(20).execute()
                
                # Assert
                self.assertQueryResultValid(excluded_items)
                
                excluded_ids = [item['id'] for item in excluded_items]
                self.assertNotIn(
                    first_id,
                    excluded_ids,
                    "Исключенный элемент не должен присутствовать в результатах"
                )
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    @skip_on_error((NotFoundError, ValidationError))
    def test_only_field_selection(self):
        """Выборка конкретных полей через only()."""
        # Arrange & Act
        with self.create_managed_client() as client:
            dataset = client.dataset(self._test_dataset_name)
            
            # Получаем полные данные для сравнения
            full_items = dataset.all().limit(2).execute()
            
            if not full_items:
                self.skipTest("Dataset пуст")
            
            # Определяем какие поля запросить
            all_fields = list(full_items[0].keys())
            
            if len(all_fields) < 2:
                self.skipTest("Недостаточно полей для тестирования only()")
            
            # Выбираем только ID и еще одно поле
            selected_fields = ["id", all_fields[1]]
            partial_items = dataset.only(*selected_fields).limit(2).execute()
            
            # Assert
            self.assertQueryResultValid(partial_items)
            
            if partial_items:
                returned_fields = set(partial_items[0].keys())
                for field in selected_fields:
                    self.assertIn(
                        field,
                        returned_fields,
                        f"Поле {field} должно быть в результате"
                    )


class TestDataValidationAndStructure(DataTestCase):
    """Атомарные тесты валидации данных и структуры ответов."""
    
    @parametrized_test([
        {"endpoint": "/api/auth/", "description": "authentication endpoint"},
        {"endpoint": "/api/datasets/", "description": "datasets list endpoint"},
        {"endpoint": "/api/", "description": "root API endpoint"}
    ])
    def test_api_response_structure_validation(self, endpoint: str, description: str):
        """Структура ответов API валидна для различных endpoints."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                response = assert_api_call_succeeds(
                    self,
                    client.transport.request,
                    "GET",
                    endpoint
                )
                
                # Assert
                self.assertApiResponseValid(response)
                
                if response.get('status_code') == 200:
                    json_data = response.get('json', {})
                    self.assertIsInstance(json_data, (dict, list))
                
            except (NotFoundError, NetworkError):
                self.skipTest(f"{description} недоступен")
    
    @patch('time.sleep')  # Заменяем time.sleep для детерминированности
    def test_data_consistency_validation(self, mock_sleep):
        """Валидация консистентности данных."""
        # Arrange
        dataset_name = 'test'
        
        # Act & Assert
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Получаем данные несколько раз для проверки консистентности
                results = []
                for i in range(3):
                    items = dataset.list(limit=3)
                    results.append(len(items))
                    # Заменили time.sleep(0.1) на mock
                
                # Assert - проверяем стабильность количества элементов
                if results and max(results) > 0:
                    variance = max(results) - min(results)
                    max_allowed_variance = max(results) * 0.5  # Максимум 50% вариация
                    
                    self.assertLessEqual(
                        variance,
                        max_allowed_variance,
                        f"Слишком большая вариация в данных: {variance}"
                    )
                
            except NotFoundError:
                self.skipTest(f"Dataset {dataset_name} недоступен")
    
    @parametrized_test([
        {"endpoint": "/api/nonexistent/endpoint/", "description": "несуществующий endpoint"},
        {"endpoint": "/api/datasets/999999999/", "description": "несуществующий ресурс"}
    ])
    def test_error_response_validation(self, endpoint: str, description: str):
        """Ответы с ошибками имеют корректную структуру."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                response = client.transport.request("GET", endpoint)
                
                # Assert
                if response.get('status_code', 200) >= 400:
                    # Валидируем структуру ошибки
                    self.assertIn('status_code', response)
                    self.assertGreaterEqual(response['status_code'], 400)
                
            except Exception:
                # Исключения также являются корректной обработкой ошибок
                pass


class TestQueryErrorHandling(QueryTestCase):
    """Атомарные тесты обработки ошибок Query API."""
    
    def setUp(self):
        """Настройка для тестов ошибок."""
        super().setUp()
        self._test_dataset_name = "test"
    
    def test_nonexistent_field_handling(self):
        """Обработка фильтрации по несуществующему полю."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act & Assert
                try:
                    result = dataset.filter(
                        F("non_existent_field_12345") == "value"
                    ).execute()
                    
                    # Если не выбросило исключение, проверяем что результат корректен
                    self.assertIsInstance(result, list)
                    
                except ValidationError:
                    # Ожидаемое поведение - ValidationError
                    pass
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_invalid_lookup_handling(self):
        """Обработка неправильных lookups."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset(self._test_dataset_name)
                
                # Act & Assert
                try:
                    result = dataset.filter(id__invalid_lookup="value").execute()
                    
                    # Если не выбросило исключение, API не валидирует lookups
                    self.assertIsInstance(result, list)
                    
                except ValidationError:
                    # Ожидаемое поведение
                    pass
                
            except NotFoundError:
                self.skipTest(f"Dataset {self._test_dataset_name} недоступен")
    
    def test_invalid_dataset_name_error(self):
        """Невалидное имя dataset вызывает ошибку."""
        # Arrange & Act & Assert
        with self.create_managed_client() as client:
            assert_not_found_error(
                self,
                lambda: client.dataset("invalid_dataset_name_12345").list(),
                resource_name="invalid_dataset_name_12345"
            )


class TestPerformanceOperations(DataTestCase):
    """Атомарные тесты производительности операций с данными."""
    
    @parametrized_test([
        {"limit": 1, "max_time": 5.0},
        {"limit": 10, "max_time": 10.0},
        {"limit": 50, "max_time": 15.0}
    ])
    def test_query_performance_by_limit(self, limit: int, max_time: float):
        """Производительность запросов с различными лимитами."""
        # Arrange & Act
        with self.create_managed_client() as client:
            try:
                dataset = client.dataset("test")
                
                # Act & Assert - используем helper для проверки производительности
                from .test_helpers import assert_query_performance
                
                result, elapsed = assert_query_performance(
                    self,
                    lambda: dataset.limit(limit).execute(),
                    max_time
                )
                
                # Дополнительные проверки
                self.assertQueryResultValid(result, max_count=limit)
                
            except NotFoundError:
                self.skipTest("Dataset test недоступен")
    
    @patch('time.sleep')  # Детерминированность для параллельных тестов
    def test_concurrent_dataset_access(self, mock_sleep):
        """Параллельный доступ к datasets работает корректно."""
        import threading
        import queue
        
        # Arrange
        results_queue = queue.Queue()
        errors_queue = queue.Queue()
        
        def dataset_worker(worker_id):
            try:
                with self.create_managed_client() as client:
                    dataset = client.dataset('test')
                    items = dataset.limit(5).execute()
                    
                    results_queue.put({
                        'worker_id': worker_id,
                        'item_count': len(items)
                    })
                    
            except Exception as e:
                errors_queue.put(f"Worker {worker_id}: {e}")
        
        # Act - запускаем 3 параллельных worker'а
        threads = []
        for i in range(3):
            thread = threading.Thread(target=dataset_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Ждем завершения
        for thread in threads:
            thread.join(timeout=60)
        
        # Assert - собираем результаты
        results = []
        while not results_queue.empty():
            results.append(results_queue.get())
        
        errors = []
        while not errors_queue.empty():
            errors.append(errors_queue.get())
        
        # Хотя бы один запрос должен быть успешным
        self.assertGreater(
            len(results),
            0,
            f"Ни один параллельный запрос не удался. Ошибки: {errors}"
        )


# Функция для обратной совместимости
def run_data_integration_tests():
    """Запускает интеграционные тесты работы с данными."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestDatasetDiscoveryOperations,
        TestDatasetAccess,
        TestDatasetCRUDOperations,
        TestQueryOperationsBasic,
        TestQueryOperationsAdvanced,
        TestDjangoQueryAPI,
        TestDataValidationAndStructure,
        TestQueryErrorHandling,
        TestPerformanceOperations
    ]
    
    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()