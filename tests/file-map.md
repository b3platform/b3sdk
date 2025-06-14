# Карта файлов тестов B3SDK

## 📍 Точные пути и назначение

### /mnt/d/big3/b3sdk/tests/unit/

#### api/
- `test_api_layer.py`
  - `TestDatasetRepository` - тесты методов DatasetRepository
  - `TestEventDecorators` - тесты декораторов @on_create, @on_update
  - `TestFieldExpressions` - тесты F() объектов

#### core/
- `test_core_layer.py`
  - `TestQueryBuilder` - построение запросов
  - `TestDatasetService` - сервис работы с данными
  - `TestEventBus` - шина событий
  - `TestIntegrationManager` - менеджер интеграций

- `test_build_params_refactored.py`
  - `TestBuildParams` - формирование параметров HTTP запросов

- `test_dataset_registry.py`
  - `TestDatasetRegistry` - реестр схем датасетов
  - `TestSchemaLoading` - загрузка JSON схем

- `test_dataset_paths_config.py`
  - `TestDatasetPathsConfig` - конфигурация путей поиска схем

- `test_field.py`
  - `TestField` - базовые операции с полями
  - `TestFieldOperators` - операторы сравнения для F()

- `test_field_expression_django.py`
  - `TestDjangoExpressions` - Django-совместимые выражения
  - `TestLookups` - __gt, __lt, __contains и др.

- `test_validators.py`
  - `TestDataValidator` - валидация по схеме
  - `TestFieldValidators` - валидаторы отдельных полей

#### transport/
- `test_auth.py`
  - `TestTokenAuthProvider` - авторизация по токену
  - `TestCredentialsAuthProvider` - логин/пароль
  - `TestJWTAuthProvider` - JWT авторизация
  - `TestAuthenticatedTransport` - транспорт с авторизацией

- `test_transport.py`
  - `TestHttpTransport` - HTTP клиент
  - `TestMockTransport` - mock режим
  - `TestRetryMechanism` - повторы при ошибках

#### types/
- `test_exceptions_schema.py`
  - `TestExceptions` - иерархия исключений
  - `TestErrorHandling` - обработка ошибок API

#### Корневые тесты
- `test_client.py`
  - `TestB3Client` - основной клиент
  - `TestClientFactory` - фабричные методы from_token, from_credentials

- `test_client_schema.py`
  - `TestClientWithSchema` - работа клиента со схемами

- `test_config.py`
  - `TestSDKConfig` - конфигурация SDK
  - `TestEnvironmentVariables` - переменные окружения

### /mnt/d/big3/b3sdk/tests/scenarios/

- `test_crud.py` - UC001
  - `TestCRUDScenario` - полный цикл CRUD

- `test_querying.py` - UC002
  - `TestQueryScenario` - сложные запросы
  - `TestFilterChaining` - цепочки фильтров

- `test_events.py` - UC003
  - `TestEventScenario` - обработка событий
  - `TestEventDecorators` - декораторы событий

- `test_bulk_ops.py` - UC004
  - `TestBulkOperations` - массовые операции
  - `TestBulkPerformance` - производительность

- `test_advanced.py` - UC005-007
  - `TestAdvancedFiltering` - продвинутая фильтрация
  - `TestTransactions` - транзакционность
  - `TestConcurrency` - параллельная работа

- `test_dataset_discovery.py`
  - `TestDiscoveryScenario` - обнаружение датасетов

- `test_dataset_etl.py`
  - `TestETLValidation` - валидация ETL процессов
  - `TestDataTransformation` - трансформация данных

### /mnt/d/big3/b3sdk/tests/integration/

Все файлы с префиксом `itest_`:

- `itest_auth_integration.py` (24 теста)
  - `TestAuthIntegration` - базовая авторизация
  - `TestTokenRefresh` - обновление токенов

- `itest_auth_comprehensive.py` (19 тестов)
  - `TestAllAuthMethods` - все методы авторизации
  - `TestAuthEdgeCases` - граничные случаи

- `itest_data_integration.py` (27 тестов)
  - `TestDataOperations` - операции с данными
  - `TestDataValidation` - валидация на сервере

