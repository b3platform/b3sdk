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

# Список unit-тестов для запуска (без интеграционных)
UNIT_TEST_MODULES = [
    'tests.test_b3client_basic',
    'tests.test_b3client_crud',
    'tests.test_b3client_integration',
    'tests.test_config',
    'tests.test_factories',
    'tests.test_query_builder_full',
    'tests.test_authentication',
    'tests.test_transport_mock_control',
    'tests.test_uc001_crud_operations',
    'tests.test_uc002_query_builder',
    'tests.test_uc003_event_driven',
    'tests.test_uc004_bulk_operations',
    'tests.test_uc005_integration_config',
    'tests.test_uc006_portal_builder',
    'tests.test_uc007_eav_json',
]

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
    for module_name in UNIT_TEST_MODULES:
        try:
            module = loader.loadTestsFromName(module_name)
            suite.addTests(module)
            print(f"✓ Загружен модуль: {module_name}")
        except Exception as e:
            print(f"✗ Ошибка загрузки {module_name}: {e}")
    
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