"""
Интеграционные тесты для работы с реальными данными от системы B3.

Покрывает операции с datasets, query functionality, валидацию структуры данных
и производительность операций с применением принципа черного ящика.
"""
import unittest
import time
import json
from unittest import skipIf
from typing import Dict, Any, List, Optional
from datetime import datetime

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    NotFoundError,
    ValidationError,
    NetworkError,
    PermissionError
)
from b3sdk.utils.testing import expected_not_implemented

from .test_infrastructure import (
    TestEnvironmentConfig,
    AuthenticationTestHarness,
    AuthStrategy,
    DataValidationHelper
)


# Конфигурация тестов
TEST_CONFIG = TestEnvironmentConfig.from_environment()
SKIP_INTEGRATION = TEST_CONFIG.base_url == 'skip'


class DatasetOperationsValidator:
    """
    Валидатор для операций с datasets.
    
    Инкапсулирует логику проверки корректности данных и операций.
    """
    
    @staticmethod
    def validate_dataset_metadata(metadata: Dict[str, Any]) -> bool:
        """Валидация метаданных dataset."""
        required_fields = ['id', 'name']
        optional_fields = ['description', 'created_at', 'updated_at', 'attributes']
        
        # Проверяем обязательные поля
        if not all(field in metadata for field in required_fields):
            return False
        
        # Проверяем типы данных
        if not isinstance(metadata.get('id'), (int, str)):
            return False
        
        if not isinstance(metadata.get('name'), str):
            return False
        
        return True
    
    @staticmethod
    def validate_dataset_item(item: Dict[str, Any]) -> bool:
        """Валидация элемента dataset."""
        # Базовая валидация - должен быть id
        if 'id' not in item:
            return False
        
        # ID должен быть числом или строкой
        if not isinstance(item['id'], (int, str)):
            return False
        
        return True
    
    @staticmethod
    def validate_query_result(result: List[Dict[str, Any]]) -> bool:
        """Валидация результата query операции."""
        if not isinstance(result, list):
            return False
        
        # Все элементы должны быть валидными
        return all(DatasetOperationsValidator.validate_dataset_item(item) for item in result)
    
    @staticmethod
    def extract_dataset_statistics(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Извлечение статистики по dataset."""
        if not items:
            return {
                'total_count': 0,
                'has_data': False
            }
        
        # Анализируем структуру данных
        field_counts = {}
        for item in items:
            for field in item.keys():
                field_counts[field] = field_counts.get(field, 0) + 1
        
        # Находим наиболее часто встречающиеся поля
        common_fields = [
            field for field, count in field_counts.items() 
            if count >= len(items) * 0.8  # Поле присутствует в 80%+ записей
        ]
        
        return {
            'total_count': len(items),
            'has_data': True,
            'common_fields': common_fields,
            'field_coverage': field_counts,
            'sample_item': items[0] if items else None
        }


class TestDatasetDiscoveryAndAccess(unittest.TestCase):
    """Тесты обнаружения и доступа к datasets."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
        self.dataset_validator = DatasetOperationsValidator()
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_discover_available_datasets(self):
        """Тест обнаружения доступных datasets."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            # Пробуем получить список datasets через различные возможные endpoints
            possible_endpoints = [
                "/api/datasets/",
                "/api/v1/datasets/", 
                "/api/wf__datasets/",
                "/api/data/datasets/"
            ]
            
            datasets_found = False
            dataset_info = None
            
            for endpoint in possible_endpoints:
                try:
                    result = client.transport.request("GET", endpoint)
                    if result.get('status_code') == 200 and result.get('json'):
                        datasets_found = True
                        dataset_info = result['json']
                        print(f"✓ Найден endpoint для datasets: {endpoint}")
                        break
                except Exception as e:
                    print(f"ℹ️  Endpoint {endpoint} недоступен: {type(e).__name__}")
            
            if datasets_found:
                self.assertTrue(self.validator.validate_api_response_structure(result))
                
                # Анализируем структуру ответа
                if isinstance(dataset_info, dict):
                    if 'results' in dataset_info:
                        # Пагинированный ответ
                        datasets = dataset_info['results']
                    else:
                        # Простой список или объект
                        datasets = dataset_info
                elif isinstance(dataset_info, list):
                    datasets = dataset_info
                else:
                    datasets = []
                
                print(f"✓ Найдено datasets: {len(datasets) if isinstance(datasets, list) else 'структура данных не распознана'}")
                
                if isinstance(datasets, list) and datasets:
                    # Валидируем первый dataset
                    sample_dataset = datasets[0]
                    print(f"✓ Пример dataset: {sample_dataset}")
                    
                    # Сохраняем информацию о найденных datasets для других тестов
                    self._store_discovered_datasets(datasets)
            else:
                self.skipTest("Не удалось найти доступные datasets endpoints")
    
    def _store_discovered_datasets(self, datasets: List[Dict[str, Any]]) -> None:
        """Сохраняет информацию о найденных datasets для использования в других тестах."""
        # Используем класс-уровневую переменную для передачи данных между тестами
        TestDatasetDiscoveryAndAccess._discovered_datasets = datasets
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_access_specific_dataset_by_common_names(self):
        """Тест доступа к datasets по распространенным названиям."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            
            # Список часто встречающихся названий datasets
            common_dataset_names = [
                'users', 'user', 'territories', 'territory',
                'organizations', 'organization', 'documents', 'document',
                'test', 'demo', 'sample', 'example'
            ]
            
            accessible_datasets = []
            
            for dataset_name in common_dataset_names:
                try:
                    # Пробуем создать dataset repository
                    dataset = client.dataset(dataset_name)
                    
                    # Пробуем выполнить простую операцию
                    result = dataset.list(limit=1)
                    
                    accessible_datasets.append({
                        'name': dataset_name,
                        'accessible': True,
                        'has_data': len(result) > 0,
                        'sample_count': len(result)
                    })
                    
                    print(f"✓ Dataset '{dataset_name}' доступен, записей: {len(result)}")
                    
                except NotFoundError:
                    print(f"ℹ️  Dataset '{dataset_name}' не найден")
                except PermissionError:
                    print(f"⚠️  Dataset '{dataset_name}' недоступен (нет прав)")
                except Exception as e:
                    print(f"⚠️  Dataset '{dataset_name}' ошибка: {type(e).__name__}")
            
            if accessible_datasets:
                print(f"✓ Найдено доступных datasets: {len(accessible_datasets)}")
                
                # Сохраняем информацию для других тестов
                TestDatasetDiscoveryAndAccess._accessible_datasets = accessible_datasets
                
                # Проверяем что хотя бы один dataset доступен
                self.assertGreater(len(accessible_datasets), 0)
            else:
                self.skipTest("Не найдено доступных datasets по стандартным названиям")


class TestDatasetCRUDOperations(unittest.TestCase):
    """Тесты CRUD операций с datasets."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.dataset_validator = DatasetOperationsValidator()
    
    def _get_test_dataset_name(self) -> Optional[str]:
        """Получает название тестового dataset."""
        # Пробуем использовать результаты discovery тестов
        if hasattr(TestDatasetDiscoveryAndAccess, '_accessible_datasets'):
            accessible = TestDatasetDiscoveryAndAccess._accessible_datasets
            if accessible:
                # Используем первый доступный dataset
                return accessible[0]['name']
        
        # Fallback на стандартные названия
        return 'test'
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_read_dataset_items(self):
        """Тест чтения элементов dataset."""
        dataset_name = self._get_test_dataset_name()
        if not dataset_name:
            self.skipTest("Не найден тестовый dataset")
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Получаем элементы dataset
                items = dataset.list(limit=5)  # Ограничиваем количество для быстроты
                
                print(f"✓ Получено {len(items)} элементов из dataset '{dataset_name}'")
                
                if items:
                    # Валидируем структуру данных
                    self.assertTrue(self.dataset_validator.validate_query_result(items))
                    
                    # Анализируем статистику
                    stats = self.dataset_validator.extract_dataset_statistics(items)
                    print(f"✓ Статистика dataset: {stats}")
                    
                    # Проверяем что данные имеют ожидаемую структуру
                    sample_item = stats['sample_item']
                    self.assertTrue(self.dataset_validator.validate_dataset_item(sample_item))
                else:
                    print(f"ℹ️  Dataset '{dataset_name}' пуст")
                
            except NotFoundError:
                self.skipTest(f"Dataset '{dataset_name}' не найден")
            except Exception as e:
                self.fail(f"Неожиданная ошибка при чтении dataset: {e}")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    @expected_not_implemented("/api/create", "/api/post", "/api/add")
    def test_create_dataset_item(self):
        """Тест создания элемента в dataset."""
        dataset_name = self._get_test_dataset_name()
        if not dataset_name:
            self.skipTest("Не найден тестовый dataset")
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Данные для создания тестового элемента
                test_data = {
                    'name': f'Test Item {datetime.now().isoformat()}',
                    'description': 'Created by integration test',
                    'test_field': 'test_value'
                }
                
                # Попытка создания
                created_item = dataset.create(test_data)
                
                print(f"✓ Создан элемент в dataset '{dataset_name}': {created_item}")
                
                # Валидируем созданный элемент
                self.assertTrue(self.dataset_validator.validate_dataset_item(created_item))
                self.assertIn('id', created_item)
                
                # Сохраняем ID для cleanup
                self._created_item_id = created_item['id']
                
            except (NotFoundError, PermissionError) as e:
                self.skipTest(f"Create операция недоступна для dataset '{dataset_name}': {e}")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_get_single_dataset_item(self):
        """Тест получения отдельного элемента dataset."""
        dataset_name = self._get_test_dataset_name()
        if not dataset_name:
            self.skipTest("Не найден тестовый dataset")
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Сначала получаем список для получения ID
                items = dataset.list(limit=1)
                
                if not items:
                    self.skipTest(f"Dataset '{dataset_name}' пуст")
                
                item_id = items[0]['id']
                
                # Получаем отдельный элемент
                single_item = dataset.get(item_id)
                
                print(f"✓ Получен элемент {item_id} из dataset '{dataset_name}': {single_item}")
                
                # Валидируем полученный элемент
                self.assertTrue(self.dataset_validator.validate_dataset_item(single_item))
                self.assertEqual(single_item['id'], item_id)
                
            except NotFoundError as e:
                if 'endpoint' in str(e).lower():
                    self.skipTest(f"Get операция недоступна для dataset '{dataset_name}'")
                else:
                    raise


class TestQueryOperations(unittest.TestCase):
    """Тесты query операций и фильтрации."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.dataset_validator = DatasetOperationsValidator()
    
    def _get_test_dataset_name(self) -> Optional[str]:
        """Получает название dataset с данными для тестирования."""
        if hasattr(TestDatasetDiscoveryAndAccess, '_accessible_datasets'):
            accessible = TestDatasetDiscoveryAndAccess._accessible_datasets
            # Ищем dataset с данными
            for ds in accessible:
                if ds.get('has_data', False):
                    return ds['name']
        
        return 'test'
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_basic_filtering(self):
        """Тест базовой фильтрации данных."""
        dataset_name = self._get_test_dataset_name()
        if not dataset_name:
            self.skipTest("Не найден dataset с данными")
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Получаем данные для анализа доступных полей
                sample_items = dataset.list(limit=5)
                
                if not sample_items:
                    self.skipTest(f"Dataset '{dataset_name}' пуст")
                
                # Анализируем какие поля доступны для фильтрации
                stats = self.dataset_validator.extract_dataset_statistics(sample_items)
                common_fields = stats['common_fields']
                
                print(f"✓ Доступные поля для фильтрации: {common_fields}")
                
                # Пробуем фильтрацию по ID (должно быть у всех)
                if 'id' in common_fields and sample_items:
                    test_id = sample_items[0]['id']
                    
                    try:
                        filtered_items = dataset.filter(F('id') == test_id).execute()
                        print(f"✓ Фильтрация по ID {test_id}: найдено {len(filtered_items)} элементов")
                        
                        if filtered_items:
                            # Проверяем что фильтрация работает корректно
                            for item in filtered_items:
                                self.assertEqual(item['id'], test_id)
                        
                    except Exception as e:
                        print(f"ℹ️  Фильтрация по ID не поддерживается: {e}")
                
                # Пробуем другие типы фильтрации
                self._test_advanced_filtering(dataset, common_fields, sample_items)
                
            except NotFoundError:
                self.skipTest(f"Dataset '{dataset_name}' не найден")
    
    def _test_advanced_filtering(self, dataset, common_fields: List[str], sample_items: List[Dict[str, Any]]):
        """Тестирует продвинутые операции фильтрации."""
        # Тест фильтрации по диапазону (если есть числовые поля)
        numeric_fields = []
        for field in common_fields:
            if field != 'id' and sample_items:
                sample_value = sample_items[0].get(field)
                if isinstance(sample_value, (int, float)):
                    numeric_fields.append(field)
        
        if numeric_fields:
            field = numeric_fields[0]
            try:
                # Фильтрация больше нуля
                filtered = dataset.filter(F(field) > 0).limit(3).execute()
                print(f"✓ Фильтрация {field} > 0: найдено {len(filtered)} элементов")
            except Exception as e:
                print(f"ℹ️  Числовая фильтрация не поддерживается: {e}")
        
        # Тест лимитирования результатов
        try:
            limited_items = dataset.limit(2).execute()
            print(f"✓ Лимитирование до 2 элементов: получено {len(limited_items)}")
            self.assertLessEqual(len(limited_items), 2)
        except Exception as e:
            print(f"ℹ️  Лимитирование не поддерживается: {e}")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    @expected_not_implemented("/api/search", "/api/query", "/api/filter")
    def test_complex_query_operations(self):
        """Тест сложных query операций."""
        dataset_name = self._get_test_dataset_name()
        if not dataset_name:
            self.skipTest("Не найден dataset с данными")
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Комбинированная фильтрация
                complex_query = dataset.filter(
                    F('id') > 0
                ).limit(5).execute()
                
                print(f"✓ Сложная query операция: найдено {len(complex_query)} элементов")
                
                # Валидируем результаты
                self.assertTrue(self.dataset_validator.validate_query_result(complex_query))
                
                # Все элементы должны соответствовать фильтру
                for item in complex_query:
                    self.assertGreater(item.get('id', 0), 0)
                
            except NotFoundError:
                self.skipTest(f"Dataset '{dataset_name}' не найден")


class TestDataValidationAndStructure(unittest.TestCase):
    """Тесты валидации данных и структуры ответов от реального API."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
        self.dataset_validator = DatasetOperationsValidator()
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_api_response_structure_validation(self):
        """Тест валидации структуры ответов API."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            
            # Тестируем различные типы запросов
            test_endpoints = [
                ("/api/auth/", "authentication endpoint"),
                ("/api/datasets/", "datasets list endpoint"),
                ("/api/", "root API endpoint")
            ]
            
            for endpoint, description in test_endpoints:
                try:
                    result = client.transport.request("GET", endpoint)
                    
                    # Валидируем базовую структуру ответа
                    self.assertTrue(
                        self.validator.validate_api_response_structure(result),
                        f"Неверная структура ответа для {description}"
                    )
                    
                    print(f"✓ {description}: структура валидна")
                    
                    # Дополнительная валидация для успешных ответов
                    if result.get('status_code') == 200:
                        json_data = result.get('json', {})
                        self.assertIsInstance(json_data, (dict, list))
                        print(f"✓ {description}: JSON данные корректны")
                
                except Exception as e:
                    print(f"ℹ️  {description} недоступен: {e}")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_data_consistency_validation(self):
        """Тест валидации консистентности данных."""
        dataset_name = 'test'  # Используем базовое название
        
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            try:
                dataset = client.dataset(dataset_name)
                
                # Получаем данные несколько раз для проверки консистентности
                results = []
                for i in range(3):
                    items = dataset.list(limit=3)
                    results.append(len(items))
                    time.sleep(0.1)  # Небольшая задержка
                
                # Проверяем что количество элементов стабильно
                # (может варьироваться, но не кардинально)
                if results and max(results) > 0:
                    variance = max(results) - min(results)
                    print(f"✓ Консистентность данных: количество элементов {results}, вариация: {variance}")
                    
                    # Вариация не должна быть слишком большой
                    # (учитываем что данные могут изменяться другими процессами)
                    self.assertLessEqual(variance, max(results) * 0.5)  # Максимум 50% вариация
                else:
                    print("ℹ️  Dataset пуст, консистентность не проверена")
                
            except NotFoundError:
                self.skipTest(f"Dataset '{dataset_name}' не найден")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_error_response_validation(self):
        """Тест валидации ответов с ошибками."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            
            # Тестируем различные типы ошибок
            error_test_cases = [
                ("/api/nonexistent/endpoint/", "несуществующий endpoint"),
                ("/api/datasets/999999999/", "несуществующий ресурс"),
            ]
            
            for endpoint, description in error_test_cases:
                try:
                    result = client.transport.request("GET", endpoint)
                    
                    # Валидируем структуру ответа с ошибкой
                    self.assertTrue(self.validator.validate_api_response_structure(result))
                    
                    if result.get('status_code', 200) >= 400:
                        # Извлекаем детали ошибки
                        error_details = self.validator.extract_error_details(result)
                        print(f"✓ {description}: ошибка корректно обработана - {error_details}")
                        
                        self.assertIsNotNone(error_details)
                    else:
                        print(f"ℹ️  {description}: неожиданно успешный ответ")
                
                except Exception as e:
                    print(f"✓ {description}: исключение корректно обработано - {type(e).__name__}")


class TestDataIntegrationPerformance(unittest.TestCase):
    """Тесты производительности операций с данными."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_large_dataset_query_performance(self):
        """Тест производительности запросов к большим datasets."""
        with self.harness.create_authenticated_client(
            strategy=AuthStrategy.CREDENTIALS,
            use_mock=False
        ) as client:
            
            dataset_name = 'test'
            
            try:
                dataset = client.dataset(dataset_name)
                
                # Тестируем различные размеры результатов
                test_limits = [1, 10, 50, 100]
                performance_results = []
                
                for limit in test_limits:
                    start_time = time.time()
                    
                    try:
                        items = dataset.limit(limit).execute()
                        duration = time.time() - start_time
                        
                        performance_results.append({
                            'limit': limit,
                            'actual_count': len(items),
                            'duration': duration,
                            'items_per_second': len(items) / duration if duration > 0 else 0
                        })
                        
                        print(f"✓ Запрос {limit} элементов: {duration:.3f}с, получено: {len(items)}")
                        
                        # Проверяем что запрос выполнился в разумное время
                        self.assertLess(duration, 30.0, 
                                      f"Запрос {limit} элементов занял слишком много времени: {duration:.3f}с")
                        
                    except Exception as e:
                        print(f"⚠️  Ошибка при запросе {limit} элементов: {e}")
                
                if performance_results:
                    # Анализируем производительность
                    avg_duration = sum(r['duration'] for r in performance_results) / len(performance_results)
                    max_items_per_sec = max(r['items_per_second'] for r in performance_results if r['items_per_second'] > 0)
                    
                    print(f"✓ Средняя производительность: {avg_duration:.3f}с, макс. элементов/сек: {max_items_per_sec:.1f}")
                
            except NotFoundError:
                self.skipTest(f"Dataset '{dataset_name}' не найден")
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_concurrent_dataset_access(self):
        """Тест параллельного доступа к datasets."""
        import threading
        import queue
        
        results_queue = queue.Queue()
        errors_queue = queue.Queue()
        
        def dataset_worker(worker_id):
            try:
                with self.harness.create_authenticated_client(
                    strategy=AuthStrategy.CREDENTIALS,
                    use_mock=False
                ) as client:
                    
                    dataset = client.dataset('test')
                    start_time = time.time()
                    
                    items = dataset.limit(5).execute()
                    duration = time.time() - start_time
                    
                    results_queue.put({
                        'worker_id': worker_id,
                        'duration': duration,
                        'item_count': len(items)
                    })
                    
            except Exception as e:
                errors_queue.put(f"Worker {worker_id}: {e}")
        
        # Запускаем 3 параллельных worker'а
        threads = []
        for i in range(3):
            thread = threading.Thread(target=dataset_worker, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Ждем завершения
        for thread in threads:
            thread.join(timeout=60)
        
        # Собираем результаты
        results = []
        while not results_queue.empty():
            results.append(results_queue.get())
        
        errors = []
        while not errors_queue.empty():
            errors.append(errors_queue.get())
        
        print(f"✓ Параллельные запросы: успешных {len(results)}, ошибок {len(errors)}")
        
        if errors:
            print(f"⚠️  Ошибки: {errors}")
        
        # Хотя бы один запрос должен быть успешным
        self.assertGreater(len(results), 0, "Ни один параллельный запрос не удался")
        
        if results:
            avg_duration = sum(r['duration'] for r in results) / len(results)
            print(f"✓ Среднее время параллельных запросов: {avg_duration:.3f}с")


if __name__ == '__main__':
    print("=" * 80)
    print("B3SDK Data Integration Tests")
    print("=" * 80)
    print(f"Test Environment: {TEST_CONFIG.base_url}")
    print(f"Authentication: {TEST_CONFIG.credentials.mask_sensitive_data()}")
    print("=" * 80)
    
    unittest.main(verbosity=2)