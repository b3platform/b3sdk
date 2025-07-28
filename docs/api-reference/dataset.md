# DatasetRepository API Reference

`DatasetRepository` — класс для выполнения CRUD операций и построения запросов к datasets в Платформе Б3.

## Получение экземпляра

`DatasetRepository` создаётся через метод `dataset()` класса `B3Client`:

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "password",
    use_mock=True  # Для примеров в документации
)
example_dataset = client.dataset("example_dataset")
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

#### Пример

```python
new_record = example_dataset.create({
    "name": "Новый элемент",
    "type": "sample",
    "value": 100,
    "category": "test",
    "active": True
})
print(f"Создана запись с ID: {new_record['id']}")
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
| `ResourceNotFoundError` | Если объект не найден |

#### Примеры

```python
# Получение всех полей
participants = client.dataset("participants")
participant = participants.get(123)
print(f"Название: {participant['name']}")

# Получение только определённых полей
brief_info = participants.get(123, only=["id", "name", "rating"])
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
| `ResourceNotFoundError` | Если объект не найден |
| `DatasetFieldValidationError` | При невалидных данных согласно схеме |
| `ValidationError` | При ошибках валидации на сервере |

#### Пример

```python
updated_record = example_dataset.update(123, {
    "value": 200,
    "updated_at": "2024-01-01T00:00:00Z"
})
print(f"Значение обновлено: {updated_record['value']}")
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
| `ResourceNotFoundError` | Если объект не найден |

#### Пример

```python
example_dataset.delete(123)
print("Запись успешно удалена")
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
new_records = example_dataset.bulk_create([
    {
        "name": "Запись 1",
        "type": "sample",
        "value": 50,
        "category": "test"
    },
    {
        "name": "Запись 2", 
        "type": "sample",
        "value": 75,
        "category": "test"
    }
])
print(f"Создано {len(new_records)} записей")

# С обработкой ошибок
data_list = [
    {"name": "Валидная запись", "type": "sample"},
    {"invalid_field": "Невалидные данные"},
    {"name": "Ещё одна запись", "type": "sample"}
]

success, errors = example_dataset.bulk_create(data_list, ignore_errors=True)
print(f"Успешно создано: {len(success)}")
print(f"Ошибок: {len(errors)}")

for error in errors:
    print(f"Ошибка в записи {error['index']}: {error['error']}")
    print(f"Данные: {error['data']}")

# Импорт данных из CSV
import csv

