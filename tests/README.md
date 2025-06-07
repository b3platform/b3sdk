# Тесты B3SDK

## 📁 Структура тестов

```
tests/
├── unit/                  # Unit тесты
│   ├── api/              # Тесты API слоя
│   │   └── test_api_layer.py
│   ├── core/             # Тесты Core слоя
│   │   └── test_core_layer.py
│   ├── transport/        # Тесты Transport слоя
│   │   ├── test_auth.py
│   │   └── test_transport.py
│   ├── test_client.py    # Тесты B3Client
│   └── test_config.py    # Тесты конфигурации
├── scenarios/            # Пользовательские сценарии
│   ├── test_crud.py      # UC001: CRUD операции
│   ├── test_querying.py  # UC002: Query Builder
│   ├── test_events.py    # UC003: События
│   ├── test_bulk_ops.py  # UC004: Массовые операции
│   └── test_advanced.py  # UC005-007: Расширенные сценарии
├── integration/          # Интеграционные тесты
│   └── ...              # (требуют реальный сервер)
├── fixtures/            # Тестовые данные
└── utils/               # Вспомогательные утилиты
```

## 🚀 Запуск тестов

### Все тесты
```bash
# Запускает unit, scenarios и integration тесты
python tests/run_all_tests.py

# Или стандартным способом
python -m unittest discover tests -v
```

### Только unit тесты
```bash
# Быстрый запуск unit тестов
python tests/run_unit_tests_fast.py

# Или через unittest
python -m unittest discover tests/unit -v
```

### Только scenarios
```bash
# Запуск пользовательских сценариев
python tests/run_scenarios.py

# Или через unittest
python -m unittest discover tests/scenarios -v
```

### Только integration тесты
```bash
# Требуется настройка .env файла
python -m unittest discover tests/integration -v
```

### Конкретная группа тестов
```bash
# Тесты API слоя
python -m unittest tests.unit.api.test_api_layer -v

# Тесты Transport слоя
python -m unittest tests.unit.transport.test_auth -v

# Конкретный сценарий
python -m unittest tests.scenarios.test_crud -v
```

### Конкретный тест
```bash
python -m unittest tests.unit.test_client.TestB3ClientBasic.test_client_import_and_initialization -v
```

## 📋 Описание тестовых модулей

### Unit тесты

#### API слой (`unit/api/`)
- **test_api_layer.py** - тесты публичного API
  - DatasetRepository методы
  - Event декораторы
  - F() объекты и query API

#### Core слой (`unit/core/`)
- **test_core_layer.py** - тесты бизнес-логики
  - QueryBuilder реализация
  - DatasetService логика
  - EventBus маршрутизация
  - IntegrationManager

#### Transport слой (`unit/transport/`)
- **test_auth.py** - тесты аутентификации
  - AuthProvider интерфейс
  - Token, Credentials, JWT провайдеры
  - AuthenticatedTransport
  
- **test_transport.py** - тесты транспорта
  - HTTP/HTTPS коммуникация
  - Mock/Real режимы
  - Retry логика

#### Основные компоненты
- **test_client.py** - тесты B3Client фасада
- **test_config.py** - тесты конфигурации

### Scenario тесты

- **test_crud.py** - UC001: базовые CRUD операции
- **test_querying.py** - UC002: построение запросов
- **test_events.py** - UC003: событийная модель
- **test_bulk_ops.py** - UC004: массовые операции
- **test_advanced.py** - UC005-007: продвинутые сценарии

### Integration тесты
Находятся в `integration/` и требуют реальный сервер Big3.
См. `integration/README.md` для настройки.

## 🔧 Управление тестами

### Переменные окружения
В файле `.env`:
- `SKIP_INTEGRATION_TESTS=true` - пропустить интеграционные тесты
- `B3SDK_USE_MOCK_TRANSPORT=true` - использовать mock транспорт

### Mock режим
Тесты используют встроенный mock режим B3SDK:
- URL с "test" активирует mock поведение
- Не требует внешних зависимостей
- Детерминированные ответы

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

## ✅ Покрытие

- **B3Client**: 100% публичного API
- **DatasetRepository**: все CRUD методы + Query Builder
- **Query Builder**: F() объекты, операторы, QuerySet
- **Transport**: базовая функциональность + auth
- **Scenarios**: основные use cases

## 🔍 Отладка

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
- Используйте фикстуры из `fixtures/` для тестовых данных