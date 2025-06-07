"""
Тесты для UC-004: Высокопроизводительные массовые операции.
Покрывает bulk операции с контролем памяти, прогрессом и обработкой ошибок.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List, Generator, Optional, Callable
import json
import time
import threading
from datetime import datetime
import io
import csv
import concurrent.futures
import sys
import os


from test_factories import (
    BulkOperationDataFactory, TerritoryFactory, ProductFactory,
    create_test_bulk_result, MockTransportFactory,
    create_test_dataset_items
)


class MockProgressMonitor:
    """Mock объект для отслеживания прогресса."""
    
    def __init__(self):
        self.progress_calls: List[Dict[str, Any]] = []
        self.checkpoint_calls: List[Dict[str, Any]] = []
        self.current_progress = 0
        self.total_items = 0
    
    def update_progress(self, done: int, total: int, callback: Optional[Callable] = None) -> None:
        """Обновление прогресса."""
        self.current_progress = done
        self.total_items = total
        
        progress_info = {
            'done': done,
            'total': total,
            'percentage': (done / total * 100) if total > 0 else 0,
            'timestamp': datetime.now().isoformat()
        }
        self.progress_calls.append(progress_info)
        
        if callback:
            callback(done, total)
    
    def save_checkpoint(self, batch_num: int, total_processed: int, callback: Optional[Callable] = None) -> None:
        """Сохранение checkpoint."""
        checkpoint_info = {
            'batch_num': batch_num,
            'total_processed': total_processed,
            'timestamp': datetime.now().isoformat()
        }
        self.checkpoint_calls.append(checkpoint_info)
        
        if callback:
            callback(batch_num, total_processed)


class MockBatchStrategy:
    """Mock объект для стратегий батчинга."""
    
    def __init__(self, batch_size: int = 100):
        self.batch_size = batch_size
        self.created_batches: List[List[Dict[str, Any]]] = []
    
    def split_into_batches(self, items: List[Dict[str, Any]]) -> Generator[List[Dict[str, Any]], None, None]:
        """Разделение на батчи."""
        for i in range(0, len(items), self.batch_size):
            batch = items[i:i + self.batch_size]
            self.created_batches.append(batch)
            yield batch
    
    def get_batch_count(self, total_items: int) -> int:
        """Получение количества батчей."""
        return (total_items + self.batch_size - 1) // self.batch_size


class MockBulkProcessor:
    """Mock объект для массовых операций."""
    
    def __init__(self, dataset_code: str, transport):
        self.dataset_code = dataset_code
        self.transport = transport
        self.batch_strategy = MockBatchStrategy()
        self.progress_monitor = MockProgressMonitor()
        self.parallel_enabled = False
        self.max_workers = 1
        self.rate_limit = None
        self.processed_batches: List[Dict[str, Any]] = []
        self.memory_usage: List[int] = []  # Имитация отслеживания памяти
    
    def bulk_create(
        self,
        items: List[Dict[str, Any]],
        batch_size: int = 100,
        parallel: bool = False,
        max_workers: int = 4,
        rate_limit: Optional[int] = None,
        progress_callback: Optional[Callable] = None,
        fail_fast: bool = True,
        transactional: bool = False
    ) -> Dict[str, Any]:
        """Массовое создание объектов."""
        
        self.batch_strategy.batch_size = batch_size
        self.parallel_enabled = parallel
        self.max_workers = max_workers
        self.rate_limit = rate_limit
        
        start_time = time.time()
        total_items = len(items)
        success_count = 0
        error_count = 0
        errors = []
        created_ids = []
        
        # Разделение на батчи
        batches = list(self.batch_strategy.split_into_batches(items))
        
        if parallel and max_workers > 1:
            # Параллельная обработка
            success_count, error_count, errors, created_ids = self._process_batches_parallel(
                batches, transactional, fail_fast, progress_callback
            )
        else:
            # Последовательная обработка
            success_count, error_count, errors, created_ids = self._process_batches_sequential(
                batches, transactional, fail_fast, progress_callback
            )
        
        duration = time.time() - start_time
        items_per_second = total_items / duration if duration > 0 else 0
        
        return {
            'total': total_items,
            'success_count': success_count,
            'error_count': error_count,
            'duration_seconds': round(duration, 2),
            'items_per_second': round(items_per_second, 1),
            'created_ids': created_ids,
            'errors': errors
        }
    
    def _process_batches_sequential(
        self,
        batches: List[List[Dict[str, Any]]],
        transactional: bool,
        fail_fast: bool,
        progress_callback: Optional[Callable]
    ) -> tuple:
        """Последовательная обработка батчей."""
        success_count = 0
        error_count = 0
        errors = []
        created_ids = []
        
        for batch_num, batch in enumerate(batches):
            # Имитация использования памяти
            self.memory_usage.append(len(batch) * 1024)  # 1KB на элемент
            
            batch_result = self._process_single_batch(batch, batch_num, transactional)
            
            if batch_result['success']:
                success_count += len(batch)
                created_ids.extend(batch_result['ids'])
            else:
                if fail_fast and not transactional:
                    # При fail_fast останавливаемся на первой ошибке
                    error_count += len(batch)
                    errors.extend(batch_result['errors'])
                    break
                else:
                    error_count += len(batch_result['errors'])
                    errors.extend(batch_result['errors'])
                    success_count += len(batch) - len(batch_result['errors'])
                    created_ids.extend(batch_result['ids'])
            
            # Обновление прогресса
            total_processed = success_count + error_count
            if progress_callback:
                self.progress_monitor.update_progress(
                    total_processed,
                    len(batches) * len(batch),
                    progress_callback
                )
            
            # Rate limiting
            if self.rate_limit:
                time.sleep(len(batch) / self.rate_limit)
        
        return success_count, error_count, errors, created_ids
    
    def _process_batches_parallel(
        self,
        batches: List[List[Dict[str, Any]]],
        transactional: bool,
        fail_fast: bool,
        progress_callback: Optional[Callable]
    ) -> tuple:
        """Параллельная обработка батчей."""
        success_count = 0
        error_count = 0
        errors = []
        created_ids = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Запуск всех батчей параллельно
            future_to_batch = {
                executor.submit(self._process_single_batch, batch, i, transactional): (batch, i)
                for i, batch in enumerate(batches)
            }
            
            completed_batches = 0
            for future in concurrent.futures.as_completed(future_to_batch):
                batch, batch_num = future_to_batch[future]
                
                try:
                    batch_result = future.result()
                    
                    if batch_result['success']:
                        success_count += len(batch)
                        created_ids.extend(batch_result['ids'])
                    else:
                        error_count += len(batch_result['errors'])
                        errors.extend(batch_result['errors'])
                        success_count += len(batch) - len(batch_result['errors'])
                        created_ids.extend(batch_result['ids'])
                    
                    completed_batches += 1
                    
                    # Обновление прогресса
                    if progress_callback:
                        total_processed = completed_batches * len(batch)
                        self.progress_monitor.update_progress(
                            total_processed,
                            len(batches) * len(batch),
                            progress_callback
                        )
                        
                except Exception as e:
                    # Ошибка выполнения батча
                    error_count += len(batch)
                    for i, item in enumerate(batch):
                        errors.append({
                            'index': batch_num * len(batch) + i,
                            'message': str(e),
                            'error_type': 'execution',
                            'item': item
                        })
        
        return success_count, error_count, errors, created_ids
    
    def _process_single_batch(self, batch: List[Dict[str, Any]], batch_num: int, transactional: bool) -> Dict[str, Any]:
        """Обработка одного батча."""
        batch_info = {
            'batch_num': batch_num,
            'size': len(batch),
            'timestamp': datetime.now().isoformat()
        }
        self.processed_batches.append(batch_info)
        
        # Имитация API вызова
        response = self.transport.request(
            'POST',
            f'/api/wf__{self.dataset_code}/bulk/',
            json={'items': batch, 'transactional': transactional}
        )
        
        if response['success']:
            # Успешная обработка
            ids = [i + batch_num * len(batch) + 1 for i in range(len(batch))]
            return {
                'success': True,
                'ids': ids,
                'errors': []
            }
        else:
            # Обработка ошибок
            error_data = response['json']
            if 'partial_errors' in error_data:
                # Частичные ошибки
                errors = []
                successful_ids = []
                
                for i, item in enumerate(batch):
                    if i in error_data['partial_errors']:
                        errors.append({
                            'index': batch_num * len(batch) + i,
                            'message': error_data['partial_errors'][i],
                            'error_type': 'validation',
                            'item': item
                        })
                    else:
                        successful_ids.append(batch_num * len(batch) + i + 1)
                
                return {
                    'success': False,
                    'ids': successful_ids,
                    'errors': errors
                }
            else:
                # Полная ошибка батча
                errors = []
                for i, item in enumerate(batch):
                    errors.append({
                        'index': batch_num * len(batch) + i,
                        'message': error_data.get('error', 'Batch failed'),
                        'error_type': 'batch_failure',
                        'item': item
                    })
                
                return {
                    'success': False,
                    'ids': [],
                    'errors': errors
                }
    
    def bulk_update(
        self,
        updates: List[Dict[str, Any]],
        batch_size: int = 200,
        strategy: str = "differential",
        on_conflict: str = "skip"
    ) -> Dict[str, Any]:
        """Массовое обновление объектов."""
        
        start_time = time.time()
        total_items = len(updates)
        
        # Имитация обновления
        response = self.transport.request(
            'PATCH',
            f'/api/wf__{self.dataset_code}/bulk/',
            json={
                'updates': updates,
                'strategy': strategy,
                'on_conflict': on_conflict
            }
        )
        
        duration = time.time() - start_time
        
        if response['success']:
            return {
                'total': total_items,
                'success_count': total_items,
                'error_count': 0,
                'duration_seconds': round(duration, 2),
                'items_per_second': round(total_items / duration, 1) if duration > 0 else 0,
                'updated_ids': [u['id'] for u in updates],
                'errors': []
            }
        else:
            return {
                'total': total_items,
                'success_count': 0,
                'error_count': total_items,
                'duration_seconds': round(duration, 2),
                'items_per_second': 0,
                'updated_ids': [],
                'errors': [{'message': response['json'].get('error', 'Update failed')}]
            }
    
    def bulk_create_stream(
        self,
        item_generator: Generator[Dict[str, Any], None, None],
        batch_size: int = 500,
        memory_limit_mb: int = 100,
        checkpoint_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """Потоковое массовое создание."""
        
        start_time = time.time()
        total_processed = 0
        success_count = 0
        error_count = 0
        batch_num = 0
        current_batch = []
        memory_used = 0
        
        for item in item_generator:
            current_batch.append(item)
            memory_used += 1024  # 1KB на элемент
            
            # Проверка лимитов
            if (len(current_batch) >= batch_size or 
                memory_used > memory_limit_mb * 1024 * 1024):
                
                # Обработка батча
                batch_result = self._process_single_batch(current_batch, batch_num, False)
                
                if batch_result['success']:
                    success_count += len(current_batch)
                else:
                    error_count += len(batch_result['errors'])
                    success_count += len(current_batch) - len(batch_result['errors'])
                
                total_processed += len(current_batch)
                batch_num += 1
                
                # Checkpoint
                if checkpoint_callback:
                    self.progress_monitor.save_checkpoint(
                        batch_num, total_processed, checkpoint_callback
                    )
                
                # Сброс состояния
                current_batch = []
                memory_used = 0
        
        # Обработка последнего батча
        if current_batch:
            batch_result = self._process_single_batch(current_batch, batch_num, False)
            
            if batch_result['success']:
                success_count += len(current_batch)
            else:
                error_count += len(batch_result['errors'])
                success_count += len(current_batch) - len(batch_result['errors'])
            
            total_processed += len(current_batch)
        
        duration = time.time() - start_time
        
        return {
            'total': total_processed,
            'success_count': success_count,
            'error_count': error_count,
            'duration_seconds': round(duration, 2),
            'items_per_second': round(total_processed / duration, 1) if duration > 0 else 0,
            'batches_processed': batch_num + 1,
            'max_memory_used_mb': max(self.memory_usage) / (1024 * 1024) if self.memory_usage else 0
        }


class BulkOperationError(Exception):
    """Исключение для ошибок массовых операций."""
    
    def __init__(self, success_count: int, total_count: int, errors: List[Dict[str, Any]]):
        super().__init__(f"Bulk operation partially failed: {success_count}/{total_count} succeeded")
        self.success_count = success_count
        self.total_count = total_count
        self.errors = errors


class QuotaExceededError(Exception):
    """Исключение для превышения квоты API."""
    
    def __init__(self, quota_info: Dict[str, Any], remaining_items: List[Dict[str, Any]], reset_time: int):
        super().__init__(f"API quota exceeded: {quota_info}")
        self.quota_info = quota_info
        self.remaining_items = remaining_items
        self.reset_time = reset_time


class MockB3ClientForBulk:
    """Mock клиента B3SDK для массовых операций."""
    
    def __init__(self):
        from test_uc001_crud_operations import MockHttpTransport
        self.transport = MockHttpTransport()
    
    def bulk_create(
        self,
        dataset_code: str,
        items: List[Dict[str, Any]],
        **kwargs
    ) -> Dict[str, Any]:
        """Массовое создание объектов."""
        processor = MockBulkProcessor(dataset_code, self.transport)
        return processor.bulk_create(items, **kwargs)
    
    def bulk_update(
        self,
        dataset_code: str,
        updates: List[Dict[str, Any]],
        **kwargs
    ) -> Dict[str, Any]:
        """Массовое обновление объектов."""
        processor = MockBulkProcessor(dataset_code, self.transport)
        return processor.bulk_update(updates, **kwargs)
    
    def bulk_create_stream(
        self,
        dataset_code: str,
        item_generator: Generator[Dict[str, Any], None, None],
        **kwargs
    ) -> Dict[str, Any]:
        """Потоковое массовое создание."""
        processor = MockBulkProcessor(dataset_code, self.transport)
        return processor.bulk_create_stream(item_generator, **kwargs)


class TestBulkCreateOperations(unittest.TestCase):
    """Тесты массового создания объектов."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
        self.test_territories = BulkOperationDataFactory.create_bulk_items(100, 'territory')
    
    def test_basic_bulk_create(self):
        """Тест базового массового создания."""
        # Подготовка успешного ответа
        self.client.transport.set_response(
            MockTransportFactory.create_success_response({'success': True})
        )
        
        # Выполнение массового создания
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_territories[:10],
            batch_size=5
        )
        
        # Проверки
        self.assertEqual(result['total'], 10)
        self.assertEqual(result['success_count'], 10)
        self.assertEqual(result['error_count'], 0)
        self.assertGreater(result['items_per_second'], 0)
        self.assertEqual(len(result['created_ids']), 10)
        self.assertEqual(len(result['errors']), 0)
    
    def test_bulk_create_with_progress_callback(self):
        """Тест массового создания с callback прогресса."""
        progress_calls = []
        
        def progress_callback(done: int, total: int):
            progress_calls.append({
                'done': done,
                'total': total,
                'percentage': done / total * 100
            })
        
        # Подготовка ответа
        self.client.transport.set_response(
            MockTransportFactory.create_success_response({'success': True})
        )
        
        # Выполнение с callback
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_territories[:20],
            batch_size=5,
            progress_callback=progress_callback
        )
        
        # Проверка вызовов callback
        self.assertGreater(len(progress_calls), 0)
        
        # Проверка последнего вызова
        last_call = progress_calls[-1]
        self.assertEqual(last_call['done'], 20)
        self.assertEqual(last_call['total'], 20)
        self.assertEqual(last_call['percentage'], 100.0)
    
    def test_bulk_create_with_partial_errors(self):
        """Тест массового создания с частичными ошибками."""
        # Подготовка ответа с частичными ошибками
        error_response = {
            'status_code': 207,  # Multi-Status
            'headers': {'Content-Type': 'application/json'},
            'json': {
                'partial_errors': {
                    1: 'Validation error in item 1',
                    3: 'Validation error in item 3'
                }
            },
            'success': False
        }
        self.client.transport.set_response(error_response)
        
        # Выполнение массового создания
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_territories[:5],
            batch_size=5,
            fail_fast=False
        )
        
        # Проверки
        self.assertEqual(result['total'], 5)
        self.assertEqual(result['success_count'], 3)  # 5 - 2 ошибки
        self.assertEqual(result['error_count'], 2)
        self.assertEqual(len(result['errors']), 2)
        
        # Проверка деталей ошибок
        error_indices = [e['index'] for e in result['errors']]
        self.assertIn(1, error_indices)
        self.assertIn(3, error_indices)
    
    def test_parallel_bulk_create(self):
        """Тест параллельного массового создания."""
        # Подготовка ответов для нескольких батчей
        for _ in range(4):  # 20 элементов по 5 в батче = 4 батча
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение параллельного создания
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_territories[:20],
            batch_size=5,
            parallel=True,
            max_workers=2
        )
        
        # Проверки
        self.assertEqual(result['total'], 20)
        self.assertEqual(result['success_count'], 20)
        self.assertEqual(result['error_count'], 0)


