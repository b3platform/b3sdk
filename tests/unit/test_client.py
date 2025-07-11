#!/usr/bin/env python3
"""
Комплексные unit тесты для B3Client.

Тестирует всю функциональность клиента:
- Инициализация и конфигурация
- Фабричные методы создания
- Работа с datasets и схемами
- Mock режим и транспорт
- Управление ресурсами
- Обработка ошибок

Тесты следуют TDD принципам:
- Фокус на публичном API
- AAA паттерн (Arrange-Act-Assert)
- Информативные assertion сообщения
- Тестирование edge cases
"""
import unittest
import sys
from pathlib import Path
from unittest.mock import patch, Mock, MagicMock
from decimal import Decimal
from typing import Dict, Any

# Импортируем константы и базовый класс
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует инициализацию и конфигурацию B3Client с различными параметрами",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.token.TokenAuthProvider",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "configuration", "factory"],
    ai_hints={
        "when_to_modify": "При изменении конструктора B3Client или параметров инициализации",
        "when_to_delete": "Если изменится архитектура создания клиента",
        "when_to_add": "При добавлении новых параметров конфигурации клиента"
    }
)
class TestB3ClientInitialization(BaseUnitTest):
    """Тесты инициализации и конфигурации B3Client."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        # BaseUnitTest уже настраивает моки для DatasetRegistry
        
        # Создаем тестовую схему
        self.test_schema = self.create_test_schema({
            "id": {"type": "number", "required": True},
            "name": {"type": "string", "required": True}
        })
    
    def test_initialization_with_token(self):
        """Тест инициализации с Bearer токеном (обратная совместимость)."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client("https://api.test.com", "test_token")
        
        # Assert
        self.assertEqual(client.base_url, "https://api.test.com", 
                        "Base URL должен сохраняться без изменений")
        self.assertEqual(client.token, "test_token", 
                        "Token должен сохраняться для обратной совместимости")
        self.assertEqual(client.api_version, "v1", 
                        "Версия API по умолчанию должна быть v1")
        self.assertEqual(client.timeout, 30.0, 
                        "Таймаут по умолчанию должен быть 30 секунд")
        self.assertIsNotNone(client._auth_provider,
                            "Auth provider должен быть создан автоматически")
    
    def test_initialization_with_auth_provider(self):
        """Тест инициализации с auth_provider (новый способ)."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.token import TokenAuthProvider
        
        auth_provider = TokenAuthProvider("test_token")
        
        # Act
        client = B3Client("https://api.test.com", auth_provider=auth_provider)
        
        # Assert
        self.assertEqual(client.base_url, "https://api.test.com")
        self.assertIsNone(client.token, "Token не должен быть установлен при использовании auth_provider")
        self.assertIs(client._auth_provider, auth_provider)
    
    def test_initialization_with_custom_parameters(self):
        """Тест инициализации с кастомными параметрами."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client(
            "https://api.test.com",
            "test_token",
            api_version="v2",
            timeout=60.0
        )
        
        # Assert
        self.assertEqual(client.api_version, "v2")
        self.assertEqual(client.timeout, 60.0)
    
    def test_initialization_without_auth_fails(self):
        """Тест что инициализация без авторизации вызывает ошибку."""
        # Arrange
        from b3sdk import B3Client
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            B3Client("https://api.test.com")
        
        self.assertIn("token или auth_provider", str(context.exception),
                     "Ошибка должна указывать на необходимость авторизации")
    
    def test_initialization_with_both_auth_methods_fails(self):
        """Тест что нельзя использовать token и auth_provider одновременно."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.token import TokenAuthProvider
        
        auth_provider = TokenAuthProvider("test_token")
        
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            B3Client("https://api.test.com", "token", auth_provider=auth_provider)
        
        self.assertIn("одновременно", str(context.exception),
                     "Ошибка должна указывать на конфликт параметров")
    
    def test_str_representation(self):
        """Тест строкового представления клиента."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client("https://api.test.com", "test_token")
        
        # Act
        repr_str = repr(client)
        
        # Assert
        self.assertIn("B3Client", repr_str)
        self.assertIn("https://api.test.com", repr_str)
        self.assertIn("v1", repr_str)


