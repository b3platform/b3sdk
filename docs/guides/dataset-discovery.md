# 📚 Автоматическое обнаружение схем датасетов

Dataset Discovery — это система автоматического обнаружения и загрузки схем датасетов, которая делает работу с B3SDK безопаснее и удобнее. Схемы описывают структуру данных и обеспечивают автоматическую валидацию перед отправкой на сервер.

## Что это даёт?

### До Dataset Discovery
```python
# Ошибка обнаружится только на сервере
territories.create({
    "name": "Москва",
    "type": "megapolis",  # Неверное значение
    "population": "много"  # Неверный тип
})
# HTTP 400: Validation error
```

### С Dataset Discovery
```python
# Ошибка обнаруживается сразу
territories.create({
    "name": "Москва", 
    "type": "megapolis",  # DatasetFieldValidationError: must be one of ['city', 'town', 'village']
    "population": "много"  # DatasetFieldValidationError: expects type 'int'
})
```

## Начало работы

### 1. Создание схемы датасета

Создайте JSON файл с описанием структуры в директории `datasets/` вашего проекта:

**datasets/territories_dataset.json**
```json
{
  "model": "territories",
  "datasets": [{
    "code": "territories",
    "name": "Территории",
    "attributes": [
      {
        "code": "id",
        "name": "ID",
        "type": "int"
      },
      {
        "code": "name",
        "name": "Название",
        "type": "text",
        "required": true
      },
      {
        "code": "type",
        "name": "Тип",
        "type": "enum",
        "enum_values": ["city", "town", "village", "settlement"],
        "required": true
      },
      {
        "code": "population",
        "name": "Население",
        "type": "int",
        "required": true
      },
      {
        "code": "region",
        "name": "Регион",
        "type": "text"
      },
      {
        "code": "is_capital",
        "name": "Столица",
        "type": "bool"
      },
      {
        "code": "coordinates",
        "name": "Координаты",
        "type": "json"
      }
    ]
  }]
}
```

### 2. Автоматическое использование

SDK автоматически находит и использует схему:

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token("https://api.example.com", "your-token")

# SDK загружает схему автоматически
territories = client.dataset("territories")

# Теперь все операции валидируются
try:
    territory = territories.create({
        "name": "Новосибирск",
        "type": "city",
        "population": 1600000,
        "region": "Новосибирская область"
    })
    print(f"Создан город: {territory['name']}")
    
except DatasetFieldValidationError as e:
    print(f"Ошибка в поле {e.field_name}: {e.message}")
```

## Структура схемы

### Корневые поля

| Поле | Тип | Описание | Обязательное |
|------|-----|----------|--------------|
| `model` | `string` | Код модели (по умолчанию "docitem") | Нет |
| `datasets` | `array` | Массив описаний датасетов | Да |

### Описание датасета

| Поле | Тип | Описание | Обязательное |
|------|-----|----------|--------------|
| `code` | `string` | Уникальный код датасета | Да |
| `name` | `string` | Человекочитаемое название | Да |
| `attributes` | `array` | Массив описаний полей | Да |

### Описание поля (attribute)

| Поле | Тип | Описание | Обязательное |
|------|-----|----------|--------------|
| `code` | `string` | Код поля | Да |
| `name` | `string` | Название поля | Да |
| `type` | `string` | Тип данных Big3 | Да |
| `required` | `boolean` | Обязательность поля | Нет (по умолчанию `false`) |
| `enum_values` | `array` | Допустимые значения для типа `enum` | Для `enum` |

## Типы данных

Dataset Discovery поддерживает все типы данных платформы Big3:

| Тип Big3 | Python тип | Описание | Пример |
|----------|------------|----------|---------|
| `int` | `int` | Целое число | `42` |
| `float` | `float` | Число с плавающей точкой | `3.14` |
| `text` | `str` | Текстовая строка | `"Москва"` |
| `bool` | `bool` | Логическое значение | `True` |
| `date_time` | `str` | Дата и время в ISO формате | `"2024-01-10T15:30:00Z"` |
| `enum` | `str` | Одно из предопределённых значений | `"city"` |
| `json` | `dict` или `list` | JSON структура | `{"lat": 55.75, "lon": 37.61}` |
| `object` | `dict` | Объект (аналог json) | `{"key": "value"}` |

## Продвинутые возможности

### Работа с множественными датасетами

Один JSON файл может содержать несколько датасетов. Например, `participant_dataset.json`:

```json
{
  "model": "participant",  // Группировка датасетов
  "datasets": [
    {
      "code": "participants",  // Уникальный код датасета
      "name": "Контрагенты",
      "attributes": [...]
    },
    {
      "code": "type_company",  // Другой датасет в том же файле
      "name": "Типы компаний",
      "attributes": [...]
    },
    {
      "code": "employees",
      "name": "Сотрудники",
      "attributes": [...]
    },
    {
      "code": "regions",
      "name": "Регионы",
      "attributes": [...]
    }
  ]
}
```

Каждый датасет доступен по своему уникальному коду:

```python
# Все датасеты из файла доступны независимо
participants = client.dataset("participants")
type_company = client.dataset("type_company")
employees = client.dataset("employees")
regions = client.dataset("regions")

