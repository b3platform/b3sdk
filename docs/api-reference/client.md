# B3Client API Reference

`B3Client` — главный класс для работы с API Платформы Б3. Предоставляет единую точку входа для всех операций с Платформой Б3.

## Импорт

```python
from b3sdk import B3Client
```

## Инициализация

### Конструктор

```python
B3Client(
    base_url: str,
    token: Optional[str] = None,
    *,
    auth_provider: Optional[AuthProvider] = None,
    api_version: str = "v1",
    timeout: float = 30.0,
    transport: Optional[Transport] = None
)
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `base_url` | `str` | Базовый URL API Платформы Б3 | Обязательный |
| `token` | `Optional[str]` | Bearer токен для авторизации (устаревший способ) | `None` |
| `auth_provider` | `Optional[AuthProvider]` | Провайдер авторизации (рекомендуемый способ) | `None` |
| `api_version` | `str` | Версия API | `"v1"` |
| `timeout` | `float` | Таймаут запросов в секундах | `30.0` |
| `transport` | `Optional[Transport]` | Кастомный транспорт для запросов | `None` |

> **Примечание**: Параметры `token` и `auth_provider` взаимоисключающие. Используйте фабричные методы для более удобной инициализации.

## Фабричные методы

### from_token

Создание клиента с готовым Bearer токеном.

```python
@classmethod
def from_token(
    cls,
    base_url: str,
    token: str,
    *,
    use_mock: Optional[bool] = None,
    **kwargs
) -> 'B3Client'
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `base_url` | `str` | Базовый URL API | Обязательный |
| `token` | `str` | Bearer токен для авторизации | Обязательный |
| `use_mock` | `Optional[bool]` | Режим работы транспорта:<br>- `None`: автоопределение по URL<br>- `False`: всегда реальные запросы<br>- `True`: всегда mock режим | `None` |
| `verify_ssl` | `bool` | Проверка SSL сертификатов:<br>- `True`: проверять сертификаты (рекомендуется)<br>- `False`: отключить проверку (только для тестирования) | `True` |
| `**kwargs` | | Дополнительные параметры для B3Client | |

#### Пример

```python
client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-bearer-token-here"
)

# Для тестовых серверов с самоподписанными сертификатами
client = B3Client.from_token(
    base_url="https://test.example.com",
    token="test-token",
    use_mock=False,  # Отключить mock режим для реальных запросов
    verify_ssl=False  # Внимание: использовать только для тестирования!
)
```

### from_credentials

Создание клиента с авторизацией через логин и пароль.

```python
@classmethod
def from_credentials(
    cls,
    base_url: str,
    username: str,
    password: str,
    *,
    use_mock: Optional[bool] = None,
    timeout: float = 30.0,
    **kwargs
) -> 'B3Client'
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `base_url` | `str` | Базовый URL API | Обязательный |
| `username` | `str` | Имя пользователя (email) | Обязательный |
| `password` | `str` | Пароль | Обязательный |
| `use_mock` | `Optional[bool]` | Режим работы транспорта:<br>- `None`: автоопределение по URL (deprecated)<br>- `False`: всегда реальные запросы к API<br>- `True`: мокирование всех запросов, включая авторизацию | `None` |
| `timeout` | `float` | Таймаут запросов в секундах | `30.0` |
| `verify_ssl` | `bool` | Проверка SSL сертификатов | `True` |
| `**kwargs` | | Дополнительные параметры для B3Client | |

#### Пример

```python
client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="secure-password",
    timeout=60.0
)

# Для локальных или тестовых серверов
client = B3Client.from_credentials(
    base_url="https://localhost:8443",
    username="admin@test.com",
    password="test-password",
    use_mock=False,  # Отключить mock режим для реальных запросов
    verify_ssl=False  # Отключить проверку сертификата для локальной разработки
)

