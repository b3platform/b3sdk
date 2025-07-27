# B3SDK Guide for AI Assistants

<!-- AI-METADATA
purpose: comprehensive_reference_for_ai_assistants
format: structured_with_code_patterns
priority: high
version: 1.0.0
-->

## Установка B3SDK

### Требования
- Python 3.11.0 или выше
- pip (менеджер пакетов Python)
- Виртуальное окружение (рекомендуется)

### Установка через pip

#### Из корпоративного репозитория Nexus (рекомендуется)
```bash
# Установка последней версии из Nexus
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Или установка конкретной версии
pip install b3sdk==0.1.0 --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Для разработки (с дополнительными зависимостями)
pip install b3sdk[dev] --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Установка с обновлением зависимостей
pip install --upgrade b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

#### Настройка pip для постоянного использования Nexus
```bash
# Создайте или отредактируйте файл ~/.pip/pip.conf (Linux/Mac) или %APPDATA%\pip\pip.ini (Windows)
mkdir -p ~/.pip
cat > ~/.pip/pip.conf << EOF
[global]
extra-index-url = https://nexus.big3.ru/repository/pypi-group/simple
trusted-host = nexus.big3.ru
EOF

# После настройки можно устанавливать без указания --extra-index-url
pip install b3sdk
```

#### Альтернативный способ через переменную окружения
```bash
# Установите переменную окружения для текущей сессии
export PIP_EXTRA_INDEX_URL="https://nexus.big3.ru/repository/pypi-group/simple"

# Или добавьте в ~/.bashrc для постоянного использования
echo 'export PIP_EXTRA_INDEX_URL="https://nexus.big3.ru/repository/pypi-group/simple"' >> ~/.bashrc
source ~/.bashrc

# Теперь pip автоматически будет использовать Nexus
pip install b3sdk
```

### Устранение проблем при установке

#### SSL сертификаты и корпоративный прокси
```bash
# Если возникают проблемы с SSL сертификатами
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple --trusted-host nexus.big3.ru

# При использовании корпоративного прокси
export HTTP_PROXY=http://proxy.big3.ru:8080
export HTTPS_PROXY=http://proxy.big3.ru:8080
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Или с указанием прокси в команде
pip install b3sdk --proxy http://proxy.big3.ru:8080 --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

#### Проблемы с SSL при подключении к API
Если при подключении к API возникают ошибки SSL сертификатов (особенно на Windows или тестовых серверах):

```python
# Временное решение для тестирования (НЕ используй в production!)
client = B3Client.from_credentials(
    base_url="https://test-api.example.com",
    username="user@example.com", 
    password="password",
    use_mock=False,    # Отключить mock режим для реальных запросов
    verify_ssl=False   # Отключить проверку SSL сертификатов
)

# ⚠️ ВАЖНО: verify_ssl=False только для:
# - Локальной разработки с localhost
# - Тестовых серверов с самоподписанными сертификатами
# - Первичной проверки подключения при настройке
```

#### Проверка доступности Nexus
```bash
# Проверка доступности репозитория
curl -I https://nexus.big3.ru/repository/pypi-group/simple/

# Поиск пакета в Nexus
pip search b3sdk --index https://nexus.big3.ru/repository/pypi-group/simple

# Просмотр доступных версий
pip index versions b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

### Проверка установки
```python
# Проверка версии и базового импорта
import b3sdk
print(f"B3SDK version: {b3sdk.__version__}")

# Проверка основных компонентов
from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError
print("✅ Установка прошла успешно!")

# Проверка источника установки
import b3sdk
print(f"Установлено из: {b3sdk.__file__}")
```

### Базовая настройка окружения
```bash
# Создайте файл .env в корне проекта
cat > .env << EOF
B3_API_URL=https://api.b3platform.ru
B3_API_TOKEN=your-api-token-here
B3SDK_MOCK_MODE=false
B3SDK_DATASET_PATHS=./datasets:./schemas
EOF

# Установите python-dotenv для работы с .env файлами
pip install python-dotenv
```

## Быстрый старт для ИИ-ассистента

### Минимальный рабочий пример

Когда пользователь просит работать с B3SDK, начни с этого шаблона:

```python
# 1. Импорты и настройка окружения
import os
from dotenv import load_dotenv
from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError, ResourceNotFoundError, SchemaNotFoundError

# Загрузка переменных окружения
load_dotenv()

# 2. Инициализация клиента
client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)

# 3. Работа с данными
try:
    # Получение датасета
    participants = client.dataset("participants")
    
    # Базовый запрос
    experts = (
        participants
        .filter(
            role="expert",
            experience__gt=5
        )
        .limit(10)
        .execute()
    )
    
    # Вывод результатов
    for expert in experts:
        print(f"{expert['name']}: {expert['experience']} лет опыта")
        
