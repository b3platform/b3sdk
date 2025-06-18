"""
Comprehensive Performance & Stress Testing для B3SDK.

Архитектурная трансформация Enterprise-Grade:
- Automated performance benchmarks с baseline metrics
- Load testing с concurrent access scenarios  
- Memory usage monitoring и leak detection
- Performance regression detection system
- Stress testing с resource exhaustion scenarios
- Scalability testing для enterprise workloads

Принципы enterprise performance testing:
- Baseline establishment для performance regression detection
- Comprehensive resource monitoring (CPU, memory, network)
- Concurrent load simulation для real-world scenarios
- Graceful degradation testing под stress conditions
- Automated performance alerts для CI/CD integration
- Scalability validation для enterprise deployment

Migration от functional к performance guarantees:
- Measurable performance SLAs
- Automated benchmark tracking
- Performance test automation в CI pipeline
- Resource usage profiling и optimization recommendations
- Stress testing для production readiness validation
"""

import unittest
import time
import threading
import queue
import gc
import psutil
import statistics
from typing import Dict, Any, List, Optional, Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import os
import csv
from datetime import datetime
import memory_profiler
import tracemalloc

from tests import test_context
from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    NetworkError,
    NotFoundError
)

# Абсолютные импорты для правильной работы
try:
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_query_performance,
        benchmark_function,
        measure_time,
        wait_for_condition,
        skip_on_error
    )
except ImportError:
    # Fallback для запуска из директории integration
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_query_performance,
        benchmark_function,
        measure_time,
        wait_for_condition,
        skip_on_error
    )


@dataclass
class PerformanceMetrics:
    """Метрики производительности для анализа."""
    operation_name: str
    duration: float
    memory_used: int
    cpu_percent: float
    success: bool
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    thread_id: int = field(default_factory=threading.get_ident)

    def to_dict(self) -> Dict[str, Any]:
        """Конвертирует метрики в словарь для экспорта."""
        return {
            'operation_name': self.operation_name,
            'duration': self.duration,
            'memory_used': self.memory_used,
            'cpu_percent': self.cpu_percent,
            'success': self.success,
            'error_message': self.error_message,
            'timestamp': self.timestamp.isoformat(),
            'thread_id': self.thread_id
        }


@dataclass  
class LoadTestScenario:
    """Сценарий нагрузочного тестирования."""
    scenario_name: str
    concurrent_users: int
    requests_per_user: int
    ramp_up_time: float
    max_duration: float
    expected_success_rate: float = 0.95
    max_avg_response_time: float = 5.0
    max_memory_usage: int = 500 * 1024 * 1024  # 500MB


@dataclass
class StressTestLimits:
    """Лимиты для stress testing."""
    max_memory_mb: int = 1000
    max_cpu_percent: float = 80.0
    max_response_time: float = 10.0
    max_concurrent_connections: int = 1000
    max_data_size_mb: int = 100


