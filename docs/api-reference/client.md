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
| `use_mock` | `Optional[bool]` | Режим работы транспорта | `None` |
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
# Схема должна быть в ./datasets/territories_dataset.json
territories = client.dataset("territories")

# Если схема не найдена
try:
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема для датасета '{e.dataset_code}' не найдена")
```

> **Важно**: С версии 2.0 схема датасета обязательна. Создайте файл `datasets/<dataset_code>_dataset.json` с описанием структуры.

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
    # Вывод: territories: Территории

# Проверить доступность датасета
if "territories" in client.discover_datasets():
    territories = client.dataset("territories")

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
    territories = client.dataset("territories")
    data = territories.all().execute()
finally:
    client.close()
```

## Контекстный менеджер

`B3Client` поддерживает протокол контекстного менеджера для автоматического управления ресурсами.

```python
with B3Client.from_token("https://api.example.com", "token") as client:
    territories = client.dataset("territories")
    # Работа с данными
    cities = territories.filter(type="city").execute()
# Соединение автоматически закрывается при выходе из блока
```

## Свойства

### transport

```python
@property
def transport(self) -> Transport
```

Возвращает транспорт для выполнения HTTP запросов. Создаётся лениво при первом обращении.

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
        # Получение репозитория (требуется схема в ./datasets/territories_dataset.json)
        territories = client.dataset("territories")

        # Создание новой записи с автоматической валидацией
        new_city = territories.create({
            "name": "Инновационный",
            "type": "city",  # Валидируется по enum из схемы
            "population": 50000,  # Валидируется тип int
            "region": "Центральный"
        })
        print(f"Создан город с ID: {new_city['id']}")

        # Поиск городов
        big_cities = territories.filter(
            type="city",
            population__gte=1000000
        ).order_by("-population").limit(10).execute()

        print(f"Найдено {len(big_cities)} городов-миллионников")

        # Обновление данных (частичная валидация)
        territories.update(new_city['id'], {
            "population": 55000
        })

    except SchemaNotFoundError as e:
        print(f"Схема не найдена: {e.dataset_code}")
        print("Создайте файл datasets/territories_dataset.json")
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