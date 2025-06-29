# Query API Reference

Fluent Query API предоставляет удобный интерфейс для построения сложных запросов к datasets с использованием Django-friendly синтаксиса. Основные компоненты: `QuerySet` для построения запросов и `F` для создания выражений фильтрации.

## QuerySet

`QuerySet` — неизменяемый (immutable) объект для построения запросов с fluent API. Каждый метод возвращает новый `QuerySet`, что позволяет строить цепочки вызовов.

### Получение QuerySet

QuerySet создаётся через методы `DatasetRepository`:

```python
from b3sdk import B3Client

client = B3Client.from_token("https://api.example.com", "token")
territories = client.dataset("territories")

# Различные способы получения QuerySet
qs1 = territories.all()                    # Все записи
qs2 = territories.filter(type="city")      # С фильтром
qs3 = territories.search("Москва")         # С поиском
```

### Методы QuerySet

#### filter

Добавление фильтров к запросу.

```python
def filter(self, *args, **kwargs) -> QuerySet
```

**Параметры:**
- `*args` — F выражения для сложных условий
- `**kwargs` — Field lookups в стиле field__lookup (Django-friendly синтаксис)

**Примеры:**

```python
# Простые фильтры
cities = territories.filter(type="city")

# Множественные условия (AND)
big_cities = territories.filter(
    type="city",
    population__gte=1000000
)

# F выражения
from b3sdk import F
modern_cities = territories.filter(
    F("type") == "city",
    F("founded_year") > 1900
)
```

#### exclude

Исключение записей из результата.

```python
def exclude(self, *args, **kwargs) -> QuerySet
```

> **Ограничение**: Поддерживает только простые исключения через kwargs.

**Примеры:**

```python
# Исключить удалённые
active = territories.exclude(status="deleted")

# Исключить несколько типов
cities_only = territories.exclude(
    type__in=["village", "settlement"]
)
```

#### only

Выборка только указанных полей.

```python
def only(self, *fields: str) -> QuerySet
```

**Примеры:**

```python
# Получить только ID и название
brief = territories.only("id", "name")

# Комбинирование с фильтрами
city_names = territories.filter(
    type="city"
).only("id", "name", "population")
```

#### order_by

Сортировка результатов.

```python
def order_by(self, *fields: str) -> QuerySet
```

**Параметры:**
- Поля для сортировки
- Префикс `-` для сортировки по убыванию

**Примеры:**

```python
# По возрастанию
by_name = territories.order_by("name")

# По убыванию
by_population = territories.order_by("-population")

# Множественная сортировка
sorted_cities = territories.order_by("-population", "name")
```

#### limit / offset

Пагинация результатов.

```python
def limit(self, count: int) -> QuerySet
def offset(self, count: int) -> QuerySet
```

**Примеры:**

```python
# Первые 10 записей
first_10 = territories.limit(10)

# Страница 3 (по 20 записей)
page_3 = territories.limit(20).offset(40)

# Топ-5 городов
top_5_cities = territories.filter(
    type="city"
).order_by("-population").limit(5)
```

#### search

Полнотекстовый поиск.

```python
def search(self, query: str) -> QuerySet
```

**Примеры:**

```python
# Простой поиск
results = territories.search("Санкт")

# Поиск с фильтрами
big_results = territories.search("Новый").filter(
    population__gte=100000
)
```

### Методы выполнения

#### execute

Выполнение запроса и получение результатов.

```python
def execute(self) -> List[Dict[str, Any]]
```

**Возвращает:** Список словарей с данными.

**Исключения:**
- `FieldError` — при обращении к несуществующему полю
- `QueryError` — при ошибке в запросе

**Пример:**

```python
cities = territories.filter(type="city").execute()
for city in cities:
    print(f"{city['name']}: {city['population']}")
```

#### exists

Проверка существования записей без загрузки данных.

```python
def exists(self) -> bool
```

**Пример:**

```python
has_megapolis = territories.filter(
    population__gt=10000000
).exists()

if has_megapolis:
    print("В базе есть города с населением > 10 млн")
```

#### count

Подсчёт количества записей без загрузки данных.

```python
def count(self) -> int
```

**Пример:**

