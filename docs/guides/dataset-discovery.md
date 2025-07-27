# 📚 Автоматическое обнаружение схем наборов данных

Система автоматического обнаружения и загрузки схем наборов данных делает работу с B3SDK безопаснее и удобнее. Схемы описывают структуру данных и обеспечивают автоматическую валидацию перед отправкой на сервер.

## Что это даёт?

### До использования системы обнаружения схем
```python
# Ошибка обнаружится только на сервере
example_dataset.create({
    "name": "Пример",
    "type": "invalid_type",  # Неверное значение
    "value": "много"  # Неверный тип
})
# HTTP 400: Validation error
```

### С использованием системы обнаружения схем
```python
# Ошибка обнаруживается сразу
example_dataset.create({
    "name": "Пример", 
    "type": "invalid_type",  # DatasetFieldValidationError: must be one of ['sample', 'test', 'demo']
    "value": "много"  # DatasetFieldValidationError: expects type 'int'
})
```

## Начало работы

### 1. Создание схемы набора данных

Создайте JSON файл с описанием структуры в директории `datasets/` вашего проекта.

> **💡 Совет**: Самый быстрый способ создать схему — использовать ИИ-ассистента. См. [руководство по созданию пользовательских наборов данных](creating-custom-datasets.md).

> **📝 Важно**: Имя файла должно заканчиваться на `_dataset.json`. Для удобства рекомендуется использовать код набора данных в начале имени. Например, для набора данных с кодом `example_dataset` удобно назвать файл `example_dataset_dataset.json`.

Пример схемы:

**datasets/example_dataset_dataset.json**
```json
{
  "model": "example_dataset",
  "datasets": [{
    "code": "example_dataset",
    "name": "Пример набора данных",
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
        "enum_values": ["sample", "test", "demo"],
        "required": true
      },
      {
        "code": "value",
        "name": "Значение",
        "type": "int",
        "required": true
      }
    ]
  }]
}
```

### 2. Загрузка схемы из Платформы Б3

Если схема набора данных уже настроена в вашем проекте на Платформе Б3, вы можете загрузить её через `b3platform`:

```python
# Просмотр доступных наборов данных
datasets = client.b3platform.list_datasets()
for ds in datasets:
    print(f"{ds.code}: {ds.name}")

# Загрузка схемы конкретного набора данных
result = client.b3platform.get_dataset("participants")
print(f"Схема загружена в: {result.saved_path}")
```

Это особенно полезно при:
- Первоначальной настройке проекта
- Синхронизации схем между окружениями
- Обновлении схем при изменениях на платформе

### 3. Автоматическое использование

SDK автоматически находит и использует схему:

```python
from b3sdk import B3Client
from b3sdk.exceptions import DatasetFieldValidationError

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "your-password",
    use_mock=True  # Для примеров в документации
)
example_dataset = client.dataset("example_dataset")

try:
    record = example_dataset.create({
        "name": "Новый элемент",
        "type": "sample",
        "value": 100
    })
except DatasetFieldValidationError as e:
    print(f"Ошибка в поле {e.field_name}: {e.message}")
```

## Готовые наборы данных в B3SDK

B3SDK поставляется с набором готовых схем для решения типовых бизнес-задач. Эти схемы находятся в директории `b3sdk/datasets_schemas/` и доступны сразу после установки библиотеки. Все файлы схем следуют стандартному паттерну именования `*_dataset.json`:

- **`doc_statuses`** — управление жизненным циклом документов через систему статусов с поддержкой категорий, цветовой индикации, иконок и правил сортировки
- **`status_transitions`** — конфигурация переходов между статусами документов с валидацией прав, привязкой к типам документов и управлением версиями
- **`doctypes`** — метамодель для управления наборами данных: настройки хранения, версионирования, уникальности и структуры атрибутов
- **`participants`** — реестр организаций с полными реквизитами (ИНН, КПП, ОГРН, банковские реквизиты), территориальной привязкой и ответственными лицами
- **`users`** — пользователи системы с данными для аутентификации, контактной информацией и управлением правами доступа
- **`waste_sites`** — места накопления отходов (МНО) с геолокацией, адресами, характеристиками контейнерных площадок, объёмами и владельцами

### Пример использования готовых наборов

```python
# Быстрый старт с готовыми наборами данных
from b3sdk import B3Client

client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com", 
    password="your-password",
    use_mock=True
)

# Работа со статусами документов
doc_statuses = client.dataset("doc_statuses")
active_statuses = (
    doc_statuses
    .filter(is_active=True)
    .execute()
)

# Создание контрагента
participants = client.dataset("participants")
new_org = participants.create({
    "name": "ООО Инновационные решения",
    "inn": "7701234567",
    "kpp": "770101001"
})

# Работа с местами накопления отходов
waste_sites = client.dataset("waste_sites")
mno_list = (
    waste_sites
    .filter(
        container_count__gte=3
    )
    .limit(100)
    .execute()
)
```

## Структура схемы

### Корневые поля

| Поле | Тип | Описание | Обязательное |
|------|-----|----------|--------------|
| `model` | `string` | Код модели (по умолчанию "docitem") | Нет |
| `datasets` | `array` | Массив описаний наборов данных | Да |

### Описание набора данных

| Поле | Тип | Описание | Обязательное |
|------|-----|----------|--------------|
| `code` | `string` | Уникальный код набора данных | Да |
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

