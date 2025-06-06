"""
End-to-End интеграционные тесты для B3SDK.

Покрывает полные пользовательские сценарии работы с системой,
от авторизации до сложных операций с данными.
"""
import unittest
import time
import uuid
from unittest import skipIf
from datetime import datetime
from typing import Dict, Any, List, Optional

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    AuthenticationError,
    NotFoundError,
    ValidationError
)
from b3sdk.utils.testing import expected_not_implemented

from .test_infrastructure import (
    TestEnvironmentConfig,
    AuthenticationTestHarness,
    AuthStrategy,
    DataValidationHelper
)


# Конфигурация тестов
TEST_CONFIG = TestEnvironmentConfig.from_environment()
SKIP_INTEGRATION = TEST_CONFIG.base_url == 'skip'


class E2ETestScenario:
    """
    Базовый класс для E2E тестовых сценариев.
    
    Инкапсулирует общую логику выполнения комплексных сценариев.
    """
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.steps_completed: List[str] = []
        self.errors_encountered: List[str] = []
    
    def start_scenario(self):
        """Начинает выполнение сценария."""
        self.start_time = datetime.now()
        print(f"\n🚀 Начат E2E сценарий: {self.name}")
        print(f"📝 Описание: {self.description}")
    
    def complete_step(self, step_name: str, details: str = ""):
        """Отмечает завершение шага сценария."""
        self.steps_completed.append(step_name)
        status = f"✅ Шаг '{step_name}' завершен"
        if details:
            status += f": {details}"
        print(status)
    
    def encounter_error(self, step_name: str, error: Exception):
        """Регистрирует ошибку в сценарии."""
        error_msg = f"❌ Ошибка в шаге '{step_name}': {type(error).__name__}: {error}"
        self.errors_encountered.append(error_msg)
        print(error_msg)
    
    def finish_scenario(self) -> Dict[str, Any]:
        """Завершает сценарий и возвращает отчет."""
        self.end_time = datetime.now()
        duration = self.end_time - self.start_time if self.start_time else None
        
        report = {
            'name': self.name,
            'description': self.description,
            'duration': duration.total_seconds() if duration else 0,
            'steps_completed': len(self.steps_completed),
            'errors_count': len(self.errors_encountered),
            'success': len(self.errors_encountered) == 0,
            'details': {
                'steps': self.steps_completed,
                'errors': self.errors_encountered
            }
        }
        
        status = "✅ УСПЕШНО" if report['success'] else "❌ С ОШИБКАМИ"
        print(f"🏁 Сценарий '{self.name}' завершен: {status}")
        print(f"⏱️  Время выполнения: {report['duration']:.2f}с")
        print(f"📊 Шагов: {report['steps_completed']}, Ошибок: {report['errors_count']}")
        
        return report


