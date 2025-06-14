"""
Тесты для UC-004: Высокопроизводительные массовые операции.
Покрывает bulk операции с контролем памяти, прогрессом и обработкой ошибок.
Демонстрирует валидацию при массовых операциях с реальными схемами.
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
import tempfile
from pathlib import Path
import shutil
import random

from b3sdk import B3Client
from b3sdk.core.dataset_registry import DatasetRegistry
from b3sdk.types.exceptions import DatasetFieldValidationError
from tests.constants import TestDatasets
from tests.scenarios.base import BaseScenarioTest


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


class TestBulkCreateWithSchemaValidation(BaseScenarioTest):
    """Тесты массового создания с валидацией по схеме."""
    
    def test_bulk_create_with_schema_validation(self):
        """Массовое создание с валидацией по схеме."""
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANT.value)
        
        # Подготавливаем данные
        valid_participants = [
            {
                "name": f"ООО Компания-{i}",
                "inn": f"{1234567890 + i}",
                "kpp": f"{123456789 + i}",
                "ownership_mode": "ООО",
                "is_active": True
            }
            for i in range(5)
        ]
        
        # Добавляем невалидные данные для демонстрации
        invalid_participants = [
            {
                "name": "Без ИНН",  # отсутствует обязательное поле inn
                "ownership_mode": "ООО"
            },
            {
                "name": "Неверный тип организации",
                "inn": "9999999999",
                "ownership_mode": "INVALID"  # не из enum
            }
        ]
        
        all_data = valid_participants + invalid_participants
        
        # Выполняем массовое создание
        # В mock режиме имитируем результат
        success_count = 0
        error_count = 0
        errors = []
        
        for i, data in enumerate(all_data):
            try:
                # Валидация данных перед созданием
                participants.get_schema().validate_data(data)
                success_count += 1
            except DatasetFieldValidationError as e:
                error_count += 1
                errors.append({
                    'index': i,
                    'field': e.field_name,
                    'message': str(e.message),
                    'data': data
                })
        
        # Проверяем результаты
        print(f"\n=== Результаты массового создания ===")
        print(f"Успешно создано: {success_count}")
        print(f"Ошибок: {error_count}")
        
        # Проверяем что валидные созданы
        self.assertEqual(success_count, len(valid_participants))
        self.assertEqual(error_count, len(invalid_participants))
        self.assertEqual(len(errors), 2)
        
        # Анализируем ошибки
        for error in errors:
            print(f"\nОшибка в записи {error['index']}:")
            print(f"  Поле: {error['field']}")
            print(f"  Сообщение: {error['message']}")
            print(f"  Данные: {error['data']['name']}")
            
            # Проверяем типы ошибок
            if "inn" in error['field']:
                self.assertIn("Без ИНН", error['data']['name'])
            elif "ownership_mode" in error['field']:
                self.assertIn("INVALID", error['data']['ownership_mode'])
    
    def test_waste_sites_bulk_validation(self):
        """Массовое создание МНО с проверкой валидации."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Получаем информацию о полях
        required_fields = [f.code for f in schema.get_fields() if f.required]
        enum_fields = {f.code: f.enum_values for f in schema.get_fields() if f.field_type == 'enum'}
        
        print(f"\n=== Схема датасета {TestDatasets.WASTE_SITE.value} ===")
        print(f"Обязательные поля: {required_fields}")
        print(f"Enum поля: {enum_fields}")
        
        # Подготавливаем тестовые данные
        test_sites = [
            # Валидные данные
            {
                "address": "г. Москва, ул. Ленина, д. 1",
                "category": "1",
                "container_quantity": 3,
                "waste_volume": 12.5
            },
            {
                "address": "г. Москва, ул. Мира, д. 2",
                "category": "2",
                "lat": 55.7558,
                "lon": 37.6173
            },
            # Невалидные данные
            {
                "address": "",  # Пустой адрес
                "category": "1"
            },
            {
                "address": "г. Москва, ул. Советская, д. 3",
                "category": "10"  # Невалидная категория
            },
            {
                "address": "г. Москва, ул. Пушкина, д. 4",
                "category": "3",
                "container_quantity": "много"  # Неверный тип
            }
        ]
        
        # Проверяем каждую запись
        validation_results = []
        for i, site_data in enumerate(test_sites):
            try:
                schema.validate_data(site_data)
                validation_results.append({
                    'index': i,
                    'status': 'valid',
                    'data': site_data
                })
            except DatasetFieldValidationError as e:
                validation_results.append({
                    'index': i,
                    'status': 'invalid',
                    'field': e.field_name,
                    'error': str(e.message),
                    'data': site_data
                })
        
        # Анализируем результаты
        valid_count = sum(1 for r in validation_results if r['status'] == 'valid')
        invalid_count = sum(1 for r in validation_results if r['status'] == 'invalid')
        
        self.assertEqual(valid_count, 2)
        self.assertEqual(invalid_count, 3)
        
        print(f"\n=== Результаты валидации массовых данных ===")
        print(f"Валидных записей: {valid_count}")
        print(f"Невалидных записей: {invalid_count}")
        
        # Детали ошибок
        for result in validation_results:
            if result['status'] == 'invalid':
                print(f"\nОшибка в записи {result['index']}:")
                print(f"  Поле: {result['field']}")
                print(f"  Ошибка: {result['error']}")
    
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


