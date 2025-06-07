#!/usr/bin/env python3
"""
Запуск scenario тестов B3SDK (пользовательские истории).
"""

import sys
import os
import unittest
import time

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    """Запуск scenario тестов."""
    print("=" * 70)
    print("B3SDK Scenario Tests Runner")
    print("=" * 70)
    print()
    
    start_time = time.time()
    
    # Создаем test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Загружаем scenario тесты
    test_dir = os.path.dirname(os.path.abspath(__file__))
    scenarios_dir = os.path.join(test_dir, 'scenarios')
    
    if os.path.exists(scenarios_dir):
        print("Загрузка scenario тестов...")
        scenario_tests = loader.discover(scenarios_dir, pattern='test_*.py', top_level_dir=test_dir)
        suite.addTests(scenario_tests)
    else:
        print("Директория scenario тестов не найдена!")
    
    print(f"\nЗапуск {suite.countTestCases()} scenario тестов...\n")
    
    # Запускаем тесты
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Время выполнения
    elapsed_time = time.time() - start_time
    
    # Статистика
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
    
    return 0 if result.wasSuccessful() else 1

if __name__ == "__main__":
    sys.exit(main())