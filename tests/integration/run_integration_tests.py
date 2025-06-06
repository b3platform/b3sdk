"""
Основной runner для всех интеграционных тестов B3SDK.

Предоставляет централизованное управление запуском различных категорий
интеграционных тестов с детальной отчетностью и диагностикой.
"""
import os
import sys
import unittest
import time
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import json

# Добавляем путь к B3SDK
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.integration.test_infrastructure import (
    TestEnvironmentConfig,
    AuthenticationTestHarness,
    NetworkCondition
)


class IntegrationTestSuite:
    """
    Управляет запуском полного набора интеграционных тестов.
    
    Инкапсулирует логику выбора тестов, их выполнения и генерации отчетов.
    """
    
    def __init__(self, config: TestEnvironmentConfig):
        self.config = config
        self.test_results: Dict[str, Any] = {}
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
    
    def run_test_category(self, category: str, verbosity: int = 2) -> bool:
        """Запускает тесты определенной категории."""
        print(f"\n{'='*60}")
        print(f"🧪 Запуск категории тестов: {category.upper()}")
        print(f"{'='*60}")
        
        test_modules = {
            'auth': 'tests.integration.test_auth_comprehensive',
            'data': 'tests.integration.test_data_integration', 
            'e2e': 'tests.integration.test_e2e_workflows',
            'legacy': 'tests.integration.test_auth_integration'
        }
        
        if category not in test_modules:
            print(f"❌ Неизвестная категория тестов: {category}")
            return False
        
        try:
            # Загружаем тестовый модуль
            module_name = test_modules[category]
            suite = unittest.TestLoader().loadTestsFromName(module_name)
            
            # Создаем runner с подробным выводом
            runner = unittest.TextTestRunner(
                verbosity=verbosity,
                stream=sys.stdout,
                failfast=False
            )
            
            # Запускаем тесты
            start_time = time.time()
            result = runner.run(suite)
            duration = time.time() - start_time
            
            # Сохраняем результаты
            self.test_results[category] = {
                'tests_run': result.testsRun,
                'failures': len(result.failures),
                'errors': len(result.errors),
                'skipped': len(result.skipped) if hasattr(result, 'skipped') else 0,
                'success_rate': (result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100 if result.testsRun > 0 else 0,
                'duration': duration,
                'success': result.wasSuccessful()
            }
            
            return result.wasSuccessful()
        
        except Exception as e:
            print(f"❌ Ошибка при запуске категории {category}: {e}")
            self.test_results[category] = {
                'error': str(e),
                'success': False
            }
            return False
    
    def run_all_tests(self, categories: Optional[List[str]] = None, verbosity: int = 2) -> Dict[str, Any]:
        """Запускает все интеграционные тесты."""
        self.start_time = datetime.now()
        
        print("🚀 Запуск полного набора интеграционных тестов B3SDK")
        print(f"📅 Время запуска: {self.start_time}")
        print(f"🌐 Тестовое окружение: {self.config.base_url}")
        print(f"👤 Пользователь: {self.config.credentials.username}")
        print(f"⏱️  Таймаут: {self.config.timeout}с")
        
        # Проверяем доступность тестового окружения
        if not self._verify_test_environment():
            print("❌ Тестовое окружение недоступно")
            return self._generate_final_report()
        
        # Определяем категории для запуска
        if categories is None:
            categories = ['auth', 'data', 'e2e']  # Исключаем legacy по умолчанию
        
        # Запускаем тесты по категориям
        for category in categories:
            try:
                success = self.run_test_category(category, verbosity)
                if not success:
                    print(f"⚠️  Категория {category} завершена с ошибками")
            except KeyboardInterrupt:
                print(f"\n⚠️  Прерывание пользователем в категории {category}")
                break
            except Exception as e:
                print(f"❌ Критическая ошибка в категории {category}: {e}")
        
        self.end_time = datetime.now()
        return self._generate_final_report()
    
    def _verify_test_environment(self) -> bool:
        """Проверяет доступность тестового окружения."""
        print("\n🔍 Проверка доступности тестового окружения...")
        
        try:
            harness = AuthenticationTestHarness(self.config)
            
            with harness.create_authenticated_client(use_mock=False) as client:
                # Простая проверка авторизации
                result = client.transport.request("GET", "/api/auth/")
                if result.get('status_code') in [200, 201]:
                    print("✅ Тестовое окружение доступно")
                    return True
                else:
                    print(f"❌ Неожиданный статус ответа: {result.get('status_code')}")
                    return False
        
        except Exception as e:
            print(f"❌ Тестовое окружение недоступно: {e}")
            return False
    
    def _generate_final_report(self) -> Dict[str, Any]:
        """Генерирует итоговый отчет по всем тестам."""
        total_duration = (self.end_time - self.start_time).total_seconds() if self.start_time and self.end_time else 0
        
        # Агрегируем статистику
        total_tests = sum(r.get('tests_run', 0) for r in self.test_results.values())
        total_failures = sum(r.get('failures', 0) for r in self.test_results.values())
        total_errors = sum(r.get('errors', 0) for r in self.test_results.values())
        total_skipped = sum(r.get('skipped', 0) for r in self.test_results.values())
        
        successful_categories = sum(1 for r in self.test_results.values() if r.get('success', False))
        total_categories = len(self.test_results)
        
        overall_success = total_failures == 0 and total_errors == 0 and successful_categories == total_categories
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'environment': {
                'base_url': self.config.base_url,
                'username': self.config.credentials.username,
                'timeout': self.config.timeout
            },
            'summary': {
                'total_duration': total_duration,
                'total_tests': total_tests,
                'successful_tests': total_tests - total_failures - total_errors,
                'failed_tests': total_failures,
                'error_tests': total_errors,
                'skipped_tests': total_skipped,
                'success_rate': (total_tests - total_failures - total_errors) / total_tests * 100 if total_tests > 0 else 0,
                'categories_passed': successful_categories,
                'categories_total': total_categories,
                'overall_success': overall_success
            },
            'categories': self.test_results
        }
        
        self._print_final_report(report)
        return report
    
    def _print_final_report(self, report: Dict[str, Any]):
        """Выводит финальный отчет в консоль."""
        print(f"\n{'='*80}")
        print("📊 ИТОГОВЫЙ ОТЧЕТ ПО ИНТЕГРАЦИОННЫМ ТЕСТАМ")
        print(f"{'='*80}")
        
        summary = report['summary']
        
        print(f"⏱️  Общее время выполнения: {summary['total_duration']:.2f}с")
        print(f"🧪 Всего тестов: {summary['total_tests']}")
        print(f"✅ Успешных: {summary['successful_tests']}")
        print(f"❌ Неудачных: {summary['failed_tests']}")
        print(f"💥 Ошибок: {summary['error_tests']}")
        print(f"⏭️  Пропущенных: {summary['skipped_tests']}")
        print(f"📈 Успешность: {summary['success_rate']:.1f}%")
        print(f"📦 Категорий пройдено: {summary['categories_passed']}/{summary['categories_total']}")
        
        # Детали по категориям
        if report['categories']:
            print(f"\n📋 Детали по категориям:")
            for category, results in report['categories'].items():
                if 'error' in results:
                    print(f"  🔴 {category.upper()}: ОШИБКА - {results['error']}")
                else:
                    status = "🟢" if results.get('success', False) else "🔴"
                    print(f"  {status} {category.upper()}: {results.get('tests_run', 0)} тестов, "
                          f"{results.get('success_rate', 0):.1f}% успешность, "
                          f"{results.get('duration', 0):.1f}с")
        
        # Общий статус
        if summary['overall_success']:
            print(f"\n🎉 ВСЕ ИНТЕГРАЦИОННЫЕ ТЕСТЫ ПРОШЛИ УСПЕШНО!")
        else:
            print(f"\n⚠️  ИНТЕГРАЦИОННЫЕ ТЕСТЫ ЗАВЕРШЕНЫ С ПРОБЛЕМАМИ")
            if summary['failed_tests'] > 0 or summary['error_tests'] > 0:
                print(f"   Рекомендуется проверить логи и исправить проблемы")
        
        print(f"{'='*80}")