# model используется для формирования URL:
# /wf__participant__participants/
# /wf__participant__type_company/
# /wf__participant__employees/
# /wf__participant__regions/
```

**Важно**: `model` и `code` - это разные поля:
- `model` - группирует датасеты (может повторяться)
- `code` - уникальный идентификатор датасета
- НЕТ требования о совпадении `model` и `code`

### Обнаружение доступных схем

```python
# Получить все доступные схемы
schemas = client.discover_datasets()

for code, schema in schemas.items():
    print(f"\nДатасет: {schema.dataset_name} (код: {code})")
    print("Поля:")
    for field in schema.get_fields():
        req = " (обязательное)" if field.required else ""
        print(f"  - {field.name} ({field.code}): {field.type_string}{req}")
```

### Работа со схемой напрямую

```python
# Получить схему датасета
territories = client.dataset("territories")
schema = territories.get_schema()

# Информация о датасете
print(f"Название: {schema.dataset_name}")
print(f"Код: {schema.dataset_code}")
print(f"Модель: {schema.model_code}")

# Работа с полями
fields = schema.get_fields()
required_fields = [f for f in fields if f.required]

print(f"Обязательных полей: {len(required_fields)}")
```

### Частичная валидация для update

```python
# При создании проверяются все обязательные поля
territories.create({
    "name": "Санкт-Петербург",
    "type": "city",
    "population": 5400000  # Все обязательные поля
})

# При обновлении проверяются только переданные поля
territories.update(territory_id, {
    "population": 5500000  # Обновляем только население
})

# Но тип всё равно проверяется
territories.update(territory_id, {
    "population": "пять миллионов"  # DatasetFieldValidationError
})
```

### Работа с enum полями

```python
# Схема определяет допустимые значения
schema = territories.get_schema()
type_field = next(f for f in schema.get_fields() if f.code == "type")

# Получаем допустимые значения
allowed_types = type_field.metadata.get("enum_values", [])
print(f"Допустимые типы: {allowed_types}")
# ['city', 'town', 'village', 'settlement']

# Валидация enum
try:
    territories.create({
        "name": "Тест",
        "type": "metropolis",  # Недопустимое значение
        "population": 1000000
    })
except DatasetFieldValidationError as e:
    print(e.message)
    # Field 'Тип' must be one of ['city', 'town', 'village', 'settlement']
```

## Миграция существующего кода

### Шаг 1: Добавление схем

Создайте схемы для используемых датасетов:

```bash
mkdir datasets
# Создайте файлы *_dataset.json для каждого датасета
```

### Шаг 2: Обновление кода

Старый код продолжит работать, но теперь с валидацией:

```python
# Старый код (без изменений)
client = B3Client.from_token(url, token)
territories = client.dataset("territories")

# Теперь автоматически валидируется!
territory = territories.create(data)
```

### Шаг 3: Обработка ошибок валидации

```python
from b3sdk.types.exceptions import DatasetFieldValidationError

try:
    result = dataset.create(data)
except DatasetFieldValidationError as e:
    # Детальная информация об ошибке
    print(f"Поле: {e.field_name}")
    print(f"Ошибка: {e.message}")
    print(f"Значение: {e.value}")
```

## Расположение схем

SDK ищет схемы в следующих директориях:

1. `./datasets/` — директория в текущем проекте
2. `~/datasets/` — директория в домашней папке пользователя

Файлы схем должны:
- Иметь расширение `.json`
- Заканчиваться на `_dataset.json`
- Содержать валидный JSON

## Настройка путей поиска схем

С версии 1.1.0 SDK поддерживает гибкую настройку путей поиска схем через переменную окружения `B3SDK_DATASET_PATHS`.

### Конфигурация через .env

```bash
# Указание нескольких путей (Unix/Linux/Mac)
B3SDK_DATASET_PATHS=./datasets:./src/datasets:~/shared-schemas