class TestBulkUpdateWithValidation(BaseScenarioTest):
    """Тесты массового обновления с валидацией."""
    
    def test_bulk_update_with_field_validation(self):
        """Массовое обновление с проверкой типов полей."""
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANT.value)
        schema = participants.get_schema()
        
        # Подготавливаем данные для обновления
        updates = [
            {
                "id": 1,
                "is_active": True,
                "comment": "Активный участник"
            },
            {
                "id": 2,
                "is_active": False,
                "ownership_mode": "АО"  # Изменение enum
            },
            {
                "id": 3,
                "ownership_mode": "НЕВЕРНЫЙ_ТИП"  # Невалидное значение enum
            },
            {
                "id": 4,
                "inn": "abc123"  # ИНН должен быть числовой строкой
            }
        ]
        
        # Валидируем обновления
        update_results = []
        for update in updates:
            try:
                # При обновлении проверяются только переданные поля
                update_fields = {k: v for k, v in update.items() if k != 'id'}
                
                # Проверяем каждое поле
                for field_code, value in update_fields.items():
                    field = next((f for f in schema.get_fields() if f.code == field_code), None)
                    if field:
                        # Простая проверка типов и enum
                        if field.field_type == 'enum' and field.enum_values:
                            if value not in field.enum_values:
                                raise DatasetFieldValidationError(
                                    field_name=field_code,
                                    message=f"Value must be one of {field.enum_values}",
                                    value=value
                                )
                        elif field.field_type == 'bool' and not isinstance(value, bool):
                            raise DatasetFieldValidationError(
                                field_name=field_code,
                                message=f"Field expects type 'bool'",
                                value=value
                            )
                
                update_results.append({'id': update['id'], 'status': 'valid'})
                
            except DatasetFieldValidationError as e:
                update_results.append({
                    'id': update['id'],
                    'status': 'invalid',
                    'field': e.field_name,
                    'error': str(e.message)
                })
        
        # Проверяем результаты
        valid_updates = [r for r in update_results if r['status'] == 'valid']
        invalid_updates = [r for r in update_results if r['status'] == 'invalid']
        
        self.assertEqual(len(valid_updates), 2)  # Первые два валидны
        self.assertEqual(len(invalid_updates), 2)  # Два невалидных
        
        print("\n=== Результаты валидации массового обновления ===")
        print(f"Валидных обновлений: {len(valid_updates)}")
        print(f"Невалидных обновлений: {len(invalid_updates)}")
        
        for result in invalid_updates:
            print(f"\nОшибка для ID {result['id']}: {result['field']} - {result['error']}")
    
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