class TestBulkUpdateOperations(unittest.TestCase):
    """Тесты массового обновления объектов."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
        self.update_data = BulkOperationDataFactory.create_bulk_updates(
            [1, 2, 3, 4, 5],
            {'status': 'verified', 'verified_at': datetime.now().isoformat()}
        )
    
    def test_basic_bulk_update(self):
        """Тест базового массового обновления."""
        # Подготовка успешного ответа
        self.client.transport.set_response(
            MockTransportFactory.create_success_response({'success': True})
        )
        
        # Выполнение массового обновления
        result = self.client.bulk_update(
            dataset_code="territories",
            updates=self.update_data,
            batch_size=200,
            strategy="differential"
        )
        
        # Проверки
        self.assertEqual(result['total'], 5)
        self.assertEqual(result['success_count'], 5)
        self.assertEqual(result['error_count'], 0)
        self.assertEqual(len(result['updated_ids']), 5)
        
        # Проверка параметров запроса
        request_json = self.client.transport.last_request.json
        self.assertEqual(request_json['strategy'], 'differential')
        self.assertIn('updates', request_json)
    
    def test_bulk_update_with_conflict_handling(self):
        """Тест массового обновления с обработкой конфликтов."""
        # Подготовка успешного ответа
        self.client.transport.set_response(
            MockTransportFactory.create_success_response({'success': True})
        )
        
        # Выполнение с обработкой конфликтов
        result = self.client.bulk_update(
            dataset_code="territories",
            updates=self.update_data,
            strategy="differential",
            on_conflict="skip"
        )
        
        # Проверка параметров
        request_json = self.client.transport.last_request.json
        self.assertEqual(request_json['on_conflict'], 'skip')
        self.assertEqual(result['success_count'], 5)


class TestStreamingBulkOperations(unittest.TestCase):
    """Тесты потоковых массовых операций."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
    
    def test_bulk_create_stream_from_generator(self):
        """Тест потокового создания из генератора."""
        def item_generator():
            """Генератор тестовых элементов."""
            for i in range(1000):
                yield {
                    "name": f"Generated Item {i}",
                    "type": "generated",
                    "value": i
                }
        
        # Подготовка ответов для батчей
        for _ in range(5):  # Ожидаем ~5 батчей для 1000 элементов по 200 в батче
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение потокового создания
        result = self.client.bulk_create_stream(
            dataset_code="generated_items",
            item_generator=item_generator(),
            batch_size=200,
            memory_limit_mb=10
        )
        
        # Проверки
        self.assertEqual(result['total'], 1000)
        self.assertEqual(result['success_count'], 1000)
        self.assertEqual(result['error_count'], 0)
        self.assertGreater(result['batches_processed'], 1)
        self.assertGreater(result['items_per_second'], 0)
    
    def test_bulk_create_stream_with_checkpoints(self):
        """Тест потокового создания с checkpoint'ами."""
        checkpoint_calls = []
        
        def checkpoint_callback(batch_num: int, total_processed: int):
            checkpoint_calls.append({
                'batch_num': batch_num,
                'total_processed': total_processed,
                'timestamp': datetime.now().isoformat()
            })
        
        def small_generator():
            """Генератор небольшого количества элементов."""
            for i in range(50):
                yield {"name": f"Item {i}", "index": i}
        
        # Подготовка ответов
        for _ in range(3):  # 50 элементов по 20 в батче = 3 батча
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение с checkpoint'ами
        result = self.client.bulk_create_stream(
            dataset_code="checkpointed_items",
            item_generator=small_generator(),
            batch_size=20,
            checkpoint_callback=checkpoint_callback
        )
        
        # Проверка checkpoint'ов
        self.assertGreater(len(checkpoint_calls), 0)
        self.assertEqual(result['total'], 50)
        
        # Проверка прогрессии checkpoint'ов
        last_checkpoint = checkpoint_calls[-1]
        self.assertEqual(last_checkpoint['total_processed'], 40)  # Последний полный батч
    
    def test_bulk_create_stream_memory_management(self):
        """Тест управления памятью в потоковых операциях."""
        def memory_heavy_generator():
            """Генератор с имитацией больших объектов."""
            for i in range(100):
                yield {
                    "name": f"Heavy Item {i}",
                    "large_data": "x" * 1000,  # 1KB данных
                    "index": i
                }
        
        # Подготовка ответов
        for _ in range(10):  # Много батчей из-за лимита памяти
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение с малым лимитом памяти
        result = self.client.bulk_create_stream(
            dataset_code="memory_test",
            item_generator=memory_heavy_generator(),
            batch_size=50,  # Большой batch_size
            memory_limit_mb=1  # Малый лимит памяти
        )
        
        # Проверка, что memory limit заставил создавать более мелкие батчи
        self.assertEqual(result['total'], 100)
        self.assertGreater(result['batches_processed'], 2)  # Больше батчей из-за лимита


class TestBulkOperationErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок в массовых операциях."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
        self.test_items = create_test_dataset_items(20, 'territory')
    
    def test_quota_exceeded_error(self):
        """Тест обработки превышения квоты API."""
        # Подготовка ответа с ошибкой квоты
        quota_error_response = {
            'status_code': 429,  # Too Many Requests
            'headers': {'Content-Type': 'application/json'},
            'json': {
                'error': 'API quota exceeded',
                'quota_info': {
                    'limit': 1000,
                    'used': 1000,
                    'reset_time': int(time.time()) + 3600
                }
            },
            'success': False
        }
        self.client.transport.set_response(quota_error_response)
        
        # Попытка выполнения операции
        with self.assertRaises(Exception):  # В реальности это был бы QuotaExceededError
            result = self.client.bulk_create(
                dataset_code="territories",
                items=self.test_items,
                batch_size=10
            )
    
    def test_transactional_batch_failure(self):
        """Тест транзакционного батча с ошибкой."""
        # Подготовка ответа с ошибкой всего батча
        batch_error_response = {
            'status_code': 400,
            'headers': {'Content-Type': 'application/json'},
            'json': {
                'error': 'Transaction failed for entire batch'
            },
            'success': False
        }
        self.client.transport.set_response(batch_error_response)
        
        # Выполнение транзакционной операции
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_items[:5],
            batch_size=5,
            transactional=True
        )
        
        # Проверки
        self.assertEqual(result['total'], 5)
        self.assertEqual(result['success_count'], 0)
        self.assertEqual(result['error_count'], 5)
        self.assertEqual(len(result['errors']), 5)
        
        # Все элементы должны быть помечены как ошибки
        for error in result['errors']:
            self.assertEqual(error['error_type'], 'batch_failure')
    
    def test_fail_fast_behavior(self):
        """Тест поведения fail_fast."""
        # Подготовка ответа с ошибкой
        error_response = {
            'status_code': 400,
            'headers': {'Content-Type': 'application/json'},
            'json': {
                'error': 'Validation failed'
            },
            'success': False
        }
        self.client.transport.set_response(error_response)
        
        # Выполнение с fail_fast=True
        result = self.client.bulk_create(
            dataset_code="territories",
            items=self.test_items[:20],
            batch_size=5,
            fail_fast=True
        )
        
        # При fail_fast должна остановиться на первом неудачном батче
        self.assertEqual(result['total'], 20)
        self.assertEqual(result['success_count'], 0)
        self.assertEqual(result['error_count'], 5)  # Только первый батч


