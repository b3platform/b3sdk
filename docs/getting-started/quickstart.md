# Быстрый старт

Это руководство поможет Вам создать первую интеграцию с Платформой Б3.

## На этой странице
- [Установка](#установка)
- [Инициализация клиента](#инициализация-клиента)
- [Работа с наборами данных](#работа-с-наборами-данных)
- [Запросы и фильтрация](#запросы-и-фильтрация) — включая Django lookups
- [Продвинутые возможности](#продвинутые-возможности)

## Установка

Библиотека доступна в корпоративном репозитории Nexus:

```bash
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

Для добавления в `requirements.txt`:
```txt
--extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
b3sdk
```

## Инициализация клиента

b3sdk поддерживает три способа авторизации. Выберите подходящий для Вашего случая:

### Способ 1: С логином и паролем

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="your-password",
    use_mock=True  # Для примеров в документации
)
```

### Способ 2: С готовым токеном

```python
from b3sdk import B3Client

client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token-here"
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
result = client.b3platform.get_dataset("participants")
print(f"Схема загружена: {result.saved_path}")
```

### Проверка конфигурации

```python
from b3sdk._core.dataset_registry import DatasetRegistry

diagnostics = DatasetRegistry.get_diagnostics()
print("Найденные схемы:", list(diagnostics['discovered_schemas'].keys()))
```

## Готовые наборы данных

B3SDK включает набор готовых схем для типовых бизнес-задач. Вы можете сразу начать работать с ними без создания собственных схем:

- **`doc_statuses`** — справочник статусов документов с поддержкой жизненного цикла, цветовой индикации и иконок
- **`status_transitions`** — управление переходами между статусами с правилами валидации и версионирования
- **`doctypes`** — метаданные о наборах данных (конфигурация структуры, настройки хранения, правила атрибутов)
- **`participants`** — организации с полными реквизитами (ИНН, КПП, ОГРН), типами компаний и регионами присутствия
- **`users`** — пользователи системы с данными для аутентификации и авторизации
- **`waste_sites`** — места накопления отходов с геолокацией, адресами и объёмами контейнеров

Пример использования готового набора данных:

```python
# Работа с контрагентами
participants = client.dataset("participants")

# Создание нового контрагента
new_participant = participants.create({
    "name": "ООО Рога и копыта",
    "inn": "1234567890",
    "kpp": "770101001",
    "ogrn": "1234567890123"
})

# Поиск контрагентов по ИНН
found = (
    participants
    .filter(inn="1234567890")
    .execute()
)
```

## Проверка и создание набора данных в Платформе Б3

Перед работой с данными рекомендуется убедиться, что набор данных существует в Платформе Б3:

```python
example_dataset = client.dataset("example_dataset")

# Проверить существование
if not example_dataset.b3platform.exists():
    # Создать набор данных  
    result = example_dataset.b3platform.push()
    print(result.message)
```

## Базовые операции CRUD

### Получение репозитория набора данных

```python
example_dataset = client.dataset("example_dataset")
```

### Создание записи

```python
new_record = example_dataset.create({
    "name": "Новый элемент",
    "type": "sample",
    "value": 100,
    "active": True
})

print(f"Создана запись с ID: {new_record['id']}")
```

### Получение записи по ID

```python
participants = client.dataset("participants")
participant = participants.get(123)
print(f"Название: {participant['name']}")

# Получение только определённых полей
participant_brief = participants.get(123, only=["id", "name", "inn"])
```

### Обновление записи

```python
updated = example_dataset.update(123, {
    "value": 150,
    "updated_at": "2024-01-01"
})
```

### Удаление записи

```python
example_dataset.delete(123)
```

## Работа с фильтрами

b3sdk предоставляет API для фильтрации данных, похожий на Django ORM.

### Простая фильтрация

```python
# Найти активных участников (ограничиваем количество)
active_participants = (
    participants
    .filter(is_active=True)
    .limit(20)
    .execute()
)

# Найти резидентов РФ (первые 10)
top_participants = (
    participants
    .filter(
        is_active=True,
        is_resident=True
    )
    .limit(10)
    .execute()
)

# Найти участников в определённых категориях с пагинацией
experts = (
    participants
    .filter(category__in=["expert", "specialist"])
    .order_by("-rating")
    .limit(50)
    .offset(0)  # Первая страница
    .execute()
)
```

### F-выражения для сложных условий

```python
from b3sdk import F

# Использование F-выражений для AND логики (с лимитом)
results = (
    participants
    .filter(
        F("role") == "expert",
        F("rating") > 85
    )
    .limit(20)
    .execute()
)

# Комбинирование условий с AND логикой
verified_experts = (
    participants
    .filter(
        F("role") == "expert",
        F("rating") > 90,
        F("verified") == True,
    )
    .limit(30)
    .execute()
)

# OR логика через __in lookup
key_participants = (
    participants
    .filter(
        role__in=["expert", "moderator"],
        rating__gte=95
    )
    .limit(100)
    .execute()
)
```

### Django lookups

b3sdk поддерживает 19 различных lookups для фильтрации:

```python
# Поиск по подстроке (без учёта регистра)
ivanovy = (
    participants
    .filter(name__icontains="иванов")
    .limit(50)
    .execute()
)

# Даты регистрации в диапазоне
recent_companies = (
    participants
    .filter(registration_date__range=['2023-01-01', '2024-12-31'])
    .limit(20)
    .execute()
)

# Проверка на NULL (с пагинацией для больших наборов)
active_participants = (
    participants
    .filter(deleted_at__isnull=True)
    .limit(100)
    .offset(0)  # Первая страница
    .execute()
)

# Исключение значений
excluded = (
    participants
    .filter(status__not_in=["deleted", "archived"])
    .limit(50)
    .execute()
)
```

📌 **[Полная таблица всех 19 Django lookups →](../api-reference/query.md#field-lookups)**

## Продвинутые возможности

### Цепочки вызовов (Fluent API)

```python
results = (
    participants
    .filter(
        role="expert",
        status__not="deleted"
    )
    .only("id", "name", "rating")
    .order_by("-rating", "name")
    .limit(10)
    .offset(20)
    .execute()
)
```

### Проверка существования и подсчёт

```python
# Проверить, есть ли компании с длинным ИНН (12 цифр)
has_long_inn = (
    participants
    .filter(inn__regex=r'^\d{12}$')
    .exists()
)

# Подсчитать количество экспертов
expert_count = (
    participants
    .filter(role="expert")
    .count()  # count испльзуется после .filter или после .all() 
)

print(f"Всего экспертов: {expert_count}")
```

### Полнотекстовый поиск

```python
# Поиск по всем текстовым полям (ограничиваем результаты)
search_results = (
    participants
    .search("Александр")
    .limit(20)
    .execute()
)

# Комбинирование поиска с фильтрами
top_search_results = (
    participants
    .search("Александр")
    .filter(is_active=True)
    .limit(10)
    .execute()
)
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
    example_dataset.create({"name": ""})
except DatasetFieldValidationError as e:
    print(f"Ошибка валидации поля '{e.field_name}': {e.message}")
except ValidationError as e:
    print(f"Ошибка валидации: {e.validation_errors}")

try:
    participants.get(999999)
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