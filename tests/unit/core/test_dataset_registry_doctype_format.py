"""
Unit тесты для поддержки doc_type формата схем датасетов (без поля datasets).

Контекст:
- camera_dataset.json использует doc_type формат где сам файл представляет один датасет
- participant_dataset.json использует multi-dataset формат с полем datasets
- SDK должен поддерживать оба формата

Архитектурное решение:
- Тестируем нормализацию doc_type формата к единому виду
- Проверяем что model по умолчанию = "doc_item" для doc_type схем
- Валидируем работу с обоими форматами одновременно
"""
import unittest
from pathlib import Path
import json

from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.exceptions import SchemaDiscoveryError

from tests.unit.core.test_dataset_registry import BaseDatasetRegistryTest
from tests import test_context


# Тестовые данные для doc_type формата (как camera_dataset.json)
DOCTYPE_CAMERA_SCHEMA = {
    "code": "camera",
    "name": "Фотоаппарат",
    "attributes": [
        {
            "code": "matrix",
            "name": "Матрица",
            "type": "text"
        },
        {
            "code": "kit",
            "name": "Китовый объектив",
            "type": "bool"
        },
        {
            "code": "test_photo_matrix_size",
            "name": "Количество пикселей",
            "type": "float"
        }
    ],
    "default_status": "v-remonte",
    "forms": [
        {
            "code": "camera_list",
            "name": "Фотоаппарат",
            "type": 2
        }
    ],
    "status_transitions": []
}

# Другой пример doc_type формата
DOCTYPE_PRINTER_SCHEMA = {
    "code": "printer",
    "name": "Принтер",
    "attributes": [
        {
            "code": "model",
            "name": "Модель",
            "type": "text"
        },
        {
            "code": "color",
            "name": "Цветной",
            "type": "bool"
        }
    ],
    "forms": []
}

# Multi-dataset формат для сравнения
MULTI_DATASET_SCHEMA = {
    "model": "participant",
    "datasets": [
        {
            "code": "participants",
            "name": "Контрагенты",
            "attributes": [
                {"code": "name", "name": "Наименование", "type": "text"},
                {"code": "inn", "name": "ИНН", "type": "text"}
            ]
        }
    ]
}


@test_context(
    purpose="Тестирует нормализацию doc_type формата схем к единому формату",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "dataset-discovery", "doctype-support"],
    ai_hints={
        "when_to_modify": "При изменении логики нормализации doc_type схем",
        "when_to_delete": "Никогда - doc_type это основной формат для гибких датасетов",
        "when_to_add": "При добавлении новых вариаций doc_type формата"
    }
)
class TestDocTypeFormatNormalization(BaseDatasetRegistryTest):
    """Тесты нормализации doc_type формата схем."""
    
    def test_normalize_doctype_format_basic(self):
        """_normalize_schema_format должен преобразовывать doc_type формат."""
        # Вызываем приватный метод напрямую (white-box testing)
        normalized = DatasetRegistry._normalize_schema_format(DOCTYPE_CAMERA_SCHEMA.copy())
        
        # Проверяем структуру нормализованной схемы
        self.assertIn("model", normalized)
        self.assertEqual(normalized["model"], "doc_item")  # По умолчанию для всех doc_type схем
        
        self.assertIn("datasets", normalized)
        self.assertIsInstance(normalized["datasets"], list)
        self.assertEqual(len(normalized["datasets"]), 1)
        
        # Проверяем датасет внутри
        dataset = normalized["datasets"][0]
        self.assertEqual(dataset["code"], "camera")
        self.assertEqual(dataset["name"], "Фотоаппарат")
        self.assertIn("attributes", dataset)
        self.assertEqual(len(dataset["attributes"]), 3)
    
    def test_normalize_keeps_all_fields(self):
        """Нормализация должна сохранять все поля из doc_type схемы."""
        normalized = DatasetRegistry._normalize_schema_format(DOCTYPE_CAMERA_SCHEMA.copy())
        
        dataset = normalized["datasets"][0]
        
        # Все поля должны быть перенесены
        self.assertIn("default_status", dataset)
        self.assertEqual(dataset["default_status"], "v-remonte")
        
        self.assertIn("forms", dataset)
        self.assertEqual(len(dataset["forms"]), 1)
        
        self.assertIn("status_transitions", dataset)
        self.assertEqual(dataset["status_transitions"], [])
    
    def test_normalize_multi_dataset_format_unchanged(self):
        """Multi-dataset формат должен оставаться без изменений."""
        original = MULTI_DATASET_SCHEMA.copy()
        normalized = DatasetRegistry._normalize_schema_format(original)
        
        # Должен вернуть тот же объект без изменений
        self.assertEqual(normalized, MULTI_DATASET_SCHEMA)
    
    def test_normalize_adds_model_doc_type_for_doctype_format(self):
        """Схемы doc_type формата всегда получают model='doc_item'."""
        normalized = DatasetRegistry._normalize_schema_format(DOCTYPE_PRINTER_SCHEMA.copy())
        
        self.assertEqual(normalized["model"], "doc_item")
        # Код датасета остается оригинальным
        self.assertEqual(normalized["datasets"][0]["code"], "printer")


