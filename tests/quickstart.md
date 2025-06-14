# Быстрый старт с тестами B3SDK

## 🚀 За 5 минут

### 1. Запустить существующие тесты

**В PyCharm:**
- Откройте любой файл `test_*.py`
- Нажмите зеленую стрелку рядом с классом или методом
- Или правый клик → Run 'Unittest ...'

**Из консоли:**
```bash
# Все unit тесты (быстро, < 10 сек)
python -m unittest discover -s tests/unit -p "test_*.py"

# Конкретный тест
python -m unittest tests.unit.test_client.TestB3Client.test_from_token
```

### 2. Написать свой первый тест

```python
import unittest
from b3sdk import B3Client

class TestMyFeature(unittest.TestCase):
    def setUp(self):
        # Mock клиент для изолированных тестов
        self.client = B3Client.from_token(
            "https://test.api", 
            "test_token",
            use_mock=True
        )
    
    def test_should_create_participant(self):
        """Создание контрагента должно возвращать объект с ID."""
        # Arrange
        data = {
            "name": "ООО Тест",
            "inn": "7707123456",
            "ownership_mode": "ООО"
        }
        
        # Act
        result = self.client.dataset("participants").create(data)
        
        # Assert
        self.assertIsNotNone(result['id'])
        self.assertEqual(result['name'], data['name'])
```

### 3. Использовать фабрики данных

```python
from tests.fixtures.test_data_factories import ValidatedDataFactory

def test_with_factory_data(self):
    # Готовые валидные данные
    participant = ValidatedDataFactory.create_valid_participant(
        ownership_mode="ПАО",
        with_email=True
    )
    
    result = self.client.dataset("participants").create(participant)
    self.assertTrue(result['id'] > 0)
```

## 📋 Чек-лист перед коммитом

- [ ] Все тесты проходят (`python -m unittest discover`)
- [ ] Новая функциональность покрыта тестами
- [ ] Тесты читаемы и понятны
- [ ] Нет хардкода в тестовых данных
- [ ] Mock режим используется для unit тестов

## 🔍 Где искать примеры

### Unit тесты
- `tests/unit/test_client.py` - примеры тестирования B3Client
- `tests/unit/core/test_field.py` - тестирование F() выражений
- `tests/unit/api/test_api_layer.py` - тестирование API слоя

### Сценарные тесты
- `tests/scenarios/test_crud.py` - CRUD операции
- `tests/scenarios/test_querying.py` - построение запросов

## 💡 Полезные советы

1. **Именование тестов**
   ```python
   # ✅ Хорошо - понятно что тестируем
   def test_should_raise_validation_error_when_inn_is_missing(self):
   
   # ❌ Плохо - непонятно
   def test_validation(self):
   ```

2. **Структура AAA**
   ```python
   def test_something(self):
       # Arrange - подготовка данных
       data = prepare_test_data()
       
       # Act - выполнение действия
       result = perform_action(data)
       
       # Assert - проверка результата
       self.assertEqual(result, expected)
   ```

3. **Изоляция тестов**
   ```python
   def setUp(self):
       # Каждый тест начинает с чистого состояния
       self.client = create_test_client()
       self.test_data = []
   
   def tearDown(self):
       # Очистка после теста
       cleanup_test_data(self.test_data)
   ```

## 🚨 Частые ошибки

### 1. Использование реального API в unit тестах
```python
# ❌ Плохо - зависит от внешнего сервиса
client = B3Client.from_token(REAL_URL, REAL_TOKEN)

# ✅ Хорошо - используем mock
client = B3Client.from_token("https://test", "token", use_mock=True)
```

### 2. Большие тесты
```python
# ❌ Плохо - тест делает слишком много
def test_full_workflow(self):
    # 100 строк кода...

# ✅ Хорошо - разделяем на отдельные тесты
def test_create_participant(self):
def test_update_participant(self):
def test_delete_participant(self):
```

### 3. Неинформативные assertions
```python
# ❌ Плохо - непонятно что ожидаем
self.assertTrue(result)

# ✅ Хорошо - явно проверяем что нужно
self.assertEqual(result['status'], 'active')
self.assertIn('id', result)
```

## 📚 Следующие шаги

- Изучите [полное руководство](testing.md) для углубленного понимания
- Посмотрите [best practices](best-practices.md) для продвинутых техник
- Прочитайте про [интеграционные тесты](integration/README.md) для работы с API