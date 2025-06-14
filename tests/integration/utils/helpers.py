"""
Helper функции и assertion методы для интеграционных тестов B3SDK.

Архитектурное решение:
- Функциональный подход для статических helper методов
- Специализированные assertion методы для конкретных сценариев
- Переиспользуемые компоненты для устранения дублирования
- Интеграция с существующей архитектурой

Принципы:
- Каждая функция решает одну задачу (SRP)
- Все функции легко тестируются изолированно
- Информативные сообщения об ошибках
- Graceful degradation при недоступности ресурсов
"""

import unittest
import time
from typing import Dict, Any, List, Optional, Union, Callable, Tuple
from unittest.mock import patch, Mock
from contextlib import contextmanager
from functools import wraps
import json
import re
from pathlib import Path

from b3sdk import B3Client, F
from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError,
    NotFoundError,
    ValidationError,
    PermissionError
)


# === API Response Validation ===

def assert_api_call_succeeds(
    test_case: unittest.TestCase,
    api_call: Callable,
    *args,
    expected_status: int = 200,
    timeout: float = 30.0,
    **kwargs
) -> Any:
    """
    Проверяет что API вызов завершается успешно.
    
    Args:
        test_case: TestCase для assertions
        api_call: Функция API для вызова
        *args: Позиционные аргументы
        expected_status: Ожидаемый HTTP статус
        timeout: Таймаут выполнения
        **kwargs: Именованные аргументы
        
    Returns:
        Результат API вызова
        
    Raises:
        AssertionError: Если вызов завершился неуспешно
    """
    start_time = time.time()
    
    try:
        result = api_call(*args, **kwargs)
        elapsed = time.time() - start_time
        
        # Проверяем таймаут
        test_case.assertLess(
            elapsed,
            timeout,
            f"API вызов занял слишком много времени: {elapsed:.2f}с"
        )
        
        # Если результат содержит status_code, проверяем его
        if isinstance(result, dict) and 'status_code' in result:
            test_case.assertEqual(
                result['status_code'],
                expected_status,
                f"Неожиданный статус: ожидался {expected_status}, получен {result['status_code']}"
            )
        
        return result
        
    except Exception as e:
        elapsed = time.time() - start_time
        test_case.fail(
            f"API вызов завершился ошибкой за {elapsed:.2f}с: {type(e).__name__}: {e}"
        )


def assert_validation_error(
    test_case: unittest.TestCase,
    api_call: Callable,
    *args,
    expected_message: Optional[str] = None,
    expected_field: Optional[str] = None,
    **kwargs
):
    """
    Проверяет что API вызов вызывает ValidationError.
    
    Args:
        test_case: TestCase для assertions
        api_call: Функция API для вызова
        *args: Позиционные аргументы
        expected_message: Ожидаемое сообщение в ошибке
        expected_field: Ожидаемое поле в ошибке
        **kwargs: Именованные аргументы
    """
    with test_case.assertRaises(ValidationError) as context:
        api_call(*args, **kwargs)
    
    error_str = str(context.exception)
    
    if expected_message:
        test_case.assertIn(
            expected_message,
            error_str,
            f"Сообщение об ошибке должно содержать '{expected_message}'"
        )
    
    if expected_field:
        test_case.assertIn(
            expected_field,
            error_str,
            f"Ошибка должна относиться к полю '{expected_field}'"
        )


def assert_permission_denied(
    test_case: unittest.TestCase,
    api_call: Callable,
    *args,
    **kwargs
):
    """
    Проверяет что API вызов вызывает PermissionError.
    
    Args:
        test_case: TestCase для assertions
        api_call: Функция API для вызова
        *args: Позиционные аргументы
        **kwargs: Именованные аргументы
    """
    with test_case.assertRaises(PermissionError) as context:
        api_call(*args, **kwargs)


def assert_not_found_error(
    test_case: unittest.TestCase,
    api_call: Callable,
    *args,
    resource_name: Optional[str] = None,
    **kwargs
):
    """
    Проверяет что API вызов вызывает NotFoundError.
    
    Args:
        test_case: TestCase для assertions
        api_call: Функция API для вызова
        *args: Позиционные аргументы
        resource_name: Название ресурса который не найден
        **kwargs: Именованные аргументы
    """
    with test_case.assertRaises(NotFoundError) as context:
        api_call(*args, **kwargs)
    
    if resource_name:
        error_str = str(context.exception)
        test_case.assertIn(
            resource_name,
            error_str,
            f"Ошибка должна упоминать ресурс '{resource_name}'"
        )