```python
city_count = territories.filter(type="city").count()
print(f"Всего городов: {city_count}")
```

#### update

Массовое обновление объектов, соответствующих запросу.

```python
def update(self, **fields) -> int
```

**Параметры:**
- `**fields` — поля для обновления в формате field=value

**Возвращает:**
- Количество обновленных объектов

**Важно:** 
- Текущая реализация использует цикл с отдельными PUT запросами
- В будущем будет оптимизирована при поддержке bulk update платформой
- Использует fail-fast стратегию: останавливается при первой ошибке

**Примеры:**

```python
# Простое обновление статуса
updated = territories.filter(status="draft").update(
    status="active",
    updated_at="2024-06-24"
)
print(f"Обновлено территорий: {updated}")

# Обновление с условиями
updated = territories.filter(
    F("population") > 1000000,
    type="city"
).update(
    category="megapolis",
    is_capital=False
)

# Обновление с Django lookups
updated = territories.filter(
    name__startswith="Санкт"
).update(
    region="northwest",
    timezone="UTC+3"
)

# Цепочка методов с update
updated = territories.filter(
    type="city"
).exclude(
    status="archived"
).only(
    "id", "name", "status"
).update(
    verified=True,
    verification_date="2024-06-24"
)
```

## F выражения

### Функция F

Создание выражений для построения сложных фильтров.

```python
from b3sdk import F

def F(field_name: str) -> FieldExpression
```

### Операторы сравнения

F выражения поддерживают стандартные операторы Python:

| Оператор | Описание | Пример |
|----------|----------|---------|
| `==` | Равно | `F("status") == "active"` |
| `!=` | Не равно | `F("status") != "deleted"` |
| `>` | Больше | `F("price") > 1000` |
| `>=` | Больше или равно | `F("age") >= 18` |
| `<` | Меньше | `F("stock") < 10` |
| `<=` | Меньше или равно | `F("discount") <= 0.5` |

### Логические операторы

| Оператор | Описание | Пример |
|----------|----------|---------|
| `&` | И (AND) | `(F("type") == "city") & (F("population") > 1000000)` |
| `\|` | ИЛИ (OR) | **НЕ ПОДДЕРЖИВАЕТСЯ** — используйте `field__in=[]` |

### Примеры использования F

```python
from b3sdk import F

# Простое условие
active_items = dataset.filter(F("is_active") == True)

# Сложные условия
urgent_tasks = dataset.filter(
    (F("priority") == "high") & 
    (F("deadline") < "2024-12-31")
)

# OR логика через отдельные запросы или __in lookup
# Для простых случаев:
featured_or_highly_rated = dataset.filter(
    is_featured=True
).execute()
# Добавляем высокорейтинговые (исключая дубликаты)
high_rated = dataset.filter(
    rating__gte=4.5,
    is_featured=False  # исключаем уже найденные
).execute()
important_items = list(featured_or_highly_rated) + list(high_rated)

# Вложенные поля
companies = dataset.filter(
    F("organization__employees") > 100
)
```

## Field Lookups

b3sdk поддерживает 18 стандартных lookups для фильтрации данных (Django-style синтаксис).

### Таблица всех lookups

| Lookup | Описание | Пример | SQL эквивалент |
|--------|----------|---------|----------------|
| `exact` | Точное совпадение | `name="Москва"`<br>`name__exact="Москва"` | `= 'Москва'` |
| `iexact` | Точное совпадение без учёта регистра | `name__iexact="москва"` | `ILIKE 'москва'` |
| `contains` | Содержит подстроку | `name__contains="град"` | `LIKE '%град%'` |
| `icontains` | Содержит подстроку без учёта регистра | `name__icontains="ГРАД"` | `ILIKE '%ГРАД%'` |
| `startswith` | Начинается с | `name__startswith="Ново"` | `LIKE 'Ново%'` |
| `istartswith` | Начинается с (без учёта регистра) | `name__istartswith="ново"` | `ILIKE 'ново%'` |
| `endswith` | Заканчивается на | `name__endswith="ск"` | `LIKE '%ск'` |
| `iendswith` | Заканчивается на (без учёта регистра) | `name__iendswith="СК"` | `ILIKE '%СК'` |
| `in` | Входит в список | `type__in=["city", "town"]` | `IN ('city', 'town')` |
| `not_in` | Не входит в список | `status__not_in=["deleted", "archived"]` | `NOT IN (...)` |
| `gt` | Больше | `population__gt=1000000` | `> 1000000` |
| `gte` | Больше или равно | `population__gte=1000000` | `>= 1000000` |
| `lt` | Меньше | `price__lt=1000` | `< 1000` |
| `lte` | Меньше или равно | `price__lte=1000` | `<= 1000` |
| `range` | В диапазоне | `age__range=[18, 65]` | `BETWEEN 18 AND 65` |
| `isnull` | Проверка на NULL | `deleted_at__isnull=True` | `IS NULL` |
| `not` | Не равно | `status__not="active"` | `!= 'active'` |
| `date` | Дата (для datetime полей) | `created__date="2024-01-15"` | `DATE(created) = '2024-01-15'` |