Система обнаружения схем поддерживает все типы данных платформы Big3:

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

### Работа с множественными наборами данных

Один JSON файл может содержать несколько наборов данных:

```json
{
  "model": "participant",
  "datasets": [
    {
      "code": "participants",
      "name": "Контрагенты",
      "attributes": [...]
    },
    {
      "code": "type_company",
      "name": "Типы компаний",
      "attributes": [...]
    }
  ]
}
```

```python
participants = client.dataset("participants")
type_company = client.dataset("type_company")
```

### Обнаружение доступных схем

```python
schemas = client.discover_datasets()

for code, schema in schemas.items():
    print(f"Набор данных: {schema.dataset_name} (код: {code})")
    for field in schema.get_fields():
        req = " (обязательное)" if field.required else ""
        print(f"  - {field.name}: {field.type_string}{req}")
```

### Частичная валидация для update

```python
# При создании проверяются все обязательные поля
example_dataset.create({
    "name": "Новый элемент",
    "type": "sample",
    "value": 150
})

# При обновлении проверяются только переданные поля
example_dataset.update(record_id, {
    "value": 200
})
```

### Работа с enum полями

```python
schema = example_dataset.get_schema()
type_field = next(f for f in schema.get_fields() if f.code == "type")
allowed_types = type_field.metadata.get("enum_values", [])
print(f"Допустимые типы: {allowed_types}")
```

## Настройка путей поиска схем

SDK поддерживает гибкую настройку путей через переменную окружения `B3SDK_DATASET_PATHS`:

```bash
# Несколько путей (Unix/Linux/Mac)
B3SDK_DATASET_PATHS=./datasets:./src/datasets:~/shared-schemas

# Windows
B3SDK_DATASET_PATHS=.\datasets;C:\schemas;D:\project\datasets
```

### Диагностика конфигурации

```python
import os
from b3sdk import B3Client

# Проверка переменной окружения с путями
paths = os.getenv('B3SDK_DATASET_PATHS')
if paths:
    print("Настроенные пути:", paths.split(':' if os.name != 'nt' else ';'))
else:
    print("B3SDK_DATASET_PATHS не задана, используются стандартные пути")

# Получение списка доступных схем
client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "your-password",
    use_mock=True  # Для примеров в документации
)
schemas = client.discover_datasets()
print("Найденные схемы:", list(schemas.keys()))
```

### Ограничения безопасности

- Максимум 20 путей в конфигурации
- Защита от directory traversal атак
- Валидация доступа на чтение
- Если переменная не задана, используется стандартное поведение

## Обработка ошибок

### SchemaNotFoundError

```python
from b3sdk.exceptions import SchemaNotFoundError

try:
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема для набора данных '{e.dataset_code}' не найдена")
```

### DatasetFieldValidationError

```python
from b3sdk.exceptions import DatasetFieldValidationError

try:
    dataset.create(invalid_data)
except DatasetFieldValidationError as e:
    print(f"Поле: {e.field_name}")
    print(f"Ошибка: {e.message}")
```

## Лучшие практики

### 1. Версионирование схем

Храните схемы в системе контроля версий вместе с кодом:

```
project/
├── datasets/
│   ├── example_dataset_dataset.json    # Заканчивается на _dataset.json
│   ├── users_dataset.json               # Рекомендуется начинать с кода набора
│   └── orders_dataset.json              # Для удобства навигации
├── src/
└── requirements.txt
```

> **📋 Напоминание**: Все файлы схем должны заканчиваться на `_dataset.json` для автоматического обнаружения

### 2. Валидация на ранних этапах

```python
from b3sdk.exceptions import DatasetFieldValidationError

def import_data(external_data):
    example_dataset = client.dataset("example_dataset")
    
    valid_records = []
    errors = []
    
    for record in external_data:
        try:
            example_dataset.create(record)
            valid_records.append(record)
        except DatasetFieldValidationError as e:
            errors.append({"record": record, "error": str(e)})
    
    return valid_records, errors
```

## Производительность

Автообнаружение схем использует кеширование:

- Схемы загружаются один раз при первом обращении
- Повторные обращения используют кеш
- SDK автоматически управляет кешем для оптимальной производительности

## Часто задаваемые вопросы

### Обязательно ли создавать схемы для всех наборов данных?

Да, без схемы набор данных не будет доступен. Это сделано намеренно для обеспечения безопасности.

### Можно ли отключить валидацию?

Нет, валидация всегда включена. Это ключевая особенность системы обнаружения схем.

### Поддерживаются ли вложенные структуры?

Да, через типы `json` и `object`. Они принимают любые валидные JSON структуры.

## См. также

- [Создание пользовательских наборов данных](creating-custom-datasets.md) — пошаговое руководство с использованием ИИ-ассистента
- [API Reference: B3Client](../api-reference/client.md#discover_datasets) — методы для работы со схемами
- [API Reference: DatasetRepository](../api-reference/dataset.md#get_schema) — получение схемы набора данных
- [Быстрый старт](../getting-started/quickstart.md) — создание первой интеграции
- [Решение проблем](troubleshooting.md) — диагностика и устранение ошибок

---

[← К руководствам](../README.md#руководства) | [К оглавлению](../README.md) | [Решение проблем →](troubleshooting.md)