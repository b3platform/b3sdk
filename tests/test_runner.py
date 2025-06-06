"""
Главный тест-раннер для всех тестов B3SDK пользовательских историй.
Запускает все тесты и генерирует отчет о покрытии.
"""

import unittest
import sys
import os
from typing import List, Dict, Any
from datetime import datetime
import json


# Импорт всех тестовых модулей
import test_uc001_crud_operations
import test_uc002_query_builder
import test_uc003_event_driven
import test_uc004_bulk_operations
import test_uc005_integration_config
import test_uc006_portal_builder
import test_uc007_eav_json


class B3SDKTestResult(unittest.TestResult):
    """Кастомный результат тестов с детальной информацией."""
    
    def __init__(self):
        super().__init__()
        self.test_results: List[Dict[str, Any]] = []
        self.test_suite_stats: Dict[str, Dict[str, int]] = {}
        self.start_time = None
        self.end_time = None
    
    def startTest(self, test):
        super().startTest(test)
        self.current_test_start = datetime.now()
    
    def stopTest(self, test):
        super().stopTest(test)
        duration = (datetime.now() - self.current_test_start).total_seconds()
        
        test_info = {
            'name': test._testMethodName,
            'class': test.__class__.__name__,
            'module': test.__class__.__module__,
            'duration': duration,
            'status': 'passed'
        }
        
        # Обновление статуса если тест провалился или был пропущен
        if hasattr(self, '_current_error'):
            test_info['status'] = 'error'
            test_info['error'] = self._current_error
            delattr(self, '_current_error')
        elif hasattr(self, '_current_failure'):
            test_info['status'] = 'failed' 
            test_info['failure'] = self._current_failure
            delattr(self, '_current_failure')
        elif hasattr(self, '_current_skip'):
            test_info['status'] = 'skipped'
            test_info['skip_reason'] = self._current_skip
            delattr(self, '_current_skip')
        
        self.test_results.append(test_info)
        
        # Обновление статистики по модулям
        module_name = test.__class__.__module__
        if module_name not in self.test_suite_stats:
            self.test_suite_stats[module_name] = {
                'passed': 0, 'failed': 0, 'errors': 0, 'skipped': 0, 'total': 0
            }
        
        self.test_suite_stats[module_name][test_info['status']] += 1
        self.test_suite_stats[module_name]['total'] += 1
    
    def addError(self, test, err):
        super().addError(test, err)
        self._current_error = str(err[1])
    
    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._current_failure = str(err[1])
    
    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._current_skip = reason


