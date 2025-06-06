"""
Тесты для UC-005: Инициализация и конфигурация интеграции.
Покрывает создание, валидацию и управление жизненным циклом интеграций.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List, Optional
import json
import os
from datetime import datetime
from dataclasses import dataclass, field
import sys


from test_factories import (
    IntegrationConfigFactory, MockTransportFactory
)


@dataclass
class AttributeSchema:
    """Схема атрибута для dataset."""
    code: str
    name: str
    type: str
    required: bool = False
    unique: bool = False
    validators: List[str] = field(default_factory=list)
    reference_to: Optional[str] = None
    format: Optional[str] = None
    item_type: Optional[str] = None  # Для массивов


@dataclass
class DatasetSchema:
    """Схема dataset для интеграции."""
    code: str
    name: str
    description: str = ""
    attributes: List[AttributeSchema] = field(default_factory=list)
    statuses: List[Dict[str, str]] = field(default_factory=list)
    transitions: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_text_field(self, code: str, name: str, required: bool = False) -> None:
        """Добавление текстового поля."""
        self.attributes.append(AttributeSchema(
            code=code,
            name=name,
            type="text",
            required=required
        ))
    
    def add_reference_field(self, code: str, name: str, references: str) -> None:
        """Добавление ссылочного поля."""
        self.attributes.append(AttributeSchema(
            code=code,
            name=name,
            type="reference",
            reference_to=references
        ))
    
    def to_json(self) -> Dict[str, Any]:
        """Преобразование в JSON для API."""
        return {
            'code': self.code,
            'name': self.name,
            'description': self.description,
            'attributes': [
                {
                    'code': attr.code,
                    'name': attr.name,
                    'type': attr.type,
                    'required': attr.required,
                    'unique': attr.unique,
                    'validators': attr.validators,
                    'reference_to': attr.reference_to,
                    'format': attr.format,
                    'item_type': attr.item_type
                }
                for attr in self.attributes
            ],
            'statuses': self.statuses,
            'transitions': self.transitions
        }


class AttributeType:
    """Константы типов атрибутов."""
    TEXT = "text"
    EMAIL = "email"
    PHONE = "phone"
    REFERENCE = "reference"
    ARRAY = "array"
    NUMBER = "number"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    JSON = "json"


@dataclass
class IntegrationConfig:
    """Конфигурация интеграции."""
    code: str
    name: str
    description: str = ""
    settings: Dict[str, Any] = field(default_factory=dict)
    schemas: List[DatasetSchema] = field(default_factory=list)
    permissions: List[str] = field(default_factory=list)
    
    def validate(self) -> None:
        """Валидация конфигурации."""
        errors = []
        
        # Проверка обязательных полей
        if not self.code:
            errors.append("Integration code is required")
        if not self.name:
            errors.append("Integration name is required")
        
        # Проверка настроек
        required_settings = ['ACCESS_TOKEN', 'HOST']
        for setting in required_settings:
            if setting not in self.settings:
                errors.append(f"Required setting '{setting}' is missing")
        
        # Проверка схем
        for schema in self.schemas:
            schema_errors = self._validate_schema(schema)
            errors.extend(schema_errors)
        
        if errors:
            raise SchemaValidationError(errors)
    
    def _validate_schema(self, schema: DatasetSchema) -> List[str]:
        """Валидация схемы dataset."""
        errors = []
        
        if not schema.code:
            errors.append("Dataset code is required")
        if not schema.name:
            errors.append("Dataset name is required")
        
        # Проверка атрибутов
        attr_codes = set()
        for attr in schema.attributes:
            if attr.code in attr_codes:
                errors.append(f"Duplicate attribute code: {attr.code}")
            attr_codes.add(attr.code)
            
            if attr.type not in ['text', 'email', 'phone', 'reference', 'array', 'number', 'boolean', 'date', 'datetime', 'json']:
                errors.append(f"Invalid attribute type: {attr.type}")
            
            if attr.type == 'reference' and not attr.reference_to:
                errors.append(f"Reference attribute '{attr.code}' must specify reference_to")
        
        return errors


class MockSchemaValidator:
    """Mock объект для валидации схем."""
    
    def __init__(self):
        self.validation_calls: List[Dict[str, Any]] = []
        self.should_fail = False
        self.validation_errors: List[str] = []
    
    def validate(self, config: IntegrationConfig) -> Dict[str, Any]:
        """Валидация конфигурации интеграции."""
        validation_call = {
            'config_code': config.code,
            'schemas_count': len(config.schemas),
            'timestamp': datetime.now().isoformat()
        }
        self.validation_calls.append(validation_call)
        
        if self.should_fail:
            return {
                'valid': False,
                'errors': self.validation_errors or ['Validation failed'],
                'warnings': []
            }
        
        return {
            'valid': True,
            'errors': [],
            'warnings': []
        }
    
    def suggest_fixes(self, errors: List[str]) -> Dict[str, Any]:
        """Предложение исправлений для ошибок."""
        return {
            'auto_fixable': len(errors) // 2,
            'manual_fixes_needed': len(errors) - len(errors) // 2,
            'suggestions': [f"Fix: {error}" for error in errors[:3]]
        }
    
    def set_failure_mode(self, should_fail: bool, errors: List[str] = None) -> None:
        """Настройка режима ошибок."""
        self.should_fail = should_fail
        self.validation_errors = errors or []


class MockIntegrationManager:
    """Mock объект для управления интеграциями."""
    
    def __init__(self):
        self.transport = MockTransportFactory()
        self.validator = MockSchemaValidator()
        self.initialized_integrations: List[Dict[str, Any]] = []
        self.status_checks: List[Dict[str, Any]] = []
        self.schema_updates: List[Dict[str, Any]] = []
        self.rollback_calls: List[Dict[str, Any]] = []
        
    def initialize(self, config: IntegrationConfig) -> Dict[str, Any]:
        """Инициализация интеграции."""
        # Валидация
        validation_result = self.validator.validate(config)
        if not validation_result['valid']:
            raise InitializationError(
                validation_result['errors'],
                suggested_fixes=validation_result.get('suggestions', [])
            )
        
        # Регистрация схем
        datasets_created = []
        for schema in config.schemas:
            response = self.transport.request(
                'POST',
                '/api/integration/schemas/',
                json=schema.to_json()
            )
            
            if response['success']:
                datasets_created.append(schema.code)
            else:
                # Rollback при ошибке
                self._rollback_created_datasets(datasets_created)
                raise InitializationError([f"Failed to create schema: {schema.code}"])
        
        # Запрос прав доступа
        permissions_response = self.transport.request(
            'POST',
            '/api/integration/permissions/',
            json={'permissions': config.permissions}
        )
        
        permissions_requested = []
        if permissions_response['success']:
            permissions_requested = config.permissions
        
        # Сохранение информации об инициализации
        init_info = {
            'config_code': config.code,
            'status': 'pending_approval' if permissions_requested else 'active',
            'datasets_created': datasets_created,
            'permissions_requested': permissions_requested,
            'timestamp': datetime.now().isoformat(),
            'warnings': validation_result.get('warnings', [])
        }
        self.initialized_integrations.append(init_info)
        
        return init_info
    
    def check_integration_status(self, integration_code: str) -> Dict[str, Any]:
        """Проверка статуса интеграции."""
        status_check = {
            'integration_code': integration_code,
            'timestamp': datetime.now().isoformat()
        }
        self.status_checks.append(status_check)
        
        # Поиск интеграции
        integration = next(
            (i for i in self.initialized_integrations if i['config_code'] == integration_code),
            None
        )
        
        if not integration:
            return {
                'state': 'not_found',
                'error_message': f'Integration {integration_code} not found'
            }
        
        # Имитация проверки статуса
        response = self.transport.request(
            'GET',
            f'/api/integration/{integration_code}/status/'
        )
        
        if response['success']:
            return response['json']
        else:
            return {
                'state': 'error',
                'error_message': response['json'].get('error', 'Status check failed')
            }
    
    def update_schemas(
        self,
        integration_code: str,
        add_datasets: List[DatasetSchema] = None,
        update_datasets: List[DatasetSchema] = None,
        remove_datasets: List[str] = None
    ) -> Dict[str, Any]:
        """Обновление схем интеграции."""
        update_info = {
            'integration_code': integration_code,
            'add_count': len(add_datasets or []),
            'update_count': len(update_datasets or []),
            'remove_count': len(remove_datasets or []),
            'timestamp': datetime.now().isoformat()
        }
        self.schema_updates.append(update_info)
        
        # Имитация обновления
        operations = []
        
        # Добавление новых схем
        for schema in (add_datasets or []):
            response = self.transport.request(
                'POST',
                '/api/integration/schemas/',
                json=schema.to_json()
            )
            operations.append({
                'operation': 'add',
                'schema': schema.code,
                'success': response['success']
            })
        
        # Обновление существующих
        for schema in (update_datasets or []):
            response = self.transport.request(
                'PUT',
                f'/api/integration/schemas/{schema.code}/',
                json=schema.to_json()
            )
            operations.append({
                'operation': 'update',
                'schema': schema.code,
                'success': response['success']
            })
        
        # Удаление схем
        for schema_code in (remove_datasets or []):
            response = self.transport.request(
                'DELETE',
                f'/api/integration/schemas/{schema_code}/'
            )
            operations.append({
                'operation': 'remove',
                'schema': schema_code,
                'success': response['success']
            })
        
        successful_ops = [op for op in operations if op['success']]
        failed_ops = [op for op in operations if not op['success']]
        
        return {
            'total_operations': len(operations),
            'successful': len(successful_ops),
            'failed': len(failed_ops),
            'operations': operations
        }
    
    def rollback_initialization(self, integration_code: str) -> Dict[str, Any]:
        """Откат инициализации интеграции."""
        rollback_call = {
            'integration_code': integration_code,
            'timestamp': datetime.now().isoformat()
        }
        self.rollback_calls.append(rollback_call)
        
        # Поиск интеграции для отката
        integration = next(
            (i for i in self.initialized_integrations if i['config_code'] == integration_code),
            None
        )
        
        if not integration:
            return {'success': False, 'error': 'Integration not found'}
        
        # Удаление созданных схем
        datasets_removed = []
        for dataset_code in integration['datasets_created']:
            response = self.transport.request(
                'DELETE',
                f'/api/integration/schemas/{dataset_code}/'
            )
            
            if response['success']:
                datasets_removed.append(dataset_code)
        
        # Отзыв запросов на права
        permissions_revoked = []
        if integration['permissions_requested']:
            response = self.transport.request(
                'DELETE',
                f'/api/integration/{integration_code}/permissions/'
            )
            
            if response['success']:
                permissions_revoked = integration['permissions_requested']
        
        # Удаление из списка инициализированных
        self.initialized_integrations = [
            i for i in self.initialized_integrations 
            if i['config_code'] != integration_code
        ]
        
        return {
            'success': True,
            'datasets_removed': datasets_removed,
            'permissions_revoked': permissions_revoked
        }
    
    def _rollback_created_datasets(self, dataset_codes: List[str]) -> None:
        """Откат созданных dataset'ов при ошибке."""
        for dataset_code in dataset_codes:
            self.transport.request(
                'DELETE',
                f'/api/integration/schemas/{dataset_code}/'
            )
    
    def export_configuration(self, integration_code: str) -> Dict[str, Any]:
        """Экспорт конфигурации интеграции."""
        response = self.transport.request(
            'GET',
            f'/api/integration/{integration_code}/export/'
        )
        
        if response['success']:
            return response['json']
        else:
            raise ConfigurationError(f"Failed to export configuration: {response['json'].get('error')}")
    
    def import_configuration(
        self,
        config_data: Dict[str, Any],
        environment_overrides: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Импорт конфигурации в другую среду."""
        # Применение переопределений для среды
        if environment_overrides:
            config_data['settings'].update(environment_overrides)
        
        response = self.transport.request(
            'POST',
            '/api/integration/import/',
            json=config_data
        )
        
        if response['success']:
            return response['json']
        else:
            raise ConfigurationError(f"Failed to import configuration: {response['json'].get('error')}")


class MockB3ClientForIntegration:
    """Mock клиента B3SDK для интеграций."""
    
    def __init__(self, base_url: str = "https://api.big3.ru", token: str = "test_token"):
        self.base_url = base_url
        self.token = token
        self.integration_manager = MockIntegrationManager()
    
    @classmethod
    def from_config(cls, config: IntegrationConfig) -> 'MockB3ClientForIntegration':
        """Создание клиента из конфигурации."""
        client = cls(
            base_url=config.settings.get('HOST', 'https://api.big3.ru'),
            token=config.settings.get('ACCESS_TOKEN', 'default_token')
        )
        client._config = config
        return client
    
    def initialize(self) -> Dict[str, Any]:
        """Инициализация интеграции."""
        if not hasattr(self, '_config'):
            raise ConfigurationError("Client not created from config")
        
        return self.integration_manager.initialize(self._config)
    
    def check_integration_status(self) -> Dict[str, Any]:
        """Проверка статуса интеграции."""
        if not hasattr(self, '_config'):
            raise ConfigurationError("Client not created from config")
        
        return self.integration_manager.check_integration_status(self._config.code)
    
    def update_schemas(self, **kwargs) -> Dict[str, Any]:
        """Обновление схем интеграции."""
        if not hasattr(self, '_config'):
            raise ConfigurationError("Client not created from config")
        
        return self.integration_manager.update_schemas(self._config.code, **kwargs)
    
    def rollback_initialization(self) -> Dict[str, Any]:
        """Откат инициализации."""
        if not hasattr(self, '_config'):
            raise ConfigurationError("Client not created from config")
        
        return self.integration_manager.rollback_initialization(self._config.code)
    
    def export_configuration(self) -> Dict[str, Any]:
        """Экспорт конфигурации."""
        if not hasattr(self, '_config'):
            raise ConfigurationError("Client not created from config")
        
        return self.integration_manager.export_configuration(self._config.code)
    
    def import_configuration(self, config_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Импорт конфигурации."""
        return self.integration_manager.import_configuration(config_data, **kwargs)
    
    def fix_initialization_errors(self) -> Dict[str, Any]:
        """Исправление ошибок инициализации."""
        # Имитация автоматического исправления
        return {
            'fixed_issues': ['Missing required setting', 'Invalid schema field'],
            'remaining_issues': [],
            'auto_fixed': True
        }


# Исключения для интеграций
class SchemaValidationError(Exception):
    """Ошибка валидации схемы."""
    
    def __init__(self, validation_errors: List[str]):
        super().__init__(f"Schema validation failed: {len(validation_errors)} errors")
        self.validation_errors = validation_errors


class PermissionDeniedError(Exception):
    """Ошибка недостаточных прав."""
    
    def __init__(self, missing_permissions: List[str]):
        super().__init__(f"Missing permissions: {', '.join(missing_permissions)}")
        self.missing_permissions = missing_permissions


class ConfigurationError(Exception):
    """Ошибка конфигурации."""
    pass


class InitializationError(Exception):
    """Ошибка инициализации."""
    
    def __init__(self, errors: List[str], suggested_fixes: List[str] = None):
        super().__init__(f"Initialization failed: {len(errors)} errors")
        self.errors = errors
        self.suggested_fixes = suggested_fixes or []


class TestIntegrationConfigValidation(unittest.TestCase):
    """Тесты валидации конфигурации интеграции."""
    
    def test_valid_config_validation(self):
        """Тест валидации корректной конфигурации."""
        config = IntegrationConfig(
            code="test_integration",
            name="Test Integration",
            description="Test integration for unit tests",
            settings={
                'ACCESS_TOKEN': 'test_token_123',
                'HOST': 'api.big3.ru',
                'RABBITMQ_URL': 'amqp://localhost:5672'
            },
            schemas=[
                DatasetSchema(
                    code="test_items",
                    name="Test Items",
                    attributes=[
                        AttributeSchema(code="name", name="Name", type="text", required=True),
                        AttributeSchema(code="email", name="Email", type="email")
                    ]
                )
            ],
            permissions=[
                "datasets.test_items.create",
                "datasets.test_items.read"
            ]
        )
        
        # Валидация не должна вызвать исключений
        try:
            config.validate()
        except SchemaValidationError:
            self.fail("Valid config should not raise validation error")
    
    def test_invalid_config_validation(self):
        """Тест валидации некорректной конфигурации."""
        config = IntegrationConfig(
            code="",  # Пустой код
            name="",  # Пустое имя
            settings={},  # Отсутствуют обязательные настройки
            schemas=[
                DatasetSchema(
                    code="test_items",
                    name="Test Items",
                    attributes=[
                        AttributeSchema(code="field1", name="Field 1", type="invalid_type"),  # Неверный тип
                        AttributeSchema(code="field1", name="Field 1 Dup", type="text")  # Дублированный код
                    ]
                )
            ]
        )
        
        # Валидация должна вызвать исключение
        with self.assertRaises(SchemaValidationError) as context:
            config.validate()
        
        errors = context.exception.validation_errors
        self.assertGreater(len(errors), 0)
        
        # Проверка наличия ожидаемых ошибок
        error_messages = ' '.join(errors)
        self.assertIn('code is required', error_messages)
        self.assertIn('name is required', error_messages)
        self.assertIn('ACCESS_TOKEN', error_messages)
        self.assertIn('invalid_type', error_messages)
        self.assertIn('Duplicate', error_messages)
    
    def test_reference_field_validation(self):
        """Тест валидации ссылочных полей."""
        config = IntegrationConfig(
            code="test_integration",
            name="Test Integration",
            settings={'ACCESS_TOKEN': 'token', 'HOST': 'host'},
            schemas=[
                DatasetSchema(
                    code="test_items",
                    name="Test Items",
                    attributes=[
                        AttributeSchema(
                            code="parent",
                            name="Parent",
                            type="reference"
                            # Отсутствует reference_to
                        )
                    ]
                )
            ]
        )
        
        with self.assertRaises(SchemaValidationError) as context:
            config.validate()
        
        errors = context.exception.validation_errors
        self.assertTrue(any('reference_to' in error for error in errors))


class TestDatasetSchemaBuilder(unittest.TestCase):
    """Тесты построителя схем dataset."""
    
    def test_schema_builder_basic_fields(self):
        """Тест добавления базовых полей в схему."""
        schema = DatasetSchema(code="test_schema", name="Test Schema")
        
        # Добавление полей через helper методы
        schema.add_text_field("name", "Name", required=True)
        schema.add_reference_field("parent", "Parent", "test_schema")
        
        # Проверки
        self.assertEqual(len(schema.attributes), 2)
        
        name_field = schema.attributes[0]
        self.assertEqual(name_field.code, "name")
        self.assertEqual(name_field.type, "text")
        self.assertTrue(name_field.required)
        
        parent_field = schema.attributes[1]
        self.assertEqual(parent_field.code, "parent")
        self.assertEqual(parent_field.type, "reference")
        self.assertEqual(parent_field.reference_to, "test_schema")
    
    def test_schema_to_json_conversion(self):
        """Тест преобразования схемы в JSON."""
        schema = DatasetSchema(
            code="json_test",
            name="JSON Test",
            description="Test schema for JSON conversion"
        )
        
        schema.add_text_field("title", "Title", required=True)
        schema.attributes.append(AttributeSchema(
            code="tags",
            name="Tags",
            type="array",
            item_type="text"
        ))
        
        # Добавление статусов и переходов
        schema.statuses = [
            {"code": "draft", "name": "Draft"},
            {"code": "published", "name": "Published"}
        ]
        
        schema.transitions = [
            {"from": "draft", "to": "published", "code": "publish"}
        ]
        
        # Преобразование в JSON
        json_data = schema.to_json()
        
        # Проверки
        self.assertEqual(json_data['code'], 'json_test')
        self.assertEqual(json_data['name'], 'JSON Test')
        self.assertEqual(len(json_data['attributes']), 2)
        self.assertEqual(len(json_data['statuses']), 2)
        self.assertEqual(len(json_data['transitions']), 1)
        
        # Проверка атрибутов
        title_attr = next(attr for attr in json_data['attributes'] if attr['code'] == 'title')
        self.assertTrue(title_attr['required'])
        
        tags_attr = next(attr for attr in json_data['attributes'] if attr['code'] == 'tags')
        self.assertEqual(tags_attr['type'], 'array')
        self.assertEqual(tags_attr['item_type'], 'text')


class TestIntegrationInitialization(unittest.TestCase):
    """Тесты инициализации интеграции."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.config = IntegrationConfig(
            code="test_crm_integration",
            name="Test CRM Integration",
            description="Integration for testing",
            settings={
                'ACCESS_TOKEN': 'test_token_12345',
                'HOST': 'api.big3.ru',
                'RABBITMQ_URL': 'amqp://localhost:5672',
                'LOG_LEVEL': 'INFO'
            },
            schemas=[
                DatasetSchema(
                    code="crm_contacts",
                    name="CRM Contacts",
                    attributes=[
                        AttributeSchema(code="external_id", name="External ID", type="text", required=True, unique=True),
                        AttributeSchema(code="full_name", name="Full Name", type="text", required=True),
                        AttributeSchema(code="email", name="Email", type="email")
                    ],
                    statuses=[
                        {"code": "new", "name": "New"},
                        {"code": "synced", "name": "Synced"}
                    ]
                )
            ],
            permissions=[
                "datasets.crm_contacts.create",
                "datasets.crm_contacts.read",
                "datasets.crm_contacts.update"
            ]
        )
    
    def test_successful_initialization(self):
        """Тест успешной инициализации интеграции."""
        client = MockB3ClientForIntegration.from_config(self.config)
        
        # Настройка успешных ответов
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'crm_contacts_schema'})
        )
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_requested': True})
        )
        
        # Выполнение инициализации
        result = client.initialize()
        
        # Проверки
        self.assertEqual(result['config_code'], 'test_crm_integration')
        self.assertEqual(result['status'], 'pending_approval')
        self.assertIn('crm_contacts', result['datasets_created'])
        self.assertEqual(len(result['permissions_requested']), 3)
        self.assertIn('datasets.crm_contacts.create', result['permissions_requested'])
    
    def test_initialization_with_validation_error(self):
        """Тест инициализации с ошибкой валидации."""
        # Настройка валидатора на сбой
        client = MockB3ClientForIntegration.from_config(self.config)
        client.integration_manager.validator.set_failure_mode(
            True, 
            ['Invalid schema structure', 'Missing required field']
        )
        
        # Попытка инициализации
        with self.assertRaises(InitializationError) as context:
            client.initialize()
        
        self.assertEqual(len(context.exception.errors), 2)
        self.assertIn('Invalid schema structure', context.exception.errors)
    
    def test_initialization_with_schema_creation_failure(self):
        """Тест инициализации с ошибкой создания схемы."""
        client = MockB3ClientForIntegration.from_config(self.config)
        
        # Настройка ответа с ошибкой создания схемы
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_error_response(400, 'Schema creation failed')
        )
        
        # Попытка инициализации
        with self.assertRaises(InitializationError) as context:
            client.initialize()
        
        self.assertIn('Failed to create schema', str(context.exception))


class TestIntegrationStatusManagement(unittest.TestCase):
    """Тесты управления статусом интеграции."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.config = IntegrationConfigFactory.build()
        self.client = MockB3ClientForIntegration.from_config(self.config)
    
    def test_check_active_integration_status(self):
        """Тест проверки статуса активной интеграции."""
        # Предварительная инициализация
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'test_schema'})
        )
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_requested': True})
        )
        
        init_result = self.client.initialize()
        
        # Настройка ответа статуса как активного
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({
                'state': 'active',
                'last_activity': datetime.now().isoformat(),
                'health_status': 'healthy'
            })
        )
        
        # Проверка статуса
        status = self.client.check_integration_status()
        
        # Проверки
        self.assertEqual(status['state'], 'active')
        self.assertIn('last_activity', status)
        self.assertEqual(status['health_status'], 'healthy')
    
    def test_check_pending_integration_status(self):
        """Тест проверки статуса интеграции, ожидающей подтверждения."""
        # Инициализация
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'test_schema'})
        )
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_requested': True})
        )
        
        self.client.initialize()
        
        # Настройка ответа статуса как ожидающего подтверждения
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({
                'state': 'pending_approval',
                'pending_permissions': ['datasets.test.create', 'datasets.test.read'],
                'approval_url': 'https://admin.big3.ru/approvals/123'
            })
        )
        
        # Проверка статуса
        status = self.client.check_integration_status()
        
        # Проверки
        self.assertEqual(status['state'], 'pending_approval')
        self.assertEqual(len(status['pending_permissions']), 2)
        self.assertIn('approval_url', status)
    
    def test_check_error_integration_status(self):
        """Тест проверки статуса интеграции с ошибкой."""
        # Настройка ответа с ошибкой
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_error_response(500, 'Internal server error')
        )
        
        # Проверка статуса
        status = self.client.check_integration_status()
        
        # Проверки
        self.assertEqual(status['state'], 'error')
        self.assertIn('error_message', status)