except SchemaNotFoundError as e:
    print(f"❌ Датасет не найден: {e.dataset_code}")
except ValidationError as e:
    print(f"❌ Ошибка валидации: {e.message}")
```

### Пошаговая инструкция для ИИ

**Шаг 1: Анализ задачи пользователя**
- Определи, какой датасет нужен
- Проверь, нужна ли фильтрация или сортировка
- Решите, нужны ли операции создания/обновления/удаления

**Шаг 2: Выбор паттерна аутентификации**
```python
# Для большинства случаев - токен
client = B3Client.from_token(url, token)

# Если указаны логин/пароль
client = B3Client.from_credentials(url, username, password)

# Для тестовых серверов с самоподписанными сертификатами
client = B3Client.from_token(
    url, token,
    use_mock=False,  # Отключить mock режим
    verify_ssl=False  # Отключить проверку SSL (только для тестирования!)
)

# Всегда используй контекстный менеджер для автоочистки
with B3Client.from_token(url, token) as client:
    # операции с данными
```

**Шаг 3: Основные операции**

1. **Чтение данных:**
```python
# Простая фильтрация
results = dataset.filter(status="active").execute()

# Сложные условия с F
results = (
    dataset
    .filter(
        F("price") > 1000,
        F("category") == "electronics"
    )
    .execute()
)
```

2. **Создание записей:**
```python
# Одиночная запись
new_record = dataset.create({"name": "Новый объект", "type": "city"})

# Массовое создание (предпочтительно)
records = [{"name": f"Объект {i}"} for i in range(10)]
created, errors = dataset.bulk_create(records, ignore_errors=True)
```

3. **Обновление и удаление:**
```python
# Обновить одну запись
dataset.update(record_id, {"status": "archived"})

# Массовое обновление через фильтр
count = dataset.filter(created_at__lt="2020-01-01").update(status="obsolete")

# Удаление
dataset.delete(record_id)
```

### Типичные первые задачи

**1. Получить список доступных датасетов:**
```python
datasets = client.b3platform.list_datasets()
for ds in datasets:
    print(f"- {ds['code']}: {ds['name']}")
```

**2. Скачать датасет локально:**
```python
result = client.b3platform.get_dataset(
    dataset_code="orders",
    save_path="./datasets/"
)
if result.success:
    print(f"Сохранено в: {result.absolute_path}")
```

**3. Поиск и фильтрация:**
```python
# Полнотекстовый поиск
results = (
    dataset
    .search("москва")
    .filter(type="city")
    .limit(100)
    .execute()
)

# Фильтрация с пагинацией
page = (
    dataset
    .filter(
        status="active"
    )
    .order_by("-created_at")
    .limit(20)
    .offset(0)
    .execute()
)
```

### Контрольный чек-лист для ИИ

Перед выполнением кода убедись:
- [ ] Импортированы все необходимые модули
- [ ] Загружены переменные окружения через `load_dotenv()`
- [ ] Используется правильный метод аутентификации
- [ ] Обрабатываются основные исключения
- [ ] Для массовых операций используется `bulk_create()`, а не цикл
- [ ] Для пагинации используется `.limit()`, а не срезы `[:10]`
- [ ] При работе с большими данными используется пагинация

### Шаблон обработки ошибок

Всегда оборачивай операции в try-except:

```python
from b3sdk.exceptions import (
    ValidationError, ResourceNotFoundError, SchemaNotFoundError,
    AuthenticationError, NetworkError, ServerError
)

try:
    # Основная логика
    result = dataset.filter(...).execute()
except ValidationError as e:
    print(f"Ошибка валидации: {e.message}")
    if hasattr(e, 'validation_errors'):
        for idx, error in e.validation_errors.items():
            print(f"  Запись {idx}: {error}")
except ResourceNotFoundError as e:
    print(f"Ресурс не найден: {e.message}")
except (NetworkError, ServerError) as e:
    print(f"Ошибка сети/сервера: {e.message}")
    # Логика повторной попытки
except AuthenticationError as e:
    print(f"Ошибка аутентификации: {e.message}")
    # Переаутентификация
