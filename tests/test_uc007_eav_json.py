"""
Тесты для UC-007: Работа с EAV и JSON атрибутами.
Покрывает динамические атрибуты, JSON поля и гибкую схему данных.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List, Optional, Union
import json
from datetime import datetime
from copy import deepcopy
import sys
import os


from test_factories import (
    ProductFactory, TerritoryFactory, MockTransportFactory
)


class MockAttributeManager:
    """Mock объект для управления динамическими атрибутами."""
    
    def __init__(self):
        self.stored_attributes: Dict[str, Dict[str, Any]] = {}
        self.attribute_schemas: Dict[str, Dict[str, Any]] = {}
        self.validation_calls: List[Dict[str, Any]] = []
        self.bulk_operations: List[Dict[str, Any]] = []
    
    def get_attrs(self, obj_id: str, path: str = None) -> Any:
        """Получение атрибутов объекта."""
        if obj_id not in self.stored_attributes:
            return None
        
        attrs = self.stored_attributes[obj_id]
        
        if path:
            # Доступ к вложенным данным по пути
            return self._get_nested_value(attrs, path)
        
        return attrs
    
    def set_attrs(
        self,
        obj_id: str,
        attributes: Dict[str, Any],
        merge: bool = False
    ) -> None:
        """Установка атрибутов объекта."""
        if obj_id not in self.stored_attributes:
            self.stored_attributes[obj_id] = {}
        
        if merge:
            # Глубокое слияние атрибутов
            self.stored_attributes[obj_id] = self._deep_merge(
                self.stored_attributes[obj_id],
                attributes
            )
        else:
            # Полная замена
            self.stored_attributes[obj_id] = deepcopy(attributes)
    
    def unset_attributes(self, obj_id: str, attr_paths: List[str]) -> None:
        """Удаление атрибутов по путям."""
        if obj_id not in self.stored_attributes:
            return
        
        attrs = self.stored_attributes[obj_id]
        
        for path in attr_paths:
            self._unset_nested_value(attrs, path)
    
    def validate_attributes(
        self,
        obj_id: str,
        attributes: Dict[str, Any],
        schema: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Валидация атрибутов."""
        validation_call = {
            'obj_id': obj_id,
            'attributes_count': len(attributes),
            'schema_provided': schema is not None,
            'timestamp': datetime.now().isoformat()
        }
        self.validation_calls.append(validation_call)
        
        if not schema:
            return {'valid': True, 'errors': []}
        
        errors = []
        
        # Проверка присутствующих атрибутов
        for attr_name, attr_value in attributes.items():
            if attr_name in schema:
                attr_schema = schema[attr_name]
                validation_error = self._validate_single_attribute(
                    attr_name, attr_value, attr_schema
                )
                if validation_error:
                    errors.append(validation_error)
        
        # Проверка обязательных отсутствующих полей
        for attr_name, attr_schema in schema.items():
            if attr_schema.get('required', False) and attr_name not in attributes:
                errors.append(f"Required attribute '{attr_name}' is missing")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    def query_by_attrs(self, filter_expression: str) -> List[str]:
        """Запрос объектов по атрибутам."""
        matching_ids = []
        
        for obj_id, attrs in self.stored_attributes.items():
            if self._evaluate_filter(attrs, filter_expression):
                matching_ids.append(obj_id)
        
        return matching_ids
    
    def bulk_set_attribute(
        self,
        filter_condition: str,
        attribute_name: str,
        value: Any
    ) -> Dict[str, Any]:
        """Массовое установка атрибута."""
        matching_ids = self.query_by_attrs(filter_condition)
        updated_count = 0
        
        for obj_id in matching_ids:
            if obj_id in self.stored_attributes:
                self.stored_attributes[obj_id][attribute_name] = value
                updated_count += 1
        
        operation_info = {
            'operation': 'bulk_set',
            'attribute': attribute_name,
            'value': value,
            'filter': filter_condition,
            'updated_count': updated_count,
            'timestamp': datetime.now().isoformat()
        }
        self.bulk_operations.append(operation_info)
        
        return {
            'updated_count': updated_count,
            'matching_objects': len(matching_ids)
        }
    
    def bulk_update_attrs(self, updates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Массовое обновление атрибутов по условиям."""
        total_updated = 0
        
        for update in updates:
            filter_condition = update['filter']
            attrs_to_set = update['set']
            
            matching_ids = self.query_by_attrs(filter_condition)
            
            for obj_id in matching_ids:
                if obj_id in self.stored_attributes:
                    for attr_name, attr_value in attrs_to_set.items():
                        if attr_name.startswith('attrs_vals.'):
                            # Обновление вложенного атрибута
                            attr_path = attr_name[11:]  # Убираем 'attrs_vals.'
                            self._set_nested_value(
                                self.stored_attributes[obj_id],
                                attr_path,
                                attr_value
                            )
                        else:
                            self.stored_attributes[obj_id][attr_name] = attr_value
                    total_updated += 1
        
        operation_info = {
            'operation': 'bulk_update_attrs',
            'updates_count': len(updates),
            'total_updated': total_updated,
            'timestamp': datetime.now().isoformat()
        }
        self.bulk_operations.append(operation_info)
        
        return {
            'total_updated': total_updated,
            'operations_processed': len(updates)
        }
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """Получение значения по вложенному пути."""
        keys = path.split('.')
        current = data
        
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None
        
        return current
    
    def _set_nested_value(self, data: Dict[str, Any], path: str, value: Any) -> None:
        """Установка значения по вложенному пути."""
        keys = path.split('.')
        current = data
        
        # Создание промежуточных словарей если они отсутствуют
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        # Установка финального значения
        current[keys[-1]] = value
    
    def _unset_nested_value(self, data: Dict[str, Any], path: str) -> None:
        """Удаление значения по вложенному пути."""
        keys = path.split('.')
        current = data
        
        # Навигация до родительского объекта
        for key in keys[:-1]:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return  # Путь не существует
        
        # Удаление финального ключа
        if isinstance(current, dict) and keys[-1] in current:
            del current[keys[-1]]
    
    def _deep_merge(self, target: Dict[str, Any], source: Dict[str, Any]) -> Dict[str, Any]:
        """Глубокое слияние словарей."""
        result = deepcopy(target)
        
        for key, value in source.items():
            if (key in result and 
                isinstance(result[key], dict) and 
                isinstance(value, dict)):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = deepcopy(value)
        
        return result
    
    def _validate_single_attribute(
        self,
        attr_name: str,
        attr_value: Any,
        attr_schema: Dict[str, Any]
    ) -> Optional[str]:
        """Валидация одного атрибута."""
        attr_type = attr_schema.get('type')
        
        # Проверка обязательности
        if attr_schema.get('required', False) and attr_value is None:
            return f"Attribute '{attr_name}' is required"
        
        if attr_value is None:
            return None
        
        # Проверка типа
        if attr_type == 'string' and not isinstance(attr_value, str):
            return f"Attribute '{attr_name}' must be a string"
        elif attr_type == 'integer' and not isinstance(attr_value, int):
            return f"Attribute '{attr_name}' must be an integer"
        elif attr_type == 'array' and not isinstance(attr_value, list):
            return f"Attribute '{attr_name}' must be an array"
        elif attr_type == 'object' and not isinstance(attr_value, dict):
            return f"Attribute '{attr_name}' must be an object"
        
        # Проверка диапазона для чисел
        if attr_type == 'integer' and isinstance(attr_value, int):
            min_val = attr_schema.get('min')
            max_val = attr_schema.get('max')
            
            if min_val is not None and attr_value < min_val:
                return f"Attribute '{attr_name}' must be >= {min_val}"
            if max_val is not None and attr_value > max_val:
                return f"Attribute '{attr_name}' must be <= {max_val}"
        
        # Валидация вложенных объектов
        if attr_type == 'object' and isinstance(attr_value, dict):
            properties = attr_schema.get('properties', {})
            for prop_name, prop_value in attr_value.items():
                if prop_name in properties:
                    nested_error = self._validate_single_attribute(
                        f"{attr_name}.{prop_name}", prop_value, properties[prop_name]
                    )
                    if nested_error:
                        return nested_error
        
        return None
    
    def _evaluate_filter(self, attrs: Dict[str, Any], filter_expression: str) -> bool:
        """Простая оценка фильтра (имитация)."""
        # Упрощенная реализация для тестов
        if 'brand == "Apple"' in filter_expression:
            return attrs.get('brand') == 'Apple'
        elif 'ram_gb >= 8' in filter_expression:
            return attrs.get('ram_gb', 0) >= 8
        elif 'features contains "5G"' in filter_expression:
            features = attrs.get('features', [])
            return '5G' in features if isinstance(features, list) else False
        elif 'specifications.camera_mp.main > 40' in filter_expression:
            camera_mp = self._get_nested_value(attrs, 'specifications.camera_mp.main')
            return camera_mp is not None and camera_mp > 40
        
        return True  # Дефолт для тестов


class MockDatasetForEAV:
    """Mock dataset репозитория с поддержкой EAV."""
    
    def __init__(self, dataset_code: str, transport):
        self.dataset_code = dataset_code
        self.transport = transport
        self.attribute_manager = MockAttributeManager()
        self.created_objects: Dict[str, Dict[str, Any]] = {}
        self.updated_objects: List[Dict[str, Any]] = []
    
    def create(
        self,
        data: Dict[str, Any],
        validate_attrs: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Создание объекта с EAV атрибутами."""
        obj_id = str(len(self.created_objects) + 1)
        
        # Валидация атрибутов если указана схема
        if validate_attrs and 'attrs_vals' in data:
            validation_result = self.attribute_manager.validate_attributes(
                obj_id, data['attrs_vals'], validate_attrs
            )
            
            if not validation_result['valid']:
                raise AttributeValidationError(validation_result['errors'])
        
        # Создание объекта
        obj_data = {**data, 'id': int(obj_id)}
        self.created_objects[obj_id] = obj_data
        
        # Сохранение EAV атрибутов
        if 'attrs_vals' in data:
            self.attribute_manager.set_attrs(obj_id, data['attrs_vals'])
        
        return obj_data
    
    def update(
        self,
        obj_id: int,
        data: Dict[str, Any],
        merge_attrs: bool = False
    ) -> Dict[str, Any]:
        """Обновление объекта с поддержкой слияния атрибутов."""
        obj_id_str = str(obj_id)
        
        if obj_id_str not in self.created_objects:
            raise ObjectNotFoundError(f"Object {obj_id} not found")
        
        # Обновление основных полей
        self.created_objects[obj_id_str].update(data)
        
        # Обновление EAV атрибутов
        if 'attrs_vals' in data:
            self.attribute_manager.set_attrs(
                obj_id_str, 
                data['attrs_vals'], 
                merge=merge_attrs
            )
            
            # Обновление attrs_vals в объекте
            if merge_attrs and 'attrs_vals' in self.created_objects[obj_id_str]:
                merged_attrs = self.attribute_manager._deep_merge(
                    self.created_objects[obj_id_str]['attrs_vals'],
                    data['attrs_vals']
                )
                self.created_objects[obj_id_str]['attrs_vals'] = merged_attrs
            else:
                self.created_objects[obj_id_str]['attrs_vals'] = data['attrs_vals']
        
        # Отслеживание обновлений
        update_info = {
            'obj_id': obj_id,
            'data': data,
            'merge_attrs': merge_attrs,
            'timestamp': datetime.now().isoformat()
        }
        self.updated_objects.append(update_info)
        
        return self.created_objects[obj_id_str]
    
    def get(self, obj_id: int) -> Dict[str, Any]:
        """Получение объекта с EAV атрибутами."""
        obj_id_str = str(obj_id)
        
        if obj_id_str not in self.created_objects:
            raise ObjectNotFoundError(f"Object {obj_id} not found")
        
        return self.created_objects[obj_id_str]
    
    def get_attr_safe(
        self,
        obj_id: int,
        attr_path: str,
        default: Any = None
    ) -> Any:
        """Безопасное получение атрибута по пути."""
        obj_id_str = str(obj_id)
        
        if obj_id_str not in self.created_objects:
            return default
        
        attrs = self.attribute_manager.get_attrs(obj_id_str)
        if attrs is None:
            return default
        
        return self.attribute_manager._get_nested_value(attrs, attr_path) or default
    
    def unset_attributes(self, obj_id: int, attr_paths: List[str]) -> None:
        """Удаление атрибутов."""
        obj_id_str = str(obj_id)
        
        if obj_id_str in self.created_objects:
            self.attribute_manager.unset_attributes(obj_id_str, attr_paths)
            
            # Обновление объекта
            if 'attrs_vals' in self.created_objects[obj_id_str]:
                for path in attr_paths:
                    self.attribute_manager._unset_nested_value(
                        self.created_objects[obj_id_str]['attrs_vals'],
                        path
                    )
    
    def bulk_set_attribute(
        self,
        filter_condition,
        attribute: str,
        value: Any
    ) -> Dict[str, Any]:
        """Массовая установка атрибута."""
        # Используем переданный filter_condition для поиска объектов
        return self.attribute_manager.bulk_set_attribute(
            filter_condition, attribute, value
        )
    
    def bulk_update_attrs(self, updates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Массовое обновление атрибутов."""
        return self.attribute_manager.bulk_update_attrs(updates)


class MockB3ClientForEAV:
    """Mock клиента B3SDK с поддержкой EAV."""
    
    def __init__(self):
        from test_uc001_crud_operations import MockHttpTransport
        self.transport = MockHttpTransport()
        self._datasets: Dict[str, MockDatasetForEAV] = {}
    
    def dataset(self, dataset_code: str) -> MockDatasetForEAV:
        """Получение dataset репозитория с EAV поддержкой."""
        if dataset_code not in self._datasets:
            self._datasets[dataset_code] = MockDatasetForEAV(dataset_code, self.transport)
        
        return self._datasets[dataset_code]


# Исключения для EAV
class AttributeError(Exception):
    """Ошибка работы с атрибутами."""
    
    def __init__(self, path: str):
        super().__init__(f"Attribute not found: {path}")
        self.path = path


class AttributeValidationError(Exception):
    """Ошибка валидации атрибутов."""
    
    def __init__(self, invalid_attrs: List[str]):
        super().__init__(f"Invalid attributes: {', '.join(invalid_attrs)}")
        self.invalid_attrs = invalid_attrs


class JSONPathError(Exception):
    """Ошибка JSON пути."""
    
    def __init__(self, path: str, message: str):
        super().__init__(f"JSON path error '{path}': {message}")
        self.path = path
        self.message = message


class ObjectNotFoundError(Exception):
    """Объект не найден."""
    pass


class TestEAVBasicOperations(unittest.TestCase):
    """Тесты базовых операций с EAV атрибутами."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForEAV()
        self.products = self.client.dataset("products")
        
    def test_create_object_with_eav_attributes(self):
        """Тест создания объекта с EAV атрибутами."""
        product_data = {
            "name": "iPhone 15",
            "category": "smartphones",
            "attrs_vals": {
                "brand": "Apple",
                "screen_size": 6.1,
                "ram_gb": 8,
                "colors": ["black", "white", "blue"],
                "specifications": {
                    "processor": "A17 Pro",
                    "battery_mah": 3200,
                    "camera_mp": {"main": 48, "ultra_wide": 12}
                }
            }
        }
        
        # Создание продукта
        result = self.products.create(product_data)
        
        # Проверки
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['name'], 'iPhone 15')
        self.assertEqual(result['attrs_vals']['brand'], 'Apple')
        self.assertEqual(result['attrs_vals']['screen_size'], 6.1)
        self.assertEqual(len(result['attrs_vals']['colors']), 3)
        self.assertEqual(result['attrs_vals']['specifications']['processor'], 'A17 Pro')
        self.assertEqual(result['attrs_vals']['specifications']['camera_mp']['main'], 48)
        
        # Проверка сохранения в attribute manager
        attrs = self.products.attribute_manager.get_attrs(str(result['id']))
        self.assertEqual(attrs['brand'], 'Apple')
        self.assertEqual(attrs['specifications']['battery_mah'], 3200)
    
    def test_read_object_with_nested_attributes(self):
        """Тест чтения объекта с вложенными атрибутами."""
        # Создание продукта с вложенными атрибутами
        product_data = {
            "name": "Samsung Galaxy",
            "attrs_vals": {
                "brand": "Samsung",
                "specifications": {
                    "display": {
                        "size": 6.8,
                        "resolution": "3200x1440",
                        "type": "AMOLED"
                    },
                    "camera": {
                        "main": 108,
                        "ultrawide": 12,
                        "telephoto": 10
                    }
                }
            }
        }
        
        created = self.products.create(product_data)
        
        # Чтение созданного продукта
        fetched = self.products.get(created['id'])
        
        # Проверки вложенных атрибутов
        self.assertEqual(fetched['attrs_vals']['brand'], 'Samsung')
        self.assertEqual(
            fetched['attrs_vals']['specifications']['display']['size'], 
            6.8
        )
        self.assertEqual(
            fetched['attrs_vals']['specifications']['camera']['main'], 
            108
        )
        self.assertEqual(
            fetched['attrs_vals']['specifications']['display']['type'], 
            'AMOLED'
        )
    
    def test_update_eav_attributes_with_merge(self):
        """Тест обновления EAV атрибутов с слиянием."""
        # Создание продукта
        product_data = {
            "name": "Test Product",
            "attrs_vals": {
                "brand": "TestBrand",
                "price": 999,
                "specifications": {
                    "weight": 200,
                    "color": "black"
                }
            }
        }
        
        created = self.products.create(product_data)
        
        # Обновление с слиянием
        update_data = {
            "attrs_vals": {
                "price": 1299,  # Обновление существующего
                "discount": 10,  # Новый атрибут
                "specifications": {
                    "color": "white",  # Обновление вложенного
                    "material": "aluminum"  # Новый вложенный
                }
            }
        }
        
        updated = self.products.update(created['id'], update_data, merge_attrs=True)
        
        # Проверки слияния
        attrs = updated['attrs_vals']
        self.assertEqual(attrs['brand'], 'TestBrand')  # Сохранился
        self.assertEqual(attrs['price'], 1299)  # Обновился
        self.assertEqual(attrs['discount'], 10)  # Добавился
        self.assertEqual(attrs['specifications']['weight'], 200)  # Сохранился
        self.assertEqual(attrs['specifications']['color'], 'white')  # Обновился
        self.assertEqual(attrs['specifications']['material'], 'aluminum')  # Добавился
    
    def test_safe_attribute_access(self):
        """Тест безопасного доступа к атрибутам."""
        # Создание продукта
        product_data = {
            "name": "Test Product",
            "attrs_vals": {
                "existing_field": "value",
                "nested": {
                    "existing_nested": "nested_value"
                }
            }
        }
        
        created = self.products.create(product_data)
        
        # Безопасный доступ к существующим полям
        existing_value = self.products.get_attr_safe(
            created['id'], 
            'existing_field'
        )
        self.assertEqual(existing_value, 'value')
        
        nested_value = self.products.get_attr_safe(
            created['id'], 
            'nested.existing_nested'
        )
        self.assertEqual(nested_value, 'nested_value')
        
        # Безопасный доступ к несуществующим полям
        missing_value = self.products.get_attr_safe(
            created['id'], 
            'non_existent_field', 
            default='default_value'
        )
        self.assertEqual(missing_value, 'default_value')
        
        missing_nested = self.products.get_attr_safe(
            created['id'], 
            'nested.non_existent', 
            default=None
        )
        self.assertIsNone(missing_nested)
    
    def test_unset_attributes(self):
        """Тест удаления атрибутов."""
        # Создание продукта с различными атрибутами
        product_data = {
            "name": "Test Product",
            "attrs_vals": {
                "temporary_field": "to_be_removed",
                "permanent_field": "to_keep",
                "nested": {
                    "remove_this": "gone",
                    "keep_this": "stays"
                }
            }
        }
        
        created = self.products.create(product_data)
        
        # Удаление атрибутов
        self.products.unset_attributes(
            created['id'],
            ['temporary_field', 'nested.remove_this']
        )
        
        # Проверка удаления
        updated = self.products.get(created['id'])
        attrs = updated['attrs_vals']
        
        self.assertNotIn('temporary_field', attrs)
        self.assertIn('permanent_field', attrs)
        self.assertNotIn('remove_this', attrs['nested'])
        self.assertIn('keep_this', attrs['nested'])


class TestEAVSchemaValidation(unittest.TestCase):
    """Тесты валидации схемы EAV атрибутов."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForEAV()
        self.products = self.client.dataset("products")
        
        # Схема для валидации
        self.attribute_schema = {
            "brand": {"type": "string", "required": True},
            "ram_gb": {"type": "integer", "min": 2, "max": 64},
            "features": {"type": "array", "items": {"type": "string"}},
            "specifications": {
                "type": "object",
                "properties": {
                    "processor": {"type": "string"},
                    "battery_mah": {"type": "integer", "min": 1000}
                }
            }
        }
    
    def test_create_with_valid_attributes(self):
        """Тест создания с валидными атрибутами."""
        valid_data = {
            "name": "Valid Product",
            "attrs_vals": {
                "brand": "Apple",
                "ram_gb": 16,
                "features": ["5G", "wireless_charging"],
                "specifications": {
                    "processor": "A16 Bionic",
                    "battery_mah": 3200
                }
            }
        }
        
        # Создание с валидацией
        result = self.products.create(valid_data, validate_attrs=self.attribute_schema)
        
        # Проверки
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['attrs_vals']['brand'], 'Apple')
        self.assertEqual(result['attrs_vals']['ram_gb'], 16)
        
        # Проверка вызова валидации
        validation_calls = self.products.attribute_manager.validation_calls
        self.assertEqual(len(validation_calls), 1)
        self.assertTrue(validation_calls[0]['schema_provided'])
    
    def test_create_with_invalid_attributes(self):
        """Тест создания с невалидными атрибутами."""
        invalid_data = {
            "name": "Invalid Product",
            "attrs_vals": {
                # "brand" отсутствует (required)
                "ram_gb": 128,  # Превышает максимум
                "features": "not_an_array",  # Неверный тип
                "specifications": {
                    "processor": "Good Processor",
                    "battery_mah": 500  # Меньше минимума
                }
            }
        }
        
        # Попытка создания с валидацией
        with self.assertRaises(AttributeValidationError) as context:
            self.products.create(invalid_data, validate_attrs=self.attribute_schema)
        
        # Проверка ошибок валидации
        errors = context.exception.invalid_attrs
        self.assertGreater(len(errors), 0)
        
        # Проверка типов ошибок
        error_text = ' '.join(errors)
        self.assertIn("brand", error_text)  # Отсутствует обязательное поле
        self.assertIn("ram_gb", error_text)  # Превышение максимума
        self.assertIn("features", error_text)  # Неверный тип
        self.assertIn("battery_mah", error_text)  # Меньше минимума
    
    def test_partial_validation_success(self):
        """Тест частичной валидации с некоторыми валидными полями."""
        partial_data = {
            "name": "Partial Product",
            "attrs_vals": {
                "brand": "Samsung",  # Валидно
                "ram_gb": 8,  # Валидно
                "unknown_field": "some_value"  # Не в схеме, игнорируется
            }
        }
        
        # Создание с валидацией
        result = self.products.create(partial_data, validate_attrs=self.attribute_schema)
        
        # Проверки
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['attrs_vals']['brand'], 'Samsung')
        self.assertEqual(result['attrs_vals']['unknown_field'], 'some_value')


class TestEAVQueryOperations(unittest.TestCase):
    """Тесты запросов по EAV атрибутам."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForEAV()
        self.products = self.client.dataset("products")
        
        # Создание тестовых продуктов
        self.create_test_products()
    
    def create_test_products(self):
        """Создание тестовых продуктов."""
        products_data = [
            {
                "name": "iPhone 15",
                "attrs_vals": {
                    "brand": "Apple",
                    "ram_gb": 8,
                    "features": ["5G", "wireless_charging"],
                    "specifications": {
                        "camera_mp": {"main": 48, "ultra_wide": 12}
                    }
                }
            },
            {
                "name": "Galaxy S24",
                "attrs_vals": {
                    "brand": "Samsung",
                    "ram_gb": 12,
                    "features": ["5G", "fast_charging", "wireless_charging"],
                    "specifications": {
                        "camera_mp": {"main": 50, "ultra_wide": 12}
                    }
                }
            },
            {
                "name": "Pixel 8",
                "attrs_vals": {
                    "brand": "Google",
                    "ram_gb": 8,
                    "features": ["5G", "ai_features"],
                    "specifications": {
                        "camera_mp": {"main": 50, "ultra_wide": 12}
                    }
                }
            }
        ]
        
        for product_data in products_data:
            self.products.create(product_data)
    
    def test_query_by_simple_attribute(self):
        """Тест запроса по простому атрибуту."""
        # Поиск продуктов Apple
        apple_products = self.products.attribute_manager.query_by_attrs('brand == "Apple"')
        
        self.assertEqual(len(apple_products), 1)
        
        # Проверка результата
        product_attrs = self.products.attribute_manager.get_attrs(apple_products[0])
        self.assertEqual(product_attrs['brand'], 'Apple')
    
    def test_query_by_numeric_attribute(self):
        """Тест запроса по числовому атрибуту."""
        # Поиск продуктов с RAM >= 8GB
        high_ram_products = self.products.attribute_manager.query_by_attrs('ram_gb >= 8')
        
        self.assertEqual(len(high_ram_products), 3)  # Все созданные продукты
        
        # Проверка результатов
        for product_id in high_ram_products:
            attrs = self.products.attribute_manager.get_attrs(product_id)
            self.assertGreaterEqual(attrs['ram_gb'], 8)
    
    def test_query_by_array_attribute(self):
        """Тест запроса по массиву атрибутов."""
        # Поиск продуктов с поддержкой 5G
        five_g_products = self.products.attribute_manager.query_by_attrs('features contains "5G"')
        
        self.assertEqual(len(five_g_products), 3)  # Все созданные продукты имеют 5G
        
        # Проверка результатов
        for product_id in five_g_products:
            attrs = self.products.attribute_manager.get_attrs(product_id)
            self.assertIn('5G', attrs['features'])
    
    def test_query_by_nested_attribute(self):
        """Тест запроса по вложенному атрибуту."""
        # Поиск продуктов с основной камерой > 40MP
        high_camera_products = self.products.attribute_manager.query_by_attrs(
            'specifications.camera_mp.main > 40'
        )
        
        self.assertEqual(len(high_camera_products), 3)  # Все созданные продукты
        
        # Проверка результатов
        for product_id in high_camera_products:
            attrs = self.products.attribute_manager.get_attrs(product_id)
            main_camera = attrs['specifications']['camera_mp']['main']
            self.assertGreater(main_camera, 40)


class TestEAVBulkOperations(unittest.TestCase):
    """Тесты массовых операций с EAV атрибутами."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForEAV()
        self.products = self.client.dataset("products")
        
        # Создание тестовых продуктов
        for i in range(5):
            product_data = {
                "name": f"Product {i}",
                "attrs_vals": {
                    "brand": "Apple" if i < 3 else "Samsung",
                    "price": 1000 + i * 100,
                    "category": "smartphone"
                }
            }
            self.products.create(product_data)
    
    def test_bulk_set_attribute(self):
        """Тест массовой установки атрибута."""
        # Массовое добавление атрибута "updated" всем продуктам Apple
        result = self.products.bulk_set_attribute(
            filter_condition='brand == "Apple"',
            attribute="updated",
            value=True
        )
        
        # Проверка результата
        self.assertEqual(result['updated_count'], 3)  # 3 продукта Apple
        self.assertEqual(result['matching_objects'], 3)
        
        # Проверка операций
        bulk_ops = self.products.attribute_manager.bulk_operations
        self.assertEqual(len(bulk_ops), 1)
        self.assertEqual(bulk_ops[0]['operation'], 'bulk_set')
        self.assertEqual(bulk_ops[0]['attribute'], 'updated')
        self.assertTrue(bulk_ops[0]['value'])
    
    def test_bulk_update_attributes_by_conditions(self):
        """Тест массового обновления атрибутов по условиям."""
        updates = [
            {
                "filter": 'brand == "Apple"',
                "set": {"attrs_vals.warranty_years": 2}
            },
            {
                "filter": 'price > 1200',
                "set": {"attrs_vals.premium": True}
            }
        ]
        
        # Выполнение массового обновления
        result = self.products.bulk_update_attrs(updates)
        
        # Проверка результата
        self.assertGreater(result['total_updated'], 0)
        self.assertEqual(result['operations_processed'], 2)
        
        # Проверка операций
        bulk_ops = self.products.attribute_manager.bulk_operations
        self.assertEqual(len(bulk_ops), 1)
        self.assertEqual(bulk_ops[0]['operation'], 'bulk_update_attrs')
        self.assertEqual(bulk_ops[0]['updates_count'], 2)


class TestEAVComplexScenarios(unittest.TestCase):
    """Тесты сложных сценариев использования EAV."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForEAV()
        self.products = self.client.dataset("products")
    
    def test_dynamic_schema_evolution(self):
        """Тест эволюции динамической схемы."""
        # Версия 1: базовые атрибуты
        v1_data = {
            "name": "Evolving Product",
            "attrs_vals": {
                "name": "Product Alpha",
                "price": 999
            }
        }
        
        created = self.products.create(v1_data)
        
        # Версия 2: добавляем новые атрибуты
        v2_update = {
            "attrs_vals": {
                "category": "electronics",
                "features": ["new_feature_1", "new_feature_2"]
            }
        }
        
        self.products.update(created['id'], v2_update, merge_attrs=True)
        
        # Версия 3: изменяем структуру
        v3_update = {
            "attrs_vals": {
                "specifications": {
                    "dimensions": {"width": 150, "height": 75, "depth": 8},
                    "weight": 200,
                    "materials": ["aluminum", "glass"]
                },
                "pricing": {
                    "base_price": 999,
                    "currency": "USD",
                    "discounts": []
                }
            }
        }
        
        self.products.update(created['id'], v3_update, merge_attrs=True)
        
        # Проверка итоговой структуры
        final = self.products.get(created['id'])
        attrs = final['attrs_vals']
        
        # Проверка сохранения старых данных
        self.assertEqual(attrs['name'], 'Product Alpha')
        self.assertEqual(attrs['price'], 999)
        
        # Проверка добавленных данных
        self.assertEqual(attrs['category'], 'electronics')
        self.assertEqual(len(attrs['features']), 2)
        
        # Проверка вложенной структуры
        self.assertEqual(attrs['specifications']['weight'], 200)
        self.assertEqual(attrs['specifications']['dimensions']['width'], 150)
        self.assertEqual(len(attrs['specifications']['materials']), 2)
        self.assertEqual(attrs['pricing']['currency'], 'USD')
    
    def test_complex_json_operations(self):
        """Тест сложных операций с JSON структурами."""
        # Создание продукта с глубокой JSON структурой
        complex_data = {
            "name": "Complex Product",
            "attrs_vals": {
                "metadata": {
                    "technical": {
                        "performance": {
                            "cpu": {"cores": 8, "frequency": 3.2},
                            "gpu": {"model": "Advanced GPU", "memory": 8},
                            "memory": {"ram": 16, "storage": 512}
                        },
                        "connectivity": {
                            "wireless": ["wifi6", "bluetooth5", "5g"],
                            "ports": ["usb-c", "thunderbolt"],
                            "sensors": ["accelerometer", "gyroscope", "magnetometer"]
                        }
                    },
                    "marketing": {
                        "campaigns": [
                            {"name": "Launch Campaign", "budget": 100000, "active": True},
                            {"name": "Holiday Sale", "budget": 50000, "active": False}
                        ],
                        "target_demographics": {
                            "age_range": {"min": 25, "max": 45},
                            "interests": ["technology", "productivity", "gaming"]
                        }
                    }
                }
            }
        }
        
        created = self.products.create(complex_data)
        
        # Проверка доступа к глубоко вложенным полям
        cpu_cores = self.products.get_attr_safe(
            created['id'], 
            'metadata.technical.performance.cpu.cores'
        )
        self.assertEqual(cpu_cores, 8)
        
        # Проверка массивов в JSON
        wireless_tech = self.products.get_attr_safe(
            created['id'], 
            'metadata.technical.connectivity.wireless'
        )
        self.assertIn('5g', wireless_tech)
        self.assertEqual(len(wireless_tech), 3)
        
        # Обновление части глубокой структуры
        performance_update = {
            "attrs_vals": {
                "metadata": {
                    "technical": {
                        "performance": {
                            "cpu": {"cores": 12, "frequency": 3.8},  # Обновление CPU
                            "storage_type": "SSD"  # Новое поле
                        }
                    }
                }
            }
        }
        
        updated = self.products.update(created['id'], performance_update, merge_attrs=True)
        
        # Проверка обновления
        final_attrs = updated['attrs_vals']
        
        # CPU обновился
        self.assertEqual(final_attrs['metadata']['technical']['performance']['cpu']['cores'], 12)
        
        # GPU сохранился
        self.assertEqual(final_attrs['metadata']['technical']['performance']['gpu']['model'], 'Advanced GPU')
        
        # Память сохранилась
        self.assertEqual(final_attrs['metadata']['technical']['performance']['memory']['ram'], 16)
        
        # Новое поле добавилось
        self.assertEqual(final_attrs['metadata']['technical']['performance']['storage_type'], 'SSD')
        
        # Другие разделы сохранились
        self.assertEqual(len(final_attrs['metadata']['marketing']['campaigns']), 2)
    
    def test_migration_between_attribute_schemas(self):
        """Тест миграции между схемами атрибутов."""
        # Старая схема продукта
        old_product = {
            "name": "Legacy Product",
            "attrs_vals": {
                "price": 999,
                "color": "black",
                "size": "large",
                "features": ["feature1", "feature2"]
            }
        }
        
        created = self.products.create(old_product)
        
        # Миграция к новой схеме
        migration_update = {
            "attrs_vals": {
                # Переименование полей
                "pricing": {
                    "base_price": 999,  # Перенос из price
                    "currency": "USD"
                },
                "appearance": {
                    "primary_color": "black",  # Перенос из color
                    "size_category": "large"   # Перенос из size
                },
                "capabilities": ["feature1", "feature2"],  # Перенос из features
                
                # Новые поля
                "metadata": {
                    "schema_version": "2.0",
                    "migrated_at": datetime.now().isoformat()
                }
            }
        }
        
        # Обновление с новой структурой
        migrated = self.products.update(created['id'], migration_update, merge_attrs=True)
        
        # Удаление старых полей
        self.products.unset_attributes(
            created['id'],
            ['price', 'color', 'size', 'features']
        )
        
        # Проверка миграции
        final = self.products.get(created['id'])
        attrs = final['attrs_vals']
        
        # Старые поля удалены
        self.assertNotIn('price', attrs)
        self.assertNotIn('color', attrs)
        self.assertNotIn('size', attrs)
        self.assertNotIn('features', attrs)
        
        # Новая структура создана
        self.assertEqual(attrs['pricing']['base_price'], 999)
        self.assertEqual(attrs['appearance']['primary_color'], 'black')
        self.assertEqual(len(attrs['capabilities']), 2)
        self.assertEqual(attrs['metadata']['schema_version'], '2.0')


if __name__ == '__main__':
    unittest.main()