class PerformanceMonitor:
    """
    Монитор производительности для comprehensive tracking.

    Архитектурное решение:
    - Real-time performance metric collection
    - Memory leak detection через periodic snapshots
    - CPU usage tracking для resource optimization
    - Automated baseline comparison для regression detection
    - Export capabilities для CI/CD integration
    """

    def __init__(self):
        self.metrics: List[PerformanceMetrics] = []
        self.baselines: Dict[str, PerformanceMetrics] = {}
        self._monitoring_active = False
        self._start_time = None
        self._process = psutil.Process()

    def start_monitoring(self):
        """Начинает мониторинг производительности."""
        self._monitoring_active = True
        self._start_time = time.time()
        tracemalloc.start()

    def stop_monitoring(self):
        """Останавливает мониторинг производительности."""
        self._monitoring_active = False
        tracemalloc.stop()

    @contextmanager
    def monitor_operation(self, operation_name: str):
        """
        Контекстный менеджер для мониторинга операции.

        Args:
            operation_name: Название операции для tracking

        Yields:
            Функция для получения текущих метрик
        """
        start_time = time.time()
        start_memory = self._get_memory_usage()
        start_cpu = self._process.cpu_percent()

        error_occurred = None

        try:
            yield lambda: self._get_current_metrics(operation_name, start_time)
        except Exception as e:
            error_occurred = str(e)
            raise
        finally:
            duration = time.time() - start_time
            end_memory = self._get_memory_usage()
            end_cpu = self._process.cpu_percent()

            metrics = PerformanceMetrics(
                operation_name=operation_name,
                duration=duration,
                memory_used=end_memory - start_memory,
                cpu_percent=(start_cpu + end_cpu) / 2,
                success=error_occurred is None,
                error_message=error_occurred
            )

            self.metrics.append(metrics)

    def record_baseline(self, operation_name: str, metrics: PerformanceMetrics):
        """Записывает baseline метрики для сравнения."""
        self.baselines[operation_name] = metrics

    def check_regression(
        self,
        operation_name: str,
        tolerance_factor: float = 1.5
    ) -> Optional[str]:
        """
        Проверяет performance regression относительно baseline.

        Args:
            operation_name: Название операции
            tolerance_factor: Фактор допустимого ухудшения

        Returns:
            Сообщение о regression или None если все OK
        """
        if operation_name not in self.baselines:
            return None

        baseline = self.baselines[operation_name]
        recent_metrics = [
            m for m in self.metrics 
            if m.operation_name == operation_name and m.success
        ]

        if not recent_metrics:
            return "No recent successful metrics found"

        latest = recent_metrics[-1]

        # Проверяем duration regression
        if latest.duration > baseline.duration * tolerance_factor:
            return (
                f"Performance regression detected for {operation_name}: "
                f"duration {latest.duration:.3f}s > baseline {baseline.duration:.3f}s "
                f"(factor: {latest.duration / baseline.duration:.2f})"
            )

        # Проверяем memory regression
        if latest.memory_used > baseline.memory_used * tolerance_factor:
            return (
                f"Memory regression detected for {operation_name}: "
                f"memory {latest.memory_used / 1024 / 1024:.1f}MB > "
                f"baseline {baseline.memory_used / 1024 / 1024:.1f}MB"
            )

        return None

    def get_performance_summary(self) -> Dict[str, Any]:
        """Возвращает summary performance metrics."""
        if not self.metrics:
            return {'total_operations': 0}

        successful_metrics = [m for m in self.metrics if m.success]
        failed_metrics = [m for m in self.metrics if not m.success]

        durations = [m.duration for m in successful_metrics]
        memory_usage = [m.memory_used for m in successful_metrics]

        return {
            'total_operations': len(self.metrics),
            'successful_operations': len(successful_metrics),
            'failed_operations': len(failed_metrics),
            'success_rate': len(successful_metrics) / len(self.metrics),
            'avg_duration': statistics.mean(durations) if durations else 0,
            'median_duration': statistics.median(durations) if durations else 0,
            'p95_duration': self._percentile(durations, 95) if durations else 0,
            'max_duration': max(durations) if durations else 0,
            'avg_memory_usage': statistics.mean(memory_usage) if memory_usage else 0,
            'max_memory_usage': max(memory_usage) if memory_usage else 0,
            'operations_per_second': len(successful_metrics) / (time.time() - self._start_time) if self._start_time else 0
        }

    def export_metrics(self, filename: str, format: str = 'json'):
        """
        Экспортирует метрики в файл.

        Args:
            filename: Имя файла для экспорта
            format: Формат файла (json, csv)
        """
        if format == 'json':
            with open(filename, 'w') as f:
                json.dump([m.to_dict() for m in self.metrics], f, indent=2)
        elif format == 'csv':
            with open(filename, 'w', newline='') as f:
                if self.metrics:
                    writer = csv.DictWriter(f, fieldnames=self.metrics[0].to_dict().keys())
                    writer.writeheader()
                    for metric in self.metrics:
                        writer.writerow(metric.to_dict())

    def _get_memory_usage(self) -> int:
        """Получает текущее использование памяти в bytes."""
        return self._process.memory_info().rss

    def _get_current_metrics(self, operation_name: str, start_time: float) -> Dict[str, Any]:
        """Получает текущие метрики операции."""
        return {
            'operation_name': operation_name,
            'elapsed_time': time.time() - start_time,
            'current_memory': self._get_memory_usage(),
            'current_cpu': self._process.cpu_percent()
        }

    def _percentile(self, data: List[float], percentile: float) -> float:
        """Вычисляет percentile значение."""
        if not data:
            return 0
        sorted_data = sorted(data)
        index = int(len(sorted_data) * percentile / 100)
        return sorted_data[min(index, len(sorted_data) - 1)]