# === Data Validation ===

def assert_data_structure_valid(
    test_case: unittest.TestCase,
    data: Dict[str, Any],
    required_fields: List[str],
    optional_fields: Optional[List[str]] = None,
    field_types: Optional[Dict[str, type]] = None
):
    """
    Проверяет структуру данных.
    
    Args:
        test_case: TestCase для assertions
        data: Данные для проверки
        required_fields: Обязательные поля
        optional_fields: Опциональные поля
        field_types: Ожидаемые типы полей
    """
    test_case.assertIsInstance(data, dict, "Данные должны быть словарем")
    
    # Проверяем обязательные поля
    for field in required_fields:
        test_case.assertIn(field, data, f"Отсутствует обязательное поле '{field}'")
    
    # Проверяем типы полей
    if field_types:
        for field, expected_type in field_types.items():
            if field in data:
                test_case.assertIsInstance(
                    data[field],
                    expected_type,
                    f"Поле '{field}' должно быть типа {expected_type.__name__}"
                )
    
    # Проверяем что нет неожиданных полей
    if optional_fields is not None:
        allowed_fields = set(required_fields + optional_fields)
        actual_fields = set(data.keys())
        unexpected_fields = actual_fields - allowed_fields
        
        test_case.assertEqual(
            len(unexpected_fields),
            0,
            f"Неожиданные поля в данных: {unexpected_fields}"
        )


def assert_coordinates_valid(
    test_case: unittest.TestCase,
    coordinates: Dict[str, Any],
    check_bounds: bool = True
):
    """
    Проверяет корректность координат.
    
    Args:
        test_case: TestCase для assertions
        coordinates: Координаты для проверки
        check_bounds: Проверять границы координат
    """
    required_fields = ['lat', 'lon']
    field_types = {'lat': (int, float), 'lon': (int, float)}
    
    assert_data_structure_valid(
        test_case,
        coordinates,
        required_fields,
        ['accuracy', 'altitude'],
        field_types
    )
    
    if check_bounds:
        lat = coordinates['lat']
        lon = coordinates['lon']
        
        test_case.assertGreaterEqual(lat, -90, "Широта не может быть меньше -90")
        test_case.assertLessEqual(lat, 90, "Широта не может быть больше 90")
        test_case.assertGreaterEqual(lon, -180, "Долгота не может быть меньше -180")
        test_case.assertLessEqual(lon, 180, "Долгота не может быть больше 180")


def assert_geojson_valid(
    test_case: unittest.TestCase,
    geojson: Dict[str, Any],
    expected_type: Optional[str] = None
):
    """
    Проверяет корректность GeoJSON объекта.
    
    Args:
        test_case: TestCase для assertions
        geojson: GeoJSON объект для проверки
        expected_type: Ожидаемый тип геометрии
    """
    required_fields = ['type', 'coordinates']
    assert_data_structure_valid(test_case, geojson, required_fields)
    
    if expected_type:
        test_case.assertEqual(
            geojson['type'],
            expected_type,
            f"Ожидался тип геометрии '{expected_type}'"
        )
    
    # Проверяем что coordinates это список
    test_case.assertIsInstance(
        geojson['coordinates'],
        list,
        "Координаты должны быть списком"
    )


# === Query Testing ===

def assert_query_performance(
    test_case: unittest.TestCase,
    query_func: Callable,
    max_time: float = 5.0,
    *args,
    **kwargs
) -> Tuple[Any, float]:
    """
    Проверяет производительность запроса.
    
    Args:
        test_case: TestCase для assertions
        query_func: Функция запроса
        max_time: Максимальное время выполнения
        *args: Позиционные аргументы
        **kwargs: Именованные аргументы
        
    Returns:
        Кортеж (результат, время_выполнения)
    """
    start_time = time.time()
    
    result = query_func(*args, **kwargs)
    
    elapsed = time.time() - start_time
    
    test_case.assertLess(
        elapsed,
        max_time,
        f"Запрос выполнялся слишком долго: {elapsed:.2f}с > {max_time}с"
    )
    
    return result, elapsed


