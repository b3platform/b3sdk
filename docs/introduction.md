# Введение в b3sdk

## Что такое b3sdk?

**b3sdk** — Python библиотека для удобной работы с REST API Платформы Б3, созданная для профессиональных разработчиков.

## Зачем использовать b3sdk?

Прямая работа с REST API требует написания большого количества технического кода для HTTP-запросов, авторизации и обработки ошибок. Библиотека решает эти задачи автоматически.

## Основные преимущества

### Знакомый Django-подобный синтаксис

```python
territories = client.dataset("territories")
big_cities = territories.filter(
    type="city",
    population__gte=1000000
).order_by("-population")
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
results = territories.filter(
    F("type") == "city",
    F("population") > 500000
).only("id", "name", "population").execute()

# OR логика через __in
cities_and_towns = territories.filter(type__in=["city", "town"]).execute()
```

### Интеграция с Portal Builder

```python
# Автоматическое управление наборами данных в Платформе Б3
territories = client.dataset("territories")

# Проверка и создание набора данных
if not territories.platform.exists():
    result = territories.platform.create()
    print(result.message)

# Валидация схемы перед работой
validation = territories.platform.validate()
if validation.is_valid:
    print("Схема валидна и готова к использованию")
```

### Полная типизация

Поддержка автодополнения и проверки типов в современных IDE.

## Сравнение подходов

### Без b3sdk
```python
import requests

headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
response = requests.post(
    "https://api.example.com/api/wf__territories__territories/",
    headers=headers,
    json={"name": "Москва", "type": "city", "population": 12500000}
)
```

### С b3sdk
```python
from b3sdk import B3Client

client = B3Client.from_token("https://api.example.com", token)
territories = client.dataset("territories")
city = territories.create({"name": "Москва", "type": "city", "population": 12500000})
```

## Ключевые концепции

### Набор данных
Коллекция структурированных данных в Платформе Б3, аналог таблицы в БД. Имеет уникальный код (например, "territories") и схему полей.

### Django lookups
Поддержка 19 стандартных lookups для фильтрации:
- `__exact`, `__icontains`, `__gte`, `__lte`, `__in` и другие
- Для OR логики используйте `__in` (Q объекты в разработке)

## Следующие шаги

Переходите к [быстрому старту](getting-started/quickstart.md) для создания первой интеграции.

---

[← К оглавлению](README.md) | [Быстрый старт →](getting-started/quickstart.md)