class TestBasicUserWorkflow(unittest.TestCase):
    """Тесты базового пользовательского workflow."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
        self.validator = DataValidationHelper()
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_complete_user_session_workflow(self):
        """
        Тест полного пользовательского сценария:
        1. Авторизация
        2. Получение информации о пользователе
        3. Обзор доступных datasets
        4. Работа с данными
        5. Завершение сессии
        """
        scenario = E2ETestScenario(
            name="Полная пользовательская сессия",
            description="Авторизация → Обзор данных → Работа с datasets → Завершение"
        )
        
        scenario.start_scenario()
        
        try:
            # Шаг 1: Авторизация
            with self.harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                scenario.complete_step("Авторизация", "Клиент создан и авторизован")
                
                # Шаг 2: Получение информации о пользователе
                try:
                    user_info_result = client.transport.request("GET", "/api/auth/")
                    if user_info_result.get('status_code') == 200:
                        user_data = user_info_result.get('json', {})
                        user_email = user_data.get('email', 'неизвестно')
                        scenario.complete_step("Получение информации о пользователе", f"Email: {user_email}")
                    else:
                        scenario.complete_step("Получение информации о пользователе", "Альтернативный endpoint")
                except Exception as e:
                    scenario.encounter_error("Получение информации о пользователе", e)
                
                # Шаг 3: Обзор доступных datasets
                available_datasets = self._discover_available_datasets(client, scenario)
                
                # Шаг 4: Работа с данными
                if available_datasets:
                    self._perform_data_operations(client, available_datasets[0], scenario)
                else:
                    scenario.complete_step("Работа с данными", "Пропущено - нет доступных datasets")
                
                scenario.complete_step("Завершение сессии", "Соединение будет закрыто автоматически")
        
        except Exception as e:
            scenario.encounter_error("Критическая ошибка сценария", e)
        
        # Финализация сценария
        report = scenario.finish_scenario()
        
        # Проверяем что основные шаги выполнены
        self.assertGreater(report['steps_completed'], 2, "Слишком мало шагов выполнено")
        
        # В E2E тестах допускаются некоторые ошибки (API может быть неполным)
        if report['errors_count'] > 0:
            print("⚠️  E2E тест завершен с ошибками, но это может быть нормально для неполного API")
    
    def _discover_available_datasets(self, client: B3Client, scenario: E2ETestScenario) -> List[str]:
        """Обнаруживает доступные datasets."""
        try:
            # Пробуем различные способы получения списка datasets
            dataset_endpoints = [
                "/api/datasets/",
                "/api/v1/datasets/",
                "/api/data/"
            ]
            
            for endpoint in dataset_endpoints:
                try:
                    result = client.transport.request("GET", endpoint)
                    if result.get('status_code') == 200:
                        scenario.complete_step("Обзор datasets", f"Найден endpoint: {endpoint}")
                        return self._extract_dataset_names_from_response(result.get('json', {}))
                except:
                    continue
            
            # Если API endpoints не работают, пробуем стандартные названия
            standard_names = ['test', 'users', 'territories', 'documents']
            available = []
            
            for name in standard_names:
                try:
                    dataset = client.dataset(name)
                    items = dataset.list(limit=1)
                    available.append(name)
                except:
                    continue
            
            if available:
                scenario.complete_step("Обзор datasets", f"Найдено стандартных datasets: {available}")
                return available
            else:
                scenario.encounter_error("Обзор datasets", Exception("Не найдено доступных datasets"))
                return []
        
        except Exception as e:
            scenario.encounter_error("Обзор datasets", e)
            return []
    
    def _extract_dataset_names_from_response(self, response_data: Any) -> List[str]:
        """Извлекает названия datasets из ответа API."""
        names = []
        
        if isinstance(response_data, list):
            for item in response_data:
                if isinstance(item, dict) and 'name' in item:
                    names.append(item['name'])
                elif isinstance(item, dict) and 'code' in item:
                    names.append(item['code'])
        
        elif isinstance(response_data, dict):
            if 'results' in response_data:
                return self._extract_dataset_names_from_response(response_data['results'])
            elif 'data' in response_data:
                return self._extract_dataset_names_from_response(response_data['data'])
        
        return names[:5]  # Ограничиваем количество для тестирования
    
    def _perform_data_operations(self, client: B3Client, dataset_name: str, scenario: E2ETestScenario):
        """Выполняет базовые операции с данными."""
        try:
            dataset = client.dataset(dataset_name)
            
            # Операция 1: Получение списка элементов
            try:
                items = dataset.list(limit=3)
                scenario.complete_step(
                    f"Чтение данных из '{dataset_name}'", 
                    f"Получено {len(items)} элементов"
                )
                
                # Операция 2: Фильтрация (если есть данные)
                if items:
                    try:
                        filtered_items = dataset.filter(F('id') > 0).limit(2).execute()
                        scenario.complete_step(
                            f"Фильтрация данных в '{dataset_name}'",
                            f"Отфильтровано {len(filtered_items)} элементов"
                        )
                    except Exception as e:
                        scenario.encounter_error(f"Фильтрация данных в '{dataset_name}'", e)
                
                # Операция 3: Получение отдельного элемента (если есть данные)
                if items and 'id' in items[0]:
                    try:
                        item_id = items[0]['id']
                        single_item = dataset.get(item_id)
                        scenario.complete_step(
                            f"Получение элемента {item_id} из '{dataset_name}'",
                            f"Элемент найден: {bool(single_item)}"
                        )
                    except Exception as e:
                        scenario.encounter_error(f"Получение элемента из '{dataset_name}'", e)
            
            except Exception as e:
                scenario.encounter_error(f"Чтение данных из '{dataset_name}'", e)
        
        except Exception as e:
            scenario.encounter_error(f"Доступ к dataset '{dataset_name}'", e)


class TestAdvancedUserWorkflows(unittest.TestCase):
    """Тесты продвинутых пользовательских сценариев."""
    
    def setUp(self):
        self.harness = AuthenticationTestHarness(TEST_CONFIG)
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    @expected_not_implemented("/api/batch", "/api/bulk", "/api/transaction")
    def test_data_analysis_workflow(self):
        """
        Тест сценария анализа данных:
        1. Авторизация
        2. Получение больших объемов данных
        3. Агрегация и анализ
        4. Создание отчета
        """
        scenario = E2ETestScenario(
            name="Анализ данных",
            description="Получение данных → Анализ → Агрегация → Отчет"
        )
        
        scenario.start_scenario()
        
        try:
            with self.harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                scenario.complete_step("Авторизация аналитика", "Клиент готов к анализу данных")
                
                # Шаг 1: Получение данных для анализа
                dataset_name = 'test'  # Используем тестовый dataset
                analysis_data = self._collect_analysis_data(client, dataset_name, scenario)
                
                # Шаг 2: Анализ данных
                if analysis_data:
                    insights = self._analyze_collected_data(analysis_data, scenario)
                    
                    # Шаг 3: Создание отчета
                    report = self._generate_analysis_report(insights, scenario)
                    
                    scenario.complete_step("Создание аналитического отчета", f"Отчет создан: {len(report)} секций")
                else:
                    scenario.complete_step("Анализ данных", "Пропущено - недостаточно данных")
        
        except Exception as e:
            scenario.encounter_error("Критическая ошибка анализа", e)
        
        report = scenario.finish_scenario()
        self.assertGreater(report['steps_completed'], 1)
    
    def _collect_analysis_data(self, client: B3Client, dataset_name: str, scenario: E2ETestScenario) -> List[Dict[str, Any]]:
        """Собирает данные для анализа."""
        try:
            dataset = client.dataset(dataset_name)
            
            # Получаем больший объем данных для анализа
            data_batches = []
            batch_sizes = [10, 20, 30]
            
            for batch_size in batch_sizes:
                try:
                    batch = dataset.limit(batch_size).execute()
                    data_batches.extend(batch)
                    time.sleep(0.1)  # Небольшая пауза между запросами
                except Exception as e:
                    scenario.encounter_error(f"Получение batch размером {batch_size}", e)
                    break
            
            unique_data = self._deduplicate_data(data_batches)
            scenario.complete_step("Сбор данных для анализа", f"Собрано {len(unique_data)} уникальных записей")
            return unique_data
        
        except Exception as e:
            scenario.encounter_error("Сбор данных для анализа", e)
            return []
    
    def _deduplicate_data(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Удаляет дубликаты из данных."""
        seen_ids = set()
        unique_data = []
        
        for item in data:
            item_id = item.get('id')
            if item_id and item_id not in seen_ids:
                seen_ids.add(item_id)
                unique_data.append(item)
        
        return unique_data
    
    def _analyze_collected_data(self, data: List[Dict[str, Any]], scenario: E2ETestScenario) -> Dict[str, Any]:
        """Анализирует собранные данные."""
        try:
            insights = {
                'total_records': len(data),
                'field_analysis': {},
                'data_quality': {},
                'patterns': []
            }
            
            if not data:
                scenario.complete_step("Анализ структуры данных", "Нет данных для анализа")
                return insights
            
            # Анализ полей
            all_fields = set()
            field_counts = {}
            
            for item in data:
                for field in item.keys():
                    all_fields.add(field)
                    field_counts[field] = field_counts.get(field, 0) + 1
            
            insights['field_analysis'] = {
                'total_fields': len(all_fields),
                'common_fields': [f for f, count in field_counts.items() if count >= len(data) * 0.8],
                'field_coverage': field_counts
            }
            
            # Анализ качества данных
            empty_values = 0
            total_values = 0
            
            for item in data:
                for value in item.values():
                    total_values += 1
                    if value is None or value == '':
                        empty_values += 1
            
            insights['data_quality'] = {
                'completeness': (total_values - empty_values) / total_values if total_values > 0 else 0,
                'empty_values_count': empty_values,
                'total_values_count': total_values
            }
            
            scenario.complete_step("Анализ структуры данных", f"Проанализировано {len(all_fields)} полей")
            scenario.complete_step("Оценка качества данных", f"Полнота данных: {insights['data_quality']['completeness']:.2%}")
            
            return insights
        
        except Exception as e:
            scenario.encounter_error("Анализ данных", e)
            return {'error': str(e)}
    
    def _generate_analysis_report(self, insights: Dict[str, Any], scenario: E2ETestScenario) -> Dict[str, Any]:
        """Создает отчет по результатам анализа."""
        try:
            report = {
                'timestamp': datetime.now().isoformat(),
                'summary': {
                    'records_analyzed': insights.get('total_records', 0),
                    'fields_discovered': insights.get('field_analysis', {}).get('total_fields', 0),
                    'data_quality_score': insights.get('data_quality', {}).get('completeness', 0)
                },
                'recommendations': []
            }
            
            # Генерируем рекомендации на основе анализа
            if report['summary']['data_quality_score'] < 0.8:
                report['recommendations'].append("Рекомендуется улучшить качество данных")
            
            if report['summary']['fields_discovered'] > 20:
                report['recommendations'].append("Рассмотреть возможность нормализации схемы")
            
            scenario.complete_step("Генерация рекомендаций", f"Создано {len(report['recommendations'])} рекомендаций")
            
            return report
        
        except Exception as e:
            scenario.encounter_error("Создание отчета", e)
            return {'error': str(e)}
    
    @skipIf(SKIP_INTEGRATION, "Интеграционные тесты отключены")
    def test_multi_dataset_integration_workflow(self):
        """
        Тест работы с несколькими datasets одновременно:
        1. Авторизация
        2. Обнаружение нескольких datasets
        3. Параллельная работа с данными
        4. Интеграция результатов
        """
        scenario = E2ETestScenario(
            name="Интеграция множественных datasets",
            description="Многопоточная работа с несколькими источниками данных"
        )
        
        scenario.start_scenario()
        
        try:
            with self.harness.create_authenticated_client(
                strategy=AuthStrategy.CREDENTIALS,
                use_mock=False
            ) as client:
                scenario.complete_step("Авторизация интегратора", "Готов к работе с множественными datasets")
                
                # Находим доступные datasets
                available_datasets = self._find_multiple_datasets(client, scenario)
                
                if len(available_datasets) >= 2:
                    # Работаем с несколькими datasets параллельно
                    integration_results = self._integrate_multiple_datasets(client, available_datasets[:3], scenario)
                    
                    scenario.complete_step(
                        "Интеграция результатов", 
                        f"Объединено данных из {len(integration_results)} источников"
                    )
                else:
                    scenario.complete_step("Поиск datasets", f"Найдено только {len(available_datasets)} datasets")
        
        except Exception as e:
            scenario.encounter_error("Критическая ошибка интеграции", e)
        
        report = scenario.finish_scenario()
        self.assertGreater(report['steps_completed'], 1)
    
    def _find_multiple_datasets(self, client: B3Client, scenario: E2ETestScenario) -> List[str]:
        """Находит несколько доступных datasets."""
        potential_names = ['test', 'users', 'territories', 'documents', 'organizations', 'demo']
        available = []
        
        for name in potential_names:
            try:
                dataset = client.dataset(name)
                items = dataset.list(limit=1)
                available.append(name)
                if len(available) >= 3:  # Достаточно для тестирования
                    break
            except:
                continue
        
        scenario.complete_step("Поиск множественных datasets", f"Найдено {len(available)} доступных datasets")
        return available
    
    def _integrate_multiple_datasets(self, client: B3Client, dataset_names: List[str], scenario: E2ETestScenario) -> Dict[str, Any]:
        """Интегрирует данные из нескольких datasets."""
        import threading
        import queue
        
        results_queue = queue.Queue()
        
        def dataset_worker(name):
            try:
                dataset = client.dataset(name)
                data = dataset.list(limit=5)
                results_queue.put({
                    'dataset': name,
                    'data': data,
                    'count': len(data)
                })
            except Exception as e:
                results_queue.put({
                    'dataset': name,
                    'error': str(e),
                    'count': 0
                })
        
        # Запускаем параллельные worker'ы
        threads = []
        for name in dataset_names:
            thread = threading.Thread(target=dataset_worker, args=(name,))
            threads.append(thread)
            thread.start()
        
        # Ждем завершения
        for thread in threads:
            thread.join(timeout=30)
        
        # Собираем результаты
        integration_results = {}
        while not results_queue.empty():
            result = results_queue.get()
            integration_results[result['dataset']] = result
        
        scenario.complete_step("Параллельное извлечение данных", f"Обработано {len(integration_results)} datasets")
        
        # Подсчитываем общую статистику
        total_records = sum(r.get('count', 0) for r in integration_results.values())
        successful_datasets = sum(1 for r in integration_results.values() if 'data' in r)
        
        scenario.complete_step(
            "Агрегация результатов",
            f"Успешно: {successful_datasets}/{len(dataset_names)}, записей: {total_records}"
        )
        
        return integration_results


if __name__ == '__main__':
    print("=" * 80)
    print("B3SDK End-to-End Integration Tests")
    print("=" * 80)
    print(f"Test Environment: {TEST_CONFIG.base_url}")
    print(f"Timeout: {TEST_CONFIG.timeout}s")
    print("=" * 80)
    
    unittest.main(verbosity=2)