with open('data.csv', 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    data_list = []
    for row in reader:
        data_list.append({
            "name": row['name'],
            "type": "sample",
            "value": int(row['value']),
            "category": row['category']
        })
    
    # Создаём батчами по 100
    for i in range(0, len(data_list), 100):
        batch = data_list[i:i+100]
        created = example_dataset.bulk_create(batch)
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
participants = client.dataset("participants")
result = participants.list(page=1, limit=50)
print(f"Всего участников: {result['count']}")
print(f"Получено: {len(result['results'])}")

# Поиск с выборкой полей
experts = participants.list(
    search="эксперт",
    only=["id", "name", "role"],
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
example_dataset = client.dataset("example_dataset")
schema = example_dataset.get_schema()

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

## B3Platform API

`DatasetRepository` предоставляет B3Platform API через свойство `b3platform`. Этот API позволяет управлять наборами данных в Платформе Б3 — создавать их, проверять существование и валидировать структуру.

### Работа с наборами данных в платформе

Прежде чем выполнять операции с данными, необходимо создать набор данных в Платформе Б3. Это похоже на создание таблицы в базе данных — сначала определяется структура, затем работа с данными.

**Процесс работы:**

1. **Подготовка схемы** — создайте JSON-файл с описанием структуры данных
2. **Размещение схемы** — поместите файл в директорию из `B3SDK_DATASET_PATHS`
3. **Создание набора данных** — используйте `dataset.b3platform.push()`
4. **Работа с данными** — после успешного создания доступны все CRUD операции

Этот подход обеспечивает:
- Валидацию данных на уровне платформы
- Оптимизацию хранения и индексации
- Версионирование структуры данных

### Основные понятия

Для работы с B3Platform API важно понимать разницу между двумя ключевыми концепциями:

#### Схема набора данных

**Схема** — это JSON-файл с описанием структуры данных. Думайте о ней как о чертеже или шаблоне. Схема определяет:
- Какие поля будут в наборе данных
- Типы данных для каждого поля
- Правила валидации
- Обязательность полей

Пример схемы `example_dataset_dataset.json`:
```json
{
  "dataset_name": "Пример набора данных",
  "dataset_code": "example_dataset",
  "fields": [
    {
      "name": "Название",
      "code": "name",
      "type": "string",
      "required": true
    },
    {
      "name": "Значение",
      "code": "value",
      "type": "integer",
      "required": false
    }
  ]
}
```

#### Набор данных в платформе

**Набор данных** — это реальная структура хранения в базе данных платформы, созданная на основе схемы. Если схема — это чертеж дома, то набор данных — это построенный дом.

После выполнения `dataset.b3platform.push()`:
- В платформе создается структура для хранения данных
- Настраиваются индексы и оптимизации
- Становятся доступны CRUD операции

#### Процесс работы в картинках

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌──────────────┐
│   JSON-схема    │ --> │ b3platform.push()│ --> │ Набор данных    │ --> │ CRUD операции│
│   (чертеж)      │     │                  │     │   в БД          │     │              │
└─────────────────┘     └──────────────────┘     └─────────────────┘     └──────────────┘
```

Без создания набора данных в платформе невозможно выполнять операции с данными, даже если схема существует локально.

### b3platform

Свойство для доступа к B3Platform API.

```python
@property
def b3platform(self) -> B3PlatformAPI
```

#### Возвращает

`B3PlatformAPI` — объект для выполнения операций с наборами данных в Платформе Б3.

#### Доступные методы

- `exists()` — проверка существования набора данных в Платформе Б3
- `push()` — создание набора данных в Платформе Б3 (идемпотентная операция)
- `validate()` — валидация схемы без создания набора данных

### b3platform.exists

Проверить существование набора данных в Платформе Б3.

```python
def exists(self) -> bool
```

#### Возвращает

`bool` — `True` если набор данных существует, `False` если нет.

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `RuntimeError` | При ошибке проверки существования (сетевые проблемы, ошибки авторизации) |
| `ValueError` | Если схема набора данных не найдена в локальном реестре |

#### Примеры

```python
# Получаем репозиторий для работы с набором данных "example_dataset"
example_dataset = client.dataset("example_dataset")

# Простая проверка существования
if example_dataset.b3platform.exists():
    print("Набор данных уже существует в Платформе Б3")
else:
    print("Набор данных отсутствует, можно создавать")
    
# Условное создание с обработкой исключений
try:
    if not example_dataset.b3platform.exists():
        # Набор данных не существует, создаём его
        result = example_dataset.b3platform.push()
        print(f"Результат создания: {result.message}")
except ValueError as e:
    # Схема не найдена в локальном реестре
    print(f"Ошибка: {e}")
    print("Проверьте наличие файла схемы в B3SDK_DATASET_PATHS")
except RuntimeError as e:
    # Проблемы с сетью или авторизацией
    print(f"Ошибка проверки: {e}")
    print("Проверьте подключение к Платформе Б3 и права доступа")
```

### b3platform.push

Создать набор данных в Платформе Б3. Операция идемпотентна — безопасна для повторного вызова.

```python
def push(self) -> PlatformOperationResult
```

#### Возвращает

`PlatformOperationResult` — результат операции со следующими атрибутами:
- `success: bool` — успешность операции
- `message: str` — человекочитаемое сообщение о результате
- `operation: str` — тип операции ("create")
- `dataset_code: str` — код набора данных

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `ValueError` | Если схема набора данных не найдена в локальном реестре |

> **Примечание**: Сетевые и другие ошибки не выбрасывают исключения, а возвращаются в виде `PlatformOperationResult` с `success=False`.

#### Примеры

```python
# Базовое создание набора данных
example_dataset = client.dataset("example_dataset")
result = example_dataset.b3platform.push()

if result.success:
    print(f"✓ {result.message}")
else:
    print(f"✗ Ошибка: {result.message}")

# Идемпотентность операции - безопасно вызывать повторно
result1 = example_dataset.b3platform.push()  # Создаст набор данных, если его нет
result2 = example_dataset.b3platform.push()  # Обновит схему, если набор существует
# Оба вызова вернут success=True при успешном выполнении

# Полная обработка с проверкой схемы
products = client.dataset("products")

try:
    # Пытаемся создать набор данных
    result = products.b3platform.push()
    
    if result.success:
        # Анализируем тип выполненной операции
        if "created" in result.message.lower():
            print("✓ Новый набор данных успешно создан")
        elif "updated" in result.message.lower():
            print("✓ Существующий набор данных обновлен")
        else:
            print(f"✓ Операция выполнена: {result.message}")
            
        # Теперь можно работать с данными
        product = products.create({
            "name": "Ноутбук",
            "price": 75000
        })
    else:
        # Анализируем тип ошибки по сообщению
        if "authentication" in result.message.lower():
            print("✗ Проблема с авторизацией. Проверьте токен.")
        elif "network" in result.message.lower():
            print("✗ Сетевая ошибка. Проверьте подключение.")
        else:
            print(f"✗ Ошибка: {result.message}")
            
except ValueError as e:
    # Схема не найдена в локальном реестре
    print(f"✗ Схема не найдена: {e}")
    print("Убедитесь, что файл products_dataset.json существует")
```

### b3platform.validate

Валидировать схему набора данных без создания в Платформе Б3. Полезно для проверки корректности схемы перед попыткой создания.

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

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `ValueError` | Если схема набора данных не найдена в локальном реестре |

> **Примечание**: Другие ошибки (сетевые, валидации) не выбрасывают исключения, а возвращаются в виде `ValidationResult` с `is_valid=False`.

#### Примеры

```python
# Простая валидация схемы
example_dataset = client.dataset("example_dataset")
validation = example_dataset.b3platform.validate()

if validation.is_valid:
    print("✓ Схема валидна, можно создавать набор данных")
else:
    print("✗ Обнаружены ошибки в схеме:")
    for error in validation.errors:
        print(f"  - {error.field}: {error.message}")

# Полный процесс валидации перед созданием
products = client.dataset("products")

try:
    # Сначала валидируем схему
    validation = products.b3platform.validate()
    
    if validation.is_valid:
        print("✓ Схема прошла валидацию")
        
        # Схема валидна, можно создавать набор данных
        result = products.b3platform.push()
        if result.success:
            print(f"✓ {result.message}")
        else:
            print(f"✗ Ошибка создания: {result.message}")
    else:
        # Обнаружены ошибки валидации
        print("✗ Схема содержит ошибки:")
        
        # Используем встроенный метод для краткой сводки
        print(f"Сводка: {validation.get_error_summary()}")
        
        # Детальный разбор для отладки
        print("\nДетальный список ошибок:")
        for i, error in enumerate(validation.errors, 1):
            print(f"{i}. Поле '{error.field}':")
            print(f"   Ошибка: {error.message}")
            print(f"   Код: {error.code}")
            
            # Пример исправления для типичных ошибок
            if error.code == "missing_required_field":
                print(f"   Совет: Добавьте обязательное поле в схему")
            elif error.code == "invalid_type":
                print(f"   Совет: Проверьте тип поля в схеме")
    
    # Проверяем предупреждения (необязательные замечания)
    if validation.warnings:
        print("\n⚠ Предупреждения (можно игнорировать):")
        for warning in validation.warnings:
            print(f"  - {warning}")
            
except ValueError as e:
    # Схема не найдена в локальном реестре
    print(f"✗ Ошибка загрузки схемы: {e}")
    print("Проверьте:")
    print("1. Наличие файла products_dataset.json")
    print("2. Правильность путей в B3SDK_DATASET_PATHS")
    print("3. Корректность JSON в файле схемы")
```

### Полный пример работы с B3Platform API

```python
from b3sdk import B3Client
from b3sdk.exceptions import ValidationError, ResourceNotFoundError

# Инициализация клиента с обработкой ошибок авторизации
try:
    client = B3Client.from_credentials(
        "https://api.example.com",
        "user@example.com",
        "your-password",
        use_mock=False  # Для реальной интеграции
    )
except Exception as e:
    print(f"Ошибка подключения: {e}")
    exit(1)

# Работа с набором данных "products"
products = client.dataset("products")

try:
    # 1. Проверка существования набора данных
    print("1. Проверяем существование набора данных...")
    if products.b3platform.exists():
        print("   ✓ Набор данных уже существует на платформе")
    else:
        print("   ⚠ Набор данных не найден, требуется создание")

    # 2. Валидация схемы перед созданием
    print("\n2. Валидируем схему набора данных...")
    validation = products.b3platform.validate()

    if not validation.is_valid:
        print(f"   ✗ Схема содержит ошибки: {validation.get_error_summary()}")
        # В реальном проекте здесь нужно исправить схему
        # Для примера просто выводим детали
        for error in validation.errors[:3]:  # Первые 3 ошибки
            print(f"     - {error.field}: {error.message}")
        exit(1)
    else:
        print("   ✓ Схема прошла валидацию")

    # 3. Создание/обновление набора данных на платформе
    print("\n3. Создаём/обновляем набор данных на платформе...")
    result = products.b3platform.push()

    if result.success:
        print(f"   ✓ {result.message}")

        # 4. Теперь можно работать с данными
        print("\n4. Создаём первую запись...")
        try:
            product = products.create({
                "name": "Ноутбук ThinkPad X1",
                "price": 75000,
                "category": "electronics",
                "in_stock": True
            })
            print(f"   ✓ Создан продукт с ID: {product['id']}")
        except ValidationError as e:
            print(f"   ✗ Ошибка валидации данных: {e}")
    else:
        print(f"   ✗ Ошибка создания: {result.message}")
        # Анализируем причину
        if "authentication" in result.message.lower():
            print("   Совет: Проверьте токен авторизации")
        elif "network" in result.message.lower():
            print("   Совет: Проверьте сетевое подключение")

except ValueError as e:
    # Схема не найдена в локальном реестре
    print(f"\n✗ Критическая ошибка: {e}")
    print("Решение:")
    print("1. Создайте файл products_dataset.json с описанием схемы")
    print("   См. руководство: https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/api-reference/client.md")
    print("2. Поместите его в одну из директорий B3SDK_DATASET_PATHS")
    print("3. Перезапустите приложение")

except RuntimeError as e:
    # Проблемы с платформой
    print(f"\n✗ Ошибка платформы: {e}")
    print("Проверьте:")
    print("- Доступность API платформы")
    print("- Корректность base_url")
    print("- Права доступа токена")


# Функция для автоматизации в CI/CD
def ensure_dataset_exists(dataset_repo, verbose=True):
    """
    Убедиться, что набор данных существует и готов к использованию.
    
    Args:
        dataset_repo: Репозиторий набора данных
        verbose: Выводить ли подробные сообщения
        
    Returns:
        bool: True если набор данных готов
        
    Raises:
        RuntimeError: При невозможности создать набор данных
        ValueError: При отсутствии схемы
    """
    dataset_code = dataset_repo.dataset_code

    try:
        # Проверяем существование
        if dataset_repo.b3platform.exists():
            if verbose:
                print(f"✓ {dataset_code}: уже существует")
            return True

        # Не существует - пробуем создать
        if verbose:
            print(f"⚠ {dataset_code}: создаём...")

        result = dataset_repo.b3platform.push()
        if result.success:
            if verbose:
                print(f"✓ {dataset_code}: {result.message}")
            return True
        else:
            raise RuntimeError(f"{dataset_code}: {result.message}")

    except ValueError as e:
        # Схема не найдена
        raise ValueError(f"{dataset_code}: схема не найдена - {e}")


# Пример использования для нескольких наборов данных
print("\n" + "=" * 50)
print("Подготовка всех наборов данных проекта:")
print("=" * 50)

datasets_to_prepare = ["products", "orders", "customers", "example_dataset"]

for dataset_code in datasets_to_prepare:
    try:
        dataset = client.dataset(dataset_code)
        ensure_dataset_exists(dataset)
    except Exception as e:
        print(f"✗ {dataset_code}: {e}")
        # В CI/CD здесь можно прервать выполнение
        # exit(1)

print("\nПодготовка завершена!")
```

### Типы данных B3Platform API

#### PlatformOperationResult

Результат операции создания набора данных в платформе.

```python
@dataclass
class PlatformOperationResult:
    success: bool        # Успешность операции
    message: str        # Человекочитаемое сообщение о результате
    operation: str      # Тип операции (всегда "push")
    dataset_code: str   # Код набора данных
```

**Пример использования:**
```python
result = example_dataset.b3platform.push()
if result.success:
    print(f"✓ Операция '{result.operation}' для '{result.dataset_code}' выполнена")
    print(f"Сообщение: {result.message}")
else:
    print(f"✗ Ошибка: {result.message}")
```

#### ValidationResult

Результат валидации схемы набора данных.

```python
@dataclass
class ValidationResult:
    is_valid: bool                    # Прошла ли схема валидацию
    errors: List[ValidationError]     # Список ошибок валидации
    warnings: List[str]               # Список предупреждений
    
    def get_error_summary(self, max_errors: int = 3) -> str:
        """Получить краткое описание первых max_errors ошибок"""
```

**Методы:**
- `get_error_summary(max_errors=3)` — возвращает краткую сводку ошибок в виде строки

**Пример использования:**
```python
validation = products.b3platform.validate()
if not validation.is_valid:
    # Краткая сводка
    print(f"Ошибки: {validation.get_error_summary()}")
    
    # Детальный разбор
    for error in validation.errors:
        print(f"Поле {error.field}: {error.message}")
```

#### ValidationError

Описание отдельной ошибки валидации.

```python
@dataclass
class ValidationError:
    field: str      # Путь к полю с ошибкой (например, "fields.name.type")
    message: str    # Описание ошибки
    code: str       # Код ошибки для программной обработки
```

**Типичные коды ошибок:**
- `missing_required_field` — отсутствует обязательное поле
- `invalid_type` — неверный тип данных
- `invalid_value` — недопустимое значение
- `duplicate_field` — дублирование поля

### Идемпотентность операции push()

**Идемпотентность** означает, что повторный вызов операции с теми же параметрами безопасен и не приводит к ошибкам.

Для `b3platform.push()` это значит:
- **Первый вызов** — создает набор данных в платформе
- **Повторные вызовы** — обновляют схему, если она изменилась, или возвращают успех без изменений

```python
# Безопасно вызывать многократно
result1 = example_dataset.b3platform.push()  # Создает набор данных
result2 = example_dataset.b3platform.push()  # Обновляет или возвращает успех
result3 = example_dataset.b3platform.push()  # Обновляет или возвращает успех

# Все вызовы вернут success=True при отсутствии ошибок
```

Это особенно полезно в CI/CD процессах, где скрипт может запускаться многократно.

### Частые вопросы

#### Зачем нужен двухэтапный процесс (схема → создание)?

Разделение на схему и набор данных дает несколько преимуществ:
- **Версионирование** — схема хранится в git вместе с кодом
- **Тестирование** — можно проверить схему локально перед созданием
- **Миграции** — легко отслеживать изменения структуры данных
- **Переносимость** — одна схема работает в разных окружениях

#### Что происходит при изменении схемы?

При изменении локальной схемы и повторном вызове `b3platform.push()`:
1. Платформа проверяет совместимость изменений
2. Обновляет структуру набора данных, если это возможно
3. Возвращает ошибку, если изменения несовместимы (например, изменение типа поля)

```python
# Безопасные изменения:
# - Добавление новых необязательных полей
# - Изменение описаний и названий
# - Ослабление ограничений (required: true → false)

# Опасные изменения:
# - Удаление полей с данными
# - Изменение типов полей
# - Добавление обязательных полей к существующим данным
```

#### Как работать с разными окружениями (dev/staging/prod)?

Используйте разные экземпляры клиента для разных окружений:

```python
# config.py
ENVIRONMENTS = {
    "dev": {
        "url": "https://dev-api.example.com",
        "token": os.getenv("DEV_TOKEN")
    },
    "prod": {
        "url": "https://api.example.com",
        "token": os.getenv("PROD_TOKEN")
    }
}

# main.py
env = os.getenv("ENVIRONMENT", "dev")
config = ENVIRONMENTS[env]
# Для использования с токенами из переменных окружения
client = B3Client.from_token(config["url"], config["token"])

# Или с учетными данными
# client = B3Client.from_credentials(
#     config["url"],
#     os.getenv(f"{env.upper()}_USERNAME"),
#     os.getenv(f"{env.upper()}_PASSWORD"),
#     use_mock=(env == "dev")  # Mock для dev окружения
# )

# Схема одна, но наборы данных создаются в разных средах
example_dataset = client.dataset("example_dataset")
if not example_dataset.b3platform.exists():
    example_dataset.b3platform.push()
```

#### Что делать при ошибке "Схема не найдена"?

Эта ошибка означает, что SDK не может найти файл схемы. Проверьте:

1. **Имя файла** — должно заканчиваться на `_dataset.json`
   
   > **⚠️ Критически важно**: Суффикс `_dataset.json` обязателен для всех файлов схем!
   
   ```bash
   # Примеры правильного именования:
   example_dataset_dataset.json  # рекомендуется для dataset("example_dataset")
   users_dataset.json            # рекомендуется для dataset("users")
   participants_dataset.json     # рекомендуется для dataset("participants")
   tasks_dataset.json            # рекомендуется для dataset("tasks")
   
   # Также корректно (хотя менее удобно):
   my_schemas_dataset.json       # будет найден SDK
   production_dataset.json       # будет найден SDK
   ```

2. **Расположение** — файл должен быть в одной из директорий `B3SDK_DATASET_PATHS`
   ```bash
   # Проверить текущие пути
   echo $B3SDK_DATASET_PATHS
   
   # Установить пути (Linux/Mac)
   export B3SDK_DATASET_PATHS="./datasets:./schemas"
   
   # Установить пути (Windows)
   set B3SDK_DATASET_PATHS=.\datasets;.\schemas
   ```

3. **Формат JSON** — файл должен быть валидным JSON
   ```bash
   # Проверить синтаксис
   python -m json.tool example_dataset_dataset.json
   ```

#### Как отладить проблемы с B3Platform API?

Включите логирование для детальной информации:

```python
import logging

# Включить debug логи для b3sdk
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger('b3sdk')
logger.setLevel(logging.DEBUG)

# Теперь будут видны детали запросов
example_dataset = client.dataset("example_dataset")
result = example_dataset.b3platform.push()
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
participants = client.dataset("participants")
experts = participants.filter(role="expert").execute()

# Django-style lookups
top_experts = (
    participants
    .filter(
        role="expert",
        rating__gte=90,
        category__in=["development", "architecture"]
    )
    .only("id", "name", "rating", "category")
    .limit(100)
    .execute()
)

# F-выражения
from b3sdk import F

verified_experts = (
    participants
    .filter(
        F("role") == "expert",
        F("experience_years") > 5
    )
    .only("id", "name", "role", "experience_years")
    .limit(100)
    .execute()
)

# Комбинирование условий
senior_experts = (
    participants
    .filter(
        F("role") == "expert",
        F("rating") > 95,
        F("verified") == True,
    )
    .only("id", "name", "rating", "verified")
    .limit(100)
    .execute()
)
```

**Примечание:** QuerySet поддерживает прямую итерацию без вызова `execute()`:
```python
# Итерация напрямую
for expert in participants.filter(role="expert"):
    print(expert['name'])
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
all_participants = participants.all().execute()

# С сортировкой
sorted_participants = (
    participants
    .all()
    .order_by("-rating")
    .limit(100)
    .execute()
)

# С пагинацией
page_2 = (
    participants
    .all()
    .limit(20)
    .offset(20)
    .execute()
)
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
alexandr_results = (
    participants
    .search("Александр")
    .limit(100)
    .execute()
)

# Поиск с дополнительными фильтрами
top_alexandr = (
    participants
    .search("Александр")
    .filter(F("is_active") == True)
    .only("id", "name", "inn", "kpp")
    .limit(100)
    .execute()
)
```

## Полный пример использования

```python
from b3sdk import B3Client, F
from b3sdk.exceptions import ValidationError, ResourceNotFoundError

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "password",
    use_mock=True  # Для примеров в документации
)
example_dataset = client.dataset("example_dataset")

# CRUD операции
try:
    # Создание
    new_record = example_dataset.create({
        "name": "Новый элемент",
        "type": "sample",
        "value": 75,
        "category": "test"
    })
    record_id = new_record['id']

    # Чтение
    record = example_dataset.get(record_id)
    print(f"Создана запись: {record['name']}")

    # Обновление
    example_dataset.update(record_id, {
        "value": 80,
        "active": True
    })

    # Поиск похожих записей
    similar_records = (
        example_dataset
        .filter(
            type="sample",
            value__range=[50, 100],
            category="test",
            id__not=record_id
        )
        .order_by("name")
        .limit(100)
        .execute()
    )

    print(f"Найдено {len(similar_records)} похожих записей")

    # Удаление (если нужно)
    # example_dataset.delete(record_id)

except ValidationError as e:
    print(f"Ошибка валидации: {e.validation_errors}")
except ResourceNotFoundError as e:
    print(f"Объект не найден: {e}")

# Сложные запросы - сначала топовые эксперты
top_performers = (
    participants
    .filter(
        F("role") == "expert",
        F("rating") > 95,
    )
    .only("id", "name", "rating", "is_verified")
    .order_by("-rating")
    .limit(10)
    .execute()
)

# Добавляем верифицированных экспертов
verified = (
    participants
    .filter(
        F("role") == "expert",
        F("is_verified") == True,
        rating__lte=95,  # исключаем уже найденных
    )
    .only("id", "name", "rating", "is_verified")
    .order_by("-rating")
    .limit(5)
    .execute()
)

# Объединяем результаты
all_top_experts = list(top_performers) + list(verified)

for expert in all_top_experts:
    status = "верифицирован" if expert.get('is_verified') else "топ-эксперт"
    print(f"{expert['name']}: {expert['rating']} баллов ({status})")
```

## Работа с вложенными полями

DatasetRepository поддерживает работу с вложенными полями через точечную нотацию:

```python
# Фильтрация по вложенным полям
companies = client.dataset("companies")
it_companies = (
    companies
    .filter(
        organization__industry__code="IT",
        organization__employees__gte=50
    )
    .only("id", "name", "organization")
    .limit(100)
    .execute()
)

# Фильтрация по attrs_vals (EAV атрибуты)
innovative = (
    companies
    .filter(attrs_vals__innovation_index__gt=0.8)
    .only("id", "name", "attrs_vals")
    .limit(100)
    .execute()
)
```

## Производительность

### Рекомендации

1. **Используйте `only()` для выборки нужных полей**:
   ```python
   # Плохо - загружаются все поля
   experts = participants.filter(role="expert").execute()
   
   # Хорошо - только нужные поля
   experts = (
       participants
       .filter(role="expert")
       .only("id", "name", "rating")
       .limit(100)
       .execute()
   )
   ```

2. **Используйте `limit()` для ограничения результатов**:
   ```python
   # Получить топ-10 экспертов
   top_experts = (
       participants
       .filter(role="expert")
       .order_by("-rating")
       .limit(10)
       .execute()
   )
   ```

3. **Используйте `exists()` и `count()` вместо загрузки данных**:
   ```python
   # Плохо
   experts = participants.filter(role="expert").execute()
   has_experts = len(experts) > 0
   
   # Хорошо
   has_experts = participants.filter(role="expert").exists()
   expert_count = participants.filter(role="expert").count()
   ```

## См. также

- [Обнаружение наборов данных](../guides/dataset-discovery.md) — автоматическое обнаружение схем
- [B3Client API](client.md) — инициализация клиента
- [Query API](query.md) — подробнее о QuerySet и фильтрах
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования

---

[← B3Client API](client.md) | [К оглавлению](../README.md) | [Query API →](query.md)