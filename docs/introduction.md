# Введение в b3sdk

## Что такое b3sdk?

**b3sdk** — Python библиотека для удобной работы с REST API Платформы Б3, созданная для профессиональных разработчиков.

## Зачем использовать b3sdk?

Прямая работа с REST API требует написания большого количества технического кода для HTTP-запросов, авторизации и обработки ошибок. Библиотека решает эти задачи автоматически.

## Основные преимущества

### Знакомый Django-подобный синтаксис

```python
participants = client.dataset("participants")
active_companies = participants.filter(
    is_active=True,
    ownership_mode="ООО"
).order_by("-registration_date")
```

### Автоматическое управление авторизацией

```python
# Поддержка разных методов авторизации
client = B3Client.from_credentials("https://api.example.com", "user", "password")
client = B3Client.from_token("https://api.example.com", "your-token")
client = B3Client.from_jwt("https://api.example.com", jwt_payload, private_key)
```

### Мощные возможности запросов

```python
from b3sdk import F

# F-выражения для сложных условий
results = participants.filter(
    F("is_active") == True,
    F("inn").isnull() == False
).only("id", "name", "inn").execute()

# OR логика через __in
companies = participants.filter(ownership_mode__in=["ООО", "ПАО"]).execute()
```

### Управление наборами данных

```python
# Автоматическое управление наборами данных в Платформе Б3
example_dataset = client.dataset("example_dataset")

# Проверка и создание набора данных
if not example_dataset.b3platform.exists():
    result = example_dataset.b3platform.push()
    print(result.message)

# Валидация схемы перед работой
validation = example_dataset.b3platform.validate()
if validation.is_valid:
    print("Схема валидна и готова к использованию")
```

### Готовые наборы данных

Библиотека включает готовые схемы для типовых бизнес-задач:

```python
# Работа с контрагентами из коробки
participants = client.dataset("participants")
companies = participants.filter(inn__isnull=False).execute()

# Управление документооборотом
doc_statuses = client.dataset("doc_statuses")
active_statuses = doc_statuses.filter(is_active=True).execute()
```

Доступны схемы для контрагентов, документооборота, пользователей и других областей.

### Полная типизация

Поддержка автодополнения и проверки типов в современных IDE.

## Сравнение подходов

### Без b3sdk
```python
import requests

headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
response = requests.post(
    "https://api.example.com/api/wf__example_dataset__example_dataset/",
    headers=headers,
    json={"name": "Пример записи", "type": "sample", "value": 100}
)
```

### С b3sdk
```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "password",
    use_mock=True  # Для примеров в документации
)
example_dataset = client.dataset("example_dataset")
record = example_dataset.create({"name": "Пример записи", "type": "sample", "value": 100})
```

## Ключевые концепции

### Набор данных
Коллекция структурированных данных в Платформе Б3, аналог таблицы в БД. Имеет уникальный код (например, "participants") и схему полей.

### Django lookups
Поддержка 19 стандартных lookups для фильтрации:
- `__exact`, `__icontains`, `__gte`, `__lte`, `__in` и другие
- Для OR логики используйте `__in`

[→ Полная таблица всех lookups с примерами](api-reference/query.md#field-lookups)

## Следующие шаги

Переходите к [быстрому старту](getting-started/quickstart.md) для создания первой интеграции.

---

[← К оглавлению](README.md) | [Быстрый старт →](getting-started/quickstart.md)