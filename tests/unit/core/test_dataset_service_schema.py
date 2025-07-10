"""
Тесты интеграции схем в DatasetRepository.

TDD: RED phase - пишем тесты до реализации.
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
import warnings
from typing import Dict, Any

from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.field import Field
from b3sdk._transport.base import Transport
from b3sdk._types.exceptions import DatasetFieldValidationError


class TestDatasetRepositoryWithSchema(unittest.TestCase):
    """Тесты DatasetRepository с интеграцией схем."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        # Mock транспорта
        self.mock_transport = Mock(spec=Transport)
        self.mock_transport.request.return_value = {
            'json': {'id': 1, 'name': 'Test'}
        }
        
        # Тестовая схема
        self.schema_dict = {
            "model": "test_model",
            "datasets": [{
                "code": "test_model",
                "name": "Test Model",
                "attributes": [
                    {
                        "code": "name",
                        "name": "Name",
                        "type": "text",
                        "required": True
                    },
                    {
                        "code": "count",
                        "name": "Count",
                        "type": "int",
                        "required": False
                    }
                ]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "test_model")
    
    def test_repository_requires_schema(self):
        """Создание репозитория требует обязательную схему."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        self.assertIsNotNone(repo._schema)
        self.assertEqual(repo._schema, self.schema)
    
    def test_repository_without_schema_raises_error(self):
        """Создание репозитория без схемы должно выдавать ошибку."""
        with self.assertRaises(TypeError) as ctx:
            DatasetRepository(
                dataset_code="test_model",
                transport=self.mock_transport
            )
        
        self.assertIn("missing 1 required positional argument: 'schema'", str(ctx.exception))
    
    def test_model_name_from_schema_always_used(self):
        """model_name всегда берется из схемы."""
        # Схема говорит model="test_model"
        repo = DatasetRepository(
            dataset_code="test",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # model_name должен быть из схемы
        self.assertEqual(repo.model_name, "test_model")
    
    def test_model_name_always_from_schema(self):
        """model_name всегда берется из схемы."""
        # Схема с кастомным model_code
        custom_schema = DatasetSchema({
            "model": "custom_model",
            "datasets": [{
                "code": "custom_model",
                "name": "Custom",
                "attributes": []
            }]
        }, "custom_model")
        
        repo = DatasetRepository(
            dataset_code="test",
            transport=self.mock_transport,
            schema=custom_schema
        )
        
        self.assertEqual(repo.model_name, "custom_model")
    
    def test_create_validates_data_with_schema(self):
        """create() должен валидировать данные через схему."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Валидные данные - должно пройти
        valid_data = {"name": "Test Product"}
        result = repo.create(valid_data)
        
        self.mock_transport.request.assert_called_once()
        self.assertEqual(result['name'], 'Test')
    
    def test_create_validates_required_fields(self):
        """create() должен проверять обязательные поля."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Данные без обязательного поля name
        invalid_data = {"count": 5}
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            repo.create(invalid_data)
        
        self.assertIn("name", str(ctx.exception))
        self.assertIn("Required field", str(ctx.exception))
        # Транспорт не должен вызываться при ошибке валидации
        self.mock_transport.request.assert_not_called()
    
    def test_create_always_validates(self):
        """create() всегда валидирует данные через схему."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Невалидные данные - неверный тип
        invalid_data = {"name": 123, "count": "not a number"}
        
        with self.assertRaises(DatasetFieldValidationError):
            repo.create(invalid_data)
        
        self.mock_transport.request.assert_not_called()
    
    def test_update_validates_partial_data(self):
        """update() должен использовать частичную валидацию."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Частичные данные (без обязательного name) должны проходить
        partial_data = {"count": 10}
        result = repo.update(1, partial_data)
        
        self.mock_transport.request.assert_called_once()
        self.assertEqual(result['name'], 'Test')
    
    def test_update_validates_field_types(self):
        """update() должен проверять типы полей при частичной валидации."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Неверный тип для count
        invalid_data = {"count": "not a number"}
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            repo.update(1, invalid_data)
        
        self.assertIn("count", str(ctx.exception))
        self.assertIn("type", str(ctx.exception).lower())
        self.mock_transport.request.assert_not_called()
    
    def test_update_always_validates_partial(self):
        """update() всегда валидирует с partial=True."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Валидные частичные данные
        valid_partial = {"count": 42}
        result = repo.update(1, valid_partial)
        
        self.mock_transport.request.assert_called_once()
        self.assertEqual(result['name'], 'Test')
    
    def test_get_schema_method(self):
        """get_schema() должен возвращать схему если она есть."""
        repo = DatasetRepository(
            dataset_code="test_model",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        retrieved_schema = repo.get_schema()
        self.assertIs(retrieved_schema, self.schema)
    
    def test_schema_cannot_be_none(self):
        """schema не может быть None."""
        with self.assertRaises(ValueError) as ctx:
            DatasetRepository(
                dataset_code="test",
                transport=self.mock_transport,
                schema=None
            )
        
        self.assertIn("Schema is required", str(ctx.exception))


class TestDatasetRepositorySchemaWithEnum(unittest.TestCase):
    """Тесты валидации enum полей."""
    
    def setUp(self):
        """Подготовка с enum схемой."""
        self.mock_transport = Mock(spec=Transport)
        self.mock_transport.request.return_value = {
            'json': {'id': 1, 'status': 'active'}
        }
        
        # Схема с enum полем
        self.schema_dict = {
            "model": "doc",
            "datasets": [{
                "code": "doc",
                "name": "Document",
                "attributes": [{
                    "code": "status",
                    "name": "Status",
                    "type": "enum",
                    "required": True,
                    "enum_values": ["draft", "active", "archived"]
                }]
            }]
        }
        self.schema = DatasetSchema(self.schema_dict, "doc")
    
    @unittest.skip("Enum валидация выполняется на сервере, не на клиенте")
    def test_create_validates_enum_values(self):
        """create() должен валидировать enum значения."""
        repo = DatasetRepository(
            dataset_code="doc",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        # Валидное enum значение
        valid_data = {"status": "active"}
        repo.create(valid_data)
        self.mock_transport.request.assert_called_once()
        
        # Невалидное enum значение
        self.mock_transport.request.reset_mock()
        invalid_data = {"status": "invalid_status"}
        
        with self.assertRaises(DatasetFieldValidationError) as ctx:
            repo.create(invalid_data)
        
        self.assertIn("status", str(ctx.exception))
        self.assertIn("must be one of", str(ctx.exception))
        self.mock_transport.request.assert_not_called()


if __name__ == '__main__':
    unittest.main()