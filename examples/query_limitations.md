# Ограничения Query API в B3SDK

## Почему были удалены Q объекты?

Универсальный эндпоинт платформы Big3 имеет важные ограничения:

1. **НЕ поддерживает `filter_expression`** с операторами AND/OR/NOT
2. **Все фильтры передаются как отдельные URL параметры**
3. **Все условия автоматически объединяются только через AND**
4. **OR логика возможна только через lookups `__in` и `__not_in`**

## Как работать без Q объектов?

### Вместо OR используйте __in

```python
# ❌ Не работает
from b3sdk.api.query import Q
dataset.filter(Q(type="city") | Q(type="town"))

# ✅ Работает
dataset.filter(type__in=["city", "town"])
```

### Вместо сложных условий используйте несколько запросов

```python
# ❌ Не работает
dataset.filter(
    (Q(type="city") & Q(population__gt=1000000)) | Q(is_capital=True)
)

# ✅ Работает - выполните два запроса
capitals = dataset.filter(is_capital=True).execute()
big_cities = dataset.filter(type="city", population__gt=1000000).execute()
# Объедините результаты в Python
results = capitals + big_cities
```

### exclude() теперь работает через __not lookups

```python
# Простое исключение
dataset.exclude(status="deleted")  # Преобразуется в status__not=deleted

# Исключение из списка
dataset.exclude(status__in=["deleted", "archived"])  # Преобразуется в status__not_in=deleted,archived

# ❌ НЕ поддерживаются F выражения в exclude
dataset.exclude(F("price") < 10)  # Вызовет NotImplementedError

# ✅ Используйте filter с __not
dataset.filter(price__not__lt=10)  # Или переформулируйте условие
```

## Поддерживаемые возможности

### Все 18 Django lookups работают

- **exact**, **iexact** - точное совпадение
- **contains**, **icontains** - содержит подстроку
- **startswith**, **istartswith** - начинается с
- **endswith**, **iendswith** - заканчивается на
- **gt**, **gte**, **lt**, **lte** - сравнения
- **in**, **not_in** - вхождение в список
- **range** - диапазон значений
- **isnull** - проверка на NULL
- **not** - отрицание
- **date** - фильтр по дате

### F выражения полностью поддерживаются

```python
from b3sdk import F

# Работают все операторы сравнения
dataset.filter(F("price") > 100)
dataset.filter(F("name").icontains("test"))

# Можно использовать логические операторы между F выражениями
dataset.filter(
    F("price") > 100,  # AND по умолчанию
    F("quantity") < 50
)
```

### Kwargs стиль полностью поддерживается

```python
# Простые фильтры
dataset.filter(status="active", type="city")

# С lookups
dataset.filter(
    name__icontains="москв",
    population__gte=100000,
    tags__in=["capital", "megapolis"]
)
```

## Рекомендации

1. **Используйте __in для простой OR логики**
2. **Для сложных условий делайте несколько запросов**
3. **Используйте filter() вместо exclude() где возможно**
4. **Планируйте структуру данных с учетом ограничений**

## Примеры обхода ограничений

### Пример 1: OR между разными полями

```python
# Задача: найти записи где name содержит "test" ИЛИ description содержит "test"

# ❌ Не работает
Q(name__icontains="test") | Q(description__icontains="test")

# ✅ Решение 1: два запроса
by_name = dataset.filter(name__icontains="test").execute()
by_desc = dataset.filter(description__icontains="test").execute()
# Удалите дубликаты по id
unique_results = {r['id']: r for r in by_name + by_desc}.values()

# ✅ Решение 2: используйте поиск если доступен
dataset.search("test").execute()
```

### Пример 2: Сложные исключения

```python
# Задача: исключить записи с определенными условиями

# ❌ Не работает
dataset.exclude(F("price") < 10, F("quality") < 3)

# ✅ Решение: инвертируйте логику
dataset.filter(price__gte=10, quality__gte=3)
```

### Пример 3: Вложенные OR условия

```python
# Задача: (type="city" OR type="town") AND (status="active" OR status="pending")

# ❌ Не работает с Q объектами

# ✅ Решение: используйте __in
dataset.filter(
    type__in=["city", "town"],
    status__in=["active", "pending"]
)
```

## Заключение

Хотя ограничения универсального эндпоинта не позволяют использовать сложные логические выражения, большинство практических задач можно решить используя:

- `__in` и `__not_in` lookups для OR логики
- Несколько запросов с объединением результатов
- Правильную структуру данных и индексов

Эти ограничения - компромисс между простотой API и функциональностью. В большинстве случаев они не создают серьезных проблем при правильном проектировании запросов.