```

## Quick Reference Matrix

| Task | Primary Pattern | Avoid |
|------|----------------|-------|
| Initialize client | `B3Client.from_token()` | Hardcoding credentials |
| Filter data | `.filter()` with lookups | Using slices `[:10]` |
| Complex queries | `F()` expressions | Q objects (not implemented) |
| Error handling | Specific exception types | Generic `except Exception` |
| Bulk operations | `.bulk_create()` | Loop with `.create()` |
| List platform datasets | `client.b3platform.list_datasets()` | Direct API calls |
| Download dataset | `client.b3platform.get_dataset()` | Manual HTTP downloads |
| Create custom dataset | JSON schema in `./datasets/` | Hardcoding dataset structure |
| Define schema | Use `schema_template.json` | Creating schema from scratch |

## Environment Setup

### ALWAYS use virtual environment:
```bash
# Activate B3SDK environment
source /big3envs/b3sdk_env/bin/activate  # Linux/Mac
# or
/big3envs/b3sdk_env/Scripts/activate     # Windows
```

### Required environment variables:
```bash
# .env file
B3SDK_DATASET_PATHS=./datasets:./schemas:./tests/fixtures/datasets
B3SDK_MOCK_MODE=false  # Set to true for testing without API
```

## Authentication Patterns

### Pattern 1: Token Authentication (RECOMMENDED)
```python
from b3sdk import B3Client

# ALWAYS use environment variables for credentials
import os
from dotenv import load_dotenv
load_dotenv()

client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)
```

### Pattern 2: Credentials Authentication
```python
client = B3Client.from_credentials(
    base_url=os.getenv("B3_API_URL"),
    username=os.getenv("B3_USERNAME"),
    password=os.getenv("B3_PASSWORD")
)
```

### Pattern 3: JWT Authentication (for pass-through auth)
```python
jwt_payload = {
    "user": {"esiaId": "123456", "email": "user@example.com"},
    "roles": ["admin", "viewer"],
    "org": {"inn": "1234567890"}
}

with open("private_key.pem", "rb") as f:
    private_key = f.read()

client = B3Client.from_jwt(
    base_url=os.getenv("B3_API_URL"),
    jwt_payload=jwt_payload,
    private_key=private_key
)
```

### Context Manager Pattern (ALWAYS PREFERRED)
```python
with B3Client.from_token(url, token) as client:
    dataset = client.dataset("participants")
    # Automatic cleanup on exit
```

## Fluent API Usage

### Basic CRUD Operations

```python
# ALWAYS get dataset first
dataset = client.dataset("dataset_code")

# CREATE - Single record
new_record = dataset.create({
    "field1": "value1",
    "field2": 123,
    "field3": True
})

# CREATE - Bulk (PREFERRED for multiple records)
records = [
    {"name": f"Item {i}", "value": i} 
    for i in range(100)
]
created, errors = dataset.bulk_create(records, ignore_errors=True)

# READ - Single record
record = dataset.get(record_id)
# With field selection
record = dataset.get(record_id, only=["id", "name", "status"])

# UPDATE - Single record
updated = dataset.update(record_id, {"status": "active"})

# UPDATE - Bulk via queryset
count = dataset.filter(status="draft").update(status="published")

# DELETE - Single record
dataset.delete(record_id)

# DELETE - Bulk via queryset
count = dataset.filter(created_at__lt="2020-01-01").delete()
```

### Query Patterns with Django Lookups

```python
from b3sdk import F

# BASIC FILTERING
results = dataset.filter(status="active").execute()

# DJANGO LOOKUPS (18 supported):
# Text: exact, iexact, contains, icontains, startswith, istartswith, endswith, iendswith
# Numeric: gt, gte, lt, lte, range, isnull
# Collection: in, not_in  
# Special: not, date

# Examples:
dataset.filter(name__icontains="москв")        # Case-insensitive contains
dataset.filter(population__gt=1000000)         # Greater than
dataset.filter(type__in=["city", "town"])      # In list
dataset.filter(created_at__date="2024-01-01")  # Extract date from datetime

# F EXPRESSIONS for complex conditions
results = (
    dataset
    .filter(
        F("population") > 1000000,
        F("area") < 500,
        F("type") == "city"
    )
    .execute()
)

# METHOD CHAINING (Fluent API)
results = (
    dataset
    .filter(
        type="city"
    )
    .exclude(
        status="deleted"  # Simple conditions only!
    )
    .order_by(
        "-population",    # Descending
        "name"           # Ascending
    )
    .only(
        "id", "name", "population"
    )
    .limit(20)
    .offset(40)
    .execute()
)

# AGGREGATION
count = dataset.filter(type="city").count()
exists = dataset.filter(name="Moscow").exists()