class TestStreamingBulkOperations(BaseScenarioTest):
    """Тесты потоковых массовых операций с валидацией.""
    
    def test_streaming_with_validation(self):
        """Тест потокового создания с валидацией по схеме."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        def waste_site_generator():
            """Генератор данных МНО с валидными и невалидными записями."""
            # Первые 10 - валидные
            for i in range(10):
                yield {
                    "address": f"г. Москва, ул. Генерируемая, д. {i+1}",
                    "category": str((i % 5) + 1),  # "1" - "5"
                    "container_quantity": (i % 3) + 1,
                    "waste_volume": round(5.5 + i * 2.5, 1)
                }
            
            # Следующие 5 - с ошибками
            yield {"address": "", "category": "1"}  # Пустой адрес
            yield {"address": "Адрес", "category": "99"}  # Невалидная категория
            yield {"category": "2"}  # Нет адреса
            yield {"address": "Адрес", "category": "1", "container_quantity": "text"}  # Неверный тип
            yield {"address": "Адрес", "category": "abc"}  # Категория не число
        
        # Обрабатываем поток с валидацией
        total_processed = 0
        valid_count = 0
        invalid_count = 0
        errors = []
        
        for item in waste_site_generator():
            total_processed += 1
            try:
                schema.validate_data(item)
                valid_count += 1
            except DatasetFieldValidationError as e:
                invalid_count += 1
                errors.append({
                    'item_number': total_processed,
                    'field': e.field_name,
                    'error': str(e.message),
                    'value': e.value
                })
        
        # Проверяем результаты
        self.assertEqual(total_processed, 15)
        self.assertEqual(valid_count, 10)
        self.assertEqual(invalid_count, 5)
        
        print("\n=== Результаты потоковой обработки с валидацией ===")
        print(f"Всего обработано: {total_processed}")
        print(f"Валидных: {valid_count}")
        print(f"С ошибками: {invalid_count}")
        
        # Анализ ошибок
        print("\nДетали ошибок валидации:")
        for error in errors:
            print(f"  Запись {error['item_number']}: {error['field']} - {error['error']}")
    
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


class TestBulkOperationErrorHandling(BaseScenarioTest):
    """Тесты обработки ошибок валидации в массовых операциях."""
    
    def test_batch_validation_error_handling(self):
        """Тест обработки ошибок валидации в батче."""
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANT.value)
        schema = participants.get_schema()
        
        # Батч с разными типами ошибок
        batch_data = [
            # Валидная запись
            {
                "name": "ООО Валидная",
                "inn": "1234567890",
                "ownership_mode": "ООО"
            },
            # Отсутствует обязательное поле
            {
                "name": "ООО Без ИНН",
                "ownership_mode": "ООО"
            },
            # Невалидное значение enum
            {
                "name": "Неверный тип",
                "inn": "9876543210",
                "ownership_mode": "ЗАО"  # Не в списке допустимых
            },
            # Множественные ошибки
            {
                "ownership_mode": "INVALID",
                "is_active": "да"  # Должно быть bool
            },
            # Еще одна валидная
            {
                "name": "ИП Иванов",
                "inn": "123456789012",
                "ownership_mode": "ИП"
            }
        ]
        
        # Обработка батча с накоплением ошибок
        batch_results = {
            'success': [],
            'errors': [],
            'partial_success': 0,
            'partial_errors': 0
        }
        
        for idx, item in enumerate(batch_data):
            try:
                schema.validate_data(item)
                batch_results['success'].append(idx)
                batch_results['partial_success'] += 1
            except DatasetFieldValidationError as e:
                batch_results['errors'].append({
                    'index': idx,
                    'field': e.field_name,
                    'message': str(e.message),
                    'item_preview': item.get('name', f'Item {idx}')
                })
                batch_results['partial_errors'] += 1
        
        # Проверяем результаты
        self.assertEqual(batch_results['partial_success'], 2)  # 2 валидных
        self.assertEqual(batch_results['partial_errors'], 3)   # 3 с ошибками
        
        print("\n=== Обработка батча с ошибками валидации ===")
        print(f"Успешно: {batch_results['partial_success']} записей")
        print(f"С ошибками: {batch_results['partial_errors']} записей")
        print(f"Индексы успешных: {batch_results['success']}")
        
        print("\nДетали ошибок:")
        for error in batch_results['errors']:
            print(f"  [{error['index']}] {error['item_preview']}: {error['field']} - {error['message']}")
    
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


