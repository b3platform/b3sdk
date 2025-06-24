"""
Тесты для UC-003: Реактивная интеграция через декораторы событий.
Покрывает event-driven интеграцию с использованием RabbitMQ/Celery и декораторов.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock, call
from tests import test_context
from typing import Dict, Any, List, Callable, Optional
import json
from datetime import datetime
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import asyncio
import sys
import os


# Временные заглушки для отсутствующих фабрик
class EventDataFactory:
    @staticmethod
    def create(**kwargs):
        return {
            'id': kwargs.get('id', 1),
            'name': kwargs.get('name', 'Test Event'),
            'timestamp': kwargs.get('timestamp', datetime.now()),
            **kwargs
        }

class ContactFactory:
    @staticmethod
    def create(**kwargs):
        return {
            'id': kwargs.get('id', 1),
            'name': kwargs.get('name', 'Test Contact'),
            'email': kwargs.get('email', 'test@example.com'),
            **kwargs
        }

class TerritoryFactory:
    @staticmethod
    def create(**kwargs):
        return {
            'id': kwargs.get('id', 1),
            'name': kwargs.get('name', 'Test Territory'),
            'code': kwargs.get('code', 'TEST'),
            **kwargs
        }

class MockTransportFactory:
    @staticmethod
    def create(**kwargs):
        mock = Mock()
        mock.request.return_value = {'json': {'success': True}}
        return mock


class MockEventBus:
    """Mock объект для Event Bus."""
    
    def __init__(self):
        self.handlers: Dict[str, Dict[str, List[Callable]]] = {
            'create': {},
            'update': {},
            'delete': {},
            'init': {}
        }
        self.dispatched_events: List[Dict[str, Any]] = []
        self.is_listening = False
        self._stop_listening = False
    
    def register_handler(self, event_type: str, dataset_code: Optional[str], handler: Callable) -> None:
        """Регистрация обработчика события."""
        if event_type not in self.handlers:
            self.handlers[event_type] = {}
        
        key = dataset_code or '*'  # '*' для глобальных обработчиков
        if key not in self.handlers[event_type]:
            self.handlers[event_type][key] = []
        
        self.handlers[event_type][key].append(handler)
    
    def get_handlers(self, event_type: str, dataset_code: Optional[str] = None) -> List[Callable]:
        """Получение обработчиков для события."""
        handlers = []
        
        if event_type in self.handlers:
            # Специфичные обработчики для dataset
            if dataset_code and dataset_code in self.handlers[event_type]:
                handlers.extend(self.handlers[event_type][dataset_code])
            
            # Глобальные обработчики
            if '*' in self.handlers[event_type]:
                handlers.extend(self.handlers[event_type]['*'])
        
        return handlers
    
    def dispatch(self, event_type: str, dataset_code: str, *args, **kwargs) -> List[Any]:
        """Диспетчеризация события."""
        event_data = {
            'type': event_type,
            'dataset_code': dataset_code,
            'args': args,
            'kwargs': kwargs,
            'timestamp': datetime.now().isoformat()
        }
        self.dispatched_events.append(event_data)
        
        handlers = self.get_handlers(event_type, dataset_code)
        results = []
        
        for handler in handlers:
            try:
                if event_type == 'init':
                    result = handler()
                elif event_type in ['create', 'delete']:
                    result = handler(args[0])
                elif event_type == 'update':
                    result = handler(args[0], args[1])  # new_data, old_data
                else:
                    result = handler(*args, **kwargs)
                
                results.append(result)
            except Exception as e:
                # В реальной системе здесь был бы retry механизм
                results.append(f"Error: {str(e)}")
        
        return results
    
    def listen(self, timeout: float = 5.0) -> None:
        """Имитация прослушивания событий."""
        self.is_listening = True
        start_time = time.time()
        
        while self.is_listening and not self._stop_listening:
            if time.time() - start_time > timeout:
                break
            time.sleep(0.1)
    
    def stop_listening(self) -> None:
        """Остановка прослушивания."""
        self._stop_listening = True
        self.is_listening = False


class MockRabbitMQPublisher:
    """Mock объект для публикации в RabbitMQ."""
    
    def __init__(self):
        self.published_messages: List[Dict[str, Any]] = []
        self.is_connected = True
    
    def publish(self, routing_key: str, message: Dict[str, Any]) -> None:
        """Публикация сообщения."""
        if not self.is_connected:
            raise ConnectionError("RabbitMQ connection lost")
        
        self.published_messages.append({
            'routing_key': routing_key,
            'message': message,
            'timestamp': datetime.now().isoformat()
        })
    
    def connect(self) -> None:
        """Подключение к RabbitMQ."""
        self.is_connected = True
    
    def disconnect(self) -> None:
        """Отключение от RabbitMQ."""
        self.is_connected = False


class MockCeleryWorker:
    """Mock объект для Celery Worker."""
    
    def __init__(self):
        self.executed_tasks: List[Dict[str, Any]] = []
        self.task_results: Dict[str, Any] = {}
        self.retry_count: Dict[str, int] = {}
    
    def execute_task(self, task_name: str, args: List[Any], kwargs: Dict[str, Any]) -> str:
        """Выполнение задачи."""
        task_id = f"task_{len(self.executed_tasks) + 1}"
        
        task_info = {
            'task_id': task_id,
            'task_name': task_name,
            'args': args,
            'kwargs': kwargs,
            'timestamp': datetime.now().isoformat()
        }
        self.executed_tasks.append(task_info)
        
        # Имитация выполнения
        try:
            if task_name == 'failing_task':
                retry_key = f"{task_name}_{args}_{kwargs}"
                self.retry_count[retry_key] = self.retry_count.get(retry_key, 0) + 1
                
                if self.retry_count[retry_key] < 3:
                    raise Exception("Temporary error")
                else:
                    result = "success_after_retries"
            else:
                result = f"success_{task_id}"
            
            self.task_results[task_id] = {'status': 'SUCCESS', 'result': result}
            
        except Exception as e:
            self.task_results[task_id] = {'status': 'FAILURE', 'error': str(e)}
        
        return task_id


# Глобальные объекты для декораторов
_event_bus = MockEventBus()
_rabbitmq = MockRabbitMQPublisher()
_celery_worker = MockCeleryWorker()


def on_create(dataset_code: Optional[str] = None):
    """Декоратор для обработки событий создания."""
    def decorator(func: Callable) -> Callable:
        _event_bus.register_handler('create', dataset_code, func)
        return func
    return decorator


def on_update(dataset_code: Optional[str] = None):
    """Декоратор для обработки событий обновления."""
    def decorator(func: Callable) -> Callable:
        _event_bus.register_handler('update', dataset_code, func)
        return func
    return decorator


def on_delete(dataset_code: Optional[str] = None):
    """Декоратор для обработки событий удаления."""
    def decorator(func: Callable) -> Callable:
        _event_bus.register_handler('delete', dataset_code, func)
        return func
    return decorator


def on_init(func: Callable) -> Callable:
    """Декоратор для обработки события инициализации."""
    _event_bus.register_handler('init', None, func)
    return func


def retry_on_failure(max_retries: int = 3, backoff_factor: float = 2):
    """Декоратор для retry логики."""
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            # В реальной системе здесь была бы реализация через Celery retry
            return func(*args, **kwargs)
        
        wrapper._max_retries = max_retries
        wrapper._backoff_factor = backoff_factor
        return wrapper
    return decorator


class MockExternalAPI:
    """Mock объект для внешнего API."""
    
    def __init__(self):
        self.created_items: List[Dict[str, Any]] = []
        self.updated_items: List[Dict[str, Any]] = []
        self.deleted_items: List[str] = []
        self.should_fail = False
        self.fail_count = 0
        self.max_failures = 0
    
    def create_item(self, data: Dict[str, Any]) -> str:
        """Создание элемента во внешней системе."""
        if self.should_fail and self.fail_count < self.max_failures:
            self.fail_count += 1
            raise APIError("External API error")
        
        external_id = f"EXT-{len(self.created_items) + 1:04d}"
        item = {**data, 'external_id': external_id}
        self.created_items.append(item)
        return external_id
    
    def update_item(self, external_id: str, changes: Dict[str, Any]) -> None:
        """Обновление элемента во внешней системе."""
        if self.should_fail and self.fail_count < self.max_failures:
            self.fail_count += 1
            raise APIError("External API error")
        
        self.updated_items.append({
            'external_id': external_id,
            'changes': changes,
            'timestamp': datetime.now().isoformat()
        })
    
    def delete_item(self, external_id: str) -> None:
        """Удаление элемента во внешней системе."""
        if self.should_fail and self.fail_count < self.max_failures:
            self.fail_count += 1
            raise APIError("External API error")
        
        self.deleted_items.append(external_id)
    
    def get_all_items(self) -> List[Dict[str, Any]]:
        """Получение всех элементов для синхронизации."""
        return [
            {'id': f'sync_{i}', 'name': f'Synced Item {i}', 'type': 'sync'}
            for i in range(5)
        ]
    
    def set_failure_mode(self, should_fail: bool, max_failures: int = 1) -> None:
        """Настройка режима ошибок для тестирования."""
        self.should_fail = should_fail
        self.max_failures = max_failures
        self.fail_count = 0


class APIError(Exception):
    """Исключение для ошибок внешнего API."""
    pass


class TemporaryError(APIError):
    """Временная ошибка API."""
    pass


class PermanentError(APIError):
    """Постоянная ошибка API."""
    pass


class MockB3ClientForEvents:
    """Mock клиента B3SDK для событий."""
    
    def __init__(self):
        self.transport = MockTransportFactory()
        self.event_bus = _event_bus
        self.rabbitmq = _rabbitmq
        self.transitions_called: List[Dict[str, Any]] = []
        self.logs_created: List[Dict[str, Any]] = []
        self.alerts_created: List[Dict[str, Any]] = []
        self.bulk_creates: List[Dict[str, Any]] = []
        self._datasets: Dict[str, MockDatasetForEvents] = {}
    
    def dataset(self, dataset_code: str):
        """Получение dataset репозитория."""
        if dataset_code not in self._datasets:
            self._datasets[dataset_code] = MockDatasetForEvents(dataset_code, self)
        return self._datasets[dataset_code]
    
    def run_transition(self, dataset_code: str, obj_id: int, transition: str, comment: str = "") -> None:
        """Запуск перехода статуса."""
        self.transitions_called.append({
            'dataset_code': dataset_code,
            'obj_id': obj_id,
            'transition': transition,
            'comment': comment,
            'timestamp': datetime.now().isoformat()
        })
    
    def create_log_entry(self, log_data: Dict[str, Any]) -> None:
        """Создание записи в логе."""
        self.logs_created.append({
            **log_data,
            'timestamp': datetime.now().isoformat()
        })
    
    def create_alert(self, alert_data: Dict[str, Any]) -> None:
        """Создание алерта."""
        self.alerts_created.append({
            **alert_data,
            'timestamp': datetime.now().isoformat()
        })
    
    def bulk_create(self, dataset_code: str, items: List[Dict[str, Any]]) -> None:
        """Массовое создание объектов."""
        self.bulk_creates.append({
            'dataset_code': dataset_code,
            'items': items,
            'count': len(items),
            'timestamp': datetime.now().isoformat()
        })
    
    def listen(self, timeout: float = 5.0) -> None:
        """Прослушивание событий."""
        self.event_bus.listen(timeout)


class MockDatasetForEvents:
    """Mock dataset репозитория для событий."""
    
    def __init__(self, dataset_code: str, client):
        self.dataset_code = dataset_code
        self.client = client
        self.updates_called: List[Dict[str, Any]] = []
    
    def update(self, obj_id: int, data: Dict[str, Any]) -> Dict[str, Any]:
        """Обновление объекта."""
        update_record = {
            'obj_id': obj_id,
            'data': data,
            'timestamp': datetime.now().isoformat()
        }
        self.updates_called.append(update_record)
        
        return {'id': obj_id, **data}


@test_context(
    purpose="Тестирует декораторы событий (@on_create, @on_update, @on_delete, @on_init) для реактивной интеграции",
    covers=["tests.scenarios.test_events.on_create", "tests.scenarios.test_events.on_update", "tests.scenarios.test_events.on_delete", "tests.scenarios.test_events.on_init"],
    depends_on=[
        "unittest.TestCase",
        "tests.scenarios.test_events.MockEventBus",
        "tests.scenarios.test_events.MockB3ClientForEvents",
        "tests.scenarios.test_events.MockExternalAPI"
    ],
    patterns=["unit", "events", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении декораторов событий или механизма регистрации обработчиков",
        "when_to_delete": "Если декораторы событий заменены другой архитектурой",
        "when_to_add": "При добавлении новых типов декораторов событий",
        "common_failures": "Изменение сигнатуры декораторов или логики регистрации"
    }
)
class TestEventDecorators(unittest.TestCase):
    """Тесты декораторов событий."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        # Очистка глобального состояния
        _event_bus.handlers = {
            'create': {},
            'update': {},
            'delete': {},
            'init': {}
        }
        _event_bus.dispatched_events = []
        self.client = MockB3ClientForEvents()
        self.external_api = MockExternalAPI()
    
    def test_decorator_registration(self):
        """Тест регистрации обработчиков через декораторы."""
        @on_create("test_dataset")
        def handler(data):
            return data["id"]
        
        handlers = _event_bus.get_handlers("create", "test_dataset")
        self.assertIn(handler, handlers)
        self.assertEqual(len(handlers), 1)
    
    def test_global_decorator_registration(self):
        """Тест регистрации глобальных обработчиков."""
        @on_create()  # Без указания dataset
        def global_handler(data):
            return f"global_{data['id']}"
        
        handlers = _event_bus.get_handlers("create", "any_dataset")
        self.assertIn(global_handler, handlers)
    
    def test_multiple_decorators_same_event(self):
        """Тест регистрации нескольких обработчиков для одного события."""
        @on_create("test_dataset")
        def handler1(data):
            return "handler1"
        
        @on_create("test_dataset")
        def handler2(data):
            return "handler2"
        
        handlers = _event_bus.get_handlers("create", "test_dataset")
        self.assertEqual(len(handlers), 2)
        self.assertIn(handler1, handlers)
        self.assertIn(handler2, handlers)
    
    def test_init_decorator(self):
        """Тест декоратора инициализации."""
        init_called = False
        
        @on_init
        def setup_integration():
            nonlocal init_called
            init_called = True
            return "initialized"
        
        results = _event_bus.dispatch("init", "")
        
        self.assertTrue(init_called)
        self.assertIn("initialized", results)