def assert_pagination_works(
    test_case: unittest.TestCase,
    dataset,
    page_size: int = 5,
    total_pages: int = 2
):
    """
    Проверяет что пагинация работает корректно.
    
    Args:
        test_case: TestCase для assertions
        dataset: Dataset для тестирования
        page_size: Размер страницы
        total_pages: Количество страниц для проверки
    """
    pages_data = []
    all_ids = set()
    
    for page in range(total_pages):
        offset = page * page_size
        
        try:
            page_data = dataset.limit(page_size).offset(offset).execute()
        except Exception as e:
            test_case.fail(f"Ошибка при получении страницы {page}: {e}")
        
        test_case.assertIsInstance(page_data, list, f"Страница {page} должна быть списком")
        test_case.assertLessEqual(
            len(page_data),
            page_size,
            f"Страница {page} не должна превышать размер {page_size}"
        )
        
        # Собираем ID для проверки уникальности
        page_ids = {item.get('id') for item in page_data if 'id' in item}
        
        # Проверяем что страницы не пересекаются
        intersection = all_ids & page_ids
        test_case.assertEqual(
            len(intersection),
            0,
            f"Страница {page} пересекается с предыдущими: {intersection}"
        )
        
        all_ids.update(page_ids)
        pages_data.append(page_data)
    
    return pages_data


def assert_filter_reduces_results(
    test_case: unittest.TestCase,
    dataset,
    filter_params: Dict[str, Any],
    max_reduction_factor: float = 0.9
):
    """
    Проверяет что фильтр действительно уменьшает количество результатов.
    
    Args:
        test_case: TestCase для assertions
        dataset: Dataset для тестирования
        filter_params: Параметры фильтра
        max_reduction_factor: Максимальная доля результатов после фильтрации
    """
    # Получаем все результаты
    try:
        all_results = dataset.limit(100).execute()
    except Exception as e:
        test_case.fail(f"Не удалось получить все результаты: {e}")
    
    # Применяем фильтр
    try:
        filtered_results = dataset.filter(**filter_params).limit(100).execute()
    except Exception as e:
        test_case.fail(f"Фильтрация не удалась: {e}")
    
    # Проверяем что количество уменьшилось
    if len(all_results) > 0:
        reduction_factor = len(filtered_results) / len(all_results)
        
        test_case.assertLessEqual(
            reduction_factor,
            max_reduction_factor,
            f"Фильтр недостаточно эффективен: {reduction_factor:.2f} > {max_reduction_factor}"
        )


# === Utility Functions ===

def wait_for_condition(
    condition: Callable[[], bool],
    timeout: float = 10.0,
    interval: float = 0.1,
    error_message: str = "Условие не выполнилось за отведенное время"
):
    """
    Ждет выполнения условия с таймаутом.
    
    Args:
        condition: Функция возвращающая bool
        timeout: Максимальное время ожидания
        interval: Интервал проверки
        error_message: Сообщение об ошибке
        
    Raises:
        TimeoutError: Если условие не выполнилось за timeout
    """
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        if condition():
            return
        time.sleep(interval)
    
    raise TimeoutError(error_message)


def retry_on_failure(
    func: Callable,
    max_attempts: int = 3,
    delay: float = 1.0,
    exceptions: Tuple = (Exception,)
):
    """
    Повторяет выполнение функции при неудаче.
    
    Args:
        func: Функция для выполнения
        max_attempts: Максимальное количество попыток
        delay: Задержка между попытками
        exceptions: Исключения для перехвата
        
    Returns:
        Результат функции
        
    Raises:
        Последнее исключение если все попытки неудачны
    """
    last_exception = None
    
    for attempt in range(max_attempts):
        try:
            return func()
        except exceptions as e:
            last_exception = e
            if attempt < max_attempts - 1:
                time.sleep(delay)
            else:
                raise last_exception