class TestBulkValidationPerformance(BaseScenarioTest):
    """Тесты производительности валидации при массовых операциях."""
    
    def test_validation_performance_metrics(self):
        """Тест производительности валидации больших объемов."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Генерируем большой набор данных
        large_dataset = []
        for i in range(100):
            large_dataset.append({
                "address": f"г. Москва, ул. Тестовая, д. {i+1}",
                "category": str((i % 5) + 1),
                "container_quantity": (i % 10) + 1,
                "waste_volume": round(10.0 + i * 0.5, 1),
                "lat": 55.0 + (i % 100) * 0.01,
                "lon": 37.0 + (i % 100) * 0.01
            })
        
        # Измеряем производительность валидации
        start_time = time.time()
        validation_count = 0
        
        for item in large_dataset:
            try:
                schema.validate_data(item)
                validation_count += 1
            except DatasetFieldValidationError:
                pass
        
        duration = time.time() - start_time
        items_per_second = len(large_dataset) / duration if duration > 0 else 0
        
        # Проверки
        self.assertEqual(validation_count, 100)  # Все должны быть валидны
        self.assertGreater(items_per_second, 100)  # Валидация должна быть быстрой
        
        print(f"\n=== Метрики производительности валидации ===")
        print(f"Обработано записей: {len(large_dataset)}")
        print(f"Время валидации: {duration:.3f} сек")
        print(f"Скорость: {items_per_second:.0f} записей/сек")
        print(f"Среднее время на запись: {(duration / len(large_dataset)) * 1000:.2f} мс")
    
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


class TestRealWorldBulkScenarios(BaseScenarioTest):
    """Реальные сценарии использования bulk операций с валидацией."""
    
    def test_data_import_with_transformation(self):
        """Импорт данных с трансформацией и валидацией."""
        participants = self.client.dataset(dataset_code=TestDatasets.PARTICIPANT.value)
        schema = participants.get_schema()
        
        # Имитация данных из внешнего источника в другом формате
        external_data = [
            {
                'company_name': 'ООО Ромашка',
                'tax_id': '1234567890',
                'tax_code': '123456789',
                'org_type': 'LLC',
                'status': 'active'
            },
            {
                'company_name': 'АО Василек',
                'tax_id': '9876543210',
                'tax_code': '987654321',
                'org_type': 'JSC',
                'status': 'active'
            },
            {
                'company_name': 'ИП Петров',
                'tax_id': '123456789012',
                'tax_code': None,
                'org_type': 'IE',
                'status': 'inactive'
            },
            {
                'company_name': '',  # Пустое имя
                'tax_id': '111111111111',
                'org_type': 'LLC',
                'status': 'active'
            },
            {
                'company_name': 'ПАО Незабудка',
                'tax_id': 'ABC123',  # Невалидный ИНН
                'org_type': 'PJSC',
                'status': 'active'
            }
        ]
        
        # Маппинг типов организаций
        org_type_mapping = {
            'LLC': 'ООО',
            'JSC': 'АО',
            'PJSC': 'ПАО',
            'IE': 'ИП'
        }
        
        # Трансформация и валидация
        import_results = []
        for idx, external_record in enumerate(external_data):
            # Трансформация данных
            transformed = {
                'name': external_record['company_name'],
                'inn': external_record['tax_id'],
                'ownership_mode': org_type_mapping.get(external_record['org_type'], 'ООО'),
                'is_active': external_record['status'] == 'active'
            }
            
            # Добавляем КПП если есть
            if external_record.get('tax_code'):
                transformed['kpp'] = external_record['tax_code']
            
            # Валидация
            try:
                schema.validate_data(transformed)
                import_results.append({
                    'index': idx,
                    'status': 'success',
                    'transformed_data': transformed
                })
            except DatasetFieldValidationError as e:
                import_results.append({
                    'index': idx,
                    'status': 'error',
                    'field': e.field_name,
                    'message': str(e.message),
                    'original_data': external_record
                })
        
        # Анализ результатов
        success_count = sum(1 for r in import_results if r['status'] == 'success')
        error_count = sum(1 for r in import_results if r['status'] == 'error')
        
        self.assertEqual(success_count, 3)  # Первые 3 валидны
        self.assertEqual(error_count, 2)    # 2 с ошибками
        
        print("\n=== Результаты импорта с трансформацией ===")
        print(f"Успешно импортировано: {success_count}")
        print(f"Ошибок при импорте: {error_count}")
        
        print("\nУспешные трансформации:")
        for result in import_results:
            if result['status'] == 'success':
                data = result['transformed_data']
                print(f"  [{result['index']}] {data['name']} ({data['ownership_mode']})")
        
        print("\nОшибки импорта:")
        for result in import_results:
            if result['status'] == 'error':
                print(f"  [{result['index']}] {result['original_data']['company_name']}: "
                      f"{result['field']} - {result['message']}")
    
    def test_csv_import_with_field_mapping(self):
        """Импорт CSV с маппингом полей и валидацией."""
        waste_sites = self.client.dataset(dataset_code=TestDatasets.WASTE_SITE.value)
        schema = waste_sites.get_schema()
        
        # Имитация CSV данных с другими названиями колонок
        csv_rows = [
            {
                'location': 'г. Москва, ул. Ленина, д. 1',
                'type': 'Жилая зона',
                'containers': '5',
                'volume_m3': '25.5',
                'latitude': '55.7558',
                'longitude': '37.6173'
            },
            {
                'location': 'г. Москва, ул. Мира, д. 2',
                'type': 'Промзона',
                'containers': '10',
                'volume_m3': '50.0',
                'latitude': '',  # Пустые координаты
                'longitude': ''
            },
            {
                'location': '',  # Пустой адрес
                'type': 'Жилая зона',
                'containers': '3',
                'volume_m3': '15'
            },
            {
                'location': 'г. Москва, ул. Советская, д. 3',
                'type': 'Неизвестно',  # Неизвестный тип
                'containers': 'много',  # Невалидное число
                'volume_m3': '30'
            }
        ]
        
        # Маппинг типов зон на категории
        zone_to_category = {
            'Жилая зона': '1',
            'Промзона': '3',
            'Торговая зона': '2',
            'Парковая зона': '4'
        }
        
        # Обработка CSV с маппингом
        processed_count = 0
        valid_count = 0
        error_details = []
        
        for row_num, csv_row in enumerate(csv_rows, 1):
            processed_count += 1
            
            # Маппинг полей
            mapped_data = {
                'address': csv_row['location'],
                'category': zone_to_category.get(csv_row['type'], '5'),  # 5 - прочее
                'container_quantity': None,
                'waste_volume': None,
                'lat': None,
                'lon': None
            }
            
            # Преобразование типов
            try:
                if csv_row['containers'] and csv_row['containers'].isdigit():
                    mapped_data['container_quantity'] = int(csv_row['containers'])
            except ValueError:
                pass
                
            try:
                if csv_row['volume_m3']:
                    mapped_data['waste_volume'] = float(csv_row['volume_m3'])
            except ValueError:
                pass
                
            try:
                if csv_row['latitude'] and csv_row['longitude']:
                    mapped_data['lat'] = float(csv_row['latitude'])
                    mapped_data['lon'] = float(csv_row['longitude'])
            except ValueError:
                pass
            
            # Валидация
            try:
                schema.validate_data(mapped_data)
                valid_count += 1
            except DatasetFieldValidationError as e:
                error_details.append({
                    'row': row_num,
                    'field': e.field_name,
                    'error': str(e.message),
                    'location': csv_row['location'][:30] + '...' if len(csv_row['location']) > 30 else csv_row['location']
                })
        
        # Результаты
        self.assertEqual(processed_count, 4)
        self.assertEqual(valid_count, 1)  # Только первая запись полностью валидна
        self.assertEqual(len(error_details), 3)
        
        print("\n=== Результаты импорта CSV с маппингом полей ===")
        print(f"Обработано строк: {processed_count}")
        print(f"Успешно импортировано: {valid_count}")
        print(f"Строк с ошибками: {len(error_details)}")
        
        print("\nДетали ошибок:")
        for error in error_details:
            print(f"  Строка {error['row']} ({error['location']}): {error['field']} - {error['error']}")
        
        print("\nПример маппинга полей:")
        print("  CSV 'location' -> API 'address'")
        print("  CSV 'type' -> API 'category' (с преобразованием)")
        print("  CSV 'containers' -> API 'container_quantity' (str -> int)")
        print("  CSV 'volume_m3' -> API 'waste_volume' (str -> float)")


if __name__ == '__main__':
    unittest.main()