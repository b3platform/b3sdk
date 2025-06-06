"""
Вспомогательные функции для интеграционных тестов B3SDK.

Содержит общие utilities для работы с реальными API,
проверки сети, настройки окружения и т.д.
"""
import os
import socket
import urllib.parse
from typing import Optional, Dict, Any
import warnings


def is_network_available(url: str, timeout: float = 5.0) -> bool:
    """
    Проверяет доступность сервера по URL.
    
    Args:
        url: URL для проверки
        timeout: Таймаут подключения в секундах
        
    Returns:
        True если сервер доступен, False иначе
    """
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        
        socket.create_connection((host, port), timeout=timeout)
        return True
    except (socket.error, socket.timeout):
        return False


def check_required_dependencies(*packages) -> bool:
    """
    Проверяет наличие необходимых пакетов.
    
    Args:
        *packages: Названия пакетов для проверки
        
    Returns:
        True если все пакеты доступны, False иначе
    """
    for package in packages:
        try:
            __import__(package.lower().replace('py', ''))
        except ImportError:
            return False
    return True


def setup_test_environment(defaults: Dict[str, str]) -> Dict[str, str]:
    """
    Настраивает переменные окружения для тестов.
    
    Args:
        defaults: Словарь с значениями по умолчанию
        
    Returns:
        Словарь с итоговыми значениями переменных
    """
    config = {}
    
    for key, default_value in defaults.items():
        config[key] = os.environ.get(key, default_value)
        if key not in os.environ:
            os.environ[key] = default_value
    
    return config


def warn_integration_test(test_url: str):
    """
    Выводит предупреждение о выполнении интеграционного теста.
    
    Args:
        test_url: URL тестового сервера
    """
    warnings.warn(
        f"Выполняются интеграционные тесты с {test_url}. "
        f"Убедитесь что используются тестовые учетные данные!",
        UserWarning
    )


def validate_test_config(config: Dict[str, str]) -> bool:
    """
    Валидирует конфигурацию для интеграционных тестов.
    
    Args:
        config: Словарь с конфигурацией
        
    Returns:
        True если конфигурация валидна, False иначе
    """
    required_keys = ['B3_TEST_URL', 'B3_TEST_USERNAME', 'B3_TEST_PASSWORD']
    
    for key in required_keys:
        if not config.get(key):
            print(f"❌ Отсутствует обязательная переменная: {key}")
            return False
    
    # Проверяем что не используются production credentials
    url = config.get('B3_TEST_URL', '')
    if 'prod' in url.lower() or 'production' in url.lower():
        print(f"❌ Похоже на production URL: {url}")
        return False
    
    return True


def print_test_configuration(config: Dict[str, str]):
    """
    Выводит конфигурацию тестов в читаемом виде.
    
    Args:
        config: Словарь с конфигурацией
    """
    print("=" * 50)
    print("КОНФИГУРАЦИЯ ИНТЕГРАЦИОННЫХ ТЕСТОВ")
    print("=" * 50)
    
    # URL
    url = config.get('B3_TEST_URL', 'НЕ ЗАДАН')
    print(f"🌐 URL сервера: {url}")
    
    # Username
    username = config.get('B3_TEST_USERNAME', 'НЕ ЗАДАН')
    print(f"👤 Пользователь: {username}")
    
    # Password (скрываем)
    password = config.get('B3_TEST_PASSWORD', '')
    if password:
        print(f"🔑 Пароль: {'*' * len(password)}")
    else:
        print("🔑 Пароль: НЕ ЗАДАН")
    
    # JWT ключ
    jwt_key = config.get('B3_TEST_JWT_PRIVATE_KEY', '')
    if jwt_key:
        print("🔐 JWT ключ: ✓ предоставлен")
    else:
        print("🔐 JWT ключ: ❌ не предоставлен")
    
    # Флаги
    skip_integration = config.get('SKIP_INTEGRATION_TESTS', 'false')
    print(f"⏭️  Пропуск тестов: {skip_integration}")
    
    print("=" * 50)


