# Query API Reference

Fluent Query API предоставляет удобный интерфейс для построения сложных запросов к datasets с использованием Django-friendly синтаксиса. Основные компоненты: `QuerySet` для построения запросов и `F` для создания выражений фильтрации.

## Быстрая навигация

- [Методы QuerySet](#методы-queryset) — filter, only, order_by, limit, offset
- [Field Lookups](#field-lookups) — таблица всех 19 Django lookups
- [F выражения](#f-выражения) — создание сложных условий
- [Примеры использования](#примеры-использования-lookups) — практические примеры

## QuerySet

`QuerySet` — неизменяемый (immutable) объект для построения запросов с fluent API. Каждый метод возвращает новый `QuerySet`, что позволяет строить цепочки вызовов.

### Получение QuerySet

QuerySet создаётся через методы `DatasetRepository`:

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "password",
    use_mock=True  # Для примеров в документации
)
participants = client.dataset("participants")

# Различные способы получения QuerySet
qs1 = participants.all()                    # Все записи
qs2 = participants.filter(role="expert")    # С фильтром
qs3 = participants.search("Москва")         # С поиском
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
experts = participants.filter(role="expert").limit(100)

# Множественные условия (AND)
senior_experts = (
    participants
    .filter(
        role="expert",
        experience__gte=10
    )
)

# F выражения
from b3sdk import F
experienced_experts = participants.filter(
    F("role") == "expert",
    F("experience") > 5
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
brief = participants.only("id", "name")

# Комбинирование с фильтрами
expert_names = (
    participants
    .filter(role="expert")
    .only("id", "name", "experience")
)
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
by_name = participants.order_by("name")

# По убыванию
by_experience = participants.order_by("-experience")

# Множественная сортировка
sorted_experts = participants.order_by("-experience", "name")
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
first_10 = participants.limit(10)

# Страница 3 (по 20 записей)
page_3 = (
    participants
    .limit(20)
    .offset(40)
)

# Топ-5 экспертов
top_5_experts = (
    participants
    .filter(role="expert")
    .order_by("-experience")
    .limit(5)
)
```

#### search

Полнотекстовый поиск.

```python
def search(self, query: str) -> QuerySet
```

**Примеры:**

```python
# Простой поиск
results = participants.search("Санкт")

# Поиск с фильтрами
experienced_results = (
    participants
    .search("Иван")
    .filter(experience__gte=5)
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
experts = (
    participants
    .filter(role="expert")
    .execute()
)
for expert in experts:
    print(f"{expert['name']}: {expert['experience']} лет опыта")
```

#### Итерация (метод `__iter__`)

QuerySet поддерживает прямую итерацию без явного вызова `execute()`:

```python
# Вместо:
for expert in participants.filter(role="expert").execute():
    print(expert['name'])

# Можно писать:
for expert in participants.filter(role="expert"):
    print(expert['name'])

# Также работает преобразование в список:
experts = list(participants.filter(role="expert"))
```

**Примечание:** Каждая итерация выполняет новый запрос к API.

#### exists

Проверка существования записей без загрузки данных.

```python
def exists(self) -> bool
```

**Пример:**

```python
has_senior_experts = (
    participants
    .filter(experience__gt=20)
    .exists()
)

if has_senior_experts:
    print("В базе есть эксперты с опытом > 20 лет")
```

#### count

Подсчёт количества записей без загрузки данных.

```python
def count(self) -> int
```

**Пример:**

```python
expert_count = (
    participants
    .filter(role="expert")
    .count()
)
print(f"Всего экспертов: {expert_count}")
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
updated = (
    participants
    .filter(status="draft")
    .update(
        status="active",
        updated_at="2024-06-24"
    )
)
print(f"Обновлено участников: {updated}")

# Обновление с условиями
updated = (
    participants
    .filter(
        F("experience") > 10,
        role="expert"
    )
    .update(
        category="senior",
        is_lead=True
    )
)

# Обновление с Django lookups
updated = (
    participants
    .filter(name__startswith="Мих")
    .update(
        department="research",
        level="senior"
    )
)

# Цепочка методов с update
updated = (
    participants
    .filter(
        role="expert",
        status__not="archived"
    )
    .only("id", "name", "status")
    .update(
        verified=True,
        verification_date="2024-06-24"
    )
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
| `&` | И (AND) | `F("type") == "city", F("population") > 1000000` |

### Примеры использования F

```python
from b3sdk import F

# Простое условие
active_items = (
    dataset
    .filter(F("is_active") == True)
    .limit(100)
)

# Сложные условия
urgent_tasks = (
    dataset
    .filter(
        F("priority") == "high",
        F("deadline") < "2024-12-31",
    )
    .only("id", "title", "priority", "deadline")
    .limit(100)
)

# OR логика через отдельные запросы или __in lookup
# Для простых случаев:
featured_or_highly_rated = (
    dataset
    .filter(is_featured=True)
    .limit(100)
    .execute()
)
# Добавляем высокорейтинговые (исключая дубликаты)
high_rated = (
    dataset
    .filter(
        rating__gte=4.5,
        is_featured=False  # исключаем уже найденные
    )
    .limit(100)
    .execute()
)
important_items = list(featured_or_highly_rated) + list(high_rated)

# Вложенные поля
companies = (
    dataset
    .filter(F("organization__employees") > 100)
    .limit(100)
)
```

## Field Lookups

b3sdk поддерживает 19 стандартных lookups для фильтрации данных (Django-style синтаксис).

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
moscow_participants = participants.filter(city__icontains="москов").limit(100)

# Участники на "А"
a_participants = (
    participants
    .filter(
        role="expert",
        name__istartswith="а"
    )
    .only("id", "name", "role")
    .limit(100)
)

# Заканчивается на "ov" или "ов" (через __in с iendswith не работает напрямую)
# Используйте отдельные запросы
ov_participants = (
    participants
    .filter(name__iendswith="ov")
    .only("id", "name")
    .limit(100)
    .execute()
)
ova_participants = (
    participants
    .filter(name__iendswith="ова")
    .only("id", "name")
    .limit(100)
    .execute()
)
combined_participants = list(ov_participants) + [x for x in ova_participants if x not in ov_participants]
```

#### Числовые операции

```python
# Больше 10 лет опыта
senior_experts = participants.filter(experience__gt=10).limit(100)

# В диапазоне
middle_experts = (
    participants
    .filter(experience__range=[3, 10])
    .limit(100)
)

# Комбинирование условий
active_experts = (
    participants
    .filter(
        experience__gte=5,
        projects_count__gt=10
    )
    .only("id", "name", "experience", "projects_count")
    .limit(100)
)
```

#### Работа со списками

```python
# Один из ролей
specialists = (
    participants
    .filter(role__in=["expert", "manager", "analyst"])
    .limit(100)
)

# Исключение статусов через filter с not_in
active = (
    participants
    .filter(status__not_in=["deleted", "archived", "draft"])
    .limit(100)
)
```

#### NULL проверки

```python
# Не удалённые записи
active = participants.filter(deleted_at__isnull=True).limit(100)

# Записи с заполненным описанием
with_bio = (
    participants
    .filter(bio__isnull=False)
    .only("id", "name", "bio")
    .limit(100)
)
```

#### Даты

```python
# Созданные сегодня
from datetime import date

today_created = (
    participants
    .filter(created_at__date=date.today().isoformat())
    .limit(100)
)

# Созданные в определённую дату
jan_15 = (
    participants
    .filter(created_at__date="2024-01-15")
    .limit(100)
)
```

### Комбинирование lookups с F выражениями

```python
from b3sdk import F

# F с lookups
results = (
    participants
    .filter(
        F("name__icontains") == "ов",
        F("experience__gte") == 5
    )
    .limit(100)
)

# Эквивалентно
results = (
    participants
    .filter(
        name__icontains="ов",
        experience__gte=5
    )
    .limit(100)
)
```

## Вложенные поля

Query API поддерживает обращение к вложенным полям через `__`:

```python
# Фильтрация по связанным объектам
companies = client.dataset("companies")

# По полям организации
it_companies = (
    companies
    .filter(
        organization__industry="IT",
        organization__employees__gte=50
    )
    .only("id", "name", "organization__industry", "organization__employees")
    .limit(100)
)

# По attrs_vals (динамические атрибуты)
innovative = (
    companies
    .filter(
        attrs_vals__innovation_score__gt=0.8,
        attrs_vals__has_patents=True
    )
    .limit(100)
)

# Глубокая вложенность
results = (
    companies
    .filter(organization__head_office__city__name="Москва")
    .limit(100)
)
```

## Полный пример

```python
from b3sdk import B3Client, F
from datetime import date, timedelta

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "password",
    use_mock=True  # Для примеров в документации
)
orders = client.dataset("orders")

# Сложный запрос с различными условиями
# Поскольку OR не поддерживается, разделяем на два запроса
high_priority_orders = (
    orders
    .filter(
        # Высокий приоритет
        priority="high",
        
        # Field lookups
        status__in=["confirmed", "processing"],
        created_at__gte=(date.today() - timedelta(days=7)).isoformat(),
        
        # Вложенные поля
        customer__region__code__in=["77", "50", "78"],
        
        # Исключения
        payment_status__not="cancelled"
    )
    .only(
        "id", "order_number", "amount", 
        "customer__name", "priority", "status"
    )
    .order_by("-priority", "-amount")
    .limit(20)
)

big_amount_orders = (
    orders
    .filter(
        # Большая сумма (исключаем уже найденные высокоприоритетные)
        F("amount") > 100000,
        
        # Field lookups  
        status__in=["confirmed", "processing"],
        created_at__gte=(date.today() - timedelta(days=7)).isoformat(),
        customer__region__code__in=["77", "50", "78"],
        payment_status__not="cancelled",
        priority__not="high"  # исключаем дубликаты
    )
    .only(
        "id", "order_number", "amount", 
        "customer__name", "priority", "status"
    )
    .order_by("-amount")
    .limit(20)
)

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
has_critical = (
    orders
    .filter(
        priority="critical",
        status="pending"
    )
    .exists()
)

if has_critical:
    critical_count = (
        orders
        .filter(
            priority="critical",
            status="pending"
        )
        .count()
    )
    print(f"ВНИМАНИЕ: {critical_count} критических заказов ожидают обработки!")
```

## Обработка ошибок

```python
from b3sdk.exceptions import FieldError, QueryError

try:
    # Обращение к несуществующему полю
    results = (
        participants
        .filter(non_existent_field="value")
        .execute()
    )
    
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
   (
       participants
       .filter(role="expert")
       .only("id", "name")
       .limit(100)
   )
   ```

2. **Используйте `exists()` вместо `count()` для проверки наличия**:
   ```python
   # Хорошо
   if participants.filter(role="lead").exists():
       ...
   
   # Менее эффективно
   if participants.filter(role="lead").count() > 0:
       ...
   ```

3. **Комбинируйте фильтры в одном вызове**:
   ```python
   # Хорошо
   participants.filter(role="expert", experience__gt=10)
   
   # Менее эффективно
   (
       participants
       .filter(role="expert")
       .filter(experience__gt=10)
   )
   ```

## Ограничения

1. **Q объекты НЕ реализованы** — используйте `field__in=[]` для OR логики
  
3. **Все фильтры в одном `filter()` объединяются через AND**
4. **OR логика ограничена** — только через `__in` lookup, нет сложных OR выражений
5. **F выражения поддерживают только AND оператор (&)** — сложные логические выражения не поддерживаются из-за ограничений универсального эндпоинта

### Рекомендации по работе с ограничениями

**Вместо Q объектов используйте:**
```python
# ❌ НЕ работает (Q объекты не реализованы)

# ✅ Используйте __in lookup
results = participants.filter(role__in=["expert", "manager"])
```

**Для сложной OR логики:**
```python
# ✅ Разделите на отдельные запросы и объедините
experts = (
    participants
    .filter(role="expert")
    .limit(100)
    .execute()
)
seniors = (
    participants
    .filter(experience__gt=10)
    .limit(100)
    .execute()
)
# Объединение в Python коде
combined = list(experts) + [x for x in seniors if x not in experts]
```

## См. также

- [DatasetRepository API](dataset.md) — CRUD операции
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования
- [B3Client API](client.md) — инициализация клиента

---

[← DatasetRepository API](dataset.md) | [К оглавлению](../README.md)