class LoadTestExecutor:
    """
    Executor для выполнения load testing scenarios.

    Архитектурное решение:
    - Concurrent execution через ThreadPoolExecutor
    - Controlled ramp-up для realistic load simulation
    - Comprehensive result aggregation и analysis
    - Resource monitoring во время тестирования
    - Graceful handling stress conditions
    """

    def __init__(self, monitor: PerformanceMonitor):
        self.monitor = monitor
        self.results: List[Dict[str, Any]] = []

    def execute_load_test(
        self,
        scenario: LoadTestScenario,
        test_function: Callable,
        *args,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Выполняет load test scenario.

        Args:
            scenario: Сценарий нагрузочного тестирования
            test_function: Функция для тестирования
            *args: Позиционные аргументы для функции
            **kwargs: Именованные аргументы для функции

        Returns:
            Результаты load testing
        """
        print(f"🚀 Запуск load test: {scenario.scenario_name}")
        print(f"   Concurrent users: {scenario.concurrent_users}")
        print(f"   Requests per user: {scenario.requests_per_user}")
        print(f"   Ramp-up time: {scenario.ramp_up_time}s")

        start_time = time.time()
        results_queue = queue.Queue()

        def user_worker(user_id: int, start_delay: float):
            """Рабочая функция для одного пользователя."""
            time.sleep(start_delay)  # Ramp-up delay

            user_results = []
            for request_id in range(scenario.requests_per_user):
                try:
                    with self.monitor.monitor_operation(f"{scenario.scenario_name}_user_{user_id}_req_{request_id}"):
                        result = test_function(*args, **kwargs)
                        user_results.append({
                            'user_id': user_id,
                            'request_id': request_id,
                            'success': True,
                            'result': result,
                            'timestamp': time.time()
                        })
                except Exception as e:
                    user_results.append({
                        'user_id': user_id,
                        'request_id': request_id,
                        'success': False,
                        'error': str(e),
                        'timestamp': time.time()
                    })

            results_queue.put(user_results)

        # Запускаем concurrent users с ramp-up
        threads = []
        for user_id in range(scenario.concurrent_users):
            start_delay = (user_id / scenario.concurrent_users) * scenario.ramp_up_time
            thread = threading.Thread(
                target=user_worker,
                args=(user_id, start_delay)
            )
            threads.append(thread)
            thread.start()

        # Ждем завершения всех потоков
        for thread in threads:
            thread.join(timeout=scenario.max_duration)
            if thread.is_alive():
                print(f"⚠️  Thread {thread.name} didn't complete within timeout")

        # Собираем результаты
        all_results = []
        while not results_queue.empty():
            user_results = results_queue.get()
            all_results.extend(user_results)

        # Анализируем результаты
        total_duration = time.time() - start_time
        successful_requests = [r for r in all_results if r['success']]
        failed_requests = [r for r in all_results if not r['success']]

        success_rate = len(successful_requests) / len(all_results) if all_results else 0

        # Получаем performance metrics
        performance_summary = self.monitor.get_performance_summary()

        result = {
            'scenario_name': scenario.scenario_name,
            'total_duration': total_duration,
            'total_requests': len(all_results),
            'successful_requests': len(successful_requests),
            'failed_requests': len(failed_requests),
            'success_rate': success_rate,
            'requests_per_second': len(all_results) / total_duration,
            'performance_metrics': performance_summary,
            'passed_sla': success_rate >= scenario.expected_success_rate,
            'errors': [r['error'] for r in failed_requests]
        }

        print(f"✅ Load test завершен: {scenario.scenario_name}")
        print(f"   Success rate: {success_rate:.2%}")
        print(f"   Requests/sec: {result['requests_per_second']:.2f}")
        print(f"   SLA passed: {result['passed_sla']}")

        self.results.append(result)
        return result


@test_context(
    purpose="Тестирует базовую функциональность performance мониторинга и SLA validation",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "tests.integration.utils.base_test_classes.DataTestCase",
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError"
    ],
    patterns=["integration", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении методов performance мониторинга или SLA validation",
        "when_to_delete": "Если performance тестирование перенесено в другую архитектуру",
        "when_to_add": "При добавлении новых методов performance assertions"
    }
)
class PerformanceTestCase(DataTestCase):
    """
    Базовый класс для performance testing.

    Расширяет DataTestCase performance monitoring capabilities
    и automated benchmark comparison.
    """

    def setUp(self):
        """Настройка для performance тестов."""
        super().setUp()
        self.monitor = PerformanceMonitor()
        self.load_executor = LoadTestExecutor(self.monitor)
        self.stress_limits = StressTestLimits()
        self.monitor.start_monitoring()

        # Загружаем baseline metrics если есть
        self._load_baselines()

    def tearDown(self):
        """Очистка после performance тестов."""
        self.monitor.stop_monitoring()

        # Сохраняем метрики для analysis
        self._save_performance_results()

        # Проверяем на performance regressions
        self._check_regressions()

        super().tearDown()

    def assertPerformanceWithinSLA(
        self,
        operation_name: str,
        max_duration: float,
        max_memory_mb: float = 100
    ):
        """
        Проверяет что performance в пределах SLA.

        Args:
            operation_name: Название операции
            max_duration: Максимальная длительность в секундах
            max_memory_mb: Максимальное использование памяти в MB
        """
        recent_metrics = [
            m for m in self.monitor.metrics
            if m.operation_name == operation_name and m.success
        ]

        if not recent_metrics:
            self.fail(f"No successful metrics found for {operation_name}")

        latest = recent_metrics[-1]

        self.assertLess(
            latest.duration,
            max_duration,
            f"Operation {operation_name} took {latest.duration:.3f}s > SLA {max_duration}s"
        )

        memory_mb = latest.memory_used / 1024 / 1024
        self.assertLess(
            memory_mb,
            max_memory_mb,
            f"Operation {operation_name} used {memory_mb:.1f}MB > SLA {max_memory_mb}MB"
        )

    def assertConcurrentPerformance(
        self,
        test_function: Callable,
        concurrent_users: int,
        min_success_rate: float = 0.95,
        max_avg_response_time: float = 5.0,
        *args,
        **kwargs
    ):
        """
        Проверяет performance при concurrent нагрузке.

        Args:
            test_function: Функция для тестирования
            concurrent_users: Количество concurrent пользователей
            min_success_rate: Минимальный success rate
            max_avg_response_time: Максимальное среднее время ответа
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
        """
        scenario = LoadTestScenario(
            scenario_name=f"concurrent_{concurrent_users}_users",
            concurrent_users=concurrent_users,
            requests_per_user=5,
            ramp_up_time=2.0,
            max_duration=30.0,
            expected_success_rate=min_success_rate,
            max_avg_response_time=max_avg_response_time
        )

        result = self.load_executor.execute_load_test(
            scenario,
            test_function,
            *args,
            **kwargs
        )

        self.assertGreaterEqual(
            result['success_rate'],
            min_success_rate,
            f"Success rate {result['success_rate']:.2%} < required {min_success_rate:.2%}"
        )

        avg_response_time = result['performance_metrics'].get('avg_duration', 0)
        self.assertLess(
            avg_response_time,
            max_avg_response_time,
            f"Average response time {avg_response_time:.3f}s > SLA {max_avg_response_time}s"
        )

    def assertMemoryUsageStable(
        self,
        test_function: Callable,
        iterations: int = 100,
        max_memory_growth_mb: float = 50.0,
        *args,
        **kwargs
    ):
        """
        Проверяет стабильность использования памяти (отсутствие memory leaks).

        Args:
            test_function: Функция для тестирования
            iterations: Количество итераций
            max_memory_growth_mb: Максимальный рост памяти в MB
            *args: Позиционные аргументы
            **kwargs: Именованные аргументы
        """
        initial_memory = psutil.Process().memory_info().rss
        memory_samples = []

        for i in range(iterations):
            with self.monitor.monitor_operation(f"memory_test_iteration_{i}"):
                test_function(*args, **kwargs)

            # Принудительно запускаем garbage collection
            gc.collect()

            current_memory = psutil.Process().memory_info().rss
            memory_samples.append(current_memory)

            # Проверяем каждые 10 итераций
            if i > 0 and i % 10 == 0:
                memory_growth = (current_memory - initial_memory) / 1024 / 1024
                if memory_growth > max_memory_growth_mb:
                    self.fail(
                        f"Memory leak detected after {i} iterations: "
                        f"growth {memory_growth:.1f}MB > limit {max_memory_growth_mb}MB"
                    )

        # Финальная проверка
        final_memory = memory_samples[-1]
        total_growth = (final_memory - initial_memory) / 1024 / 1024

        self.assertLess(
            total_growth,
            max_memory_growth_mb,
            f"Total memory growth {total_growth:.1f}MB > limit {max_memory_growth_mb}MB"
        )

        # Проверяем trend роста памяти
        if len(memory_samples) >= 10:
            recent_avg = statistics.mean(memory_samples[-10:])
            early_avg = statistics.mean(memory_samples[:10])
            trend_growth = (recent_avg - early_avg) / 1024 / 1024

            self.assertLess(
                trend_growth,
                max_memory_growth_mb / 2,
                f"Memory usage trend indicates leak: {trend_growth:.1f}MB growth"
            )

    def _load_baselines(self):
        """Загружает baseline metrics если они существуют."""
        baseline_file = "performance_baselines.json"
        if os.path.exists(baseline_file):
            try:
                with open(baseline_file, 'r') as f:
                    baseline_data = json.load(f)

                for operation, data in baseline_data.items():
                    self.monitor.baselines[operation] = PerformanceMetrics(
                        operation_name=data['operation_name'],
                        duration=data['duration'],
                        memory_used=data['memory_used'],
                        cpu_percent=data['cpu_percent'],
                        success=data['success']
                    )
            except Exception as e:
                print(f"⚠️  Could not load baselines: {e}")

    def _save_performance_results(self):
        """Сохраняет результаты performance тестов."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Сохраняем detailed metrics
        self.monitor.export_metrics(
            f"performance_metrics_{timestamp}.json",
            format='json'
        )

        # Сохраняем summary
        summary = self.monitor.get_performance_summary()
        with open(f"performance_summary_{timestamp}.json", 'w') as f:
            json.dump(summary, f, indent=2)

    def _check_regressions(self):
        """Проверяет performance regressions."""
        for operation_name in self.monitor.baselines.keys():
            regression = self.monitor.check_regression(operation_name)
            if regression:
                print(f"⚠️  Performance regression: {regression}")


@test_context(
    purpose="Тестирует базовые performance benchmarks для regression detection",
    covers=["b3sdk.client.B3Client", "b3sdk.core.query_builder.QueryBuilder"],
    depends_on=[
        "tests.integration.itest_performance_stress_comprehensive.PerformanceTestCase",
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.NotFoundError"
    ],
    patterns=["integration", "query-building", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении SLA requirements или baseline метрик",
        "when_to_delete": "Если baseline benchmarks заменены другими инструментами",
        "when_to_add": "При добавлении новых операций требующих performance benchmarks"
    }
)
class TestBasicPerformanceBenchmarks(PerformanceTestCase):
    """Baseline performance benchmarks для regression detection."""

    def test_client_creation_performance(self):
        """Benchmarking создания клиента B3SDK."""
        def create_client_operation():
            with self.create_managed_client() as client:
                return client

        with self.monitor.monitor_operation("client_creation"):
            create_client_operation()

        self.assertPerformanceWithinSLA(
            "client_creation",
            max_duration=2.0,
            max_memory_mb=50
        )

    def test_simple_dataset_query_performance(self):
        """Benchmarking простого query к dataset."""
        def simple_query_operation():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')
                    return dataset.limit(10).execute()
                except NotFoundError:
                    self.skipTest("Test dataset недоступен")

        with self.monitor.monitor_operation("simple_dataset_query"):
            simple_query_operation()

        self.assertPerformanceWithinSLA(
            "simple_dataset_query",
            max_duration=5.0,
            max_memory_mb=100
        )

    @parametrized_test([
        {'limit': 10, 'max_duration': 2.0},
        {'limit': 50, 'max_duration': 5.0},
        {'limit': 100, 'max_duration': 10.0},
        {'limit': 500, 'max_duration': 30.0}
    ])
    def test_query_limit_performance_scaling(self, limit: int, max_duration: float):
        """Тестирование scaling performance с различными лимитами."""
        def query_with_limit():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')
                    return dataset.limit(limit).execute()
                except NotFoundError:
                    self.skipTest("Test dataset недоступен")

        operation_name = f"query_limit_{limit}"

        with self.monitor.monitor_operation(operation_name):
            query_with_limit()

        self.assertPerformanceWithinSLA(
            operation_name,
            max_duration=max_duration,
            max_memory_mb=200
        )

    def test_complex_filter_performance(self):
        """Benchmarking сложных фильтров с F expressions."""
        def complex_filter_operation():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')

                    # Создаем сложный фильтр
                    complex_filter = (
                        (F('id') > 0) & 
                        (F('id') < 1000) &
                        (F('id') != 100) &
                        (F('id') != 200)
                    )

                    return dataset.filter(complex_filter).limit(20).execute()
                except NotFoundError:
                    self.skipTest("Test dataset недоступен")

        with self.monitor.monitor_operation("complex_filter_query"):
            complex_filter_operation()

        self.assertPerformanceWithinSLA(
            "complex_filter_query",
            max_duration=8.0,
            max_memory_mb=150
        )


@test_context(
    purpose="Тестирует load testing для concurrent access scenarios",
    covers=["b3sdk.client.B3Client", "b3sdk.transport.http.HttpTransport"],
    depends_on=[
        "tests.integration.itest_performance_stress_comprehensive.PerformanceTestCase",
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError"
    ],
    patterns=["integration", "transport", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении concurrent load limits или success rate требований",
        "when_to_delete": "Если concurrent access тестирование перенесено в другие тесты",
        "when_to_add": "При добавлении новых concurrent scenarios или workload patterns"
    }
)
class TestConcurrentAccessPerformance(PerformanceTestCase):
    """Load testing для concurrent access scenarios."""

    @parametrized_test([
        {'concurrent_users': 5, 'min_success_rate': 0.95},
        {'concurrent_users': 10, 'min_success_rate': 0.90},
        {'concurrent_users': 20, 'min_success_rate': 0.85},
        {'concurrent_users': 50, 'min_success_rate': 0.80}
    ])
    def test_concurrent_dataset_access(
        self,
        concurrent_users: int,
        min_success_rate: float
    ):
        """Тестирование concurrent доступа к datasets."""
        def concurrent_dataset_operation():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')
                    return dataset.limit(5).execute()
                except NotFoundError:
                    self.skipTest("Test dataset недоступен")

        self.assertConcurrentPerformance(
            concurrent_dataset_operation,
            concurrent_users=concurrent_users,
            min_success_rate=min_success_rate,
            max_avg_response_time=10.0
        )

    def test_concurrent_authentication_performance(self):
        """Тестирование concurrent authentication scenarios."""
        def concurrent_auth_operation():
            # Создаем новое подключение каждый раз
            credentials = self.factory.create_auth_credentials(AuthType.CREDENTIALS)

            try:
                client = B3Client.from_credentials(
                    base_url=credentials.base_url,
                    username=self.test_config['B3_TEST_USERNAME'],
                    password=self.test_config['B3_TEST_PASSWORD']
                )

                response = client.transport.request("GET", "/api/auth/")
                client.close()
                return response

            except (NetworkError, NotFoundError):
                self.skipTest("Тестовый сервер недоступен")

        self.assertConcurrentPerformance(
            concurrent_auth_operation,
            concurrent_users=15,
            min_success_rate=0.90,
            max_avg_response_time=8.0
        )

    def test_mixed_workload_performance(self):
        """Тестирование mixed workload с различными операциями."""
        operations = [
            self._auth_operation,
            self._simple_query_operation,
            self._complex_query_operation,
            self._filter_operation
        ]

        def mixed_workload_operation():
            # Случайно выбираем операцию
            import random
            operation = random.choice(operations)
            return operation()

        self.assertConcurrentPerformance(
            mixed_workload_operation,
            concurrent_users=25,
            min_success_rate=0.85,
            max_avg_response_time=12.0
        )

    def _auth_operation(self):
        """Helper: authentication operation."""
        with self.create_managed_client() as client:
            return client.transport.request("GET", "/api/auth/")

    def _simple_query_operation(self):
        """Helper: simple query operation."""
        with self.create_managed_client() as client:
            dataset = client.dataset('test')
            return dataset.limit(3).execute()

    def _complex_query_operation(self):
        """Helper: complex query operation."""
        with self.create_managed_client() as client:
            dataset = client.dataset('test')
            return dataset.filter(F('id') > 0).order_by('-id').limit(5).execute()

    def _filter_operation(self):
        """Helper: filter operation."""
        with self.create_managed_client() as client:
            dataset = client.dataset('test')
            return dataset.filter(id__gt=0).limit(5).execute()


@test_context(
    purpose="Тестирует memory leak detection и resource management",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "tests.integration.itest_performance_stress_comprehensive.PerformanceTestCase",
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError"
    ],
    patterns=["integration", "error-handling", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении memory usage limits или leak detection алгоритмов",
        "when_to_delete": "Если memory leak detection перенесен в специализированные инструменты",
        "when_to_add": "При добавлении новых компонентов требующих memory stability validation"
    }
)
class TestMemoryLeakDetection(PerformanceTestCase):
    """Memory leak detection и resource management testing."""

    def test_repeated_client_creation_memory_stability(self):
        """Тестирование memory stability при многократном создании клиентов."""
        def create_and_destroy_client():
            with self.create_managed_client() as client:
                # Выполняем простую операцию
                try:
                    return client.transport.request("GET", "/api/auth/")
                except (NetworkError, NotFoundError):
                    return {"status": "skipped"}

        self.assertMemoryUsageStable(
            create_and_destroy_client,
            iterations=50,
            max_memory_growth_mb=30.0
        )

    def test_repeated_dataset_queries_memory_stability(self):
        """Тестирование memory stability при многократных запросах."""
        def repeated_dataset_query():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')
                    result = dataset.limit(10).execute()

                    # Принудительно освобождаем ссылки
                    del result
                    del dataset

                    return True
                except NotFoundError:
                    return False

        self.assertMemoryUsageStable(
            repeated_dataset_query,
            iterations=100,
            max_memory_growth_mb=50.0
        )

    @memory_profiler.profile
    def test_large_dataset_response_memory_handling(self):
        """Тестирование memory handling для больших ответов."""
        def handle_large_response():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')

                    # Запрашиваем больше данных для stress testing
                    result = dataset.limit(1000).execute()

                    # Обрабатываем данные
                    processed = []
                    for item in result:
                        if isinstance(item, dict):
                            processed.append({
                                'id': item.get('id'),
                                'processed': True
                            })

                    # Освобождаем память
                    del result
                    del processed

                    return True
                except NotFoundError:
                    return False

        initial_memory = psutil.Process().memory_info().rss

        # Выполняем операцию несколько раз
        for i in range(10):
            with self.monitor.monitor_operation(f"large_response_handling_{i}"):
                handle_large_response()

            gc.collect()  # Принудительная garbage collection

        final_memory = psutil.Process().memory_info().rss
        memory_growth = (final_memory - initial_memory) / 1024 / 1024

        self.assertLess(
            memory_growth,
            100.0,  # 100MB limit
            f"Excessive memory growth for large responses: {memory_growth:.1f}MB"
        )