# Для unit тестов с полным мокированием
client = B3Client.from_credentials(
    base_url="https://api.test.com",
    username="test@example.com",
    password="any_password",  # В mock режиме пароль не проверяется
    use_mock=True  # Включить полное мокирование, включая авторизацию
)
# В mock режиме:
# - Авторизация происходит локально без сетевых запросов
# - Возвращаются предсказуемые mock токены
# - Все API операции также мокируются
```

### from_jwt

Создание клиента с JWT сквозной авторизацией.

```python
@classmethod
def from_jwt(
    cls,
    base_url: str,
    jwt_payload: Dict[str, Any],
    private_key: Union[str, bytes],
    *,
    use_mock: Optional[bool] = None,
    **kwargs
) -> 'B3Client'
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `base_url` | `str` | Базовый URL API | Обязательный |
| `jwt_payload` | `Dict[str, Any]` | Данные для JWT токена | Обязательный |
| `private_key` | `Union[str, bytes]` | Приватный ключ для подписи JWT | Обязательный |
| `use_mock` | `Optional[bool]` | Режим работы транспорта | `None` |
| `verify_ssl` | `bool` | Проверка SSL сертификатов | `True` |
| `**kwargs` | | Дополнительные параметры для B3Client | |

#### Структура JWT payload

```python
jwt_payload = {
    "user": {
        "esiaId": "123456789",
        "email": "user@example.com",
        "firstName": "Иван",
        "lastName": "Иванов"
    },
    "roles": ["admin", "manager"],
    "org": {
        "inn": "1234567890",
        "name": "ООО Пример"
    }
}
```

#### Пример

```python
with open("private_key.pem", "rb") as f:
    private_key = f.read()

client = B3Client.from_jwt(
    base_url="https://api.example.com",
    jwt_payload=jwt_payload,
    private_key=private_key
)

# Для корпоративных серверов с внутренними сертификатами
client = B3Client.from_jwt(
    base_url="https://internal-api.company.local",
    jwt_payload=jwt_payload,
    private_key=private_key,
    use_mock=False,  # Отключить mock режим для реальных запросов
    verify_ssl=False  # Временное решение для внутренних сертификатов
)
```

## Методы экземпляра

### dataset

Получение репозитория для работы с указанным dataset.

```python
def dataset(
    self,
    dataset_code: str
) -> DatasetRepository
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `dataset_code` | `str` | Код dataset без префикса wf__ | Обязательный |

#### Возвращает

`DatasetRepository` — объект для выполнения CRUD операций с dataset.

#### Исключения

| Исключение | Когда возникает |
|------------|-----------------|
| `SchemaNotFoundError` | Если схема для dataset не найдена в директориях `./datasets/` или `~/datasets/` |

#### Примеры

```python
# Схема должна быть в ./datasets/example_dataset_dataset.json
example_dataset = client.dataset("example_dataset")

# Если схема не найдена
try:
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема для датасета '{e.dataset_code}' не найдена")
```

### discover_datasets

Получение списка всех доступных схем датасетов.

```python
def discover_datasets(self) -> Dict[str, DatasetSchema]
```

#### Возвращает

`Dict[str, DatasetSchema]` — словарь с доступными схемами, где ключ — код датасета, значение — объект схемы.

#### Примеры

```python
# Получить все доступные схемы
schemas = client.discover_datasets()

for code, schema in schemas.items():
    print(f"{code}: {schema.dataset_name}")
    # Вывод: participants: Участники

# Проверить доступность датасета
if "participants" in client.discover_datasets():
    participants = client.dataset("participants")

# Изучить структуру датасета
schemas = client.discover_datasets()
if "users" in schemas:
    user_schema = schemas["users"]
    fields = user_schema.get_fields()
    for field in fields:
        print(f"- {field.name} ({field.code}): {field.type_string}")
```

### close

Закрывает все ресурсы клиента и освобождает соединения.

```python
def close(self) -> None
```

#### Пример

```python
client = B3Client.from_token("https://api.example.com", "token")
try:
    # Работа с клиентом
    participants = client.dataset("participants")
    data = (
        participants
        .all()
        .execute()
    )
finally:
    client.close()
```

## Контекстный менеджер

`B3Client` поддерживает протокол контекстного менеджера для автоматического управления ресурсами.

```python
with B3Client.from_token("https://api.example.com", "token") as client:
    participants = client.dataset("participants")
    # Работа с данными
    experts = (
        participants
        .filter(role="expert")
        .execute()
    )