@test_context(
    purpose="Тестирует работу с datasets, создание репозиториев и кеширование схем",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._types.exceptions.SchemaNotFoundError",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "dataset-discovery", "caching"],
    ai_hints={
        "when_to_modify": "При изменении логики создания или кеширования dataset репозиториев",
        "when_to_delete": "Если dataset API изменится кардинально",
        "when_to_add": "При добавлении новых методов работы с datasets"
    }
)
class TestB3ClientDatasets(BaseUnitTest):
    """Тесты работы с datasets."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        
        # Настраиваем mock схему
        from b3sdk._core.dataset_schema import DatasetSchema
        self.mock_schema = Mock(spec=DatasetSchema)
        self.mock_schema.model_code = TestDatasets.TERRITORIES.value
        self.mock_schema.dataset_code = TestDatasets.TERRITORIES.value
        self.mock_schema.validate_data = Mock()
        
        # Патчим DatasetRegistry.get_schema
        self.registry_patcher = patch('b3sdk.client.DatasetRegistry.get_schema')
        self.mock_get_schema = self.registry_patcher.start()
        self.mock_get_schema.return_value = self.mock_schema
        
        # Создаем клиент для тестов
        from b3sdk import B3Client
        self.client = B3Client("https://api.test.com", "test_token")
    
    def tearDown(self):
        """Очистка после тестов."""
        self.registry_patcher.stop()
        super().tearDown()
    
    def test_dataset_repository_creation(self):
        """Тест создания DatasetRepository через B3Client."""
        # Act
        dataset = self.client.dataset(TestDatasets.TERRITORIES.value)
        
        # Assert
        self.assertEqual(dataset.dataset_code, TestDatasets.TERRITORIES.value,
                        "Dataset code должен совпадать с запрошенным")
        self.assertEqual(dataset.full_dataset_code, 
                        f"wf__{TestDatasets.TERRITORIES.value}__{TestDatasets.TERRITORIES.value}",
                        "Full dataset code должен включать префикс wf__ и model name")
        self.assertIsNotNone(dataset.transport, "Transport должен быть инициализирован")
    
    def test_dataset_repository_caching(self):
        """Тест кеширования DatasetRepository."""
        # Act
        dataset1 = self.client.dataset(TestDatasets.TERRITORIES.value)
        dataset2 = self.client.dataset(TestDatasets.TERRITORIES.value)
        
        # Assert - должны получить тот же объект
        self.assertIs(dataset1, dataset2, "Повторный вызов должен вернуть закешированный объект")
        
        # Проверяем что get_schema вызывался только один раз
        self.mock_get_schema.assert_called_once_with(TestDatasets.TERRITORIES.value)
    
    def test_dataset_with_missing_schema(self):
        """Тест обработки отсутствующей схемы dataset."""
        # Arrange
        from b3sdk import SchemaNotFoundError
        
        self.mock_get_schema.return_value = None
        
        # Act & Assert
        with self.assertRaises(SchemaNotFoundError) as context:
            self.client.dataset("non_existent_dataset")
        
        self.assertIn("non_existent_dataset", str(context.exception))
    
    def test_dataset_with_deprecated_model_name(self):
        """Тест что параметр model_name вызывает ошибку (deprecated)."""
        # Act & Assert
        with self.assertRaises(ValueError) as context:
            self.client.dataset(TestDatasets.TERRITORIES.value, model_name="old_model")
        
        self.assertIn("deprecated", str(context.exception),
                     "Ошибка должна указывать что параметр устарел")
    
    def test_discover_datasets(self):
        """Тест обнаружения доступных datasets."""
        # Arrange
        mock_schemas = {
            TestDatasets.TERRITORIES.value: self.mock_schema,
            TestDatasets.PARTICIPANTS.value: Mock(dataset_name="Participants")
        }
        
        with patch('b3sdk.client.DatasetRegistry.discover_datasets', return_value=mock_schemas):
            # Act
            schemas = self.client.discover_datasets()
            
            # Assert
            self.assertEqual(len(schemas), 2)
            self.assertIn(TestDatasets.TERRITORIES.value, schemas)
            self.assertIn(TestDatasets.PARTICIPANTS.value, schemas)
    
    def test_discover_datasets_handles_errors(self):
        """Тест что discover_datasets возвращает пустой словарь при ошибках."""
        # Arrange
        with patch('b3sdk.client.DatasetRegistry.discover_datasets', side_effect=Exception("Test error")):
            # Act
            schemas = self.client.discover_datasets()
            
            # Assert
            self.assertEqual(schemas, {}, "При ошибке должен вернуться пустой словарь")


@test_context(
    purpose="Тестирует фабричные методы создания B3Client и режимы авторизации",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "b3sdk._transport.auth.jwt.JWTAuthProvider",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "factory", "auth"],
    ai_hints={
        "when_to_modify": "При добавлении новых фабричных методов или изменении auth провайдеров",
        "when_to_delete": "Если фабричные методы заменены другим способом создания",
        "when_to_add": "При поддержке новых методов авторизации"
    }
)
class TestB3ClientFactoryMethods(BaseUnitTest):
    """Тесты фабричных методов создания клиента."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        
        # Мокаем HttpTransport
        self.transport_patcher = patch('b3sdk.client.HttpTransport')
        self.mock_transport_class = self.transport_patcher.start()
        self.mock_transport = Mock()
        self.mock_transport_class.return_value = self.mock_transport
        
        # Мокаем AuthenticatedTransport
        self.auth_transport_patcher = patch('b3sdk.client.AuthenticatedTransport')
        self.mock_auth_transport_class = self.auth_transport_patcher.start()
        self.mock_auth_transport = Mock()
        self.mock_auth_transport_class.return_value = self.mock_auth_transport
    
    def tearDown(self):
        """Очистка после тестов."""
        self.transport_patcher.stop()
        self.auth_transport_patcher.stop()
        super().tearDown()
    
    def test_from_token_factory(self):
        """Тест создания клиента через from_token."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client.from_token("https://api.test.com", "test_token")
        
        # Assert
        self.assertEqual(client.base_url, "https://api.test.com")
        self.assertIsNotNone(client._auth_provider)
        self.assertIs(client._transport, self.mock_auth_transport)
        
        # Проверяем что HttpTransport создан с правильными параметрами
        self.mock_transport_class.assert_called_once()
        call_args = self.mock_transport_class.call_args
        self.assertEqual(call_args.kwargs['base_url'], "https://api.test.com")
        self.assertEqual(call_args.kwargs['timeout'], 30.0)
    
    def test_from_token_with_mock_mode_disabled(self):
        """Тест создания клиента с явным отключением mock режима."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client.from_token(
            "https://api.test.com", 
            "test_token",
            use_mock=False  # Явно отключаем mock режим
        )
        
        # Assert
        # Проверяем что force_real_requests=True передан в HttpTransport
        call_args = self.mock_transport_class.call_args
        self.assertTrue(call_args.kwargs.get('force_real_requests'),
                       "force_real_requests должен быть True при use_mock=False")
    
    def test_from_token_with_mock_mode_enabled(self):
        """Тест создания клиента с явным включением mock режима."""
        # Arrange
        from b3sdk import B3Client
        
        # Act
        client = B3Client.from_token(
            "https://api.test.com", 
            "test_token",
            use_mock=True  # Явно включаем mock режим
        )
        
        # Assert
        # При use_mock=True, force_real_requests должен быть False
        call_args = self.mock_transport_class.call_args
        self.assertFalse(call_args.kwargs.get('force_real_requests'),
                        "force_real_requests должен быть False при use_mock=True")
    
    def test_from_credentials_factory(self):
        """Тест создания клиента через from_credentials."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.credentials import CredentialsAuthProvider
        
        with patch('b3sdk.client.CredentialsAuthProvider') as mock_cred_provider:
            mock_provider = Mock(spec=CredentialsAuthProvider)
            mock_cred_provider.return_value = mock_provider
            
            # Act
            client = B3Client.from_credentials(
                "https://api.test.com",
                "test_user",
                "test_password"
            )
            
            # Assert
            self.assertEqual(client.base_url, "https://api.test.com")
            mock_cred_provider.assert_called_once_with(
                "https://api.test.com", "test_user", "test_password"
            )
    
    def test_from_jwt_factory(self):
        """Тест создания клиента через from_jwt."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._transport.auth.jwt import JWTAuthProvider
        
        jwt_payload = {
            "user": {"esiaId": "123", "email": "test@example.com"},
            "roles": ["admin"],
            "org": {"inn": "1234567890"}
        }
        private_key = "test_private_key"
        
        with patch('b3sdk.client.JWTAuthProvider') as mock_jwt_provider:
            mock_provider = Mock(spec=JWTAuthProvider)
            mock_jwt_provider.return_value = mock_provider
            
            # Act
            client = B3Client.from_jwt(
                "https://api.test.com",
                jwt_payload,
                private_key
            )
            
            # Assert
            self.assertEqual(client.base_url, "https://api.test.com")
            mock_jwt_provider.assert_called_once_with(
                "https://api.test.com", jwt_payload, private_key
            )