# SEARCH (fulltext)
results = (
    dataset
    .search("Санкт")
    .filter(type="city")
    .limit(100)
    .execute()
)
```

## Limitations & Common Pitfalls

### Key Limitations:
1. **No array slicing** - Use `.limit()` instead of `[:10]`
2. **No Q objects** - Use `__in` for OR logic
3. **No complex exclude()** - Only simple field conditions
4. **No async/await** - All operations are synchronous
5. **No nested JSON queries** - Fetch and filter in Python

### Quick Reference:
```python
# ❌ WRONG → ✅ CORRECT
dataset.all()[:10]                    → dataset.all().limit(10).execute()
Q(a=1) | Q(b=2)                      → filter(field__in=[1, 2])
dataset.exclude(F("x") > 100)        → dataset.filter(F("x") <= 100)
await dataset.filter().execute()      → dataset.filter().execute()
filter(json__nested__field="val")    → # Fetch all, filter in Python

# Common mistakes:
for city in dataset.filter(type="city"):  # TypeError: QuerySet not iterable
    pass                                   → Add .execute()

client.auth = NewAuth()                    → Create new client instead
dataset.all().execute()                    → Use pagination for large data
```

## Error Handling

```python
from b3sdk.exceptions import (
    ValidationError, ResourceNotFoundError, SchemaNotFoundError,
    AuthenticationError, NetworkError, ServerError
)

# 1. Validation and Data Errors
try:
    dataset.create({"invalid": "data"})
except ValidationError as e:
    print(f"Validation failed: {e.message}")
    # For bulk operations: e.validation_errors contains per-record errors

# 2. Resource Not Found
try:
    record = dataset.get(99999)
    dataset = client.dataset("non_existent")
except ResourceNotFoundError as e:
    print(f"Not found: {e.message}")
except SchemaNotFoundError as e:
    print(f"Dataset {e.dataset_code} not configured")

# 3. Network and Auth Errors
try:
    results = dataset.filter().execute()
except (NetworkError, ServerError) as e:
    print(f"API error: {e.message}")
    # Implement retry logic
except AuthenticationError as e:
    print(f"Auth failed: {e.message}")
    # Re-authenticate
```

## Data Processing Patterns

### Working with Results

```python
# Single record - dict-like access
record = dataset.get(123)
name = record["name"]
population = record.get("population", 0)  # With default

# Multiple records - list of dicts
results = (
    dataset
    .filter(type="city")
    .limit(100)
    .execute()
)
for city in results:
    print(f"{city['name']}: {city['population']}")

# Only specific fields
cities = (
    dataset
    .filter(type="city")
    .only("id", "name")
    .limit(100)
    .execute()
)
# Returns: [{"id": 1, "name": "Moscow"}, ...]

# Processing large datasets - use pagination
page_size = 100
offset = 0

while True:
    batch = (
        dataset
        .all()
        .limit(page_size)
        .offset(offset)
        .execute()
    )
    if not batch:
        break
        
    for record in batch:
        # Process record
        pass
        
    offset += page_size
    
# Transform data
city_names = [
    city["name"] 
    for city in dataset.filter(type="city").only("name").execute()
]

# Group by field
from collections import defaultdict
by_type = defaultdict(list)
for record in dataset.all().execute():
    by_type[record["type"]].append(record)
```

### Mock Mode for Testing

```python
# Enable mock mode via environment
os.environ["B3SDK_MOCK_MODE"] = "true"

# Or programmatically
import os
os.environ["B3SDK_MOCK_MODE"] = "true"

# Mock mode returns predictable test data
dataset = client.dataset("any_dataset")
results = dataset.filter(anything="works").execute()
# Returns generated test data
```

## B3Platform API

B3SDK provides access to platform-level operations through the `b3platform` property.

```python
# Initialize client once
from b3sdk import B3Client
import os

client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)
```

### List Available Datasets
```python
# List all datasets
datasets = client.b3platform.list_datasets()
for dataset in datasets:
    print(f"Code: {dataset['code']}, Name: {dataset['name']}")
```

### Download Dataset Files
```python
# Download a specific dataset
result = client.b3platform.get_dataset(
    dataset_code="orders",
    save_path="./datasets/",  # Optional, defaults to current directory
    overwrite=False  # Skip if file exists
)

if result.success:
    print(f"Downloaded to: {result.absolute_path}")
else:
    print(f"Failed: {result.error}")
```

### Complete Example: Working with Datasets
```python

# 1. Get list of available datasets
datasets = client.b3platform.list_datasets()
print(f"Available datasets: {len(datasets)}")

# 2. Find specific dataset
orders_dataset = next(
    (ds for ds in datasets if ds['code'] == 'orders'),
    None
)

if orders_dataset:
    print(f"Found: {orders_dataset['name']}")
    
    # 3. Download the dataset
    result = client.b3platform.get_dataset(
        dataset_code="orders",
        save_path="./data/"
    )
    
    if result.success:
        print(f"Downloaded to: {result.absolute_path}")
        
        # 4. Load and use the dataset
        import json
        with open(result.absolute_path) as f:
            data = json.load(f)
            print(f"Loaded {len(data)} records")