- `itest_dataset_discovery_integration.py` (19 тестов)
  - `TestDiscoveryAPI` - API обнаружения
  - `TestSchemaRetrieval` - получение схем

- `itest_e2e_workflows.py` (20 тестов)
  - `TestEndToEndScenarios` - полные сценарии
  - `TestRealWorldUseCases` - реальные кейсы

- `itest_edge_cases_comprehensive.py` (13 тестов)
  - `TestEdgeCases` - граничные случаи
  - `TestErrorScenarios` - сценарии ошибок

- `itest_performance_stress_comprehensive.py` (13 тестов)
  - `TestPerformance` - производительность
  - `TestStressScenarios` - нагрузочные тесты

- `itest_waste_sites_integration.py` (19 тестов)
  - `TestWasteSitesDataset` - работа с МНО
  - `TestGeoQueries` - гео-запросы

#### utils/
- `base_test_classes.py`
  - `BaseIntegrationTestCase` - базовый класс
  - `AuthTestCase` - для тестов авторизации
  - `DataTestCase` - для тестов данных
  - `QueryTestCase` - для Query API
  - `EdgeCaseTestCase` - для граничных случаев
  - `PerformanceTestCase` - для производительности

- `helpers.py`
  - `create_test_client()` - создание клиента
  - `wait_for_condition()` - ожидание условия
  - `measure_time()` - замер времени

- `infrastructure.py`
  - `TestServer` - mock сервер для тестов
  - `DatabaseHelper` - работа с тестовой БД

- `suite_enterprise_metrics.py`
  - `EnterpriseMetrics` - сбор метрик
  - `TestReport` - генерация отчетов

### /mnt/d/big3/b3sdk/tests/fixtures/

- `test_data_factories.py`
  - `ValidatedDataFactory` - фабрика данных
    - `create_valid_participant(**kwargs)`
    - `create_valid_waste_site(**kwargs)`
    - `create_valid_employee(**kwargs)`
    - `create_bulk_data(dataset_type, count)`

### /mnt/d/big3/b3sdk/tests/datasets/

- `participant_dataset.json` - схема контрагентов
- `waste_sites_dataset.json` - схема МНО
- `README.md` - документация по схемам

## 🔍 Быстрый поиск

### По функциональности

**Авторизация:**
- unit: `test_auth.py`, `test_client.py`
- integration: `itest_auth_*.py`

**Query Builder:**
- unit: `test_field*.py`, `test_queryset*.py`
- scenarios: `test_querying.py`

**Валидация:**
- unit: `test_validators.py`
- integration: `itest_data_integration.py`

**Mock режим:**
- unit: `test_transport.py`
- docs: `mock-mode.md`

### По паттернам

**Фабрики данных:**
- `fixtures/test_data_factories.py`
- Использование: `factory.create_valid_participant()`

**Базовые классы:**
- unit: ищи `BaseTestCase` в файлах
- integration: `utils/base_test_classes.py`

**Декораторы:**
- `test_events.py` - примеры использования
- `test_api_layer.py` - тестирование декораторов

## 📝 Соглашения

### Именование классов
- Unit: `Test<Component>` (например, `TestQueryBuilder`)
- Integration: `Test<Feature>Integration`
- Scenarios: `Test<UseCase>Scenario`

### Именование методов
- `test_should_<action>_when_<condition>`
- `test_<method>_<expected_behavior>`
- `test_<feature>_<scenario>`

### Структура тестового метода
```python
def test_example(self):
    # Arrange (Given)
    
    # Act (When)
    
    # Assert (Then)
```

## 🚨 Важные файлы

### Конфигурация
- `/mnt/d/big3/b3sdk/.env` - переменные окружения
- `/mnt/d/big3/b3sdk/CLAUDE.md` - команды запуска

### Документация
- `tests/README.md` - точка входа
- `tests/testing.md` - полное руководство
- `tests/.ai-context.md` - контекст для ИИ

### Схемы данных
- `tests/datasets/*.json` - JSON схемы
- Загружаются автоматически DatasetRegistry