### Примеры использования lookups

#### Текстовые операции

```python
# Поиск по подстроке
moscow_region = territories.filter(name__icontains="москов")

# Города на "Н"
n_cities = territories.filter(
    type="city",
    name__istartswith="н"
)

# Заканчивается на "burg" или "град" (через __in с iendswith не работает напрямую)
# Используйте отдельные запросы
burg_cities = territories.filter(name__iendswith="burg").execute()
grad_cities = territories.filter(name__iendswith="град").execute()
combined_cities = list(burg_cities) + [x for x in grad_cities if x not in burg_cities]
```

#### Числовые операции

```python
# Больше миллиона
big_cities = territories.filter(population__gt=1000000)

# В диапазоне
medium_cities = territories.filter(
    population__range=[100000, 500000]
)

# Комбинирование условий
growing_cities = territories.filter(
    population__gte=50000,
    growth_rate__gt=0.02
)
```

#### Работа со списками

```python
# Один из типов
settlements = territories.filter(
    type__in=["city", "town", "village"]
)

# Исключение статусов
active = territories.exclude(
    status__in=["deleted", "archived", "draft"]
)

# NOT IN через filter
active_alt = territories.filter(
    status__not_in=["deleted", "archived", "draft"]
)
```

#### NULL проверки

```python
# Не удалённые записи
active = territories.filter(deleted_at__isnull=True)

# Записи с заполненным описанием
with_description = territories.filter(
    description__isnull=False
)
```

#### Даты

```python
# Созданные сегодня
from datetime import date

today_created = territories.filter(
    created_at__date=date.today().isoformat()
)

# Созданные в определённую дату
jan_15 = territories.filter(
    created_at__date="2024-01-15"
)
```

### Комбинирование lookups с F выражениями

```python
from b3sdk import F

# F с lookups
results = territories.filter(
    F("name__icontains") == "град",
    F("population__gte") == 100000
)

# Эквивалентно
results = territories.filter(
    name__icontains="град",
    population__gte=100000
)
```

## Вложенные поля

Query API поддерживает обращение к вложенным полям через `__`:

```python
# Фильтрация по связанным объектам
companies = client.dataset("companies")

# По полям организации
it_companies = companies.filter(
    organization__industry="IT",
    organization__employees__gte=50
)

# По attrs_vals (динамические атрибуты)
innovative = companies.filter(
    attrs_vals__innovation_score__gt=0.8,
    attrs_vals__has_patents=True
)

# Глубокая вложенность
results = companies.filter(
    organization__head_office__city__name="Москва"
)
```

## Полный пример