```



## Complete Working Examples

### Example 1: Participant Management

```python
from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError, ResourceNotFoundError
import os
from dotenv import load_dotenv

load_dotenv()


def manage_participants():
    """Complete example of participant management"""

    with B3Client.from_token(
            os.getenv("B3_API_URL"),
            os.getenv("B3_API_TOKEN")
    ) as client:
        participants = client.dataset("participants")

        # 1. Create new participants
        new_participants = [
            {"name": "Иван Петров", "role": "expert", "experience": 10},
            {"name": "Мария Сидорова", "role": "manager", "experience": 8},
        ]

        created, errors = participants.bulk_create(
            new_participants,
            ignore_errors=True
        )
        print(f"Created {len(created)} participants")

        # 2. Find experienced experts
        experienced_experts = (
            participants
            .filter(
                F("role") == "expert",
                F("experience") > 5
            )
            .order_by("-experience")
            .limit(100)
            .execute()
        )

        # 3. Update status
        updated = (
            participants
            .filter(
                verified=False
            )
            .update(
                verified=True,
                verified_date="2024-01-01"
            )
        )
        print(f"Updated {updated} records")

        # 4. Search and process
        moscow_participants = (
            participants
            .search("Москов")
            .filter(
                role__in=["expert", "manager"]
            )
            .limit(100)
            .execute()
        )

        for participant in moscow_participants:
            print(f"{participant['name']} ({participant['role']})")
```

### Example 2: Error-Safe Data Import
```python
def import_data_safely(client, data_file):
    """Import data with comprehensive error handling"""
    
    dataset = client.dataset("target_dataset")
    successful = 0
    failed = 0
    
    # Read and validate data
    import json
    with open(data_file) as f:
        records = json.load(f)
    
    # Process in batches
    batch_size = 100
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        
        try:
            created, errors = dataset.bulk_create(
                batch,
                ignore_errors=True
            )
            successful += len(created)
            failed += len(errors)
            
            # Log errors
            for idx, error in errors.items():
                record = batch[idx]
                print(f"Failed to import {record.get('id', idx)}: {error}")
                
        except ValidationError as e:
            print(f"Batch validation failed: {e.validation_errors}")
            failed += len(batch)
        except Exception as e:
            print(f"Unexpected error: {type(e).__name__}: {e}")
            failed += len(batch)
    
    print(f"Import complete: {successful} successful, {failed} failed")
```

## Best Practices

### Core Principles:
✅ **DO**: Environment variables, specific exceptions, bulk operations, context managers, `.limit()`, F expressions
❌ **DON'T**: Array slices, Q objects, complex exclude(), hardcoded credentials, create in loops

### Performance Optimization:
```python
# 1. Use field selection
results = (
    dataset
    .filter(status="active")
    .only("id", "name")
    .limit(100)
    .execute()
)

# 2. Implement pagination
def process_large_data(dataset, batch_size=100):
    offset = 0
    while True:
        batch = (
            dataset
            .limit(batch_size)
            .offset(offset)
            .execute()
        )
        if not batch: break
        process_batch(batch)
        offset += batch_size

# 3. Use bulk operations
created, errors = dataset.bulk_create(records, ignore_errors=True)

# 4. Use count() method
count = dataset.filter(status="active").count()  # Not len(results)

# 5. Cache reference data
from functools import lru_cache

@lru_cache(maxsize=128)
def get_reference_data(dataset_code):
    with B3Client.from_token(url, token) as client:
        return client.dataset(dataset_code).all().execute()
```

### Platform API Guidelines:
- Check dataset availability before download
- Use organized save paths (`./data/datasets/`)
- Handle file conflicts with `overwrite` parameter
- Platform API prevents directory traversal attacks


## Working with JSON Fields

B3SDK supports RestQL-style JSON field queries compatible with CraftHub API:

### Basic JSON Field Access
```python
# Access JSON field attributes using double underscore
results = (
    dataset
    .filter(
        attrs_values__contract_number="КТ-2024-001"
    )
    .limit(100)
    .execute()
)

# Multiple JSON field filters
results = (
    dataset
    .filter(
        attrs_values__status="active",
        attrs_values__amount__gt=100000
    )
    .limit(100)
    .execute()
)
```

### JSON Field Lookups
```python
# Text lookups on JSON fields
dataset.filter(attrs_values__name__icontains="москва")
dataset.filter(attrs_values__code__startswith="КТ-")