# Соединение автоматически закрывается при выходе из блока
```

## Свойства

### transport

```python
@property
def transport(self) -> Transport
```

Возвращает транспорт для выполнения HTTP запросов. Создаётся лениво при первом обращении.

### b3platform

```python
@property
def b3platform(self) -> B3PlatformClient
```

Предоставляет доступ к операциям с удаленной Платформой Б3 для работы со схемами наборов данных. Создаётся лениво при первом обращении.

#### Методы b3platform

##### get_dataset

Загружает схему набора данных из Платформы Б3 и сохраняет её локально.

```python
def get_dataset(
    self,
    dataset_code: str,
    save_path: Optional[str] = None,
    overwrite: bool = False
) -> GetDatasetResult
```

**Параметры:**

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `dataset_code` | `str` | Код набора данных для загрузки | Обязательный |
| `save_path` | `Optional[str]` | Путь для сохранения схемы. Может быть:<br>- Путь к файлу (например, `"./schemas/orders.json"`)<br>- Путь к директории (например, `"./schemas/"`)<br>- `None` - автоматически сохранит в `./datasets/` | `None` (сохранение в `./datasets/`) |
| `overwrite` | `bool` | Перезаписать существующий файл | `False` |

**Возвращает:**

`GetDatasetResult` — объект с информацией о сохраненном файле.

**Исключения:**

| Исключение | Когда возникает |
|------------|-----------------|
| `ValidationError` | Невалидный dataset_code (пустой или содержит недопустимые символы) |
| `DatasetNotFoundError` | Набор данных не найден на платформе |
| `DatasetExistsError` | Файл существует и `overwrite=False` |
| `NetworkError` | Проблемы с сетевым соединением |

**Примеры:**

```python
# Загрузка схемы с автоматическим сохранением в ./datasets/
result = client.b3platform.get_dataset("orders")
print(f"Схема сохранена в: {result.saved_path}")
# Вывод: Схема сохранена в: ./datasets/orders_dataset.json

# Сохранение в конкретный файл
result = client.b3platform.get_dataset(
    "users",
    save_path="./schemas/custom_users.json"
)

# Сохранение в указанную директорию (имя файла генерируется автоматически)
result = client.b3platform.get_dataset(
    "products", 
    save_path="./my_schemas/"
)
# Файл будет сохранен как ./my_schemas/products_dataset.json

# Перезапись существующего файла
result = client.b3platform.get_dataset("products", overwrite=True)

# Обработка ошибок
try:
    result = client.b3platform.get_dataset("orders", save_path="./schemas/")
except DatasetNotFoundError:
    print("Набор данных не найден на платформе")
except DatasetExistsError:
    print("Файл уже существует. Используйте overwrite=True для перезаписи")
except ValidationError as e:
    print(f"Некорректный код набора данных: {e}")
```

##### list_datasets

Получает список всех доступных наборов данных в удаленном проекте Платформы Б3.

```python
def list_datasets(self) -> List[DatasetInfo]
```

**Возвращает:**

`List[DatasetInfo]` — список объектов с информацией о наборах данных.

**Исключения:**

| Исключение | Когда возникает |
|------------|-----------------|
| `NetworkError` | Проблемы с сетевым соединением |
| `ValidationError` | Ошибка при обработке ответа сервера |

**Примеры:**

```python
# Получение списка доступных наборов данных
datasets = client.b3platform.list_datasets()

for ds in datasets:
    print(f"{ds.code}: {ds.name}")
    # Вывод: orders: Заказы
    #        users: Пользователи
    #        products: Товары

# Проверка доступности набора данных перед загрузкой
available_codes = {ds.code for ds in client.b3platform.list_datasets()}
if "orders" in available_codes:
    client.b3platform.get_dataset("orders")