class TestSchemaUpdatesAndMigration(unittest.TestCase):
    """Тесты обновления схем и миграции."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.config = IntegrationConfigFactory.build()
        self.client = MockB3ClientForIntegration.from_config(self.config)
        
        # Предварительная инициализация
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'test_schema'})
        )
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_requested': True})
        )
        
        self.client.initialize()
    
    def test_add_new_dataset_schema(self):
        """Тест добавления новой схемы dataset."""
        new_schema = DatasetSchema(
            code="new_dataset",
            name="New Dataset",
            attributes=[
                AttributeSchema(code="name", name="Name", type="text", required=True),
                AttributeSchema(code="description", name="Description", type="text")
            ]
        )
        
        # Настройка успешного ответа
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'new_dataset_schema'})
        )
        
        # Выполнение обновления
        result = self.client.update_schemas(add_datasets=[new_schema])
        
        # Проверки
        self.assertEqual(result['total_operations'], 1)
        self.assertEqual(result['successful'], 1)
        self.assertEqual(result['failed'], 0)
        
        # Проверка деталей операции
        add_operation = next(op for op in result['operations'] if op['operation'] == 'add')
        self.assertEqual(add_operation['schema'], 'new_dataset')
        self.assertTrue(add_operation['success'])
    
    def test_update_existing_dataset_schema(self):
        """Тест обновления существующей схемы dataset."""
        updated_schema = DatasetSchema(
            code="existing_dataset",
            name="Updated Dataset",
            attributes=[
                AttributeSchema(code="name", name="Name", type="text", required=True),
                AttributeSchema(code="new_field", name="New Field", type="text")  # Новое поле
            ]
        )
        
        # Настройка успешного ответа
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_updated': True})
        )
        
        # Выполнение обновления
        result = self.client.update_schemas(update_datasets=[updated_schema])
        
        # Проверки
        self.assertEqual(result['total_operations'], 1)
        self.assertEqual(result['successful'], 1)
        
        update_operation = next(op for op in result['operations'] if op['operation'] == 'update')
        self.assertEqual(update_operation['schema'], 'existing_dataset')
        self.assertTrue(update_operation['success'])
    
    def test_remove_dataset_schema(self):
        """Тест удаления схемы dataset."""
        # Настройка успешного ответа
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_deleted': True})
        )
        
        # Выполнение удаления
        result = self.client.update_schemas(remove_datasets=["old_dataset"])
        
        # Проверки
        self.assertEqual(result['total_operations'], 1)
        self.assertEqual(result['successful'], 1)
        
        remove_operation = next(op for op in result['operations'] if op['operation'] == 'remove')
        self.assertEqual(remove_operation['schema'], 'old_dataset')
        self.assertTrue(remove_operation['success'])
    
    def test_configuration_export_import(self):
        """Тест экспорта и импорта конфигурации."""
        # Экспорт
        export_data = {
            'integration_code': self.config.code,
            'schemas': [schema.to_json() for schema in self.config.schemas],
            'settings': self.config.settings,
            'permissions': self.config.permissions,
            'export_timestamp': datetime.now().isoformat()
        }
        
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response(export_data)
        )
        
        exported_config = self.client.export_configuration()
        
        # Проверка экспорта
        self.assertEqual(exported_config['integration_code'], self.config.code)
        self.assertIn('export_timestamp', exported_config)
        
        # Импорт в другую среду
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({
                'import_successful': True,
                'integration_id': 'imported_integration_123'
            })
        )
        
        environment_overrides = {
            'HOST': 'staging.big3.ru',
            'RABBITMQ_URL': 'amqp://staging-rabbitmq:5672'
        }
        
        import_result = self.client.import_configuration(
            exported_config,
            environment_overrides=environment_overrides
        )
        
        # Проверка импорта
        self.assertTrue(import_result['import_successful'])
        self.assertIn('integration_id', import_result)


class TestIntegrationErrorHandlingAndRecovery(unittest.TestCase):
    """Тесты обработки ошибок и восстановления интеграций."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.config = IntegrationConfigFactory.build()
        self.client = MockB3ClientForIntegration.from_config(self.config)
    
    def test_rollback_after_initialization_failure(self):
        """Тест отката после ошибки инициализации."""
        # Успешная инициализация сначала
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'test_schema'})
        )
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_requested': True})
        )
        
        init_result = self.client.initialize()
        self.assertEqual(init_result['status'], 'pending_approval')
        
        # Настройка успешных ответов для отката
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_deleted': True})
        )
        self.client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'permissions_revoked': True})
        )
        
        # Выполнение отката
        rollback_result = self.client.rollback_initialization()
        
        # Проверки
        self.assertTrue(rollback_result['success'])
        self.assertIn('datasets_removed', rollback_result)
        self.assertIn('permissions_revoked', rollback_result)
        
        # Проверка, что интеграция удалена из списка
        integrations = self.client.integration_manager.initialized_integrations
        remaining = [i for i in integrations if i['config_code'] == self.config.code]
        self.assertEqual(len(remaining), 0)
    
    def test_automatic_error_fixing(self):
        """Тест автоматического исправления ошибок."""
        # Имитация ошибки конфигурации
        self.client.integration_manager.validator.set_failure_mode(
            True,
            ['Missing required setting: WEBHOOK_URL', 'Invalid email format in admin_email']
        )
        
        # Попытка инициализации с ошибкой
        with self.assertRaises(InitializationError):
            self.client.initialize()
        
        # Автоматическое исправление
        fix_result = self.client.fix_initialization_errors()
        
        # Проверки
        self.assertTrue(fix_result['auto_fixed'])
        self.assertEqual(len(fix_result['fixed_issues']), 2)
        self.assertEqual(len(fix_result['remaining_issues']), 0)
    
    def test_partial_schema_creation_rollback(self):
        """Тест отката при частичном сбое создания схем."""
        # Конфигурация с несколькими схемами
        multi_schema_config = IntegrationConfig(
            code="multi_schema_test",
            name="Multi Schema Test",
            settings={'ACCESS_TOKEN': 'token', 'HOST': 'host'},
            schemas=[
                DatasetSchema(code="schema1", name="Schema 1"),
                DatasetSchema(code="schema2", name="Schema 2"),
                DatasetSchema(code="schema3", name="Schema 3")
            ]
        )
        
        client = MockB3ClientForIntegration.from_config(multi_schema_config)
        
        # Настройка ответов: первые две схемы успешно, третья с ошибкой
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'schema1_id'})
        )
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'schema_id': 'schema2_id'})
        )
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_error_response(400, 'Schema validation failed')
        )
        
        # Настройка ответов для отката (удаление созданных схем)
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'deleted': True})
        )
        client.integration_manager.transport.set_response(
            MockTransportFactory.create_success_response({'deleted': True})
        )
        
        # Попытка инициализации
        with self.assertRaises(InitializationError):
            client.initialize()
        
        # Проверка, что интеграция не была добавлена в список инициализированных
        integrations = client.integration_manager.initialized_integrations
        multi_schema_integrations = [
            i for i in integrations 
            if i['config_code'] == 'multi_schema_test'
        ]
        self.assertEqual(len(multi_schema_integrations), 0)


if __name__ == '__main__':
    unittest.main()