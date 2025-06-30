# DatasetRepository API Reference

`DatasetRepository` — класс для выполнения CRUD операций и построения запросов к datasets в Платформе BIG3.

## Получение экземпляра

`DatasetRepository` создаётся через метод `dataset()` класса `B3Client`:

```python
from b3sdk import B3Client

client = B3Client.from_token("https://api.example.com", "token")
territories = client.dataset("territories")
```

## CRUD методы

### create

Создание нового объекта в dataset с автоматической валидацией по схеме.

```python
def create(self, data: Dict[str, Any]) -> Dict[str, Any]
```

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `data` | `Dict[str, Any]` | Данные для создания объекта |

#### Возвращает

`Dict[str, Any]` — созданный объект с присвоенным ID.

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `DatasetFieldValidationError` | При невалидных данных согласно схеме |
| `ValidationError` | При ошибках валидации на сервере |
| `PermissionError` | При недостатке прав доступа |

#### Пример

```python
new_territory = territories.create({
    "name": "Екатеринбург",
    "type": "city",
    "population": 1500000,
    "federal_district": "УФО",
    "area": 1143.0
})
print(f"Создана территория с ID: {new_territory['id']}")
```

### get

Получение объекта по ID.

```python
def get(
    self,
    obj_id: Union[int, str],
    *,
    only: Optional[List[str]] = None
) -> Dict[str, Any]
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `obj_id` | `Union[int, str]` | ID объекта | Обязательный |
| `only` | `Optional[List[str]]` | Список полей для выборки | `None` |

#### Возвращает

`Dict[str, Any]` — данные объекта.

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `NotFoundError` | Если объект не найден |

#### Примеры

```python
# Получение всех полей
territory = territories.get(123)
print(f"Название: {territory['name']}")

# Получение только определённых полей
brief_info = territories.get(123, only=["id", "name", "population"])
```

### update

Обновление объекта с частичной валидацией по схеме.

```python
def update(
    self,
    obj_id: Union[int, str],
    data: Dict[str, Any]
) -> Dict[str, Any]
```

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `obj_id` | `Union[int, str]` | ID объекта |
| `data` | `Dict[str, Any]` | Новые данные для обновления |

#### Возвращает

`Dict[str, Any]` — обновлённый объект.

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `NotFoundError` | Если объект не найден |
| `DatasetFieldValidationError` | При невалидных данных согласно схеме |
| `ValidationError` | При ошибках валидации на сервере |

#### Пример

```python
updated_territory = territories.update(123, {
    "population": 1550000,
    "updated_at": "2024-01-01T00:00:00Z"
})
print(f"Население обновлено: {updated_territory['population']}")
```

### delete

Удаление объекта.

```python
def delete(self, obj_id: Union[int, str]) -> None
```

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `obj_id` | `Union[int, str]` | ID объекта для удаления |

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `NotFoundError` | Если объект не найден |
| `PermissionError` | При недостатке прав доступа |

#### Пример

```python
territories.delete(123)
print("Территория успешно удалена")
```

### bulk_create

Массовое создание объектов в dataset.

```python
def bulk_create(
    self, 
    data_list: List[Dict[str, Any]], 
    *, 
    batch_size: Optional[int] = None,
    ignore_errors: bool = False
) -> Union[List[Dict[str, Any]], Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]]
```

> **Важно**: Текущая реализация использует цикл с отдельными POST запросами. В будущем будет оптимизирована при поддержке bulk эндпоинта платформой.

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `data_list` | `List[Dict[str, Any]]` | Список словарей с данными для создания | Обязательный |
| `batch_size` | `Optional[int]` | Размер батча (зарезервировано для будущего) | `None` |
| `ignore_errors` | `bool` | Продолжать при ошибках | `False` |

#### Возвращает

- Если `ignore_errors=False`: `List[Dict[str, Any]]` — список созданных объектов
- Если `ignore_errors=True`: `Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]` — кортеж (успешные_объекты, список_ошибок)

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `DatasetFieldValidationError` | При невалидных данных (если `ignore_errors=False`) |
| `ValidationError` | При ошибках создания на сервере (если `ignore_errors=False`) |

#### Примеры

```python
# Простое массовое создание
new_cities = territories.bulk_create([
    {
        "name": "Город 1",
        "type": "city",
        "population": 50000,
        "federal_district": "ЦФО"
    },
    {
        "name": "Город 2", 
        "type": "city",
        "population": 75000,
        "federal_district": "ЦФО"
    }
])
print(f"Создано {len(new_cities)} городов")