@test_context(
    purpose="Тестирует обнаружение и загрузку doc_type схем через discover_datasets",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "dataset-discovery", "doctype-support"],
    ai_hints={
        "when_to_modify": "При изменении логики обнаружения doc_type схем",
        "when_to_delete": "Никогда - doc_type это основной формат",
        "when_to_add": "При добавлении новых сценариев работы с doc_type схемами"
    }
)
class TestDocTypeSchemaDiscovery(BaseDatasetRegistryTest):
    """Тесты обнаружения и загрузки doc_type схем."""
    
    def test_discover_doctype_schema(self):
        """Doc_type схема должна успешно обнаруживаться и загружаться."""
        self.create_schema_file("camera_dataset.json", DOCTYPE_CAMERA_SCHEMA)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша схема найдена (всего схем больше из-за datasets_schemas)
        self.assertIn("camera", schemas)
        
        # Проверяем DatasetSchema
        schema = schemas["camera"]
        self.assertIsInstance(schema, DatasetSchema)
        self.assertEqual(schema.dataset_code, "camera")
        self.assertEqual(schema.model_code, "doc_item")  # Важно!
        self.assertEqual(schema.dataset_name, "Фотоаппарат")
    
    def test_doctype_schema_fields_loaded(self):
        """Поля из doc_type схемы должны корректно загружаться."""
        self.create_schema_file("camera_dataset.json", DOCTYPE_CAMERA_SCHEMA)
        
        schemas = DatasetRegistry.discover_datasets()
        camera_schema = schemas["camera"]
        
        fields = camera_schema.get_fields()
        field_codes = [f.code for f in fields]
        
        self.assertEqual(len(fields), 3)
        self.assertIn("matrix", field_codes)
        self.assertIn("kit", field_codes)
        self.assertIn("test_photo_matrix_size", field_codes)
        
        # Проверяем типы
        kit_field = next(f for f in fields if f.code == "kit")
        self.assertEqual(kit_field.field_type, bool)
    
    def test_mixed_doctype_and_multi_dataset_formats(self):
        """Doc_type и multi-dataset форматы должны работать вместе."""
        # Создаем файлы обоих форматов
        self.create_schema_file("camera_dataset.json", DOCTYPE_CAMERA_SCHEMA)
        self.create_schema_file("participant_dataset.json", MULTI_DATASET_SCHEMA)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Должны загрузиться оба наших датасета
        self.assertIn("camera", schemas)
        self.assertIn("participants", schemas)
        
        # Проверяем model коды
        self.assertEqual(schemas["camera"].model_code, "doc_item")
        self.assertEqual(schemas["participants"].model_code, "participant")
    
    def test_multiple_doctype_schemas(self):
        """Несколько doc_type схем должны корректно загружаться."""
        self.create_schema_file("camera_dataset.json", DOCTYPE_CAMERA_SCHEMA)
        self.create_schema_file("printer_dataset.json", DOCTYPE_PRINTER_SCHEMA)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что обе наши схемы найдены
        self.assertIn("camera", schemas)
        self.assertIn("printer", schemas)
        
        # Оба должны иметь model=doc_type
        self.assertEqual(schemas["camera"].model_code, "doc_item")
        self.assertEqual(schemas["printer"].model_code, "doc_item")