@test_context(
    purpose="Тестирует логику обработчиков событий создания, обновления и условной обработки",
    covers=["tests.scenarios.test_events.MockEventBus"],
    depends_on=[
        "unittest.TestCase",
        "tests.scenarios.test_events.MockEventBus",
        "tests.scenarios.test_events.MockB3ClientForEvents",
        "tests.scenarios.test_events.MockExternalAPI",
        "datetime.datetime"
    ],
    patterns=["unit", "events", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении логики обработки событий или структуры данных событий",
        "when_to_delete": "Если логика обработчиков перенесена в другие компоненты",
        "when_to_add": "При добавлении новых типов обработчиков или событий",
        "edge_cases": "Обработка событий с пустыми данными, конфликтующие изменения"
    }
)
class TestEventHandlerLogic(unittest.TestCase):
    """Тесты логики обработчиков событий."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        # Очистка глобального состояния
        _event_bus.handlers = {
            'create': {},
            'update': {},
            'delete': {},
            'init': {}
        }
        _event_bus.dispatched_events = []
        self.client = MockB3ClientForEvents()
        self.external_api = MockExternalAPI()
    
    def test_create_event_handler(self):
        """Тест обработчика события создания."""
        # Сохраняем ссылки на объекты для использования в handler
        external_api = self.external_api
        client = self.client
        
        @on_create("external_items")
        def handle_new_item(item_data):
            # Создание во внешней системе
            external_id = external_api.create_item({
                "name": item_data["name"],
                "description": item_data.get("description", ""),
                "metadata": item_data.get("attrs_vals", {})
            })
            
            # Обновление с external_id
            client.dataset("external_items").update(
                item_data["id"],
                {"external_id": external_id}
            )
            
            # Переход в статус синхронизирован
            client.run_transition(
                "external_items",
                item_data["id"],
                "sync_complete"
            )
            
            return external_id
        
        # Симуляция события создания
        test_item = {
            'id': 123,
            'name': 'Test Item',
            'description': 'Test Description',
            'attrs_vals': {'custom_field': 'value'}
        }
        
        results = _event_bus.dispatch("create", "external_items", test_item)
        
        # Проверки
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].startswith("EXT-"))
        
        # Проверка вызова внешнего API
        self.assertEqual(len(self.external_api.created_items), 1)
        created_item = self.external_api.created_items[0]
        self.assertEqual(created_item['name'], 'Test Item')
        self.assertEqual(created_item['description'], 'Test Description')
        
        # Проверка обновления объекта
        dataset = self.client.dataset("external_items")
        self.assertEqual(len(dataset.updates_called), 1)
        update = dataset.updates_called[0]
        self.assertEqual(update['obj_id'], 123)
        self.assertIn('external_id', update['data'])
        
        # Проверка перехода статуса
        self.assertEqual(len(self.client.transitions_called), 1)
        transition = self.client.transitions_called[0]
        self.assertEqual(transition['dataset_code'], 'external_items')
        self.assertEqual(transition['obj_id'], 123)
        self.assertEqual(transition['transition'], 'sync_complete')
    
    def test_update_event_handler(self):
        """Тест обработчика события обновления."""
        @on_update("external_items")
        def handle_item_update(new_data, old_data):
            # Определение измененных полей
            changes = {}
            for field in ["name", "description", "status"]:
                if new_data.get(field) != old_data.get(field):
                    changes[field] = new_data[field]
            
            if changes and new_data.get("external_id"):
                self.external_api.update_item(
                    new_data["external_id"],
                    changes
                )
            
            # Логирование изменений
            self.client.create_log_entry({
                "item_id": new_data["id"],
                "changes": changes,
                "synced_at": datetime.now().isoformat()
            })
            
            return changes
        
        # Симуляция события обновления
        old_item = {
            'id': 123,
            'name': 'Old Name',
            'description': 'Old Description',
            'external_id': 'EXT-0001'
        }
        
        new_item = {
            'id': 123,
            'name': 'New Name',
            'description': 'Old Description',  # Не изменилось
            'external_id': 'EXT-0001'
        }
        
        results = _event_bus.dispatch("update", "external_items", new_item, old_item)
        
        # Проверки
        self.assertEqual(len(results), 1)
        changes = results[0]
        self.assertEqual(changes['name'], 'New Name')
        self.assertNotIn('description', changes)  # Не изменилось
        
        # Проверка обновления во внешней системе
        self.assertEqual(len(self.external_api.updated_items), 1)
        update = self.external_api.updated_items[0]
        self.assertEqual(update['external_id'], 'EXT-0001')
        self.assertEqual(update['changes']['name'], 'New Name')
        
        # Проверка логирования
        self.assertEqual(len(self.client.logs_created), 1)
        log = self.client.logs_created[0]
        self.assertEqual(log['item_id'], 123)
        self.assertEqual(log['changes']['name'], 'New Name')
    
    def test_conditional_event_processing(self):
        """Тест условной обработки событий."""
        @on_update("orders")
        def handle_important_orders(new_data, old_data):
            # Обработка только важных заказов
            if new_data.get("priority") != "high":
                return "skipped"  # Пропускаем обычные заказы
            
            if new_data["status"] != old_data["status"]:
                # Имитация уведомления менеджеров
                return f"notified_managers_about_status_change_{new_data['status']}"
            
            return "no_changes"
        
        # Тест обычного заказа (должен быть пропущен)
        normal_old = {'id': 1, 'priority': 'normal', 'status': 'new'}
        normal_new = {'id': 1, 'priority': 'normal', 'status': 'processing'}
        
        results = _event_bus.dispatch("update", "orders", normal_new, normal_old)
        self.assertEqual(results[0], "skipped")
        
        # Тест важного заказа с изменением статуса
        important_old = {'id': 2, 'priority': 'high', 'status': 'new'}
        important_new = {'id': 2, 'priority': 'high', 'status': 'urgent'}
        
        results = _event_bus.dispatch("update", "orders", important_new, important_old)
        self.assertEqual(results[0], "notified_managers_about_status_change_urgent")


@test_context(
    purpose="Тестирует обработку ошибок в событиях и механизмы retry для внешних API",
    covers=["tests.scenarios.test_events.retry_on_failure"],
    depends_on=[
        "unittest.TestCase",
        "tests.scenarios.test_events.MockEventBus",
        "tests.scenarios.test_events.MockB3ClientForEvents",
        "tests.scenarios.test_events.MockExternalAPI",
        "tests.scenarios.test_events.APIError",
        "tests.scenarios.test_events.retry_on_failure"
    ],
    patterns=["unit", "events", "error-handling", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении стратегии обработки ошибок или retry логики",
        "when_to_delete": "Если обработка ошибок перенесена на уровень транспорта",
        "when_to_add": "При добавлении новых типов ошибок или retry стратегий",
        "common_failures": "Изменение типов исключений или retry параметров"
    }
)
class TestErrorHandlingInEvents(unittest.TestCase):
    """Тесты обработки ошибок в событиях."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        # Очистка глобального состояния
        _event_bus.handlers = {
            'create': {},
            'update': {},
            'delete': {},
            'init': {}
        }
        _event_bus.dispatched_events = []
        self.client = MockB3ClientForEvents()
        self.external_api = MockExternalAPI()
    
    def test_external_api_error_handling(self):
        """Тест обработки ошибок внешнего API."""
        @on_create("critical_items")
        def handle_critical_item(item_data):
            try:
                result = self.external_api.create_item(item_data)
                return result
            except APIError as e:
                # Переход в статус ошибки
                self.client.run_transition(
                    "critical_items",
                    item_data["id"],
                    "sync_error",
                    comment=str(e)
                )
                
                # Создание алерта
                self.client.create_alert({
                    "severity": "critical",
                    "message": f"Failed to sync item {item_data['id']}: {e}"
                })
                
                raise  # Повторный выброс для retry
        
        # Настройка API на сбой
        self.external_api.set_failure_mode(True, 1)
        
        test_item = {'id': 456, 'name': 'Critical Item'}
        
        # Выполнение обработчика
        results = _event_bus.dispatch("create", "critical_items", test_item)
        
        # Проверка обработки ошибки
        self.assertTrue(results[0].startswith("Error:"))
        
        # Проверка перехода в статус ошибки
        self.assertEqual(len(self.client.transitions_called), 1)
        transition = self.client.transitions_called[0]
        self.assertEqual(transition['transition'], 'sync_error')
        self.assertIn('External API error', transition['comment'])
        
        # Проверка создания алерта
        self.assertEqual(len(self.client.alerts_created), 1)
        alert = self.client.alerts_created[0]
        self.assertEqual(alert['severity'], 'critical')
        self.assertIn('Failed to sync item 456', alert['message'])
    
    def test_retry_decorator_simulation(self):
        """Тест имитации retry декоратора."""
        call_count = 0
        
        @on_update("test_dataset")
        @retry_on_failure(max_retries=3)
        def failing_handler(new, old):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Temporary error")
            return "success"
        
        # Имитация множественных вызовов (как retry)
        for i in range(3):
            try:
                results = _event_bus.dispatch("update", "test_dataset", {}, {})
                if "success" in str(results):
                    break
            except:
                continue
        
        self.assertEqual(call_count, 3)
        self.assertIn("success", str(results))


