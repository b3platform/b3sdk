# Быстрый старт

Это руководство поможет Вам создать первую интеграцию с Платформой Б3.

## Установка

Установите b3sdk через pip:

```bash
pip install b3sdk
```

## Инициализация клиента

b3sdk поддерживает три способа авторизации. Выберите подходящий для Вашего случая:

### Способ 1: С готовым токеном

```python
from b3sdk import B3Client

client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token-here"
)
```

### Способ 2: С логином и паролем

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="your-password"
)
```

### Способ 3: С JWT для сквозной авторизации

```python
from b3sdk import B3Client

jwt_payload = {
    "user": {"esiaId": "123", "email": "user@example.com"},
    "roles": ["admin"],
    "org": {"inn": "123456789"}
}

client = B3Client.from_jwt(
    base_url="https://api.example.com",
    jwt_payload=jwt_payload,
    private_key=private_key_content
)
```

### Решение проблем с подключением

Если у вас возникают проблемы с SSL сертификатами при первом подключении (особенно на Windows или с тестовыми серверами), вы можете временно отключить проверку сертификатов:

```python
# Только для тестирования и первоначальной настройки!
client = B3Client.from_credentials(
    base_url="https://test-api.example.com",
    username="user@example.com",
    password="your-password",
    use_mock=False,  # Отключить mock режим для реальных запросов
    verify_ssl=False  # Отключить проверку SSL
)
```

> **⚠️ Важно**: Параметр `verify_ssl=False` следует использовать только для:
> - Локальной разработки
> - Тестовых серверов с самоподписанными сертификатами
> - Первоначальной проверки подключения
> 
> Никогда не используйте его в production с реальными данными!

## Настройка схем наборов данных

Перед работой с данными убедитесь, что SDK может найти схемы наборов данных. По умолчанию схемы ищутся в директориях `./datasets/` и `~/datasets/`. 

### Настройка путей поиска схем

```bash
# .env файл
B3SDK_DATASET_PATHS=./datasets:./schemas:./tests/fixtures/datasets

# Для Windows используйте ; вместо :
B3SDK_DATASET_PATHS=.\datasets;C:\project\schemas
```

### Загрузка схем из Платформы Б3

Если схемы наборов данных уже настроены в вашем проекте на платформе, вы можете загрузить их:

```python
# Просмотр доступных наборов
datasets = client.b3platform.list_datasets()
for ds in datasets:
    print(f"- {ds.code}: {ds.name}")

# Загрузка нужных схем
result = client.b3platform.get_dataset("territories")
print(f"Схема загружена: {result.saved_path}")
```

### Проверка конфигурации

```python
from b3sdk._core.dataset_registry import DatasetRegistry

diagnostics = DatasetRegistry.get_diagnostics()
print("Найденные схемы:", list(diagnostics['discovered_schemas'].keys()))
```

## Проверка и создание набора данных в Платформе Б3

Перед работой с данными рекомендуется убедиться, что набор данных существует в Платформе Б3:

```python
territories = client.dataset("territories")

# Проверить существование
if not territories.b3platform.exists():
    # Создать набор данных  
    result = territories.b3platform.push()
    print(result.message)
```

## Базовые операции CRUD

### Получение репозитория набора данных

```python
territories = client.dataset("territories")
```

### Создание записи

```python
new_territory = territories.create({
    "name": "Новосибирск",
    "type": "city",
    "population": 1625000,
    "area": 502.7
})

print(f"Создана территория с ID: {new_territory['id']}")
```

### Получение записи по ID

```python
territory = territories.get(123)
print(f"Название: {territory['name']}")

# Получение только определённых полей
territory_brief = territories.get(123, only=["id", "name", "type"])
```

### Обновление записи

```python
updated = territories.update(123, {
    "population": 1650000,
    "updated_at": "2024-01-01"
})
```

### Удаление записи

```python
territories.delete(123)
```

## Работа с фильтрами

b3sdk предоставляет API для фильтрации данных, похожий на Django ORM.

### Простая фильтрация

```python
# Найти все города
cities = territories.filter(type="city").execute()

# Найти города с населением больше миллиона
big_cities = territories.filter(
    type="city",
    population__gte=1000000
).execute()

# Найти территории в определённых округах
cfo_territories = territories.filter(
    federal_district__in=["ЦФО", "СЗФО"]
).order_by("-population").execute()
```

### F-выражения для сложных условий

```python
from b3sdk import F

# Использование F-выражений для AND логики
results = territories.filter(
    F("type") == "city",
    F("population") > 500000
).execute()

# Комбинирование условий с AND логикой
metro_cities = territories.filter(
    F("type") == "city",
    F("population") > 1000000,
    F("has_metro") == True,
).execute()

# OR логика через __in lookup
major_territories = territories.filter(
    type__in=["capital", "city"],
    population__gte=5000000
).execute()
```

### Django lookups

b3sdk поддерживает 19 различных lookups для фильтрации:

```python
# Поиск по подстроке (без учёта регистра)
moscow_region = territories.filter(
    name__icontains="москов"
).execute()

# Диапазон значений
medium_cities = territories.filter(
    population__range=[100000, 500000]
).execute()

# Проверка на NULL
active_territories = territories.filter(
    deleted_at__isnull=True
).execute()

# Исключение значений
territories.filter(
    status__not_in=["deleted", "archived"]
).execute()
```

## Продвинутые возможности

### Цепочки вызовов (Fluent API)

```python
results = territories.filter(
    type="city",
    status__not="deleted"
).only(
    "id", "name", "population"
).order_by(
    "-population", "name"
).limit(10).offset(20).execute()
```

### Проверка существования и подсчёт

```python
# Проверить, есть ли города с населением > 10 млн
has_megapolis = territories.filter(
    population__gt=10000000
).exists()

# Подсчитать количество городов
city_count = territories.filter(
    type="city"
).count()

print(f"Всего городов: {city_count}")
```

### Полнотекстовый поиск

```python
# Поиск по всем текстовым полям
search_results = territories.search("Санкт").execute()

# Комбинирование поиска с фильтрами
big_search_results = territories.search("Санкт").filter(
    population__gte=100000
).execute()
```

## Обработка ошибок

```python
from b3sdk.exceptions import (
    ValidationError,
    ResourceNotFoundError,
    DatasetFieldValidationError,
    SchemaNotFoundError
)

try:
    territories.create({"name": ""})
except DatasetFieldValidationError as e:
    print(f"Ошибка валидации поля '{e.field_name}': {e.message}")
except ValidationError as e:
    print(f"Ошибка валидации: {e.validation_errors}")

try:
    territories.get(999999)
except ResourceNotFoundError as e:
    print(f"Запись не найдена: {e.message}")

try:
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема не найдена: {e.dataset_code}")
```

## См. также

- [API Reference: B3Client](../api-reference/client.md) — полный справочник по клиенту
- [API Reference: DatasetRepository](../api-reference/dataset.md) — CRUD операции с данными
- [API Reference: Query API](../api-reference/query.md) — сложные запросы и фильтрация
- [Обнаружение наборов данных](../guides/dataset-discovery.md) — настройка схем и валидация
- [Создание пользовательских наборов данных](../guides/creating-custom-datasets.md) — быстрое создание схем с помощью ИИ
- [Решение проблем](../guides/troubleshooting.md) — диагностика и устранение ошибок

---

[← Введение](../introduction.md) | [К оглавлению](../README.md) | [Обнаружение наборов данных →](../guides/dataset-discovery.md)