def main():
    """Главная функция для запуска интеграционных тестов."""
    parser = argparse.ArgumentParser(
        description="Интеграционные тесты B3SDK",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python run_integration_tests.py                    # Все тесты
  python run_integration_tests.py --category auth    # Только тесты авторизации
  python run_integration_tests.py --category data    # Только тесты данных
  python run_integration_tests.py --category e2e     # Только E2E тесты
  python run_integration_tests.py --quick            # Быстрые тесты
  python run_integration_tests.py --slow             # Медленные но полные тесты
  python run_integration_tests.py --offline          # Только offline тесты
        """
    )
    
    parser.add_argument(
        '--category', 
        choices=['auth', 'data', 'e2e', 'legacy', 'all'], 
        help='Категория тестов для запуска'
    )
    
    parser.add_argument(
        '--quick', 
        action='store_true', 
        help='Быстрые тесты (mock режим, короткие таймауты)'
    )
    
    parser.add_argument(
        '--slow', 
        action='store_true', 
        help='Полные тесты (реальные запросы, длинные таймауты)'
    )
    
    parser.add_argument(
        '--offline', 
        action='store_true', 
        help='Только offline тесты (без сетевых запросов)'
    )
    
    parser.add_argument(
        '--verbosity', '-v', 
        type=int, 
        choices=[0, 1, 2], 
        default=2, 
        help='Уровень детализации вывода (0=минимум, 2=максимум)'
    )
    
    parser.add_argument(
        '--timeout', 
        type=float, 
        help='Таймаут для сетевых запросов (секунды)'
    )
    
    parser.add_argument(
        '--base-url', 
        help='URL тестового сервера'
    )
    
    parser.add_argument(
        '--username', 
        help='Имя пользователя для тестов'
    )
    
    parser.add_argument(
        '--password', 
        help='Пароль для тестов'
    )
    
    parser.add_argument(
        '--output-report', 
        help='Файл для сохранения JSON отчета'
    )
    
    args = parser.parse_args()
    
    # Создаем конфигурацию
    config = TestEnvironmentConfig.from_environment()
    
    # Применяем переопределения из аргументов
    if args.timeout:
        config.timeout = args.timeout
    if args.base_url:
        config.base_url = args.base_url
    if args.username:
        from tests.integration.test_infrastructure import TestCredentials
        config.credentials = TestCredentials(
            username=args.username,
            password=args.password or config.credentials.password,
            jwt_private_key=config.credentials.jwt_private_key,
            bearer_token=config.credentials.bearer_token
        )
    
    # Применяем режимы работы
    if args.quick:
        config.timeout = 5.0
        config.retry_attempts = 1
        os.environ['B3_TEST_QUICK_MODE'] = 'true'
    elif args.slow:
        config.timeout = 60.0
        config.retry_attempts = 5
    elif args.offline:
        config.base_url = 'skip'  # Пропускаем сетевые тесты
    
    # Создаем и запускаем test suite
    suite = IntegrationTestSuite(config)
    
    try:
        if args.category and args.category != 'all':
            # Запускаем одну категорию
            success = suite.run_test_category(args.category, args.verbosity)
            report = suite._generate_final_report()
        else:
            # Запускаем все тесты
            categories = None
            if args.offline:
                categories = []  # Пустой список = только unit тесты
            
            report = suite.run_all_tests(categories, args.verbosity)
            success = report['summary']['overall_success']
        
        # Сохраняем отчет если запрошено
        if args.output_report:
            with open(args.output_report, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            print(f"📄 Отчет сохранен в {args.output_report}")
        
        # Возвращаем соответствующий exit code
        sys.exit(0 if success else 1)
    
    except KeyboardInterrupt:
        print("\n⚠️  Тестирование прервано пользователем")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()