@test_context(
    purpose="Тестирует валидацию doc_type схем и обработку ошибок",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["unit", "validation", "doctype-support", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении правил валидации doc_type схем",
        "when_to_delete": "Никогда - doc_type это основной формат",
        "when_to_add": "При добавлении новых правил валидации для doc_type формата"
    }
)
class TestDocTypeSchemaValidation(BaseDatasetRegistryTest):
    """Тесты валидации doc_type схем."""
    
    def test_doctype_schema_without_code_rejected(self):
        """Doc_type схема без поля code должна отклоняться."""
        invalid_doctype = {
            "name": "Без кода",
            "attributes": []
        }
        
        self.create_schema_file("invalid_dataset.json", invalid_doctype)
        
        # Схема должна быть пропущена при загрузке
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что невалидная схема не загрузилась
        # (но другие схемы из datasets_schemas могут присутствовать)
        self.assertNotIn("invalid", schemas)
        self.assertNotIn("Без кода", [s.dataset_name for s in schemas.values()])
    
    def test_doctype_schema_without_attributes_accepted(self):
        """Doc_type схема без attributes должна приниматься (пустой список)."""
        minimal_doctype = {
            "code": "minimal",
            "name": "Минимальная схема"
            # Нет attributes
        }
        
        self.create_schema_file("minimal_dataset.json", minimal_doctype)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что наша минимальная схема найдена
        self.assertIn("minimal", schemas)
        
        # Проверяем что attributes стал пустым списком
        fields = schemas["minimal"].get_fields()
        self.assertEqual(len(fields), 0)
    
    def test_validate_schema_structure_doctype_format(self):
        """_validate_schema_structure должен принимать doc_type формат после нормализации."""
        # Сначала нормализуем
        normalized = DatasetRegistry._normalize_schema_format(DOCTYPE_CAMERA_SCHEMA.copy())
        
        # Затем валидируем
        is_valid = DatasetRegistry._validate_schema_structure(normalized)
        
        self.assertTrue(is_valid)
    
    def test_empty_json_file_handled(self):
        """Пустой JSON файл должен обрабатываться корректно."""
        self.create_schema_file("empty_dataset.json", {})
        
        # Не должно быть исключений, схема просто пропускается
        schemas = DatasetRegistry.discover_datasets()
        
        # Проверяем что пустой файл не создал схему
        self.assertNotIn("empty", schemas)