```

#### Два уровня B3Platform API

b3sdk предоставляет два уровня работы с Платформой Б3:

1. **Уровень клиента** (`client.b3platform`) - документирован здесь:
   - `list_datasets()` - просмотр всех доступных наборов данных
   - `get_dataset()` - загрузка схемы набора данных

2. **Уровень репозитория** (`dataset.b3platform`) - см. [DatasetRepository API](dataset.md):
   - `exists()` - проверка существования набора в платформе
   - `push()` - создание/обновление структуры в платформе
   - Другие методы для управления конкретным набором данных

#### Когда использовать b3platform

Свойство `client.b3platform` полезно в следующих случаях:

- **Синхронизация схем**: Когда нужно получить актуальную схему набора данных из платформы
- **Обнаружение наборов данных**: Для просмотра всех доступных наборов в удаленном проекте
- **Настройка нового окружения**: При развертывании приложения в новом окружении для получения необходимых схем
- **Интеграция с CI/CD**: Автоматическая загрузка схем в процессе сборки

**Пример рабочего процесса:**

```python
# 1. Просмотр доступных наборов данных
datasets = client.b3platform.list_datasets()
print(f"Доступно {len(datasets)} наборов данных")

# 2. Загрузка необходимых схем
for dataset_code in ["orders", "users", "products"]:
    try:
        result = client.b3platform.get_dataset(dataset_code)
        print(f"✓ {dataset_code}: загружен в {result.saved_path}")
    except Exception as e:
        print(f"✗ {dataset_code}: ошибка загрузки - {e}")

# 3. Работа с локальными схемами
orders = client.dataset("orders")  # Использует загруженную схему
```

## Полный пример использования

```python
from b3sdk import B3Client
from b3sdk.exceptions import (
    DatasetFieldValidationError,
    SchemaNotFoundError,
    ResourceNotFoundError
)

# Инициализация клиента
with B3Client.from_credentials(
        base_url="https://api.example.com",
        username="admin@example.com",
        password="secure-password"
) as client:
    # Проверка доступных датасетов
    schemas = client.discover_datasets()
    print(f"Доступно {len(schemas)} датасетов")

    try:
        # Получение репозитория (требуется схема в ./datasets/example_dataset_dataset.json)
        example_dataset = client.dataset("example_dataset")

        # Создание новой записи с автоматической валидацией
        new_record = example_dataset.create({
            "name": "Новый элемент",
            "type": "sample",  # Валидируется по enum из схемы
            "value": 100,  # Валидируется тип int
            "status": "active"
        })
        print(f"Создана запись с ID: {new_record['id']}")

        # Поиск активных записей
        active_records = (
            example_dataset
            .filter(
                type="sample",
                value__gte=50
            )
            .order_by("-value")
            .limit(10)
            .execute()
        )

        print(f"Найдено {len(active_records)} активных записей")

        # Обновление данных (частичная валидация)
        example_dataset.update(new_record['id'], {
            "value": 150
        })

    except SchemaNotFoundError as e:
        print(f"Схема не найдена: {e.dataset_code}")
        print("Создайте файл datasets/example_dataset_dataset.json")
        print("См. руководство: https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/api-reference/client.md")
    except DatasetFieldValidationError as e:
        print(f"Ошибка в поле '{e.field_name}': {e.message}")
    except ResourceNotFoundError as e:
        print(f"Запись не найдена: {e}")
```

## Имитационный режим для тестирования

b3sdk автоматически включает mock режим для тестовых URL, содержащих "test":

```python
# Имитационный режим включится автоматически
client = B3Client.from_token("https://api.test.example.com", "test-token")

# Явное управление режимом
client = B3Client.from_token(
    "https://api.production.com",
    "token",
    use_mock=True  # Принудительно включить имитационный режим
)
```

## Обработка ошибок

При работе с `B3Client` могут возникать следующие исключения:

| Исключение | Когда возникает |
|------------|-----------------|
| `ValueError` | При некорректных параметрах инициализации |
| `ConnectionError` | При проблемах с сетевым соединением |
| `TimeoutError` | При превышении таймаута запроса |
| `AuthenticationError` | При ошибках авторизации |
| `SchemaNotFoundError` | При попытке доступа к dataset без схемы |
| `SchemaDiscoveryError` | При проблемах обнаружения схем |
| `DatasetFieldValidationError` | При невалидных данных согласно схеме |

## См. также

- [Обнаружение наборов данных](../guides/dataset-discovery.md) — автоматическое обнаружение схем
- [DatasetRepository API](dataset.md) — CRUD операции с данными
- [Query API](query.md) — построение сложных запросов
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования

---

[← К оглавлению](../README.md) | [DatasetRepository API →](dataset.md)