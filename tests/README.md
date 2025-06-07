# Тесты B3SDK

## 📁 Структура тестов

### Базовые тесты
- **test_b3client_basic.py** - основная функциональность B3Client
  - Инициализация клиента
  - Создание dataset репозиториев
  - Работа с исключениями
  - HTTP транспорт

### CRUD тесты  
- **test_b3client_crud.py** - операции с данными
  - Create, Read, Update, Delete
  - Пагинация и фильтрация
  - Выборка полей
  - Query Builder интеграция

### Интеграционные тесты
- **test_b3client_integration.py** - взаимодействие компонентов
  - Полные сценарии использования
  - Обработка ошибок
  - Работа с несколькими datasets
  - Миграция данных

### Query Builder тесты
- **test_query_builder_full.py** - построитель запросов
  - F() объекты и операторы
  - Логические выражения
  - QuerySet API
  - Обратная совместимость

### Оригинальные тесты (mock-based)
- **test_uc001_crud_operations.py** - UC-001 CRUD
- **test_uc002_query_builder.py** - UC-002 Query Builder
- **test_uc003_event_driven.py** - UC-003 Events
- И другие...

## 🚀 Запуск тестов

### Быстрый запуск (только unit-тесты)
```bash
# Запускает только unit-тесты без интеграционных
python tests/run_unit_tests_fast.py
```

### Все тесты (включая интеграционные)
```bash
# Учитывает переменную SKIP_INTEGRATION_TESTS из .env
python tests/run_all_tests.py

# Или стандартным способом
python -m unittest discover tests -v
```

### По модулям
```bash
# Базовые тесты
python -m unittest tests.test_b3client_basic -v

# CRUD операции
python -m unittest tests.test_b3client_crud -v

# Query Builder
python -m unittest tests.test_query_builder_full -v
```

### Конкретный тест
```bash
python -m unittest tests.test_b3client_basic.TestB3ClientBasic.test_client_import_and_initialization -v
```

### Управление интеграционными тестами
В файле `.env` установите:
- `SKIP_INTEGRATION_TESTS=true` - пропустить интеграционные тесты (по умолчанию)
- `SKIP_INTEGRATION_TESTS=false` - запустить интеграционные тесты

## 📝 Соглашения

### Именование
- Файлы: `test_*.py`
- Классы: `Test*`
- Методы: `test_*`

### Структура теста
```python
def test_should_create_user_with_valid_data(self):
    """Тест должен создать пользователя с валидными данными."""
    # Arrange - подготовка
    data = {"name": "John", "email": "john@example.com"}
    
    # Act - действие
    user = self.service.create_user(data)
    
    # Assert - проверка
    self.assertEqual(user.name, "John")
```

### Mock режим
Тесты используют встроенный mock режим B3SDK:
- URL с "test" активирует mock поведение
- Не требует внешних зависимостей
- Детерминированные ответы

## ✅ Покрытие

- **B3Client**: 100% публичного API
- **DatasetRepository**: все CRUD методы + Query Builder
- **Query Builder**: F() объекты, операторы, QuerySet
- **Исключения**: вся иерархия ошибок
- **Transport**: базовая функциональность

## 🔧 Отладка

При падении теста:
1. Запустите конкретный тест с `-v` для деталей
2. Добавьте print() в тест для отладки
3. Используйте `pdb` для пошаговой отладки:
   ```python
   import pdb; pdb.set_trace()
   ```

## 📚 Дополнительно

- Тесты служат документацией к API
- Каждый публичный метод должен иметь тест
- Тесты должны быть быстрыми (< 0.1s для unit)
- Избегайте сложной логики в тестах