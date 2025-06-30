# Введение в b3sdk

## Что такое b3sdk?

**b3sdk** — это Python библиотека, предоставляющая удобный интерфейс для работы с REST API Платформы BIG3. Библиотека создана для разработчиков, которым необходимо создавать интеграции с платформой.

Библиотека предназначена для профессиональных Python-разработчиков, создающих проекты на базе Платформы BIG3.

## Какие проблемы решает b3sdk?

### Сложность прямой работы с REST API

При работе напрямую с REST API разработчики сталкиваются с необходимостью вручную формировать HTTP-запросы, обрабатывать различные форматы ответов и управлять авторизацией.

### Сложность разработки интеграций

Без SDK каждая операция с данными требует написания кода для формирования HTTP-запросов, обработки ответов и управления ошибками. Интеграция включает множество повторяющихся технических задач.

## Преимущества использования b3sdk

### Django-подобный API для Python разработчиков

Если Вы знакомы с Django ORM, то сразу почувствуете себя как дома:
```python
# Знакомый синтаксис фильтрации наборов данных
territories = client.dataset("territories")
big_cities = territories.filter(
    type="city",
    population__gte=1000000
).order_by("-population")
```

### Автоматическая обработка авторизации

Библиотека автоматически управляет токенами и обновляет их при необходимости:
```python
# Выберите удобный метод авторизации
client = B3Client.from_credentials("https://api.example.com", "user", "password")
# или
client = B3Client.from_token("https://api.example.com", "your-token")
# или
client = B3Client.from_jwt("https://api.example.com", jwt_payload, private_key)
```

### Удобная работа с данными через QuerySet

Query API позволяет строить сложные запросы с минимумом кода:
```python
from b3sdk import F

# Сложные условия с F-выражениями
results = territories.filter(
    (F("type") == "city") & 
    (F("population") > 500000)
).only("id", "name", "population").execute()

# OR логика через __in lookup
cities_and_towns = territories.filter(
    type__in=["city", "town"]
).execute()
```

### Типизация и автодополнение в IDE

Библиотека полностью типизирована, что обеспечивает поддержку в современных IDE с автодополнением и проверкой типов.

## Пример: До и После

### До: Прямые HTTP запросы

```python
import requests

headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

# Создание записи
response = requests.post(
    "https://api.example.com/api/wf__territories__territories/",
    headers=headers,
    json={"name": "Новый город", "type": "city", "population": 50000}
)
result = response.json()

# Получение с фильтрацией
response = requests.get(
    "https://api.example.com/api/wf__territories__territories/",
    headers=headers,
    params={"type": "city", "population__gte": 100000, "limit": 10}
)
cities = response.json()["results"]
```

### После: С использованием b3sdk

```python
from b3sdk import B3Client

client = B3Client.from_token("https://api.example.com", token)
territories = client.dataset("territories")

# Создание записи (с автоматической валидацией по схеме)
new_city = territories.create({
    "name": "Новый город",
    "type": "city",
    "population": 50000
})

# Получение с фильтрацией и сортировкой
big_cities = territories.filter(
    type="city",
    population__gte=100000
).order_by("-population").limit(10).execute()
```

## Основные концепции

### Набор данных (Dataset)

**Набор данных** — это коллекция структурированных данных определённого типа в Платформе BIG3, аналогичная таблице в реляционной базе данных. Каждый набор данных имеет уникальный код (например, "territories") и определённую структуру полей.

### Django lookups

Библиотека поддерживает знакомые Django-разработчикам **lookups** — специальные суффиксы для фильтрации данных:
- `field__exact` — точное совпадение
- `field__icontains` — поиск подстроки (без учёта регистра)
- `field__gte` — больше или равно
- `field__in` — входит в список (основной способ для OR логики)
- и другие (всего 18 lookups)

**Важно:** Для OR логики используйте `field__in=[]` вместо Q объектов.

## Следующие шаги

Теперь, когда Вы понимаете основные преимущества b3sdk, переходите к [быстрому старту](getting-started/quickstart.md) для создания Вашей первой интеграции.

---

[← К оглавлению](README.md) | [Быстрый старт →](getting-started/quickstart.md)