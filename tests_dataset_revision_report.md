# Отчет о ревизии тестов по использованию наборов данных

## Резюме

В ходе ревизии выявлено **38 тестовых файлов**, из которых **23 файла** требуют доработки для корректной работы с наборами данных. Основные проблемы связаны с использованием устаревшего подхода (параметр `model_name`), отсутствием обязательного указания `dataset_code` и захардкоженными тестовыми названиями наборов данных.

## Категории проблем

### 1. Захардкоженные названия наборов данных

#### Unit тесты
- **test_dataset_registry.py**: Использует фиксированные значения `"test_model"`, `"docitem"`, `"participant"`
- **test_exceptions_schema.py**: Использует `dataset_code="test_dataset"`
- **test_client.py**: Захардкожены `"territories"`, `"boroughs"` 
- **test_api_layer.py**: Используются тестовые `"test_dataset"`, `"products"`

#### Интеграционные тесты
- **itest_waste_sites_integration.py**: Везде жестко прописано `dataset("waste_site", model_name="waste_site")`
- **itest_dataset_discovery_integration.py**: Множественные упоминания `"waste_site"`, `"participant"`, `"territory"`, `"test_validation"`

#### Сценарные тесты
- **test_dataset_discovery.py**: Использует `dataset("waste_site")`, `dataset("users")`, `dataset("participant")`
- **test_crud.py**: Захардкожены `"territories"`, `"products"`

### 2. Использование устаревшего параметра `model_name`

- **itest_waste_sites_integration.py** (строки 103, 113, 134, 198): `client.dataset("waste_site", model_name="waste_site")`
- **itest_data_factory.py** (строка 68): `model_name: Optional[str] = None`
- **base_test_classes.py**: Метод `create_test_dataset_repository` принимает параметр `model_name`

### 3. Наборы данных как опциональные

- **itest_data_factory.py**: `model_name` может быть `None`
- **test_dataset_service_schema.py**: Тестирует что схема обязательна, но не во всех местах это проверяется
- Многие тесты не проверяют обязательность указания `dataset_code`

### 4. Неверные пути и несуществующие endpoints

- **itest_data_integration.py** (строки 54, 76, 540, 599): Используется несуществующий endpoint `/api/datasets/`
- **integration/README.md**: Ссылки на пути `./datasets/` и `~/datasets/` могут быть некорректными

### 5. Фейковые и тестовые наборы данных

- **test_data_factories.py**: Фабрики создают данные без привязки к реальным схемам
- **MockTransportFactory** в различных тестах не учитывает требования к схемам
- Использование значений по умолчанию типа `"docitem"` без явного указания

## Детальный список файлов, требующих доработки

### Критические (требуют немедленного исправления)

1. **tests/integration/itest_waste_sites_integration.py**
   - Заменить все вызовы с `model_name` на правильное использование схем
   - Обновить до: `client.dataset(dataset_code="waste_site")`

2. **tests/integration/itest_data_integration.py**
   - Исправить использование несуществующего endpoint `/api/datasets/`
   - Добавить корректную работу со схемами

3. **tests/unit/core/test_dataset_service_schema.py**
   - Убедиться что все тесты проверяют обязательность схемы
   - Удалить тесты с опциональными схемами

### Важные (требуют обновления)

4. **tests/unit/core/test_dataset_registry.py**
   - Параметризовать тесты вместо захардкоженных значений
   - Использовать константы или enum для названий датасетов

5. **tests/scenarios/test_dataset_discovery.py**
   - Обновить все вызовы `dataset()` для явного указания `dataset_code`
   - Добавить тесты миграции со старого API

6. **tests/fixtures/test_data_factories.py**
   - Привязать фабрики к реальным схемам из `tests/datasets/`
   - Добавить валидацию создаваемых данных по схемам

### Средний приоритет

7. **tests/unit/test_client.py**
8. **tests/unit/api/test_api_layer.py**
9. **tests/scenarios/test_crud.py**
10. **tests/scenarios/test_bulk_ops.py**
11. **tests/scenarios/test_events.py**
12. **tests/scenarios/test_querying.py**

Во всех этих файлах:
- Заменить захардкоженные названия на параметры
- Использовать схемы из `tests/datasets/`
- Добавить проверки обязательности `dataset_code`

## Рекомендации по доработке

### 1. Создать константы для тестовых наборов данных

```python
# tests/constants.py
class TestDatasets:
    WASTE_SITE = "waste_site"
    PARTICIPANT = "participant"
    TERRITORY = "territory"
    # ... другие константы
```

### 2. Обновить базовые тестовые классы

```python
# tests/integration/utils/base_test_classes.py
def create_test_dataset_repository(dataset_code: str, schema: DatasetSchema):
    # Убрать параметр model_name
    # Сделать schema обязательным
```

### 3. Создать миграционные тесты

```python
def test_old_api_shows_deprecation_warning():
    """Старый API должен показывать предупреждение о миграции."""
    with warnings.catch_warnings(record=True) as w:
        client.dataset("waste_site", model_name="waste_site")
        assert len(w) == 1
        assert "deprecated" in str(w[0].message)
```

### 4. Использовать схемы из tests/datasets/

- `tests/datasets/participant_dataset.json` - для тестов с участниками
- `tests/datasets/waste_sites_dataset.json` - для тестов с местами накопления отходов

### 5. Параметризовать тесты

```python
@pytest.mark.parametrize("dataset_code", [
    TestDatasets.WASTE_SITE,
    TestDatasets.PARTICIPANT,
    TestDatasets.TERRITORY
])
def test_dataset_operations(dataset_code):
    # Тест работает с разными датасетами
```

## Итоговые метрики

- **Всего тестовых файлов**: 38
- **Требуют доработки**: 23 (60%)
- **Критических проблем**: 3 файла
- **Важных проблем**: 3 файла
- **Средний приоритет**: 17 файлов

## План действий

1. **Фаза 1** (1-2 дня): Исправить критические проблемы
2. **Фаза 2** (3-4 дня): Обновить важные файлы и базовые классы
3. **Фаза 3** (1 неделя): Рефакторинг всех остальных тестов
4. **Фаза 4** (2-3 дня): Добавить миграционные тесты и документацию

## Заключение

Основная проблема - использование устаревшего подхода с `model_name` и отсутствие строгой привязки к схемам датасетов. Рекомендуется начать с обновления базовых классов и критических интеграционных тестов, затем постепенно мигрировать остальные тесты на новый подход с обязательным указанием `dataset_code` и использованием схем.