class TestBulkOperationPerformance(unittest.TestCase):
    """Тесты производительности массовых операций."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
    
    def test_performance_metrics_calculation(self):
        """Тест расчета метрик производительности."""
        large_dataset = create_test_dataset_items(1000, 'territory')
        
        # Подготовка ответов
        for _ in range(10):  # 1000 элементов по 100 в батче
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение операции
        start_time = time.time()
        result = self.client.bulk_create(
            dataset_code="territories",
            items=large_dataset,
            batch_size=100
        )
        actual_duration = time.time() - start_time
        
        # Проверка метрик
        self.assertEqual(result['total'], 1000)
        self.assertGreater(result['items_per_second'], 0)
        self.assertGreater(result['duration_seconds'], 0)
        self.assertLessEqual(result['duration_seconds'], actual_duration + 1.0)  # С небольшой погрешностью
    
    def test_rate_limiting(self):
        """Тест ограничения скорости операций."""
        # Подготовка ответов
        for _ in range(2):
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение с rate limiting
        start_time = time.time()
        result = self.client.bulk_create(
            dataset_code="territories",
            items=create_test_dataset_items(10, 'territory'),
            batch_size=5,
            rate_limit=100  # 100 операций в секунду
        )
        duration = time.time() - start_time
        
        # При rate_limit=100 и 10 элементах ожидаем минимум 0.1 секунды
        self.assertGreater(duration, 0.05)  # Небольшая погрешность
        self.assertEqual(result['success_count'], 10)


class TestBulkDataMigration(unittest.TestCase):
    """Тесты миграции данных с использованием bulk операций."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForBulk()
    
    def test_large_dataset_migration(self):
        """Тест миграции большого dataset."""
        # Имитация экспорта из источника
        source_data = [
            {
                'source_id': i,
                'name': f'Migrated Item {i}',
                'category': 'migration',
                'attrs_vals': {'migrated': True, 'source': 'legacy_system'}
            }
            for i in range(500)
        ]
        
        # Подготовка ответов
        for _ in range(5):  # 500 элементов по 100 в батче
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Выполнение миграции
        progress_log = []
        
        def log_progress(done: int, total: int):
            progress_log.append({
                'timestamp': datetime.now(),
                'done': done,
                'total': total,
                'percentage': done / total * 100
            })
        
        result = self.client.bulk_create(
            dataset_code="migrated_data",
            items=source_data,
            batch_size=100,
            progress_callback=log_progress,
            parallel=False  # Последовательно для стабильности
        )
        
        # Проверка результатов миграции
        self.assertEqual(result['total'], 500)
        self.assertEqual(result['success_count'], 500)
        self.assertEqual(result['error_count'], 0)
        
        # Проверка логирования прогресса
        self.assertGreater(len(progress_log), 0)
        final_progress = progress_log[-1]
        self.assertEqual(final_progress['done'], 500)
        self.assertEqual(final_progress['percentage'], 100.0)
    
    def test_csv_file_processing(self):
        """Тест обработки CSV файла через потоковые операции."""
        # Создание имитации CSV данных
        csv_data = []
        for i in range(100):
            csv_data.append({
                'city_name': f'City {i}',
                'population': str(random.randint(10000, 5000000)),
                'region': f'Region {i % 10}'
            })
        
        def csv_reader_generator():
            """Имитация чтения CSV файла."""
            for row in csv_data:
                yield {
                    "name": row["city_name"],
                    "population": int(row["population"]),
                    "type": "city",
                    "attrs_vals": {"region": row["region"]}
                }
        
        # Подготовка ответов
        for _ in range(5):  # 100 элементов по ~20 в батче
            self.client.transport.set_response(
                MockTransportFactory.create_success_response({'success': True})
            )
        
        # Обработка CSV через streaming
        result = self.client.bulk_create_stream(
            dataset_code="csv_import",
            item_generator=csv_reader_generator(),
            batch_size=20,
            memory_limit_mb=5
        )
        
        # Проверки
        self.assertEqual(result['total'], 100)
        self.assertEqual(result['success_count'], 100)
        self.assertGreater(result['batches_processed'], 1)


if __name__ == '__main__':
    import random
    unittest.main()