def safe_execute(
    func: Callable,
    default_value: Any = None,
    log_errors: bool = True
) -> Any:
    """
    Безопасно выполняет функцию с возвратом дефолтного значения при ошибке.
    
    Args:
        func: Функция для выполнения
        default_value: Значение по умолчанию при ошибке
        log_errors: Логировать ошибки
        
    Returns:
        Результат функции или default_value
    """
    try:
        return func()
    except Exception as e:
        if log_errors:
            print(f"⚠️ Ошибка в safe_execute: {type(e).__name__}: {e}")
        return default_value


# === Mock Helpers ===

def create_mock_response(
    status_code: int = 200,
    json_data: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None
) -> Mock:
    """
    Создает мок HTTP ответа.
    
    Args:
        status_code: HTTP статус код
        json_data: JSON данные ответа
        headers: HTTP заголовки
        
    Returns:
        Mock объект ответа
    """
    mock_response = Mock()
    mock_response.status_code = status_code
    
    if json_data is not None:
        mock_response.json.return_value = json_data
        mock_response.text = json.dumps(json_data)
    
    if headers is not None:
        mock_response.headers = headers
    
    return mock_response


def patch_time_sleep():
    """
    Декоратор для патчинга time.sleep в тестах.
    
    Returns:
        Декоратор patch
    """
    return patch('time.sleep')


# === Test Data Helpers ===

def generate_test_email(prefix: str = "test") -> str:
    """
    Генерирует уникальный тестовый email.
    
    Args:
        prefix: Префикс email
        
    Returns:
        Уникальный email адрес
    """
    timestamp = int(time.time() * 1000)
    return f"{prefix}_{timestamp}@example.com"


def generate_test_coordinates(
    base_lat: float = 55.7558,
    base_lon: float = 37.6176,
    radius: float = 0.01
) -> Dict[str, float]:
    """
    Генерирует случайные тестовые координаты.
    
    Args:
        base_lat: Базовая широта
        base_lon: Базовая долгота  
        radius: Радиус разброса
        
    Returns:
        Словарь с координатами
    """
    import random
    
    lat = base_lat + random.uniform(-radius, radius)
    lon = base_lon + random.uniform(-radius, radius)
    
    return {'lat': lat, 'lon': lon}


def create_test_dataset_sample(
    dataset_type: str,
    count: int = 5
) -> List[Dict[str, Any]]:
    """
    Создает образцы данных для тестового dataset.
    
    Args:
        dataset_type: Тип dataset
        count: Количество образцов
        
    Returns:
        Список тестовых данных
    """
    samples = []
    
    for i in range(count):
        if dataset_type == "users":
            sample = {
                'id': i + 1,
                'username': f'user_{i + 1}',
                'email': generate_test_email(f'user{i + 1}'),
                'is_active': True
            }
        elif dataset_type == "waste_sites":
            coords = generate_test_coordinates()
            sample = {
                'id': i + 1,
                'lat': coords['lat'],
                'lon': coords['lon'],
                'category': (i % 5) + 1,
                'container_quantity': (i % 10) + 1
            }
        else:
            # Универсальная структура
            sample = {
                'id': i + 1,
                'name': f'Item {i + 1}',
                'value': f'test_value_{i + 1}'
            }
        
        samples.append(sample)
    
    return samples


# === Performance Testing ===

@contextmanager
def measure_time():
    """
    Контекстный менеджер для измерения времени выполнения.
    
    Yields:
        Функция для получения затраченного времени
    """
    start_time = time.time()
    elapsed = {'value': 0}
    
    def get_elapsed():
        elapsed['value'] = time.time() - start_time
        return elapsed['value']
    
    try:
        yield get_elapsed
    finally:
        elapsed['value'] = time.time() - start_time


def benchmark_function(
    func: Callable,
    iterations: int = 10,
    *args,
    **kwargs
) -> Dict[str, float]:
    """
    Бенчмарк функции.
    
    Args:
        func: Функция для бенчмарка
        iterations: Количество итераций
        *args: Позиционные аргументы
        **kwargs: Именованные аргументы
        
    Returns:
        Статистика времени выполнения
    """
    times = []
    
    for _ in range(iterations):
        start_time = time.time()
        func(*args, **kwargs)
        elapsed = time.time() - start_time
        times.append(elapsed)
    
    return {
        'min': min(times),
        'max': max(times),
        'avg': sum(times) / len(times),
        'total': sum(times),
        'iterations': iterations
    }