@test_context(
    purpose="Тестирует массовые операции создания объектов в datasets",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.mock.Mock",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "bulk-operations", "crud"],
    ai_hints={
        "when_to_modify": "При изменении логики bulk операций или обработки ошибок",
        "when_to_delete": "Если bulk операции перенесены в отдельный модуль",
        "when_to_add": "При добавлении новых типов массовых операций"
    }
)
class TestB3ClientBulkOperations(BaseUnitTest):
    """Тесты массовых операций."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        
        # Создаем клиент
        from b3sdk import B3Client
        self.client = B3Client("https://api.test.com", "test_token")
        
        # Мокаем dataset repository
        self.mock_repository = Mock()
        self.mock_repository.create = Mock(side_effect=lambda x: {"id": x.get("id", 1), **x})
        
        # Патчим client.dataset чтобы вернуть наш mock
        self.client.dataset = Mock(return_value=self.mock_repository)
    
    def test_bulk_create_success(self):
        """Тест успешного массового создания объектов."""
        # Arrange
        items = [
            {"id": 1, "name": "Item 1"},
            {"id": 2, "name": "Item 2"},
            {"id": 3, "name": "Item 3"}
        ]
        
        # Act
        result = self.client.bulk_create(TestDatasets.TEST_DATASET.value, items)
        
        # Assert
        self.assertEqual(result['total'], 3)
        self.assertEqual(result['success_count'], 3)
        self.assertEqual(result['error_count'], 0)
        self.assertEqual(len(result['created_objects']), 3)
        
        # Проверяем что create был вызван для каждого элемента
        self.assertEqual(self.mock_repository.create.call_count, 3)
    
    def test_bulk_create_with_partial_errors(self):
        """Тест массового создания с частичными ошибками."""
        # Arrange
        items = [
            {"id": 1, "name": "Item 1"},
            {"id": 2, "name": "Item 2"},
            {"id": 3, "name": "Item 3"}
        ]
        
        # Настраиваем mock чтобы второй вызов вызывал ошибку
        def create_side_effect(data):
            if data.get("id") == 2:
                raise Exception("Test error")
            return {"id": data.get("id", 1), **data}
        
        self.mock_repository.create.side_effect = create_side_effect
        
        # Act
        result = self.client.bulk_create(TestDatasets.TEST_DATASET.value, items)
        
        # Assert
        self.assertEqual(result['total'], 3)
        self.assertEqual(result['success_count'], 2, "Должно быть 2 успешных создания")
        self.assertEqual(result['error_count'], 1, "Должна быть 1 ошибка")
        self.assertEqual(len(result['created_objects']), 2)
    
    def test_get_dataset_structure(self):
        """Тест получения структуры dataset с новой реализацией."""
        # Мокаем DatasetRegistry чтобы он возвращал None (схема не найдена)
        with patch('b3sdk.client.DatasetRegistry.get_schema') as mock_get_schema:
            mock_get_schema.return_value = None
            
            # Act
            structure = self.client.get_dataset_structure(TestDatasets.TEST_DATASET.value)
            
            # Assert - проверяем базовую структуру для несуществующего датасета
            self.assertEqual(structure['code'], TestDatasets.TEST_DATASET.value)
            self.assertEqual(structure['name'], TestDatasets.TEST_DATASET.value.replace('_', ' ').title())
            self.assertIn('fields', structure)
            self.assertEqual(structure['fields'], {})
            self.assertIsNone(structure.get('description'))


@test_context(
    purpose="Тестирует управление ресурсами B3Client и context manager",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.mock.Mock",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении логики управления ресурсами или context manager",
        "when_to_delete": "Если управление ресурсами упростится",
        "when_to_add": "При добавлении новых ресурсов для управления"
    }
)
class TestB3ClientResourceManagement(BaseUnitTest):
    """Тесты управления ресурсами и контекстного менеджера."""
    
    def test_context_manager_support(self):
        """Тест поддержки context manager (with statement)."""
        # Arrange
        from b3sdk import B3Client
        
        mock_close = Mock()
        
        # Act
        with B3Client("https://api.test.com", "test_token") as client:
            # Подменяем метод close для проверки вызова
            client.close = mock_close
            
            # Assert - внутри контекста клиент должен работать
            self.assertIsNotNone(client)
            self.assertEqual(client.base_url, "https://api.test.com")
        
        # Assert - после выхода должен быть вызван close
        mock_close.assert_called_once()
    
    def test_close_method_with_transport(self):
        """Тест закрытия ресурсов с инициализированным транспортом."""
        # Arrange
        from b3sdk import B3Client
        
        mock_transport = Mock()
        mock_transport.close = Mock()
        
        client = B3Client("https://api.test.com", "test_token", transport=mock_transport)
        
        # Act
        client.close()
        
        # Assert
        mock_transport.close.assert_called_once()
    
    def test_close_method_with_authenticated_transport(self):
        """Тест закрытия ресурсов с AuthenticatedTransport."""
        # Arrange
        from b3sdk import B3Client
        
        # Создаем mock для базового транспорта
        mock_base_transport = Mock()
        mock_base_transport.close = Mock()
        
        # Создаем mock для AuthenticatedTransport БЕЗ метода close
        mock_auth_transport = Mock(spec=['base_transport'])  # Указываем что у него нет close
        mock_auth_transport.base_transport = mock_base_transport
        
        client = B3Client("https://api.test.com", "test_token", transport=mock_auth_transport)
        
        # Act
        client.close()
        
        # Assert
        mock_base_transport.close.assert_called_once()
    
    def test_close_method_without_transport(self):
        """Тест закрытия ресурсов без инициализированного транспорта."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        # Убеждаемся что транспорт не инициализирован
        self.assertIsNone(client._transport)
        
        # Act & Assert - не должно быть ошибок
        client.close()
    
    def test_del_method_calls_close(self):
        """Тест что __del__ вызывает close."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        mock_close = Mock()
        client.close = mock_close
        
        # Act
        client.__del__()
        
        # Assert
        mock_close.assert_called_once()
    
    def test_del_method_handles_exceptions(self):
        """Тест что __del__ обрабатывает исключения."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        client.close = Mock(side_effect=Exception("Test error"))
        
        # Act & Assert - не должно быть исключений
        client.__del__()


