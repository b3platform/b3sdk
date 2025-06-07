#!/usr/bin/env python3
"""
Финальное решение для запуска всех тестов B3SDK в Claude Code.

Проблема: Claude Code имеет таймаут 2 минуты по умолчанию, а тесты выполняются дольше.
Решение: Использовать прямой запуск unittest без subprocess и с правильной обработкой путей.
"""

import sys
import os
import unittest
import time
from pathlib import Path

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Загружаем переменные окружения из .env файла
def load_env():
    """Загрузка переменных окружения из .env файла."""
    env_file = Path(__file__).parent.parent / '.env'
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()

load_env()

def main():
    """Запуск всех тестов проекта."""
    print("=" * 70)
    print("B3SDK Complete Test Suite")
    print("=" * 70)
    print()
    
    # Начальное время
    start_time = time.time()
    
    # Загружаем тесты из основной директории
    test_loader = unittest.TestLoader()
    test_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Создаем test suite
    suite = unittest.TestSuite()
    
    # Загружаем unit тесты
    print("Загрузка unit тестов...")
    unit_dir = os.path.join(test_dir, 'unit')
    if os.path.exists(unit_dir):
        unit_tests = test_loader.discover(unit_dir, pattern='test_*.py', top_level_dir=test_dir)
        suite.addTests(unit_tests)
    
    # Загружаем scenario тесты
    print("Загрузка scenario тестов...")
    scenarios_dir = os.path.join(test_dir, 'scenarios')
    if os.path.exists(scenarios_dir):
        scenario_tests = test_loader.discover(scenarios_dir, pattern='test_*.py', top_level_dir=test_dir)
        suite.addTests(scenario_tests)
    
    # Загружаем интеграционные тесты
    integration_dir = os.path.join(test_dir, 'integration')
    if os.path.exists(integration_dir):
        print("Загрузка интеграционных тестов...")
        # Добавляем integration директорию в path
        sys.path.insert(0, integration_dir)
        integration_tests = test_loader.discover(integration_dir, pattern='test_*.py', top_level_dir=integration_dir)
        suite.addTests(integration_tests)
    
    # Запускаем тесты
    print(f"\nЗапуск {suite.countTestCases()} тестов...\n")
    
    # Используем TextTestRunner с подробным выводом
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout, buffer=False)
    result = runner.run(suite)
    
    # Время выполнения
    elapsed_time = time.time() - start_time
    
    # Итоговая статистика
    print("\n" + "=" * 70)
    print("ИТОГОВАЯ СТАТИСТИКА")
    print("=" * 70)
    print(f"Всего тестов:     {result.testsRun}")
    print(f"Успешных:         {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Провалов:         {len(result.failures)}")
    print(f"Ошибок:           {len(result.errors)}")
    print(f"Пропущено:        {len(result.skipped)}")
    print(f"Время выполнения: {elapsed_time:.2f} секунд")
    print("=" * 70)
    
    # Детали ошибок
    if result.failures:
        print("\nПРОВАЛЕННЫЕ ТЕСТЫ:")
        for test, traceback in result.failures:
            print(f"\n- {test}")
            print(f"  {traceback}")
    
    if result.errors:
        print("\nТЕСТЫ С ОШИБКАМИ:")
        for test, traceback in result.errors:
            print(f"\n- {test}")
            print(f"  {traceback}")
    
    # Возвращаем код выхода
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    sys.exit(main())