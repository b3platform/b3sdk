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

## Platform Dataset API

`DatasetRepository` предоставляет Platform Dataset API через свойство `platform`. Этот API позволяет управлять наборами данных на платформе Portal Builder — создавать наборы данных в платформе, проверять их существование и валидировать их структуру.

### platform

Свойство для доступа к Platform Dataset API.

```python
@property
def platform(self) -> DatasetPlatformAPI
```

#### Возвращает

`DatasetPlatformAPI` — объект для выполнения операций со схемами на платформе.

#### Доступные методы

- `exists()` — проверка существования набора данных на платформе
- `create()` — создание набора данных на платформе (идемпотентная операция)
- `validate()` — валидация схемы без создания набора данных

### platform.exists

Проверить существование набора данных в платформе Portal Builder.

```python
def exists(self) -> bool
```

#### Возвращает

`bool` — `True` если набор данных существует, `False` если нет.

#### Примеры

```python
# Проверка перед созданием
territories = client.dataset("territories")

if territories.platform.exists():
    print("Набор данных уже существует в платформе")
else:
    print("Набор данных отсутствует, можно создавать")
    
# Условное создание
if not territories.platform.exists():
    result = territories.platform.create()
    print(result.message)
```

### platform.create

Создать набор данных в платформе Portal Builder. Операция идемпотентна — безопасна для повторного вызова.

```python
def create(self) -> PlatformOperationResult
```

#### Возвращает

`PlatformOperationResult` — результат операции со следующими атрибутами:
- `success: bool` — успешность операции
- `message: str` — человекочитаемое сообщение о результате
- `operation: str` — тип операции ("create")
- `dataset_code: str` — код набора данных

#### Примеры

```python
# Создание набора данных
territories = client.dataset("territories")
result = territories.platform.create()

if result.success:
    print(f"✓ {result.message}")
else:
    print(f"✗ Ошибка: {result.message}")

# Идемпотентность - безопасно вызывать повторно
result1 = territories.platform.create()  # Создаст набор данных
result2 = territories.platform.create()  # Обновит существующий
# Оба вызова вернут success=True

# Обработка различных сценариев
products = client.dataset("products")
result = products.platform.create()

if result.success:
    if "created" in result.message.lower():
        print("Новый набор данных успешно создан")
    elif "updated" in result.message.lower():
        print("Существующий набор данных обновлен")
else:
    # Обработка ошибок
    if "authentication" in result.message.lower():
        print("Проблема с авторизацией")
    elif "network" in result.message.lower():
        print("Сетевая ошибка")
    else:
        print(f"Ошибка: {result.message}")
```

### platform.validate

Валидировать схему набора данных без создания в платформе. Полезно для проверки корректности схемы перед попыткой создания.

```python
def validate(self) -> ValidationResult
```

#### Возвращает

`ValidationResult` — результат валидации со следующими атрибутами:
- `is_valid: bool` — прошла ли схема валидацию
- `errors: List[ValidationError]` — список ошибок валидации
- `warnings: List[str]` — список предупреждений (необязательные замечания)

Каждая `ValidationError` содержит:
- `field: str` — путь к полю с ошибкой
- `message: str` — описание ошибки
- `code: str` — код ошибки для программной обработки

#### Примеры

```python
# Простая валидация
territories = client.dataset("territories")
validation = territories.platform.validate()

if validation.is_valid:
    print("✓ Схема валидна, можно создавать набор данных")
else:
    print("✗ Обнаружены ошибки в схеме:")
    for error in validation.errors:
        print(f"  - {error.field}: {error.message}")

# Проверка перед созданием
products = client.dataset("products")
validation = products.platform.validate()

if validation.is_valid:
    # Схема валидна, создаем набор данных
    result = products.platform.create()
    print(result.message)
else:
    # Есть ошибки, выводим краткую сводку
    print(f"Ошибки валидации: {validation.get_error_summary()}")
    
    # Или детальный разбор
    print("\nДетальный список ошибок:")
    for i, error in enumerate(validation.errors, 1):
        print(f"{i}. Поле '{error.field}':")
        print(f"   Ошибка: {error.message}")
        print(f"   Код: {error.code}")

# Обработка предупреждений
if validation.warnings:
    print("\nПредупреждения:")
    for warning in validation.warnings:
        print(f"  ⚠ {warning}")
```

### Полный пример работы с Platform Dataset API

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token("https://api.example.com", "your-token")

# Работа с набором данных "products"
products = client.dataset("products")

# 1. Проверка существования
if products.platform.exists():
    print("Набор данных уже существует")
else:
    print("Набор данных не найден")

# 2. Валидация схемы
validation = products.platform.validate()
if not validation.is_valid:
    print(f"Схема содержит ошибки: {validation.get_error_summary()}")
    # Исправляем схему и повторяем...
else:
    print("Схема валидна")

# 3. Создание/обновление набора данных
result = products.platform.create()
if result.success:
    print(f"Успех: {result.message}")
    
    # Теперь можно работать с данными
    products.create({
        "name": "Ноутбук",
        "price": 75000,
        "category": "electronics"
    })
else:
    print(f"Ошибка: {result.message}")

# Типичный сценарий для CI/CD
def ensure_dataset_exists(dataset_repo):
    """Убедиться, что набор данных существует в платформе."""
    if not dataset_repo.platform.exists():
        result = dataset_repo.platform.create()
        if not result.success:
            raise RuntimeError(f"Failed to create dataset: {result.message}")
    return True

# Использование
for dataset_code in ["products", "orders", "customers"]:
    dataset = client.dataset(dataset_code)
    ensure_dataset_exists(dataset)
    print(f"✓ Dataset {dataset_code} готов к использованию")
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
    F("type") == "city",
    F("population") > 1000000,
    F("has_metro") == True,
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
        federal_district="СФО",
        id__not=city_id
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
    F("type") == "city",
    F("population") > 5000000,
).only(
    "id", "name", "population", "is_capital"
).order_by(
    "-population"
).limit(10).execute()

# Добавляем столицы если нужно
capitals = territories.filter(
    F("type") == "city",
    F("is_capital") == True,
    population__lte=5000000,  # исключаем уже найденные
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

- [Обнаружение наборов данных](../guides/dataset-discovery.md) — автоматическое обнаружение схем
- [B3Client API](client.md) — инициализация клиента
- [Query API](query.md) — подробнее о QuerySet и фильтрах
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования

---

[← B3Client API](client.md) | [К оглавлению](../README.md) | [Query API →](query.md)