@test_context(
    purpose="Тестирует интеграцию B3Client с транспортом и ленивую инициализацию",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "_transport"],
    ai_hints={
        "when_to_modify": "При изменении логики ленивой инициализации транспорта",
        "when_to_delete": "Если транспорт станет обязательным для инициализации",
        "when_to_add": "При поддержке новых типов транспорта"
    }
)
class TestB3ClientTransportIntegration(BaseUnitTest):
    """Тесты интеграции клиента с транспортом."""
    
    def test_lazy_transport_initialization(self):
        """Тест ленивой инициализации транспорта."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        
        # Assert - транспорт не инициализирован сразу
        self.assertIsNone(client._transport)
        
        # Act - обращение к свойству transport
        transport = client.transport
        
        # Assert - транспорт инициализирован
        self.assertIsNotNone(transport)
        self.assertIs(client.transport, transport, "Повторное обращение должно вернуть тот же объект")
    
    def test_custom_transport_injection(self):
        """Тест инъекции кастомного транспорта."""
        # Arrange
        from b3sdk import B3Client
        from b3sdk._core.dataset_schema import DatasetSchema
        
        # Создаем mock транспорт
        mock_transport = Mock()
        mock_transport.request.return_value = {
            'success': True,
            'status_code': 200,
            'json': {'id': 1, 'name': 'Test'},
            'headers': {}
        }
        
        # Создаем mock схему
        mock_schema = Mock(spec=DatasetSchema)
        mock_schema.model_code = TestDatasets.TEST_DATASET.value
        mock_schema.dataset_code = TestDatasets.TEST_DATASET.value  
        mock_schema.validate_data = Mock()
        
        # Патчим get_schema
        with patch('b3sdk.client.DatasetRegistry.get_schema', return_value=mock_schema):
            # Act
            client = B3Client("https://api.test.com", "test_token", transport=mock_transport)
            
            # Assert
            self.assertIs(client.transport, mock_transport)
            
            # Проверяем что кастомный транспорт используется
            dataset = client.dataset(TestDatasets.TEST_DATASET.value)
            result = dataset.create({"name": "Test"})
            
            # Assert
            mock_transport.request.assert_called()
            self.assertEqual(result['id'], 1)
            self.assertEqual(result['name'], 'Test')


@test_context(
    purpose="Тестирует создание и использование исключений B3SDK",
    covers=[
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.NotFoundError",
        "b3sdk._types.exceptions.PermissionError",
        "b3sdk._types.exceptions.NetworkError"
    ],
    depends_on=[
        "b3sdk._types.exceptions.B3SDKException",
        "b3sdk._types.exceptions.ValidationError",
        "b3sdk._types.exceptions.NotFoundError",
        "b3sdk._types.exceptions.PermissionError",
        "b3sdk._types.exceptions.NetworkError",
        "b3sdk._types.exceptions.SchemaValidationError",
        "b3sdk._types.exceptions.PermissionDeniedError",
        "b3sdk._types.exceptions.ConfigurationError",
        "b3sdk._types.exceptions.InitializationError",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении новых исключений или изменении иерархии ошибок",
        "when_to_delete": "Если система исключений кардинально изменится",
        "when_to_add": "При создании новых типов исключений"
    }
)
class TestB3SDKExceptions(BaseUnitTest):
    """Тесты исключений B3SDK."""
    
    def test_exception_imports(self):
        """Тест импорта всех исключений."""
        # Act & Assert - импорты не должны вызывать ошибок
        from b3sdk import (
            B3SDKException,
            ValidationError,
            NotFoundError,
            PermissionError,
            NetworkError,
            SchemaValidationError,
            PermissionDeniedError,
            ConfigurationError,
            InitializationError
        )
    
    def test_validation_error_creation(self):
        """Тест создания ValidationError с деталями."""
        # Arrange
        from b3sdk import ValidationError
        
        validation_errors = {
            "name": ["Field is required"],
            "email": ["Invalid email format"]
        }
        
        # Act
        error = ValidationError(validation_errors)
        
        # Assert
        self.assertIn("Validation failed", str(error))
        self.assertEqual(error.validation_errors, validation_errors)
        self.assertEqual(error.validation_errors["name"], ["Field is required"])
    
    def test_not_found_error(self):
        """Тест NotFoundError."""
        # Arrange & Act
        from b3sdk import NotFoundError
        error = NotFoundError("User", "123")
        
        # Assert
        self.assertIn("User", str(error))
        self.assertIn("123", str(error))
        # Проверяем через details, так как атрибуты не сохраняются напрямую
        self.assertEqual(error.details.get('resource_type'), "User")
        self.assertEqual(error.details.get('resource_id'), "123")
    
    def test_permission_error(self):
        """Тест PermissionError."""
        # Arrange & Act
        from b3sdk import PermissionError
        error = PermissionError("admin", "Insufficient privileges")
        
        # Assert
        self.assertEqual(error.required_permission, "admin")
        self.assertIn("Insufficient privileges", str(error))
    
    def test_network_error(self):
        """Тест NetworkError."""
        # Arrange & Act
        from b3sdk import NetworkError
        error = NetworkError(404, "Not Found")
        
        # Assert
        # NetworkError сохраняет status_code как атрибут
        self.assertEqual(error.status_code, 404)
        self.assertIn("Not Found", str(error))


@test_context(
    purpose="Тестирует HTTP транспорт с инициализацией и mock режимом",
    covers=["b3sdk._transport.http.HttpTransport"],
    depends_on=[
        "b3sdk._transport.http.HttpTransport",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "_transport", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении HttpTransport или mock режима в тестах",
        "when_to_delete": "Если HttpTransport заменен другой реализацией",
        "when_to_add": "При добавлении новых методов транспорта"
    }
)
class TestHttpTransport(BaseUnitTest):
    """Тесты HTTP транспорта."""
    
    def test_transport_initialization(self):
        """Тест инициализации HttpTransport."""
        # Arrange & Act
        from b3sdk._transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com", "test_token")
        
        # Assert - должен добавить /api к base_url
        self.assertEqual(transport.base_url, "https://api.test.com/api")
        self.assertEqual(transport.token, "test_token")
        self.assertEqual(transport.timeout, 30.0)
    
    def test_transport_with_api_suffix(self):
        """Тест что /api не дублируется если уже есть."""
        # Arrange & Act
        from b3sdk._transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com/api", "test_token")
        
        # Assert - не должен добавить еще один /api
        self.assertEqual(transport.base_url, "https://api.test.com/api")
    
    def test_mock_request_in_test_environment(self):
        """Тест mock поведения в тестовом окружении."""
        # Arrange
        from b3sdk._transport.http import HttpTransport
        transport = HttpTransport("https://api.test.com", "test_token")
        
        # Act - в тестовом окружении должен вернуть mock ответ
        response = transport.request('GET', '/test/')
        
        # Assert
        self.assertTrue(response['success'])
        self.assertEqual(response['status_code'], 200)
        self.assertIn('json', response)
        self.assertIn('headers', response)


if __name__ == '__main__':
    unittest.main(verbosity=2)