def create_test_client_safely(client_class, **kwargs):
    """
    Безопасно создает тестовый клиент с обработкой ошибок.
    
    Args:
        client_class: Класс клиента для создания
        **kwargs: Параметры для создания клиента
        
    Returns:
        Экземпляр клиента или None при ошибке
    """
    try:
        return client_class(**kwargs)
    except Exception as e:
        print(f"❌ Ошибка создания клиента: {type(e).__name__}: {e}")
        return None


def measure_request_time(func, *args, **kwargs):
    """
    Измеряет время выполнения запроса.
    
    Args:
        func: Функция для выполнения
        *args: Позиционные аргументы
        **kwargs: Именованные аргументы
        
    Returns:
        Кортеж (результат, время_выполнения)
    """
    import time
    
    start_time = time.time()
    try:
        result = func(*args, **kwargs)
        elapsed = time.time() - start_time
        return result, elapsed
    except Exception as e:
        elapsed = time.time() - start_time
        return e, elapsed


def safe_api_request(transport, method: str, path: str, **kwargs):
    """
    Безопасно выполняет API запрос с обработкой ошибок.
    
    Args:
        transport: Transport для выполнения запроса
        method: HTTP метод
        path: Путь к ресурсу
        **kwargs: Дополнительные параметры
        
    Returns:
        Результат запроса или None при ошибке
    """
    try:
        return transport.request(method, path, **kwargs)
    except Exception as e:
        print(f"⚠️  Ошибка API запроса {method} {path}: {type(e).__name__}")
        return None


def find_available_dataset(client, possible_names=None):
    """
    Находит доступный dataset для тестирования.
    
    Args:
        client: B3Client экземпляр
        possible_names: Список возможных названий datasets
        
    Returns:
        Название найденного dataset или None
    """
    if possible_names is None:
        possible_names = ['users', 'territories', 'test', 'demo', 'sample']
    
    for ds_name in possible_names:
        try:
            dataset = client.dataset(ds_name)
            # Пробуем выполнить простой запрос
            items = dataset.filter().limit(1).execute()
            print(f"✅ Dataset '{ds_name}' доступен")
            return ds_name
        except Exception:
            print(f"ℹ️  Dataset '{ds_name}' недоступен")
    
    return None


class TestReporter:
    """Класс для красивого вывода результатов тестов."""
    
    def __init__(self):
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.start_time = None
    
    def start_testing(self):
        """Начинает отсчет времени тестирования."""
        import time
        self.start_time = time.time()
        print("🚀 Начинаем интеграционные тесты...")
    
    def test_started(self, test_name: str):
        """Отмечает начало теста."""
        self.tests_run += 1
        print(f"\n📋 Тест {self.tests_run}: {test_name}")
    
    def test_passed(self, test_name: str):
        """Отмечает успешное прохождение теста."""
        self.tests_passed += 1
        print(f"✅ {test_name} - ПРОЙДЕН")
    
    def test_failed(self, test_name: str, error: str):
        """Отмечает неудачное прохождение теста."""
        self.tests_failed += 1
        print(f"❌ {test_name} - ПРОВАЛЕН: {error}")
    
    def finish_testing(self):
        """Завершает тестирование и выводит итоги."""
        import time
        
        if self.start_time:
            elapsed = time.time() - self.start_time
            print(f"\n⏱️  Время выполнения: {elapsed:.2f} секунд")
        
        print(f"\n📊 ИТОГИ ТЕСТИРОВАНИЯ:")
        print(f"   Всего тестов: {self.tests_run}")
        print(f"   Пройдено: {self.tests_passed} ✅")
        print(f"   Провалено: {self.tests_failed} ❌")
        
        if self.tests_failed == 0:
            print("🎉 Все тесты прошли успешно!")
        else:
            print(f"⚠️  {self.tests_failed} тестов провалились")
        
        return self.tests_failed == 0