# Numeric lookups on JSON fields
dataset.filter(attrs_values__amount__gte=100000)
dataset.filter(attrs_values__price__range=[1000, 5000])

# Check for field existence
dataset.filter(attrs_values__phone__isnull=False)
```

### Complex JSON Queries
```python
from b3sdk import F

# Using F expressions with JSON fields
results = (
    dataset
    .filter(
        F("attrs_values__amount") > 100000,
        F("attrs_values__status") == "active"
    )
    .limit(100)
    .execute()
)

# Selecting specific JSON fields
results = (
    dataset
    .only(
        "id", 
        "name",
        "attrs_values__contract_number",
        "attrs_values__amount"
    )
    .limit(100)
    .execute()
)
```

### JSON Field Limitations
```python
# ⚠️ Nested JSON queries are limited
# Cannot directly filter on nested objects
# dataset.filter(attrs_values__address__city="Moscow")  # Not supported

# ✅ Workaround: Fetch and filter in Python
results = dataset.all().execute()
moscow_results = [
    r for r in results 
    if r.get("attrs_values", {}).get("address", {}).get("city") == "Moscow"
]
```

## Dataset Schema Creation

B3SDK позволяет создавать пользовательские наборы данных через JSON-схемы. Схемы определяют структуру данных, типы полей, статусы и интерфейсы управления.

### Schema Location

SDK автоматически обнаруживает схемы в следующих директориях:
- `./datasets/` - локальная директория проекта (по умолчанию)
- `~/datasets/` - домашняя директория пользователя
- Пути из переменной окружения `B3SDK_DATASET_PATHS`
- `b3sdk/datasets_schemas/` - встроенные схемы SDK

```bash
# Настройка пользовательских путей
export B3SDK_DATASET_PATHS="./my_schemas:./project_schemas:~/shared_schemas"
```

### Basic Schema Structure

Каждая схема - это JSON файл на основе шаблона `b3sdk/datasets_schemas/schema_template.json`:

```json
{
  "datasets": [...],               // Наборы данных
  "personal_offices": [...],       // Личные кабинеты (опционально)
  "statuses": [...]               // Глобальные статусы (опционально)
}
```

### Creating a Simple Dataset

#### Step 1: Define Basic Dataset Info

```json
{
  "datasets": [
    {
      "code": "products",          // Уникальный код для client.dataset("products")
      "name": "Товары",           // Отображаемое название
      "default_status": "draft"    // Статус по умолчанию (опционально)
    }
  ]
}
```

#### Step 2: Add Attributes (Fields)

```json
{
  "code": "products",
  "name": "Товары",
  "attributes": [
    {
      "code": "name",
      "name": "Название товара",
      "type": "text"
    },
    {
      "code": "price",
      "name": "Цена",
      "type": "float"
    },
    {
      "code": "quantity",
      "name": "Количество",
      "type": "int"
    },
    {
      "code": "is_active",
      "name": "Активен",
      "type": "bool"
    },
    {
      "code": "created_at",
      "name": "Дата создания",
      "type": "date_time"
    }
  ]
}
```

### Attribute Types Reference

| Type | Description | Example Value |
|------|-------------|---------------|
| `text` | Текстовое поле | "Ноутбук Dell XPS" |
| `bool` | Логическое значение | true/false |
| `int` | Целое число | 42 |
| `float` | Дробное число | 99.99 |
| `date` | Дата | "2024-01-15" |
| `date_time` | Дата и время | "2024-01-15T10:30:00+03:00" |
| `json` | Произвольный JSON | {"key": "value"} |
| `enum` | Перечисление | "small" (из enum_values) |
| `object` | Ссылка на другой набор | ID записи |

### Advanced Attribute Features

#### Enum (Перечисления)

```json
{
  "code": "size",
  "name": "Размер",
  "type": "enum",
  "enum_values": ["small", "medium", "large", "xl"]
}
```

#### Object References (Связи)

```json
{
  "code": "category",
  "name": "Категория",
  "type": "object",
  "ref": "categories"     // Ссылка на dataset с code="categories"
}
```

#### Multiple Values

```json
{
  "code": "tags",
  "name": "Теги",
  "type": "enum",
  "is_multiple": true,    // Множественные значения
  "enum_values": ["new", "sale", "popular", "exclusive"]
}
```

### Status Transitions

Определите возможные переходы между статусами:

```json
{
  "code": "products",
  "name": "Товары",
  "attributes": [...],
  "status_transitions": [
    {
      "status_from": "draft",
      "status_to": "active",
      "name": "Опубликовать",      // Текст кнопки
      "code": "publish",            // Уникальный код перехода
      "color_theme": "success"      // Цвет кнопки
    },
    {
      "status_from": "active",
      "status_to": "archived",
      "name": "В архив",
      "code": "archive",
      "color_theme": "warning",
      "form": "archive_form"        // Форма для перехода (опционально)
    }
  ]
}
```

#### Available Color Themes
`info`, `warning`, `danger`, `success`, `neutral`, `primary`, `secondary`, и другие (см. schema_template.json)

### Example: Simple Categories Dataset

Минимальная схема для справочника категорий:

```json
{
  "model": "categories",
  "datasets": [
    {
      "code": "categories",
      "name": "Категории товаров",
      "attributes": [
        {
          "code": "name",
          "name": "Название",
          "type": "text"
        },
        {
          "code": "parent",
          "name": "Родительская категория",
          "type": "object",
          "ref": "categories"    // Самореференция для дерева категорий
        },
        {
          "code": "description",
          "name": "Описание",
          "type": "text"
        },
        {
          "code": "is_active",
          "name": "Активна",
          "type": "bool"
        }
      ]
    }
  ]
}
```

### Complete Example: Orders Dataset

Создадим схему для управления заказами с полным функционалом:

```json
{
  "model": "orders",
  "datasets": [
    {
      "code": "orders",
      "name": "Заказы",
      "default_status": "new",
      "attributes": [
        {
          "code": "order_number",
          "name": "Номер заказа",
          "type": "text"
        },
        {
          "code": "customer",
          "name": "Клиент",
          "type": "object",
          "ref": "customers"
        },
        {
          "code": "items",
          "name": "Товары",
          "type": "json"
        },
        {
          "code": "total_amount",
          "name": "Сумма заказа",
          "type": "float"
        },
        {
          "code": "payment_method",
          "name": "Способ оплаты",
          "type": "enum",
          "enum_values": ["cash", "card", "online"]
        },
        {
          "code": "delivery_type",
          "name": "Тип доставки",
          "type": "enum",
          "enum_values": ["pickup", "courier", "mail"]
        },
        {
          "code": "delivery_address",
          "name": "Адрес доставки",
          "type": "text"
        },
        {
          "code": "created_at",
          "name": "Дата создания",
          "type": "date_time"
        },
        {
          "code": "delivered_at",
          "name": "Дата доставки",
          "type": "date_time"
        },
        {
          "code": "notes",
          "name": "Примечания",
          "type": "text"
        }
      ],
      "status_transitions": [
        {
          "status_from": "new",
          "status_to": "confirmed",
          "name": "Подтвердить",
          "code": "confirm",
          "color_theme": "primary"
        },
        {
          "status_from": "confirmed",
          "status_to": "paid",
          "name": "Оплачен",
          "code": "mark_paid",
          "color_theme": "success"
        },
        {
          "status_from": "paid",
          "status_to": "shipping",
          "name": "Отправить",
          "code": "ship",
          "color_theme": "info"
        },
        {
          "status_from": "shipping",
          "status_to": "delivered",
          "name": "Доставлен",
          "code": "deliver",
          "color_theme": "success"
        },
        {
          "status_from": "new",
          "status_to": "cancelled",
          "name": "Отменить",
          "code": "cancel",
          "color_theme": "danger"
        }
      ]
    }
  ],
  "statuses": [
    {
      "code": "new",
      "name": "Новый",
      "color": "info",
      "icon": "fas fa-inbox"
    },
    {
      "code": "confirmed",
      "name": "Подтвержден",
      "color": "primary",
      "icon": "fas fa-check-circle"
    },
    {
      "code": "paid",
      "name": "Оплачен",
      "color": "success",
      "icon": "fas fa-dollar-sign"
    },
    {
      "code": "shipping",
      "name": "В доставке",
      "color": "warning",
      "icon": "fas fa-truck"
    },
    {
      "code": "delivered",
      "name": "Доставлен",
      "color": "success",
      "icon": "fas fa-check-double"
    },
    {
      "code": "cancelled",
      "name": "Отменен",
      "color": "danger",
      "icon": "fas fa-times-circle"
    }
  ]
}
```

### Using Custom Datasets

После создания и размещения схемы в одной из директорий поиска:

```python
# 1. Убедитесь, что схема находится в правильной директории
# Например: ./datasets/orders_dataset.json

