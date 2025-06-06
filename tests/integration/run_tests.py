#!/usr/bin/env python3
"""
Скрипт для запуска интеграционных тестов B3SDK.

Автоматически устанавливает нужные переменные окружения
и запускает интеграционные тесты с реальным API.

Использование:
    python tests/integration/run_tests.py
    python tests/integration/run_tests.py --verbose
    python tests/integration/run_tests.py --test specific_test
    python tests/integration/run_tests.py --help
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path


def setup_environment():
    """Устанавливает переменные окружения для тестов."""
    # Значения по умолчанию для тестового сервера
    defaults = {
        'B3_TEST_URL': 'https://app.test.oc.big3.ru',
        'B3_TEST_USERNAME': 'admin',
        'B3_TEST_PASSWORD': 'yt45dEkQ',
        'SKIP_INTEGRATION_TESTS': 'false',
        'B3_TEST_TIMEOUT': '30.0',
        'B3_TEST_API_VERSION': 'v1'
    }
    
    print("🔧 Настройка переменных окружения:")
    # Устанавливаем только если переменная не задана
    for key, value in defaults.items():
        if key not in os.environ:
            os.environ[key] = value
            print(f"  ✓ Установлена {key}")
        else:
            print(f"  ℹ️  Используется существующая {key}")


def check_dependencies():
    """Проверяет наличие необходимых зависимостей."""
    print("\n🔍 Проверка зависимостей:")
    required_packages = ['httpx', 'PyJWT']
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.lower().replace('py', ''))
            print(f"  ✓ {package} установлен")
        except ImportError:
            missing_packages.append(package)
            print(f"  ✗ {package} НЕ установлен")
    
    if missing_packages:
        print(f"\n❌ Ошибка: Отсутствуют зависимости: {', '.join(missing_packages)}")
        print("Установите их командой:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    return True


def check_network():
    """Проверяет доступность тестового сервера."""
    print("\n🌐 Проверка доступности сервера:")
    import socket
    import urllib.parse
    
    url = os.environ.get('B3_TEST_URL', 'https://app.test.oc.big3.ru')
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    
    try:
        socket.create_connection((host, port), timeout=5)
        print(f"  ✓ Сервер {host}:{port} доступен")
        return True
    except (socket.error, socket.timeout):
        print(f"  ✗ Сервер {host}:{port} недоступен")
        print("  Проверьте интернет-соединение и доступность сервера")
        return False


def find_test_directory():
    """Находит директорию с интеграционными тестами."""
    script_dir = Path(__file__).parent
    
    # Проверяем что мы в правильной директории
    if script_dir.name != 'integration':
        print("❌ Скрипт должен запускаться из папки tests/integration/")
        return None
    
    # Проверяем наличие тестовых файлов
    test_files = list(script_dir.glob('test_*.py'))
    if not test_files:
        print("❌ Не найдены файлы тестов в текущей директории")
        return None
    
    return script_dir


def run_tests_unittest(test_dir, verbose=False, specific_test=None):
    """Запускает тесты через unittest."""
    print(f"\n🧪 Запуск тестов через unittest:")
    
    # Переходим в корневую директорию проекта для правильных импортов
    project_root = test_dir.parent.parent
    
    # Формируем команду
    cmd = [sys.executable, "-m", "unittest"]
    
    if specific_test:
        # Конкретный тест
        cmd.append(f"tests.integration.{specific_test}")
    else:
        # Автодискавери тестов в папке integration
        cmd.extend(["discover", "-s", "tests/integration", "-p", "test_*.py"])
    
    if verbose:
        cmd.append("-v")
    
    print(f"  Команда: {' '.join(cmd)}")
    print(f"  Рабочая директория: {project_root}")
    print("  " + "=" * 60)
    
    # Запускаем тесты
    try:
        result = subprocess.run(cmd, cwd=project_root)
        return result.returncode == 0
    except KeyboardInterrupt:
        print("\n\n⚠️  Тесты прерваны пользователем")
        return False
    except Exception as e:
        print(f"❌ Ошибка при запуске тестов: {e}")
        return False


def run_tests_pytest(test_dir, verbose=False, specific_test=None):
    """Запускает тесты через pytest (если доступен)."""
    try:
        import pytest
    except ImportError:
        print("ℹ️  pytest не установлен, используется unittest")
        return run_tests_unittest(test_dir, verbose, specific_test)
    
    print(f"\n🧪 Запуск тестов через pytest:")
    
    # Переходим в корневую директорию проекта
    project_root = test_dir.parent.parent
    
    # Формируем команду
    cmd = [sys.executable, "-m", "pytest"]
    
    # Указываем путь к тестам
    if specific_test:
        test_path = f"tests/integration/{specific_test}"
    else:
        test_path = "tests/integration/"
    
    cmd.append(test_path)
    
    # Добавляем флаги
    if verbose:
        cmd.extend(["-v", "-s"])
    
    # Показываем только интеграционные тесты
    cmd.extend(["-m", "integration"])
    
    print(f"  Команда: {' '.join(cmd)}")
    print(f"  Рабочая директория: {project_root}")
    print("  " + "=" * 60)
    
    # Запускаем тесты
    try:
        result = subprocess.run(cmd, cwd=project_root)
        return result.returncode == 0
    except KeyboardInterrupt:
        print("\n\n⚠️  Тесты прерваны пользователем")
        return False
    except Exception as e:
        print(f"❌ Ошибка при запуске тестов: {e}")
        return False


def print_configuration():
    """Выводит текущую конфигурацию тестов."""
    print("\n📋 Конфигурация тестов:")
    
    config_vars = [
        'B3_TEST_URL',
        'B3_TEST_USERNAME', 
        'B3_TEST_PASSWORD',
        'B3_TEST_JWT_PRIVATE_KEY',
        'SKIP_INTEGRATION_TESTS',
        'B3_TEST_TIMEOUT',
        'B3_TEST_API_VERSION'
    ]
    
    for var in config_vars:
        value = os.environ.get(var, 'НЕ ЗАДАНО')
        
        # Скрываем пароль и JWT ключ
        if var in ['B3_TEST_PASSWORD', 'B3_TEST_JWT_PRIVATE_KEY'] and value != 'НЕ ЗАДАНО':
            if var == 'B3_TEST_PASSWORD':
                display_value = '*' * len(value)
            else:
                display_value = '✓ предоставлен' if value else 'НЕ ЗАДАНО'
        else:
            display_value = value
        
        print(f"  {var}: {display_value}")


def main():
    """Главная функция."""
    parser = argparse.ArgumentParser(
        description="Запуск интеграционных тестов B3SDK",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:

  # Запуск всех интеграционных тестов
  python run_tests.py

  # Запуск с подробным выводом
  python run_tests.py --verbose

  # Запуск конкретного теста
  python run_tests.py --test test_auth_integration.py

  # Проверка окружения без запуска тестов
  python run_tests.py --check-only

  # Использование pytest вместо unittest
  python run_tests.py --pytest
        """
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Подробный вывод тестов'
    )
    
    parser.add_argument(
        '-t', '--test',
        help='Запустить конкретный тест (например: test_auth_integration.py)'
    )
    
    parser.add_argument(
        '--check-only',
        action='store_true',
        help='Только проверить окружение, не запускать тесты'
    )
    
    parser.add_argument(
        '--no-network-check',
        action='store_true',
        help='Пропустить проверку сети'
    )
    
    parser.add_argument(
        '--pytest',
        action='store_true',
        help='Использовать pytest вместо unittest'
    )
    
    args = parser.parse_args()
    
    print("🚀 B3SDK Integration Tests Runner")
    print("=" * 50)
    
    # 1. Настройка окружения
    setup_environment()
    
    # 2. Проверка зависимостей
    if not check_dependencies():
        return 1
    
    # 3. Проверка сети (если не отключена)
    if not args.no_network_check:
        if not check_network():
            print("💡 Используйте --no-network-check для пропуска проверки сети")
            return 1
    else:
        print("\n🌐 Проверка сети пропущена")
    
    # 4. Поиск директории с тестами
    test_dir = find_test_directory()
    if not test_dir:
        return 1
    
    print(f"\n📁 Найдена директория тестов: {test_dir}")
    
    # 5. Конфигурация
    print_configuration()
    
    # Если только проверка - завершаем
    if args.check_only:
        print("\n✓ Проверка окружения завершена. Готово к запуску тестов.")
        return 0
    
    # 6. Запуск тестов
    print(f"\n" + "=" * 70)
    print("🧪 ЗАПУСК ИНТЕГРАЦИОННЫХ ТЕСТОВ")
    print("=" * 70)
    
    if args.pytest:
        success = run_tests_pytest(test_dir, verbose=args.verbose, specific_test=args.test)
    else:
        success = run_tests_unittest(test_dir, verbose=args.verbose, specific_test=args.test)
    
    print("\n" + "=" * 70)
    if success:
        print("🎉 Все тесты прошли успешно!")
        return 0
    else:
        print("💥 Некоторые тесты не прошли")
        return 1


if __name__ == '__main__':
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Непредвиденная ошибка: {e}")
        sys.exit(1)