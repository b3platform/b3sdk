"""
Конфигурация и fixtures для интеграционных тестов B3SDK.

Содержит общие настройки и фикстуры для всех интеграционных тестов.
"""
import os
import pytest
from typing import Dict, Any

from .utils import (
    setup_test_environment,
    validate_test_config,
    is_network_available,
    check_required_dependencies
)


# Значения по умолчанию для тестового окружения
DEFAULT_TEST_CONFIG = {
    'B3_TEST_URL': 'https://app.test.oc.big3.ru',
    'B3_TEST_USERNAME': 'admin',
    'B3_TEST_PASSWORD': 'yt45dEkQ',
    'B3_TEST_JWT_PRIVATE_KEY': '',
    'SKIP_INTEGRATION_TESTS': 'false',
    'B3_TEST_TIMEOUT': '30.0',
    'B3_TEST_API_VERSION': 'v1'
}


@pytest.fixture(scope="session")
def test_config() -> Dict[str, str]:
    """
    Фикстура конфигурации для интеграционных тестов.
    
    Настраивает переменные окружения и возвращает итоговую конфигурацию.
    """
    config = setup_test_environment(DEFAULT_TEST_CONFIG)
    
    # Валидация конфигурации
    if not validate_test_config(config):
        pytest.skip("Невалидная конфигурация для интеграционных тестов")
    
    return config


@pytest.fixture(scope="session")
def test_dependencies():
    """
    Фикстура проверки зависимостей.
    
    Проверяет наличие необходимых пакетов для интеграционных тестов.
    """
    required_packages = ['httpx', 'PyJWT']
    
    if not check_required_dependencies(*required_packages):
        pytest.skip("Отсутствуют необходимые зависимости для интеграционных тестов")
    
    return True


@pytest.fixture(scope="session")
def network_availability(test_config):
    """
    Фикстура проверки доступности сети.
    
    Проверяет что тестовый сервер доступен.
    """
    test_url = test_config['B3_TEST_URL']
    
    if not is_network_available(test_url):
        pytest.skip(f"Тестовый сервер {test_url} недоступен")
    
    return True


@pytest.fixture
def integration_skip_check(test_config):
    """
    Фикстура проверки флага пропуска интеграционных тестов.
    """
    if test_config.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true':
        pytest.skip("Интеграционные тесты отключены флагом SKIP_INTEGRATION_TESTS")
    
    return True


@pytest.fixture
def b3_client_credentials(test_config, test_dependencies, network_availability, integration_skip_check):
    """
    Фикстура создания B3Client с авторизацией через credentials.
    """
    from b3sdk import B3Client
    
    client = B3Client.from_credentials(
        base_url=test_config['B3_TEST_URL'],
        username=test_config['B3_TEST_USERNAME'],
        password=test_config['B3_TEST_PASSWORD'],
        timeout=float(test_config['B3_TEST_TIMEOUT']),
        api_version=test_config['B3_TEST_API_VERSION']
    )
    
    yield client
    
    # Cleanup - закрываем соединения если нужно
    if hasattr(client.transport, 'close'):
        client.transport.close()


@pytest.fixture
def b3_client_jwt(test_config, test_dependencies, network_availability, integration_skip_check):
    """
    Фикстура создания B3Client с JWT авторизацией.
    
    Пропускается если JWT ключ не предоставлен.
    """
    jwt_key = test_config.get('B3_TEST_JWT_PRIVATE_KEY', '')
    if not jwt_key:
        pytest.skip("JWT приватный ключ не предоставлен")
    
    from b3sdk import B3Client
    
    # Тестовый JWT payload
    jwt_payload = {
        "user": {
            "email": f"{test_config['B3_TEST_USERNAME']}@example.com",
            "esiaId": "test-esia-id-123"
        },
        "roles": ["admin", "test_role"],
        "org": {
            "inn": "1234567890",
            "name": "Test Organization"
        }
    }
    
    client = B3Client.from_jwt(
        base_url=test_config['B3_TEST_URL'],
        jwt_payload=jwt_payload,
        private_key=jwt_key,
        timeout=float(test_config['B3_TEST_TIMEOUT']),
        api_version=test_config['B3_TEST_API_VERSION']
    )
    
    yield client
    
    # Cleanup
    if hasattr(client.transport, 'close'):
        client.transport.close()


@pytest.fixture
def sample_dataset_name(b3_client_credentials):
    """
    Фикстура поиска доступного dataset для тестирования.
    """
    from .utils import find_available_dataset
    
    dataset_name = find_available_dataset(b3_client_credentials)
    if not dataset_name:
        pytest.skip("Не найден доступный dataset для тестирования")
    
    return dataset_name


# Метки для группировки тестов
def pytest_configure(config):
    """Регистрация меток для pytest."""
    config.addinivalue_line(
        "markers", "integration: отмечает интеграционные тесты"
    )
    config.addinivalue_line(
        "markers", "auth: отмечает тесты авторизации"
    )
    config.addinivalue_line(
        "markers", "performance: отмечает тесты производительности"
    )
    config.addinivalue_line(
        "markers", "slow: отмечает медленные тесты"
    )


def pytest_collection_modifyitems(config, items):
    """Автоматическое добавление меток к тестам."""
    for item in items:
        # Добавляем метку integration ко всем тестам в папке integration
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        
        # Добавляем метку auth к тестам авторизации
        if "auth" in item.name.lower():
            item.add_marker(pytest.mark.auth)
        
        # Добавляем метку performance к тестам производительности
        if "performance" in item.name.lower():
            item.add_marker(pytest.mark.performance)
        
        # Добавляем метку slow к медленным тестам
        if any(keyword in item.name.lower() for keyword in ['concurrent', 'timeout', 'refresh']):
            item.add_marker(pytest.mark.slow)


# Настройки для вывода
def pytest_runtest_setup(item):
    """Настройка перед каждым тестом."""
    # Добавляем небольшую задержку между тестами
    import time
    time.sleep(0.1)


def pytest_runtest_teardown(item):
    """Очистка после каждого теста."""
    # Можно добавить логику очистки если нужно
    pass