# 2. Используйте набор данных как обычно
client = B3Client.from_token(url, token)
orders = client.dataset("orders")

# 3. Создайте новый заказ
new_order = orders.create({
    "order_number": "ORD-2024-001",
    "customer": 123,  # ID клиента
    "items": [
        {"product_id": 1, "quantity": 2, "price": 99.99},
        {"product_id": 5, "quantity": 1, "price": 49.99}
    ],
    "total_amount": 249.97,
    "payment_method": "card",
    "delivery_type": "courier",
    "delivery_address": "ул. Ленина, д. 1, кв. 10"
})

# 4. Используйте переходы статусов
orders.update(new_order["id"], {"status": "confirmed"})
```

### Schema Validation & Debugging

```python
# Проверка загруженных схем
import os
os.environ["B3SDK_MOCK_MODE"] = "true"

# При ошибках загрузки схемы появится в логах
import logging
logging.basicConfig(level=logging.DEBUG)
logging.getLogger('b3sdk').setLevel(logging.DEBUG)

# Попытка использовать набор данных
try:
    dataset = client.dataset("my_new_dataset")
except SchemaNotFoundError as e:
    print(f"Схема не найдена: {e}")
    print("Проверьте:")
    print("1. Файл схемы находится в правильной директории")
    print("2. Код набора данных в схеме совпадает")
    print("3. JSON схемы валиден")