# Указание нескольких путей (Windows)
B3SDK_DATASET_PATHS=.\datasets;C:\schemas;D:\project\datasets

# Один путь
B3SDK_DATASET_PATHS=./all-my-datasets
```

### Примеры использования

#### Монорепозиторий
```bash
# Схемы разбросаны по разным модулям
B3SDK_DATASET_PATHS=./shared/datasets:./services/api/datasets:./services/worker/datasets
```

#### Разные окружения
```bash
# .env.development
B3SDK_DATASET_PATHS=./datasets:./test-datasets

# .env.production
B3SDK_DATASET_PATHS=/app/datasets:/shared/company-schemas
```

#### Docker
```bash
# Пути внутри контейнера
B3SDK_DATASET_PATHS=/app/datasets:/schemas
```

### Приоритет путей

При конфликте схем с одинаковым `dataset_code` используется схема из первого пути в списке:

```bash
B3SDK_DATASET_PATHS=./priority-high:./priority-low

# Если users_dataset.json есть в обоих путях,
# будет использована схема из ./priority-high
```

### Отладка конфигурации

SDK предоставляет диагностический API для проверки конфигурации:

```python
from b3sdk.core.dataset_registry import DatasetRegistry

# Получить информацию о конфигурации
diagnostics = DatasetRegistry.get_diagnostics()

print("Настроенные пути:", diagnostics['configured_paths'])
print("Валидные пути:", diagnostics['valid_paths'])
print("Время загрузки:", f"{diagnostics['load_time_ms']:.2f}ms")

# Проверить найденные схемы
print("\nНайденные схемы:")
for code, path in diagnostics['discovered_schemas'].items():
    print(f"  {code}: {path}")

# Проверить конфликты
if diagnostics['conflicts']:
    print("\nОбнаружены конфликты:")
    for code, paths in diagnostics['conflicts'].items():
        print(f"  {code}: {', '.join(paths)}")
```

### Особенности

1. **Автоматическое определение разделителя**: SDK использует `:` на Unix/Linux/Mac и `;` на Windows
2. **Валидация путей**: все пути проверяются на существование и доступ на чтение
3. **Защита от ошибок**: если все пути невалидны, используется `./datasets` по умолчанию
4. **Ограничения безопасности**: максимум 20 путей, защита от directory traversal
5. **Обратная совместимость**: если переменная не задана, используется стандартное поведение

### Примеры файлов .env

```bash
# Простой проект
B3SDK_DATASET_PATHS=./datasets

# Для разработки с тестовыми схемами
B3SDK_DATASET_PATHS=./datasets:./tests/datasets

# Множественные источники
B3SDK_DATASET_PATHS=./datasets:./vendor/datasets:~/shared-schemas

# Windows пути
B3SDK_DATASET_PATHS=.\datasets;C:\SharedSchemas;%USERPROFILE%\datasets

# Docker окружение
B3SDK_DATASET_PATHS=/app/datasets:/schemas

# Относительные пути для разных окружений
B3SDK_DATASET_PATHS=../../shared/datasets:./local-datasets
```

### Безопасность

SDK реализует несколько уровней защиты при работе с путями:

1. **Валидация путей**:
   - Все пути резолвятся к абсолютным
   - Проверка доступа на чтение
   - Защита от directory traversal атак

2. **Ограничения**:
   - Максимум 20 путей в конфигурации
   - Максимум 500 символов на путь
   - Таймаут проверки путей 5 секунд

3. **Логирование**:
   - Все попытки доступа логируются
   - Предупреждения о проблемных путях
   - Информация о загруженных схемах

### Особые случаи

1. **Пустая переменная**: используются пути по умолчанию (`./datasets`, `~/datasets`)
2. **Все пути невалидны**: автоматический fallback на `./datasets`
3. **Символические ссылки**: автоматически резолвятся к реальным путям
4. **Timeout при проверке**: если проверка путей занимает > 5 секунд, используются уже проверенные пути
5. **Дубликаты путей**: автоматически игнорируются
6. **Пути-файлы**: игнорируются (нужны только директории)
7. **Нет доступа на чтение**: путь пропускается с предупреждением

### Полная диагностика

Диагностический API предоставляет исчерпывающую информацию:

```python
diagnostics = DatasetRegistry.get_diagnostics()