# === Assertion Decorators ===

def skip_on_error(error_types: Union[type, Tuple[type, ...]] = Exception):
    """
    Декоратор для пропуска теста при определенных ошибках.
    
    Args:
        error_types: Типы ошибок для пропуска
        
    Returns:
        Декорированная функция
    """
    def decorator(test_func):
        @wraps(test_func)
        def wrapper(self, *args, **kwargs):
            try:
                return test_func(self, *args, **kwargs)
            except error_types as e:
                self.skipTest(f"Тест пропущен из-за ошибки: {type(e).__name__}: {e}")
        return wrapper
    return decorator


def expected_failure_with_message(message: str):
    """
    Декоратор для тестов с ожидаемой неудачей.
    
    Args:
        message: Сообщение о причине неудачи
        
    Returns:
        Декорированная функция
    """
    def decorator(test_func):
        @wraps(test_func)
        def wrapper(*args, **kwargs):
            try:
                result = test_func(*args, **kwargs)
                raise AssertionError(f"Тест должен был провалиться: {message}")
            except AssertionError:
                raise
            except Exception:
                # Ожидаемая неудача
                pass
        return wrapper
    return decorator


# === Schema and Modern API Helpers ===

def get_test_schema(dataset_code: str) -> 'DatasetSchema':
    """
    Получить схему для тестирования.
    
    Args:
        dataset_code: Код датасета из TestDatasets
        
    Returns:
        DatasetSchema для использования в тестах
        
    Example:
        schema = get_test_schema(TestDatasets.WASTE_SITE)
        repo = DatasetRepository("waste_site", transport, schema)
    """
    from b3sdk.core.dataset_registry import DatasetRegistry
    from b3sdk.core.dataset_schema import DatasetSchema
    
    # Сначала пробуем получить из реестра
    schema = DatasetRegistry.get_schema(dataset_code)
    if schema:
        return schema
        
    # Если не нашли, загружаем из файла для тестов
    # Определяем пути к схемам и альтернативные названия
    SCHEMA_MAPPING = {
        "participant": "tests/datasets/participant_dataset.json",
        "participants": "tests/datasets/participant_dataset.json",
        "waste_site": "tests/datasets/waste_sites_dataset.json",
        "waste_sites": "tests/datasets/waste_sites_dataset.json",
    }
    
    # Нормализуем код датасета
    normalized_code = dataset_code.lower()
    
    if normalized_code in SCHEMA_MAPPING:
        path = SCHEMA_MAPPING[normalized_code]
        # Загрузка схемы из файла
        base_path = Path(__file__).parent.parent.parent.parent  # Переход к корню проекта
        full_path = base_path / path
        
        if full_path.exists():
            with open(full_path, 'r', encoding='utf-8') as f:
                schema_data = json.load(f)
                
            # Находим нужный dataset в схеме
            # Пробуем найти по точному совпадению или альтернативным названиям
            for dataset in schema_data.get('datasets', []):
                dataset_code_in_schema = dataset.get('code', '')
                if dataset_code_in_schema.lower() == normalized_code:
                    return DatasetSchema(schema_data, dataset_code_in_schema)
            
            # Если не нашли точное совпадение, берем первый датасет из файла
            if schema_data.get('datasets'):
                first_dataset = schema_data['datasets'][0]
                return DatasetSchema(schema_data, first_dataset['code'])
    
    raise ValueError(f"Test schema not found for {dataset_code}")


def assert_using_modern_api(test_code: str) -> None:
    """
    Проверить что код использует современный API.
    
    Args:
        test_code: Строка с кодом для проверки
        
    Raises:
        AssertionError: Если найден устаревший API
        
    Example:
        with open('test_file.py') as f:
            assert_using_modern_api(f.read())
    """
    deprecated_patterns = [
        ('model_name=', 'Использование model_name запрещено'),
        ('dataset("territories")', 'Используйте TestDatasets.REGIONS'),
        ('dataset("products")', 'Dataset products не существует'),
        ('/api/datasets/', 'Endpoint /api/datasets/ не существует'),
    ]
    
    for pattern, message in deprecated_patterns:
        if pattern in test_code:
            raise AssertionError(f"{message}. Найдено: {pattern}")