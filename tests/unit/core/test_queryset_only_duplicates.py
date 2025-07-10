"""
Тесты валидации дубликатов полей в методе QuerySet.only().

Проверяет:
- Обнаружение дублирующихся полей
- Корректную обработку edge cases (пустые строки, None)
- Сохранение нормальной работы без дубликатов
- Информативность сообщений об ошибках

Архитектурное решение:
- Валидация на клиенте предотвращает ошибки на сервере
- Простая проверка без overengineering
- Fail fast принцип
"""
import unittest
from tests.unit.base import BaseUnitTest
from tests import test_context
from b3sdk._types.exceptions import ValidationError


@test_context(
    purpose="Тестирует валидацию дубликатов полей в методе only()",
    covers=["b3sdk._core.query_builder.QuerySet.only"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.ValidationError",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "validation", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики валидации в only() методе",
        "when_to_delete": "Если платформа начнет принимать дубликаты",
        "when_to_add": "При добавлении новых типов валидации полей"
    }
)
class TestQuerySetOnlyDuplicates(BaseUnitTest):
    """Тесты валидации дубликатов в методе only()."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.dataset = self.client.dataset("test_dataset")
    
    def test_only_with_duplicate_fields_raises_error(self):
        """only() должен выбрасывать ошибку при дублировании полей."""
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.dataset.all().only('id', 'name', 'id')
        
        # Проверяем информативность сообщения
        self.assertIn('id', str(context.exception))
        self.assertIn('duplicate', str(context.exception).lower())
    
    def test_only_with_multiple_duplicates_shows_all(self):
        """only() должен показывать все дублирующиеся поля в ошибке."""
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.dataset.all().only('id', 'name', 'id', 'status', 'name')
        
        # Проверяем что оба дубликата упомянуты
        error_message = str(context.exception).lower()
        self.assertIn('id', error_message)
        self.assertIn('name', error_message)
    
    def test_only_with_same_field_three_times(self):
        """only() должен обнаруживать поле повторенное более двух раз."""
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.dataset.all().only('status', 'status', 'status')
        
        self.assertIn('status', str(context.exception))
    
    def test_only_without_duplicates_works_normally(self):
        """only() должен работать нормально без дубликатов."""
        # Act
        qs = self.dataset.all().only('id', 'name', 'status')
        
        # Assert - проверяем что поля сохранены
        self.assertEqual(qs._only_fields, ['id', 'name', 'status'])
    
    def test_only_with_empty_fields_works(self):
        """only() без аргументов должен работать."""
        # Act
        qs = self.dataset.all().only()
        
        # Assert
        self.assertEqual(qs._only_fields, [])
    
    def test_only_preserves_field_order(self):
        """only() должен сохранять порядок полей."""
        # Act
        qs = self.dataset.all().only('status', 'name', 'id')
        
        # Assert
        self.assertEqual(qs._only_fields, ['status', 'name', 'id'])
    
    def test_only_case_sensitive_duplicates(self):
        """only() должен учитывать регистр при проверке дубликатов."""
        # Act - разный регистр не считается дубликатом
        qs = self.dataset.all().only('Name', 'name', 'NAME')
        
        # Assert - все три варианта должны сохраниться
        self.assertEqual(qs._only_fields, ['Name', 'name', 'NAME'])
    
    def test_only_chaining_overwrites_previous(self):
        """Повторный вызов only() должен перезаписывать предыдущие поля."""
        # Act
        qs = self.dataset.all().only('id', 'name').only('status', 'created')
        
        # Assert - должны остаться только поля из последнего вызова
        self.assertEqual(qs._only_fields, ['status', 'created'])
    
    def test_only_immutability(self):
        """only() должен возвращать новый QuerySet (иммутабельность)."""
        # Arrange
        qs1 = self.dataset.all()
        # Сохраняем копию полей из первого QuerySet
        original_fields = list(qs1._only_fields) if qs1._only_fields else []
        
        # Act
        qs2 = qs1.only('id', 'name')
        
        # Assert
        # Проверяем что исходный QuerySet не изменился
        self.assertEqual(qs1._only_fields, original_fields)
        
        # Проверяем что новый QuerySet имеет новые поля
        self.assertEqual(qs2._only_fields, ['id', 'name'])
        
        # Проверяем что это разные объекты
        self.assertIsNot(qs1, qs2)
    
    def test_only_fluent_interface(self):
        """only() должен поддерживать fluent interface."""
        # Act
        qs = (self.dataset.all()
              .only('id', 'name')
              .filter(status='active')
              .limit(10))
        
        # Assert
        self.assertEqual(qs._only_fields, ['id', 'name'])
        self.assertEqual(qs._limit_value, 10)
    
    def test_only_with_special_characters_in_fields(self):
        """only() должен корректно обрабатывать специальные символы в полях."""
        # Act
        qs = self.dataset.all().only('field__with__lookups', 'field.dot', 'field-dash')
        
        # Assert
        self.assertEqual(qs._only_fields, ['field__with__lookups', 'field.dot', 'field-dash'])
    
    def test_only_error_message_clarity(self):
        """Сообщение об ошибке должно быть понятным и actionable."""
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.dataset.all().only('id', 'name', 'id', 'status')
        
        error_message = str(context.exception)
        # Проверяем что сообщение содержит полезную информацию
        self.assertIn('duplicate', error_message.lower())
        self.assertIn('field', error_message.lower())
        # Сообщение должно указывать конкретные дубликаты
        self.assertIn('id', error_message)