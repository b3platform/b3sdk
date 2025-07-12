"""
Тесты интеграции схем в B3Client.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
import warnings
from typing import Dict, Any

from tests import test_context

from b3sdk.client import B3Client
from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._transport.base import Transport
from b3sdk._types.exceptions import SchemaDiscoveryError


@test_context(
    purpose="Тестирует интеграцию схем в B3Client с автоматической загрузкой из DatasetRegistry",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._transport.base.Transport",
        "b3sdk._types.exceptions.SchemaDiscoveryError",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "unittest.mock.MagicMock"
    ],
    patterns=["integration", "dataset-discovery", "caching", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении интеграции схем в B3Client или DatasetRegistry API",
        "when_to_delete": "Если автоматическая загрузка схем убрана из B3Client",
        "when_to_add": "При добавлении новых способов работы со схемами в клиенте",
        "common_failures": "Изменения в DatasetRegistry API или структуре схем"
    }
)
class TestB3ClientSchemaIntegration(unittest.TestCase):
    """Тесты B3Client с автоматической загрузкой схем."""
    
    def setUp(self):
        """Подготовка для тестов."""
        # Mock транспорта
        self.mock_transport = Mock(spec=Transport)
        
        # Тестовая схема
        self.test_schema = Mock(spec=DatasetSchema)
        self.test_schema.model_code = "participant"
        self.test_schema.dataset_code = "participants"
        
        # Мокаем DatasetRegistry
        self.registry_patcher = patch('b3sdk.client.DatasetRegistry')
        self.mock_registry = self.registry_patcher.start()
        
    def tearDown(self):
        """Очистка после тестов."""
        self.registry_patcher.stop()
    
    def test_dataset_automatically_loads_schema(self):
        """dataset() должен автоматически загружать схему из DatasetRegistry."""
        # Настраиваем mock
        self.mock_registry.get_schema.return_value = self.test_schema
        
        # Создаем клиент
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # Получаем dataset
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            
            dataset_repo = client.dataset("participants")
            
            # Проверяем что схема была запрошена
            self.mock_registry.get_schema.assert_called_once_with("participants")
            
            # Проверяем что репозиторий создан со схемой
            self.assertIsInstance(dataset_repo, DatasetRepository)
            self.assertEqual(dataset_repo._schema, self.test_schema)
    
    
    def test_dataset_handles_registry_exceptions(self):
        """dataset() пробрасывает исключения от DatasetRegistry."""
        # DatasetRegistry выбрасывает исключение
        self.mock_registry.get_schema.side_effect = RuntimeError("Registry error")
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # Ошибка registry должна пробрасываться
        with self.assertRaises(RuntimeError) as ctx:
            client.dataset("regions")
        
        self.assertEqual(str(ctx.exception), "Registry error")
    
    def test_dataset_uses_model_name_from_schema(self):
        """dataset() использует model_name из схемы если она загружена."""
        # Схема с model_code отличным от dataset_code
        self.test_schema.model_code = "participant"
        self.test_schema.dataset_code = "employees"
        self.mock_registry.get_schema.return_value = self.test_schema
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # Теперь model_name вызывает ValueError
        with self.assertRaises(ValueError) as ctx:
            dataset_repo = client.dataset("employees", model_name="ignored_model")
            
        self.assertIn("model_name is deprecated", str(ctx.exception))
        
        # Правильное использование без model_name
        dataset_repo = client.dataset("employees")
        # model_name должен быть из схемы
        self.assertEqual(dataset_repo.model_name, "participant")
    
    def test_dataset_caching_with_schema(self):
        """dataset() кеширует репозитории правильно при наличии схем."""
        self.mock_registry.get_schema.return_value = self.test_schema
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            
            # Первый вызов
            repo1 = client.dataset("participants")
            
            # Второй вызов - должен вернуть тот же объект
            repo2 = client.dataset("participants")
            
            self.assertIs(repo1, repo2)
            
            # DatasetRegistry.get_schema вызван только один раз
            self.mock_registry.get_schema.assert_called_once()
    
    def test_discover_datasets_new_method(self):
        """discover_datasets() - новый метод для просмотра доступных схем."""
        # Настраиваем mock для discover_datasets
        mock_schemas = {
            "dataset1": Mock(dataset_name="Dataset 1"),
            "dataset2": Mock(dataset_name="Dataset 2")
        }
        self.mock_registry.discover_datasets.return_value = mock_schemas
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # Вызываем новый метод
        schemas = client.get_available_schemas()
        
        # Проверяем результат
        self.assertEqual(schemas, mock_schemas)
        self.mock_registry.discover_datasets.assert_called_once()
    
    def test_discover_datasets_handles_no_schemas(self):
        """discover_datasets() обрабатывает случай когда схем нет."""
        # DatasetRegistry выбрасывает NoSchemasFoundError
        self.mock_registry.discover_datasets.side_effect = SchemaDiscoveryError.no_schemas([])
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # Должен вернуть пустой словарь, а не упасть
        schemas = client.get_available_schemas()
        
        self.assertEqual(schemas, {})
        self.mock_registry.discover_datasets.assert_called_once()
    
    def test_dataset_with_different_model_and_code(self):
        """dataset() правильно обрабатывает случай когда model != code."""
        # Схема с model отличным от code
        mock_schema = Mock(spec=DatasetSchema)
        mock_schema.model_code = "actual_model"
        mock_schema.dataset_code = "waste_site"
        self.mock_registry.get_schema.return_value = mock_schema
        
        client = B3Client(
            base_url="https://test.api",
            token="test_token",
            transport=self.mock_transport
        )
        
        # model_name теперь вызывает ошибку
        with self.assertRaises(ValueError) as ctx:
            repo = client.dataset("waste_site", model_name="ignored_model")
        
        self.assertIn("model_name is deprecated", str(ctx.exception))
        
        # Правильное использование
        repo = client.dataset("waste_site")
        
        # model_name из схемы
        self.assertEqual(repo.dataset_code, "waste_site")
        self.assertEqual(repo.model_name, "actual_model")


@test_context(
    purpose="Тестирует фабричные методы создания B3Client с поддержкой схем",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "b3sdk._transport.auth.jwt.JWTAuthProvider",
        "unittest.mock.Mock",
        "unittest.mock.patch"
    ],
    patterns=["unit", "factory", "auth", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При добавлении новых фабричных методов или изменении существующих",
        "when_to_delete": "Если фабричные методы убраны или кардинально изменена архитектура создания клиента",
        "when_to_add": "При добавлении новых способов создания клиента"
    }
)
class TestB3ClientFactoryMethodsWithSchema(unittest.TestCase):
    """Тесты фабричных методов B3Client с учетом схем."""
    
    def setUp(self):
        """Подготовка."""
        # Мокаем DatasetRegistry
        self.registry_patcher = patch('b3sdk.client.DatasetRegistry')
        self.mock_registry = self.registry_patcher.start()
        # Создаем mock схему по умолчанию
        mock_schema = Mock(spec=DatasetSchema)
        mock_schema.model_code = "participant"
        self.mock_registry.get_schema.return_value = mock_schema
    
    def tearDown(self):
        """Очистка."""
        self.registry_patcher.stop()
    
    def test_from_token_creates_client_with_schema_support(self):
        """from_token() создает клиент с поддержкой схем."""
        client = B3Client.from_token("https://test.api", "test_token")
        
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            
            # Должен работать dataset() метод
            repo = client.dataset("regions")
            self.assertIsInstance(repo, DatasetRepository)
    
    def test_from_credentials_creates_client_with_schema_support(self):
        """from_credentials() создает клиент с поддержкой схем."""
        with patch('b3sdk.client.CredentialsAuthProvider'):
            client = B3Client.from_credentials(
                "https://test.api",
                "user",
                "pass"
            )
            
            # Настраиваем mock 
            mock_schema = Mock(spec=DatasetSchema)
            mock_schema.model_code = "participant"
            self.mock_registry.get_schema.return_value = mock_schema
            
            repo = client.dataset("regions")
            self.assertIsInstance(repo, DatasetRepository)
    
    def test_from_jwt_creates_client_with_schema_support(self):
        """from_jwt() создает клиент с поддержкой схем."""
        with patch('b3sdk.client.JWTAuthProvider'):
            client = B3Client.from_jwt(
                "https://test.api",
                {"user": "test"},
                "private_key"
            )
            
            # Настраиваем mock
            mock_schema = Mock(spec=DatasetSchema)
            mock_schema.model_code = "participant"
            self.mock_registry.get_schema.return_value = mock_schema
            
            repo = client.dataset("regions")
            self.assertIsInstance(repo, DatasetRepository)


if __name__ == '__main__':
    unittest.main()