# С обработкой ошибок
data_list = [
    {"name": "Валидный город", "type": "city"},
    {"invalid_field": "Невалидные данные"},
    {"name": "Ещё один город", "type": "city"}
]

success, errors = territories.bulk_create(data_list, ignore_errors=True)
print(f"Успешно создано: {len(success)}")
print(f"Ошибок: {len(errors)}")

for error in errors:
    print(f"Ошибка в записи {error['index']}: {error['error']}")
    print(f"Данные: {error['data']}")

# Импорт данных из CSV
import csv

with open('cities.csv', 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    cities_data = []
    for row in reader:
        cities_data.append({
            "name": row['name'],
            "type": "city",
            "population": int(row['population']),
            "federal_district": row['district']
        })
    
    # Создаём батчами по 100
    for i in range(0, len(cities_data), 100):
        batch = cities_data[i:i+100]
        created = territories.bulk_create(batch)
        print(f"Создано записей {i+1}-{i+len(created)}")
```

### list

Получение списка объектов с пагинацией.

```python
def list(
    self,
    *,
    page: int = 1,
    limit: int = 20,
    search: Optional[str] = None,
    only: Optional[List[str]] = None
) -> Dict[str, Any]
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `page` | `int` | Номер страницы (начиная с 1) | `1` |
| `limit` | `int` | Количество объектов на странице | `20` |
| `search` | `Optional[str]` | Строка для текстового поиска | `None` |
| `only` | `Optional[List[str]]` | Список полей для выборки | `None` |

#### Возвращает

Словарь с данными и метаинформацией о пагинации:

```python
{
    "results": [...],      # Список объектов
    "count": 150,         # Общее количество записей
    "page": 1,            # Текущая страница
    "page_size": 20,      # Размер страницы
    "total_pages": 8      # Всего страниц
}
```

#### Пример

```python
# Получение первой страницы
result = territories.list(page=1, limit=50)
print(f"Всего территорий: {result['count']}")
print(f"Получено: {len(result['results'])}")

# Поиск с выборкой полей
cities = territories.list(
    search="город",
    only=["id", "name", "type"],
    limit=100
)
```

### get_schema

Получение схемы датасета для работы с метаинформацией о полях.

```python
def get_schema(self) -> DatasetSchema
```

#### Возвращает

`DatasetSchema` — объект схемы с информацией о структуре датасета.

#### Примеры

```python
# Получение схемы
schema = territories.get_schema()

print(f"Датасет: {schema.dataset_name}")
print(f"Код: {schema.dataset_code}")
print(f"Модель: {schema.model_code}")

# Работа с полями
fields = schema.get_fields()
for field in fields:
    required = " (обязательное)" if field.required else ""
    print(f"- {field.name} ({field.code}): {field.type_string}{required}")

# Получение обязательных полей
required_fields = [f for f in fields if f.required]
print(f"Обязательных полей: {len(required_fields)}")

# Проверка enum значений
for field in fields:
    if field.type_string == "enum":
        values = field.metadata.get("enum_values", [])
        print(f"Поле {field.name} может принимать значения: {values}")
```

## Query методы

### filter

Создание QuerySet с фильтрами для построения сложных запросов.

```python
def filter(self, *args, **kwargs) -> QuerySet
```

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `*args` | `FilterExpression` | F() выражения для фильтрации |
| `**kwargs` | | Django-style поля для фильтрации |

#### Возвращает

`QuerySet` — объект для построения запросов.

#### Примеры

```python
# Простая фильтрация
cities = territories.filter(type="city").execute()

# Django-style lookups
big_cities = territories.filter(
    type="city",
    population__gte=1000000,
    federal_district__in=["ЦФО", "СЗФО"]
).execute()

# F-выражения
from b3sdk import F

modern_cities = territories.filter(
    F("type") == "city",
    F("founded_year") > 1900
).execute()

# Комбинирование условий
metro_cities = territories.filter(
    (F("type") == "city") & 
    (F("population") > 1000000) &
    (F("has_metro") == True)
).execute()
```

### exclude

Создание QuerySet с исключающими фильтрами.

```python
def exclude(self, *args, **kwargs) -> QuerySet
```

> **Важно**: Из-за ограничений API, `exclude()` поддерживает только простые исключения через kwargs. F выражения не поддерживаются.

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `**kwargs` | | Поля для исключения |

#### Примеры

```python
# Исключить удалённые записи
active_territories = territories.exclude(
    status="deleted"
).execute()

# Исключить несколько значений
main_territories = territories.exclude(
    type__in=["settlement", "village"]
).execute()
```

### all

Получение всех записей через QuerySet.

```python
def all(self) -> QuerySet
```

#### Возвращает

`QuerySet` — объект запроса без фильтров.

#### Примеры

```python
# Все записи
all_territories = territories.all().execute()

# С сортировкой
sorted_territories = territories.all().order_by("-population").execute()

# С пагинацией
page_2 = territories.all().limit(20).offset(20).execute()
```

### search

Создание QuerySet с текстовым поиском.

```python
def search(self, query: str) -> QuerySet
```

#### Параметры

| Параметр | Тип | Описание |
|----------|-----|----------|
| `query` | `str` | Поисковый запрос |

#### Примеры

```python
# Простой поиск
moscow_results = territories.search("Москва").execute()

# Поиск с дополнительными фильтрами
big_moscow = territories.search("Москва").filter(
    F("population") > 100000
).execute()
```

## Полный пример использования

```python
from b3sdk import B3Client, F
from b3sdk.types.exceptions import ValidationError, NotFoundError

client = B3Client.from_token("https://api.example.com", "token")
territories = client.dataset("territories")

# CRUD операции
try:
    # Создание
    new_city = territories.create({
        "name": "Технополис",
        "type": "city",
        "population": 75000,
        "federal_district": "СФО"
    })
    city_id = new_city['id']
    
    # Чтение
    city = territories.get(city_id)
    print(f"Создан город: {city['name']}")
    
    # Обновление
    territories.update(city_id, {
        "population": 80000,
        "has_university": True
    })
    
    # Поиск похожих городов
    similar_cities = territories.filter(
        type="city",
        population__range=[50000, 100000],
        federal_district="СФО"
    ).exclude(
        id=city_id
    ).order_by("name").execute()
    
    print(f"Найдено {len(similar_cities)} похожих городов")
    
    # Удаление (если нужно)
    # territories.delete(city_id)
    
except ValidationError as e:
    print(f"Ошибка валидации: {e.validation_errors}")
except NotFoundError as e:
    print(f"Объект не найден: {e}")

# Сложные запросы - сначала мегаполисы по населению
megapolises = territories.filter(
    (F("type") == "city") & 
    (F("population") > 5000000)
).only(
    "id", "name", "population", "is_capital"
).order_by(
    "-population"
).limit(10).execute()

# Добавляем столицы если нужно
capitals = territories.filter(
    (F("type") == "city") & 
    (F("is_capital") == True)
).exclude(
    population__gt=5000000  # исключаем уже найденные
).only(
    "id", "name", "population", "is_capital"
).order_by(
    "-population"
).limit(5).execute()

# Объединяем результаты
all_major_cities = list(megapolises) + list(capitals)

for city in all_major_cities:
    status = "столица" if city.get('is_capital') else "мегаполис"
    print(f"{city['name']}: {city['population']:,} чел. ({status})")
```

## Работа с вложенными полями

DatasetRepository поддерживает работу с вложенными полями через точечную нотацию:

```python
# Фильтрация по вложенным полям
companies = client.dataset("companies")
it_companies = companies.filter(
    organization__industry__code="IT",
    organization__employees__gte=50
).execute()

# Фильтрация по attrs_vals (EAV атрибуты)
innovative = companies.filter(
    attrs_vals__innovation_index__gt=0.8
).execute()
```

## Производительность

### Рекомендации

1. **Используйте `only()` для выборки нужных полей**:
   ```python
   # Плохо - загружаются все поля
   cities = territories.filter(type="city").execute()
   
   # Хорошо - только нужные поля
   cities = territories.filter(type="city").only(
       "id", "name", "population"
   ).execute()
   ```

2. **Используйте `limit()` для ограничения результатов**:
   ```python
   # Получить топ-10 городов
   top_cities = territories.filter(
       type="city"
   ).order_by("-population").limit(10).execute()
   ```

3. **Используйте `exists()` и `count()` вместо загрузки данных**:
   ```python
   # Плохо
   cities = territories.filter(type="city").execute()
   has_cities = len(cities) > 0
   
   # Хорошо
   has_cities = territories.filter(type="city").exists()
   city_count = territories.filter(type="city").count()
   ```

## См. также

- [Dataset Discovery](../guides/dataset-discovery.md) — автоматическое обнаружение схем
- [B3Client API](client.md) — инициализация клиента
- [Query API](query.md) — подробнее о QuerySet и фильтрах
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования

---

[← B3Client API](client.md) | [К оглавлению](../README.md) | [Query API →](query.md)