@test_context(
    purpose="Тестирует специфичное поведение DatasetSchema с doc_type схемами",
    covers=["b3sdk._core.dataset_schema.DatasetSchema"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    patterns=["unit", "dataset-discovery", "doctype-support"],
    ai_hints={
        "when_to_modify": "При изменении работы DatasetSchema с doc_type форматом",
        "when_to_delete": "Никогда - doc_type это основной формат",
        "when_to_add": "При добавлении специфичной логики для doc_type в DatasetSchema"
    }
)
class TestDatasetSchemaWithDocType(BaseDatasetRegistryTest):
    """Тесты работы DatasetSchema с нормализованными doc_type схемами."""
    
    def test_dataset_schema_initialization_with_normalized_doctype(self):
        """DatasetSchema должен корректно работать с нормализованной doc_type схемой."""
        # Нормализуем doc_type схему
        normalized = DatasetRegistry._normalize_schema_format(DOCTYPE_CAMERA_SCHEMA.copy())
        
        # Создаем DatasetSchema
        schema = DatasetSchema(normalized, "camera")
        
        self.assertEqual(schema.model_code, "doc_item")
        self.assertEqual(schema.dataset_code, "camera")
        self.assertEqual(schema.dataset_name, "Фотоаппарат")
        
        # Проверяем что поля загружаются
        fields = schema.get_fields()
        self.assertEqual(len(fields), 3)
    
    def test_get_schema_returns_correct_instance_for_doctype(self):
        """get_schema должен возвращать корректный DatasetSchema для doc_type схем."""
        self.create_schema_file("camera_dataset.json", DOCTYPE_CAMERA_SCHEMA)
        
        schema = DatasetRegistry.get_schema("camera")
        
        self.assertIsNotNone(schema)
        self.assertIsInstance(schema, DatasetSchema)
        self.assertEqual(schema.model_code, "doc_item")
        self.assertEqual(schema.dataset_code, "camera")


@test_context(
    purpose="Тестирует граничные случаи работы с doc_type форматом",
    covers=["b3sdk._core.dataset_registry.DatasetRegistry"],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    patterns=["unit", "doctype-support", "error-handling"],
    ai_hints={
        "when_to_modify": "При обнаружении новых edge cases с doc_type форматом",
        "when_to_delete": "Никогда - doc_type это основной формат",
        "when_to_add": "При выявлении новых граничных случаев"
    }
)
class TestDocTypeFormatEdgeCases(BaseDatasetRegistryTest):
    """Тесты граничных случаев с doc_type форматом."""
    
    def test_doctype_with_datasets_field_treated_as_multi_dataset(self):
        """Если в схеме есть поле datasets, она считается multi-dataset форматом."""
        ambiguous_schema = {
            "code": "ambiguous",
            "name": "Неоднозначная схема",
            "datasets": [
                {"code": "test", "name": "Test"}
            ],
            "attributes": []  # Это поле будет проигнорировано
        }
        
        self.create_schema_file("ambiguous_dataset.json", ambiguous_schema)
        
        schemas = DatasetRegistry.discover_datasets()
        
        # Должен загрузиться датасет с кодом "test", а не "ambiguous"
        self.assertIn("test", schemas)
        self.assertNotIn("ambiguous", schemas)
    
    def test_doctype_schema_code_conflicts_handled(self):
        """Конфликты кодов между doc_type схемами должны обрабатываться."""
        # Две doc_type схемы с одинаковым кодом
        camera1 = DOCTYPE_CAMERA_SCHEMA.copy()
        camera2 = DOCTYPE_CAMERA_SCHEMA.copy()
        camera2["name"] = "Другой фотоаппарат"
        
        self.create_schema_file("camera1_dataset.json", camera1)
        self.create_schema_file("camera2_dataset.json", camera2)
        
        # Не должно быть исключения
        schemas = DatasetRegistry.discover_datasets()
        
        self.assertIn("camera", schemas)
        # Должен быть зарегистрирован конфликт
        diagnostics = DatasetRegistry.get_diagnostics()
        self.assertIn("camera", diagnostics["conflicts"])
    
    def test_doctype_schema_with_model_field(self):
        """Doc_type схема с явным полем model должна использовать его, а не doc_type по умолчанию."""
        doctype_with_model = {
            "code": "special",
            "name": "Специальная схема",
            "model": "custom_model",  # Явно указана модель
            "attributes": []
        }
        
        normalized = DatasetRegistry._normalize_schema_format(doctype_with_model.copy())
        
        # model должен сохраниться
        self.assertEqual(normalized["model"], "custom_model")
        self.assertEqual(normalized["datasets"][0]["code"], "special")
    
    def test_unicode_in_doctype_schemas(self):
        """Doc_type схемы с unicode символами должны корректно обрабатываться."""
        unicode_doctype = {
            "code": "фотоаппарат",
            "name": "Фотоаппарат",
            "attributes": [
                {
                    "code": "описание",
                    "name": "Описание товара",
                    "type": "text"
                }
            ]
        }
        
        self.create_schema_file("unicode_dataset.json", unicode_doctype)
        
        schemas = DatasetRegistry.discover_datasets()
        
        self.assertIn("фотоаппарат", schemas)
        self.assertEqual(schemas["фотоаппарат"].dataset_name, "Фотоаппарат")


if __name__ == '__main__':
    unittest.main(verbosity=2)