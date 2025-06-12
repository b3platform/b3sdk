# Тесты B3SDK

## 📁 Структура тестов

```
tests/
├── unit/                               # Unit тесты
│   ├── api/                           # Тесты API слоя
│   │   └── test_api_layer.py
│   ├── core/                          # Тесты Core слоя
│   │   ├── test_core_layer.py
│   │   ├── test_build_params_refactored.py
│   │   ├── test_dataset_registry.py
│   │   ├── test_dataset_schema.py
│   │   ├── test_dataset_service_schema.py
│   │   ├── test_exclude_edge_cases.py
│   │   ├── test_field.py
│   │   ├── test_field_expression_django.py
│   │   ├── test_field_filter_consistency.py
│   │   ├── test_none_in_lists.py
│   │   ├── test_queryset_kwargs.py
│   │   ├── test_refactoring_integration.py
│   │   └── test_validators.py
│   ├── transport/                     # Тесты Transport слоя
│   │   ├── test_auth.py
│   │   └── test_transport.py
│   ├── types/                         # Тесты типов
│   │   └── test_exceptions_schema.py
│   ├── test_client.py                 # Тесты B3Client
│   ├── test_client_schema.py          # Тесты схемы клиента
│   └── test_config.py                 # Тесты конфигурации
├── scenarios/                         # Пользовательские сценарии
│   ├── test_crud.py                   # UC001: CRUD операции
│   ├── test_querying.py               # UC002: Query Builder
│   ├── test_events.py                 # UC003: События
│   ├── test_bulk_ops.py               # UC004: Массовые операции
│   ├── test_advanced.py               # UC005-007: Расширенные сценарии
│   └── test_dataset_discovery.py      # Discovery API тесты
├── integration/                       # Интеграционные тесты
│   ├── test_auth_comprehensive.py     # Полный набор тестов авторизации
│   ├── test_auth_integration.py       # Интеграция авторизации
│   ├── test_data_integration.py       # Интеграция работы с данными
│   ├── test_dataset_discovery_integration.py
│   ├── test_e2e_workflows.py          # End-to-end сценарии
│   ├── test_edge_cases_comprehensive.py
│   ├── test_negative_scenarios_comprehensive.py
│   ├── test_performance_stress_comprehensive.py
│   ├── test_suite_enterprise_metrics.py
│   ├── test_waste_sites_integration.py
│   ├── base_test_classes.py          # Базовые классы для тестов
│   ├── test_data_factory.py          # Фабрика тестовых данных
│   ├── test_helpers.py               # Вспомогательные функции
│   ├── test_infrastructure.py        # Инфраструктурные тесты
│   └── run_enterprise_test_suite.py  # Запуск enterprise тестов
├── fixtures/                         # Тестовые данные
│   └── test_data_factories.py
├── datasets/                         # JSON файлы с тестовыми датасетами
│   ├── participant_dataset.json
│   └── waste_sites_dataset.json
├── run_all_tests.py                  # Запуск всех тестов
├── run_scenarios.py                  # Запуск сценарных тестов
└── run_unit_tests_fast.py            # Быстрый запуск unit тестов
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
- **test_build_params_refactored.py** - тесты построения параметров запросов
- **test_dataset_registry.py** - тесты реестра датасетов
- **test_dataset_schema.py** - тесты схем датасетов
- **test_dataset_service_schema.py** - тесты схем сервиса датасетов
- **test_exclude_edge_cases.py** - тесты граничных случаев exclude()
- **test_field.py** - тесты F() объектов и полей
- **test_field_expression_django.py** - тесты Django-совместимых выражений
- **test_field_filter_consistency.py** - тесты консистентности фильтров
- **test_none_in_lists.py** - тесты обработки None в списках
- **test_queryset_kwargs.py** - тесты QuerySet параметров
- **test_refactoring_integration.py** - интеграционные тесты рефакторинга
- **test_validators.py** - тесты валидаторов

#### Transport слой (`unit/transport/`)
- **test_auth.py** - тесты аутентификации
  - AuthProvider интерфейс
  - Token, Credentials, JWT провайдеры
  - AuthenticatedTransport
  
- **test_transport.py** - тесты транспорта
  - HTTP/HTTPS коммуникация
  - Mock/Real режимы
  - Retry логика

#### Types (`unit/types/`)
- **test_exceptions_schema.py** - тесты исключений и схем типов

#### Основные компоненты
- **test_client.py** - тесты B3Client фасада
- **test_client_schema.py** - тесты схем клиента
- **test_config.py** - тесты конфигурации

### Scenario тесты

- **test_crud.py** - UC001: базовые CRUD операции
- **test_querying.py** - UC002: построение запросов
- **test_events.py** - UC003: событийная модель
- **test_bulk_ops.py** - UC004: массовые операции
- **test_advanced.py** - UC005-007: продвинутые сценарии
- **test_dataset_discovery.py** - тесты обнаружения датасетов

### Integration тесты
Находятся в `integration/` и требуют реальный сервер Big3.

#### Основные тесты
- **test_auth_integration.py** - интеграция аутентификации
- **test_data_integration.py** - интеграция работы с данными
- **test_dataset_discovery_integration.py** - интеграция API обнаружения
- **test_waste_sites_integration.py** - интеграция с датасетом waste_sites

#### Enterprise тесты
- **test_auth_comprehensive.py** - полный набор тестов авторизации
- **test_e2e_workflows.py** - сквозные сценарии работы
- **test_edge_cases_comprehensive.py** - граничные случаи
- **test_negative_scenarios_comprehensive.py** - негативные сценарии
- **test_performance_stress_comprehensive.py** - производительность и нагрузка
- **test_suite_enterprise_metrics.py** - enterprise метрики
- **run_enterprise_test_suite.py** - запуск всех enterprise тестов

#### Вспомогательные модули
- **base_test_classes.py** - базовые классы для тестов
- **test_data_factory.py** - генерация тестовых данных
- **test_helpers.py** - вспомогательные функции
- **test_infrastructure.py** - инфраструктурные тесты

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