```python
from b3sdk import B3Client, F
from datetime import date, timedelta

client = B3Client.from_token("https://api.example.com", "token")
orders = client.dataset("orders")

# Сложный запрос с различными условиями
# Поскольку OR не поддерживается, разделяем на два запроса
high_priority_orders = orders.filter(
    # Высокий приоритет
    priority="high",
    
    # Field lookups
    status__in=["confirmed", "processing"],
    created_at__gte=(date.today() - timedelta(days=7)).isoformat(),
    
    # Вложенные поля
    customer__region__code__in=["77", "50", "78"],
    
    # Исключения
).exclude(
    payment_status="cancelled"
).only(
    "id", "order_number", "amount", 
    "customer__name", "priority", "status"
).order_by("-priority", "-amount").limit(20)

big_amount_orders = orders.filter(
    # Большая сумма (исключаем уже найденные высокоприоритетные)
    F("amount") > 100000,
    
    # Field lookups  
    status__in=["confirmed", "processing"],
    created_at__gte=(date.today() - timedelta(days=7)).isoformat(),
    customer__region__code__in=["77", "50", "78"],
).exclude(
    payment_status="cancelled",
    priority="high"  # исключаем дубликаты
).only(
    "id", "order_number", "amount", 
    "customer__name", "priority", "status"
).order_by("-amount").limit(20)

# Выполнение обоих запросов
high_priority_results = high_priority_orders.execute()
big_amount_results = big_amount_orders.execute()

# Объединение результатов
results = list(high_priority_results) + list(big_amount_results)

# Анализ результатов
total_amount = sum(order['amount'] for order in results)
high_priority_count = sum(
    1 for order in results 
    if order['priority'] == 'high'
)

print(f"Найдено заказов: {len(results)}")
print(f"Общая сумма: {total_amount:,.2f}")
print(f"Высокий приоритет: {high_priority_count}")

# Проверка наличия критических заказов
has_critical = orders.filter(
    priority="critical",
    status="pending"
).exists()

if has_critical:
    critical_count = orders.filter(
        priority="critical",
        status="pending"
    ).count()
    print(f"ВНИМАНИЕ: {critical_count} критических заказов ожидают обработки!")
```

## Обработка ошибок

```python
from b3sdk.api.query import FieldError, QueryError

try:
    # Обращение к несуществующему полю
    results = territories.filter(
        non_existent_field="value"
    ).execute()
    
except FieldError as e:
    print(f"Поле '{e.field}' не существует")
    print(f"Доступные поля: {', '.join(e.available_fields)}")
    
except QueryError as e:
    print(f"Ошибка запроса: {e.message}")
    if e.problematic_expression:
        print(f"Проблемное выражение: {e.problematic_expression}")
```

## Рекомендации по производительности

1. **Используйте `only()` для больших datasets**:
   ```python
   # Загружаем только нужные поля
   territories.filter(type="city").only("id", "name")
   ```

2. **Используйте `exists()` вместо `count()` для проверки наличия**:
   ```python
   # Хорошо
   if territories.filter(type="megapolis").exists():
       ...
   
   # Менее эффективно
   if territories.filter(type="megapolis").count() > 0:
       ...
   ```

3. **Комбинируйте фильтры в одном вызове**:
   ```python
   # Хорошо
   territories.filter(type="city", population__gt=1000000)
   
   # Менее эффективно
   territories.filter(type="city").filter(population__gt=1000000)
   ```

## Ограничения

1. **Q объекты НЕ реализованы** — используйте `field__in=[]` для OR логики
2. **`exclude()` работает только с простыми условиями** — не поддерживает F выражения  
3. **Все фильтры в одном `filter()` объединяются через AND**
4. **OR логика ограничена** — только через `__in` lookup, нет сложных OR выражений
5. **F выражения поддерживают только AND оператор (&)** — OR оператор (|) не работает из-за ограничений универсального эндпоинта

### Рекомендации по работе с ограничениями

**Вместо Q объектов используйте:**
```python
# ❌ НЕ работает (Q объекты не реализованы)
# results = territories.filter(Q(type="city") | Q(type="town"))

# ✅ Используйте __in lookup
results = territories.filter(type__in=["city", "town"])
```

**Для сложной OR логики:**
```python
# ❌ НЕ работает (OR оператор не поддерживается)  
# territories.filter((F("type") == "city") | (F("population") > 1000000))

# ✅ Разделите на отдельные запросы и объедините
cities = territories.filter(type="city").execute()
big_areas = territories.filter(population__gt=1000000).execute()
# Объединение в Python коде
combined = list(cities) + [x for x in big_areas if x not in cities]
```

## См. также

- [DatasetRepository API](dataset.md) — CRUD операции
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования
- [B3Client API](client.md) — инициализация клиента

---

[← DatasetRepository API](dataset.md) | [К оглавлению](../README.md)