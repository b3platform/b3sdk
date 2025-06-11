#!/usr/bin/env python3
"""
Быстрый запуск только unit-тестов B3SDK (без интеграционных).
"""

import sys
import os
import unittest
import time

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Устанавливаем переменную окружения для mock транспорта и поиска тестовых схем
os.environ['B3SDK_USE_MOCK_TRANSPORT'] = 'true'

# Для новой структуры используем discovery вместо списка модулей

def main():
    """Запуск unit-тестов."""
    print("=" * 70)
    print("B3SDK Unit Tests Runner (Fast)")
    print("=" * 70)
    print()
    
    start_time = time.time()
    
    # Создаем test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Загружаем только unit тесты
    test_dir = os.path.dirname(os.path.abspath(__file__))
    unit_dir = os.path.join(test_dir, 'unit')
    
    if os.path.exists(unit_dir):
        print("Загрузка unit тестов...")
        unit_tests = loader.discover(unit_dir, pattern='test_*.py', top_level_dir=test_dir)
        suite.addTests(unit_tests)
    else:
        print("Директория unit тестов не найдена!")
    
    print(f"\nЗапуск {suite.countTestCases()} unit-тестов...\n")
    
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