# Все доступные поля диагностики
print("Переменная окружения:", diagnostics['env_value'])
print("Настроенные пути:", diagnostics['configured_paths'])
print("Валидные пути:", diagnostics['valid_paths'])
print("Найденные схемы:", diagnostics['discovered_schemas'])
print("Конфликты:", diagnostics['conflicts'])
print("Время загрузки (мс):", diagnostics['load_time_ms'])
print("Макс. путей:", diagnostics['max_paths'])
print("Макс. длина пути:", diagnostics['max_path_length'])
print("Таймаут проверки:", diagnostics['path_check_timeout'])
```

## Обработка ошибок

### SchemaNotFoundError

Возникает когда схема для датасета не найдена:

```python
try:
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема для датасета '{e.dataset_code}' не найдена")
    print("Создайте файл datasets/unknown_dataset_dataset.json")
```

### SchemaDiscoveryError

Возникает при проблемах обнаружения схем:

```python
try:
    schemas = client.discover_datasets()
except SchemaDiscoveryError as e:
    print(f"Ошибка обнаружения схем: {e}")
    print(f"Проверялись пути: {e.searched_paths}")
```

### DatasetFieldValidationError

Возникает при невалидных данных:

```python
try:
    dataset.create(invalid_data)
except DatasetFieldValidationError as e:
    # Детальная информация для отладки
    error_info = {
        "field": e.field_name,
        "message": e.message,
        "value": e.value
    }
    log_validation_error(error_info)
```

## Лучшие практики

### 1. Версионирование схем

Храните схемы в системе контроля версий вместе с кодом:

```
project/
├── datasets/
│   ├── territories_dataset.json
│   ├── users_dataset.json
│   └── orders_dataset.json
├── src/
└── requirements.txt
```

### 2. Валидация на ранних этапах

Валидируйте данные как можно раньше:

```python
def import_territories(external_data):
    """Импорт территорий с валидацией."""
    territories = client.dataset("territories")
    
    valid_records = []
    errors = []
    
    for record in external_data:
        try:
            # Валидация происходит автоматически
            territories.create(record)
            valid_records.append(record)
        except DatasetFieldValidationError as e:
            errors.append({
                "record": record,
                "error": str(e)
            })
    
    return valid_records, errors
```

### 3. Использование информации о полях

```python
def generate_form_fields(dataset_code):
    """Генерация полей формы на основе схемы."""
    dataset = client.dataset(dataset_code)
    schema = dataset.get_schema()
    
    form_fields = []
    for field in schema.get_fields():
        field_info = {
            "name": field.code,
            "label": field.name,
            "type": map_to_html_type(field.type_string),
            "required": field.required
        }
        
        if field.type_string == "enum":
            field_info["choices"] = field.metadata.get("enum_values", [])
            
        form_fields.append(field_info)
    
    return form_fields
```

## Производительность

Dataset Discovery использует кеширование для оптимальной производительности:

- Схемы загружаются один раз при первом обращении
- Повторные обращения используют кеш
- Кеш можно очистить при необходимости:

```python
from b3sdk.core.dataset_registry import DatasetRegistry

# Очистить кеш (например, после обновления схем)
DatasetRegistry.clear_cache()
```

## Часто задаваемые вопросы

### Обязательно ли создавать схемы для всех датасетов?

Да, без схемы датасет не будет доступен. Это сделано намеренно для обеспечения безопасности и предсказуемости.

### Можно ли отключить валидацию?

Нет, валидация всегда включена. Это ключевая особенность Dataset Discovery, обеспечивающая надёжность.

### Что делать если структура данных часто меняется?

Обновляйте схему при изменении структуры. Схемы версионируются вместе с кодом, что упрощает отслеживание изменений.

### Поддерживаются ли вложенные структуры?

Да, через типы `json` и `object`. Они принимают любые валидные JSON структуры.

### Как добавить свои типы данных?

Текущая версия поддерживает только стандартные типы Big3. Используйте `json` для сложных структур.

## См. также

- [API Reference: B3Client](../api-reference/client.md#discover_datasets) — методы для работы со схемами
- [API Reference: DatasetRepository](../api-reference/dataset.md#get_schema) — получение схемы датасета
- [Быстрый старт](../getting-started/quickstart.md) — создание первой интеграции

---

[← К руководствам](../README.md#руководства) | [К оглавлению](../README.md) | [Query API →](query-api.md)