# Проверка путей поиска схем
from b3sdk._core.dataset_registry import DatasetRegistry
print("Пути поиска схем:")
for path in DatasetRegistry._get_search_paths():
    print(f"  - {path}")

# Список всех загруженных схем
schemas = DatasetRegistry.discover_datasets()
print(f"\nЗагружено схем: {len(schemas)}")
for code in schemas:
    print(f"  - {code}")
```

### Best Practices for Schema Design

1. **Используйте понятные коды полей**
   - ✅ `order_number`, `customer_email`
   - ❌ `field1`, `attr_23`

2. **Группируйте связанные данные**
   - Используйте `json` тип для сложных структур
   - Используйте `object` для связей между наборами

3. **Планируйте статусы заранее**
   - Определите полный жизненный цикл данных
   - Создайте логичные переходы между статусами

4. **Документируйте в названиях**
   - Поле `name` должно быть понятным для пользователей
   - Добавляйте комментарии в JSON (если нужно)

5. **Тестируйте в Mock Mode**
   - Сначала проверьте схему в mock режиме
   - Затем используйте с реальным API

## Logging & Debug

```python
import logging

# Enable debug logging
logging.basicConfig(level=logging.DEBUG)
logging.getLogger('b3sdk').setLevel(logging.DEBUG)
logging.getLogger('httpx').setLevel(logging.DEBUG)  # HTTP traffic

# Check environment
import os
print(f"Mock mode: {os.getenv('B3SDK_MOCK_MODE', 'false')}")
print(f"Dataset paths: {os.getenv('B3SDK_DATASET_PATHS', 'Not set')}")

# Debug queries
try:
    results = dataset.filter(complex=True).execute()
except Exception as e:
    print(f"Query failed: {e}")
    # Check generated params
    qs = dataset.filter(complex=True)
    print(f"Query params: {qs._build_query_params()}")
```

## Working with Dates

```python
# Date formats: "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM:SS+TZ"
from datetime import datetime, date, timezone, timedelta

# Date filtering
dataset.filter(created_date="2024-01-15")
dataset.filter(created_at__date="2024-01-15")  # Extract date from datetime
dataset.filter(created_date__gte="2024-01-01", created_date__lte="2024-12-31")

# Use Python datetime
today = date.today()
dataset.filter(created_date=today.isoformat())

week_ago = (datetime.now() - timedelta(days=7)).date()
dataset.filter(created_date__gte=week_ago.isoformat())
```



## Version Information
- B3SDK Version: 0.1.dev1
- Python Required: >=3.11.0
- Status: Active Development
- Django API Compatibility: ~85%

## Summary of Key Features

### ✅ Implemented Features:
- Django-style ORM API (filter, exclude, order_by, etc.)
- F expressions for complex queries
- 18 Django lookups support
- Bulk operations (bulk_create, bulk update via queryset)
- JSON field queries (RestQL-compatible)
- Authentication methods (Token, Credentials, JWT)
- Mock mode for testing
- Context manager support
- Pagination (limit/offset)
- Field selection (only())
- Count and exists operations
- B3Platform API (list_datasets, get_dataset)
- Custom dataset creation via JSON schemas

### ❌ Not Implemented:
- Q objects for complex OR queries
- Array slicing on QuerySets
- Async/await support
- Complex exclude() with F expressions
- Direct nested JSON filtering
- Aggregation functions (Sum, Avg, etc.)
- Distinct() method
- Raw SQL queries

### 📚 Additional Resources:
- Full API Reference: `/docs/api-reference/`
- RestQL JSON Guide: `/restql_json_fields_guide.md`
- Test Examples: `/tests/scenarios/`
- Integration Tests: `/tests/integration/`