@test_context(
    purpose="Тестирует интеграционные сценарии событий: синхронизацию, batch обработку и lifecycle",
    covers=["tests.scenarios.test_events.MockEventBus", "tests.scenarios.test_events.MockB3ClientForEvents"],
    depends_on=[
        "unittest.TestCase",
        "tests.scenarios.test_events.MockEventBus",
        "tests.scenarios.test_events.MockB3ClientForEvents",
        "tests.scenarios.test_events.MockExternalAPI",
        "concurrent.futures.ThreadPoolExecutor",
        "threading",
        "time"
    ],
    patterns=["integration", "events", "bulk-operations", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении интеграционных сценариев или добавлении новых workflow",
        "when_to_delete": "Если интеграционная архитектура кардинально изменилась",
        "when_to_add": "При появлении новых интеграционных паттернов или внешних систем",
        "performance_notes": "Проверка производительности batch обработки и таймаутов listener"
    }
)
class TestEventIntegrationScenarios(unittest.TestCase):
    """Тесты интеграционных сценариев событий."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        # Очистка глобального состояния
        _event_bus.handlers = {
            'create': {},
            'update': {},
            'delete': {},
            'init': {}
        }
        _event_bus.dispatched_events = []
        self.client = MockB3ClientForEvents()
        self.external_api = MockExternalAPI()
    
    def test_full_sync_workflow(self):
        """Тест полного рабочего процесса синхронизации."""
        # Регистрация обработчиков
        @on_init
        def setup_initial_sync():
            existing_data = self.external_api.get_all_items()
            self.client.bulk_create("sync_items", existing_data)
            return f"synced_{len(existing_data)}_items"
        
        @on_create("sync_items")
        def sync_new_item(data):
            ext_id = self.external_api.create_item(data)
            self.client.dataset("sync_items").update(
                data["id"],
                {"external_id": ext_id, "sync_status": "completed"}
            )
            return ext_id
        
        @on_update("sync_items")
        def sync_item_changes(new_data, old_data):
            if new_data.get("external_id") and new_data["name"] != old_data["name"]:
                self.external_api.update_item(
                    new_data["external_id"],
                    {"name": new_data["name"]}
                )
            return "updated"
        
        # 1. Инициализация
        init_results = _event_bus.dispatch("init", "")
        self.assertIn("synced_5_items", init_results[0])
        self.assertEqual(len(self.client.bulk_creates), 1)
        self.assertEqual(self.client.bulk_creates[0]['count'], 5)
        
        # 2. Создание нового элемента
        new_item = {"id": 100, "name": "New Test Item", "type": "test"}
        create_results = _event_bus.dispatch("create", "sync_items", new_item)
        
        self.assertTrue(create_results[0].startswith("EXT-"))
        self.assertEqual(len(self.external_api.created_items), 1)
        
        # Проверка обновления статуса
        dataset = self.client.dataset("sync_items")
        self.assertEqual(len(dataset.updates_called), 1)
        update = dataset.updates_called[0]
        self.assertEqual(update['data']['sync_status'], 'completed')
        
        # 3. Обновление элемента
        old_item = {"id": 100, "name": "New Test Item", "external_id": "EXT-0001"}
        updated_item = {"id": 100, "name": "Updated Item", "external_id": "EXT-0001"}
        
        update_results = _event_bus.dispatch("update", "sync_items", updated_item, old_item)
        
        self.assertEqual(update_results[0], "updated")
        self.assertEqual(len(self.external_api.updated_items), 1)
        
        external_update = self.external_api.updated_items[0]
        self.assertEqual(external_update['external_id'], 'EXT-0001')
        self.assertEqual(external_update['changes']['name'], 'Updated Item')
    
    def test_batch_event_processing(self):
        """Тест пакетной обработки событий."""
        processed_batches = []
        
        @on_create("products")  # Имитация batch decorator через обычный
        def handle_product_batch(product_data):
            # В реальной системе это была бы batch обработка
            if not hasattr(handle_product_batch, 'batch'):
                handle_product_batch.batch = []
            
            handle_product_batch.batch.append(product_data)
            
            # Обработка batch при достижении размера 3
            if len(handle_product_batch.batch) >= 3:
                batch = handle_product_batch.batch.copy()
                handle_product_batch.batch = []
                
                # Массовое создание во внешней системе
                external_ids = []
                for item in batch:
                    ext_id = self.external_api.create_item(item)
                    external_ids.append(ext_id)
                
                processed_batches.append({
                    'batch_size': len(batch),
                    'external_ids': external_ids
                })
                
                return f"batch_processed_{len(batch)}_items"
            
            return "added_to_batch"
        
        # Создание 5 продуктов
        products = [
            {"id": i, "name": f"Product {i}", "type": "product"}
            for i in range(1, 6)
        ]
        
        results = []
        for product in products:
            result = _event_bus.dispatch("create", "products", product)
            results.extend(result)
        
        # Проверка пакетной обработки
        batch_results = [r for r in results if "batch_processed" in str(r)]
        self.assertEqual(len(batch_results), 1)
        self.assertIn("batch_processed_3_items", batch_results[0])
        
        # Проверка создания во внешней системе
        self.assertEqual(len(self.external_api.created_items), 3)
    
    def test_event_listener_lifecycle(self):
        """Тест жизненного цикла слушателя событий."""
        listener_started = False
        
        @on_init
        def start_listener():
            nonlocal listener_started
            listener_started = True
            return "listener_started"
        
        # Инициализация
        _event_bus.dispatch("init", "")
        self.assertTrue(listener_started)
        
        # Запуск прослушивания с таймаутом
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(self.client.listen, 1.0)  # 1 секунда таймаут
            
            # Отправка события во время прослушивания
            time.sleep(0.1)
            _event_bus.dispatch("create", "test", {"id": 1})
            
            # Ожидание завершения
            future.result()
        
        # Проверка, что события были обработаны
        self.assertTrue(len(_event_bus.dispatched_events) > 0)


if __name__ == '__main__':
    unittest.main()