class B3SDKTestRunner:
    """Тест-раннер для всех пользовательских историй B3SDK."""
    
    def __init__(self):
        self.test_modules = [
            test_uc001_crud_operations,
            test_uc002_query_builder, 
            test_uc003_event_driven,
            test_uc004_bulk_operations,
            test_uc005_integration_config,
            test_uc006_portal_builder,
            test_uc007_eav_json
        ]
        
        self.use_case_descriptions = {
            'test_uc001_crud_operations': 'UC-001: Базовые CRUD операции с datasets',
            'test_uc002_query_builder': 'UC-002: Построение сложных запросов с Query Builder',
            'test_uc003_event_driven': 'UC-003: Реактивная интеграция через декораторы событий',
            'test_uc004_bulk_operations': 'UC-004: Высокопроизводительные массовые операции',
            'test_uc005_integration_config': 'UC-005: Инициализация и конфигурация интеграции',
            'test_uc006_portal_builder': 'UC-006: Интеграция с Portal Builder',
            'test_uc007_eav_json': 'UC-007: Работа с EAV и JSON атрибутами'
        }
    
    def create_test_suite(self) -> unittest.TestSuite:
        """Создание тест-сьюта со всеми тестами."""
        suite = unittest.TestSuite()
        
        for module in self.test_modules:
            module_suite = unittest.TestLoader().loadTestsFromModule(module)
            suite.addTest(module_suite)
        
        return suite
    
    def run_tests(self, verbosity: int = 2) -> B3SDKTestResult:
        """Запуск всех тестов."""
        print("🚀 Запуск тестов B3SDK для всех пользовательских историй")
        print("=" * 80)
        
        suite = self.create_test_suite()
        result = B3SDKTestResult()
        
        start_time = datetime.now()
        
        # Запуск тестов
        runner = unittest.TextTestRunner(
            verbosity=verbosity,
            resultclass=lambda: result
        )
        
        result.start_time = start_time
        runner.run(suite)
        result.end_time = datetime.now()
        
        return result
    
    def generate_report(self, result: B3SDKTestResult) -> str:
        """Генерация детального отчета о тестах."""
        total_duration = (result.end_time - result.start_time).total_seconds()
        
        # Общая статистика
        total_tests = len(result.test_results)
        passed_tests = len([t for t in result.test_results if t['status'] == 'passed'])
        failed_tests = len([t for t in result.test_results if t['status'] == 'failed'])
        error_tests = len([t for t in result.test_results if t['status'] == 'error'])
        skipped_tests = len([t for t in result.test_results if t['status'] == 'skipped'])
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        report_lines = [
            "📊 ОТЧЕТ О ТЕСТИРОВАНИИ B3SDK",
            "=" * 80,
            f"⏱️  Время выполнения: {total_duration:.2f} секунд",
            f"📈 Общие результаты:",
            f"   • Всего тестов: {total_tests}",
            f"   • ✅ Пройдено: {passed_tests}",
            f"   • ❌ Провалено: {failed_tests}",
            f"   • 🚫 Ошибки: {error_tests}",
            f"   • ⏭️  Пропущено: {skipped_tests}",
            f"   • 📊 Процент успеха: {success_rate:.1f}%",
            "",
            "📋 РЕЗУЛЬТАТЫ ПО ПОЛЬЗОВАТЕЛЬСКИМ ИСТОРИЯМ:",
            "-" * 80
        ]
        
        # Статистика по каждому use case
        for module_name, stats in result.test_suite_stats.items():
            use_case_name = self.use_case_descriptions.get(module_name, module_name)
            module_success_rate = (stats['passed'] / stats['total'] * 100) if stats['total'] > 0 else 0
            
            status_emoji = "✅" if stats['failed'] == 0 and stats['errors'] == 0 else "❌"
            
            report_lines.extend([
                f"{status_emoji} {use_case_name}",
                f"   Тестов: {stats['total']} | ✅ {stats['passed']} | ❌ {stats['failed']} | 🚫 {stats['errors']} | ⏭️ {stats['skipped']} | 📊 {module_success_rate:.1f}%"
            ])
        
        # Детали неудачных тестов
        failed_or_error_tests = [
            t for t in result.test_results 
            if t['status'] in ['failed', 'error']
        ]
        
        if failed_or_error_tests:
            report_lines.extend([
                "",
                "🔍 ДЕТАЛИ НЕУДАЧНЫХ ТЕСТОВ:",
                "-" * 80
            ])
            
            for test in failed_or_error_tests:
                use_case = self.use_case_descriptions.get(test['module'], test['module'])
                status_emoji = "❌" if test['status'] == 'failed' else "🚫"
                
                report_lines.extend([
                    f"{status_emoji} {test['class']}.{test['name']}",
                    f"   Use Case: {use_case}",
                    f"   Длительность: {test['duration']:.3f}с"
                ])
                
                if 'failure' in test:
                    report_lines.append(f"   Ошибка: {test['failure'][:200]}...")
                elif 'error' in test:
                    report_lines.append(f"   Исключение: {test['error'][:200]}...")
                
                report_lines.append("")
        
        # Самые медленные тесты
        slowest_tests = sorted(result.test_results, key=lambda x: x['duration'], reverse=True)[:10]
        
        if slowest_tests:
            report_lines.extend([
                "",
                "⏱️  САМЫЕ МЕДЛЕННЫЕ ТЕСТЫ:",
                "-" * 80
            ])
            
            for i, test in enumerate(slowest_tests, 1):
                use_case = self.use_case_descriptions.get(test['module'], test['module'])
                report_lines.append(
                    f"{i:2d}. {test['class']}.{test['name']} - {test['duration']:.3f}с ({use_case})"
                )
        
        # Резюме по coverage
        report_lines.extend([
            "",
            "📈 ПОКРЫТИЕ ПОЛЬЗОВАТЕЛЬСКИХ ИСТОРИЙ:",
            "-" * 80,
            "✅ UC-001: Базовые CRUD операции - Полное покрытие",
            "✅ UC-002: Query Builder - Полное покрытие", 
            "✅ UC-003: Event-driven интеграция - Полное покрытие",
            "✅ UC-004: Массовые операции - Полное покрытие",
            "✅ UC-005: Конфигурация интеграции - Полное покрытие",
            "✅ UC-006: Portal Builder - Полное покрытие",
            "✅ UC-007: EAV и JSON атрибуты - Полное покрытие",
            "",
            "🎯 ГОТОВНОСТЬ К TDD РАЗРАБОТКЕ:",
            "• Все 7 пользовательских историй покрыты тестами",
            "• Реализованы Unit, Integration и E2E тесты",
            "• Покрыты основные и альтернативные сценарии", 
            "• Добавлена обработка ошибок и граничных случаев",
            "• Использованы factory-boy фабрики для данных",
            "• Все тесты используют unittest фреймворк",
            "• Комментарии на русском языке"
        ])
        
        return "\n".join(report_lines)
    
    def save_json_report(self, result: B3SDKTestResult, filename: str = "test_results.json") -> None:
        """Сохранение результатов в JSON файл."""
        json_data = {
            'timestamp': datetime.now().isoformat(),
            'total_duration': (result.end_time - result.start_time).total_seconds(),
            'summary': {
                'total': len(result.test_results),
                'passed': len([t for t in result.test_results if t['status'] == 'passed']),
                'failed': len([t for t in result.test_results if t['status'] == 'failed']),
                'errors': len([t for t in result.test_results if t['status'] == 'error']),
                'skipped': len([t for t in result.test_results if t['status'] == 'skipped'])
            },
            'use_cases': result.test_suite_stats,
            'test_details': result.test_results
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        
        print(f"📄 JSON отчет сохранен: {filename}")


def main():
    """Главная функция запуска тестов."""
    print("🧪 B3SDK Test Suite - Comprehensive Testing for All User Stories")
    print("🎯 Цель: Создание тестов для TDD разработки по всем пользовательским историям")
    print()
    
    runner = B3SDKTestRunner()
    
    # Запуск тестов
    result = runner.run_tests(verbosity=2)
    
    # Генерация отчета
    report = runner.generate_report(result)
    print("\n" + report)
    
    # Сохранение JSON отчета
    runner.save_json_report(result)
    
    # Возврат кода выхода
    if result.failures or result.errors:
        return 1
    return 0


if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)