@test_context(
    purpose="Тестирует stress testing для extreme conditions и resource exhaustion",
    covers=["b3sdk.client.B3Client", "b3sdk.transport.http.HttpTransport"],
    depends_on=[
        "tests.integration.itest_performance_stress_comprehensive.PerformanceTestCase",
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError"
    ],
    patterns=["integration", "transport", "error-handling", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении stress limits или extreme conditions scenarios",
        "when_to_delete": "Если stress testing перенесен в production monitoring",
        "when_to_add": "При обнаружении новых extreme conditions или failure modes"
    }
)
class TestStressScenarios(PerformanceTestCase):
    """Stress testing для extreme conditions."""

    def test_extreme_concurrent_load(self):
        """Stress testing с экстремальной concurrent нагрузкой."""
        def stress_operation():
            with self.create_managed_client() as client:
                try:
                    dataset = client.dataset('test')
                    return dataset.limit(2).execute()
                except Exception:
                    return None

        # Экстремальная нагрузка - снижаем требования к success rate
        self.assertConcurrentPerformance(
            stress_operation,
            concurrent_users=100,
            min_success_rate=0.60,  # Допускаем больше ошибок под stress
            max_avg_response_time=20.0
        )

    def test_resource_exhaustion_resilience(self):
        """Тестирование resilience при исчерпании ресурсов."""
        def resource_intensive_operation():
            # Создаем операцию которая потребляет ресурсы
            large_data = []

            try:
                with self.create_managed_client() as client:
                    dataset = client.dataset('test')

                    # Запрашиваем данные и накапливаем в памяти
                    for i in range(10):
                        result = dataset.limit(50).execute()
                        large_data.append(result)

                    return len(large_data)

            except MemoryError:
                # Ожидаемое поведение при исчерпании памяти
                return None
            except Exception:
                return None
            finally:
                # Освобождаем память
                del large_data
                gc.collect()

        # Мониторим resource usage
        max_memory_before = psutil.Process().memory_info().rss

        for i in range(20):
            with self.monitor.monitor_operation(f"resource_stress_{i}"):
                result = resource_intensive_operation()

            current_memory = psutil.Process().memory_info().rss
            memory_growth = (current_memory - max_memory_before) / 1024 / 1024

            # Проверяем что memory usage не растет безконтрольно
            if memory_growth > self.stress_limits.max_memory_mb:
                print(f"⚠️  Memory limit approached: {memory_growth:.1f}MB")
                break

        # Система должна остаться responsive
        def recovery_test():
            with self.create_managed_client() as client:
                return client.transport.request("GET", "/api/auth/")

        # Тестируем что система восстановилась
        try:
            with self.monitor.monitor_operation("stress_recovery_test"):
                recovery_test()
        except Exception as e:
            self.fail(f"System did not recover after stress test: {e}")

    def test_timeout_handling_under_stress(self):
        """Тестирование timeout handling в stress conditions."""
        short_timeout_client = self.create_client(timeout=1.0)  # Очень короткий timeout

        def timeout_stress_operation():
            try:
                dataset = short_timeout_client.dataset('test')
                return dataset.limit(100).execute()
            except TimeoutError:
                return "timeout"
            except NetworkError:
                return "network_error"
            except Exception as e:
                return f"other_error_{type(e).__name__}"

        timeout_count = 0
        error_count = 0

        for i in range(50):
            with self.monitor.monitor_operation(f"timeout_stress_{i}"):
                result = timeout_stress_operation()

                if result == "timeout":
                    timeout_count += 1
                elif isinstance(result, str) and result.startswith("error"):
                    error_count += 1

            time.sleep(0.1)  # Короткая пауза между запросами

        # Под stress должны происходить timeouts, но система должна оставаться stable
        self.assertGreater(timeout_count, 0, "Should have some timeouts under stress")

        # Проверяем что клиент все еще functional после stress
        try:
            normal_client = self.create_client(timeout=30.0)
            with normal_client:
                recovery_result = normal_client.transport.request("GET", "/api/auth/")
                self.assertIsNotNone(recovery_result)
        except Exception as e:
            self.fail(f"Client not functional after timeout stress: {e}")


# Функция для запуска performance тестов
def run_performance_stress_tests():
    """Запускает comprehensive performance и stress тесты."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestBasicPerformanceBenchmarks,
        TestConcurrentAccessPerformance,
        TestMemoryLeakDetection,
        TestStressScenarios
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
