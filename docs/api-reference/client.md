# B3Client API Reference

`B3Client` — главный класс для работы с API Платформы BIG3. Предоставляет единую точку входа для всех операций с платформой.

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
| `base_url` | `str` | Базовый URL API платформы | Обязательный |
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
| `**kwargs` | | Дополнительные параметры для B3Client | |

#### Пример

```python
client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-bearer-token-here"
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
| `**kwargs` | | Дополнительные параметры для B3Client | |

#### Пример

```python
client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="secure-password",
    timeout=60.0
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
```

## Методы экземпляра

### dataset

Получение репозитория для работы с указанным dataset.

```python
def dataset(
    self,
    dataset_code: str,
    model_name: Optional[str] = None
) -> DatasetRepository
```

#### Параметры

| Параметр | Тип | Описание | По умолчанию |
|----------|-----|----------|--------------|
| `dataset_code` | `str` | Код dataset без префикса wf__ | Обязательный |
| `model_name` | `Optional[str]` | Имя модели (если отличается от dataset_code) | `None` |

#### Возвращает

`DatasetRepository` — объект для выполнения CRUD операций с dataset.

#### Примеры

```python
# Простое использование
territories = client.dataset("territories")

# С указанием model_name
waste_sites = client.dataset("waste_site", model_name="waste_site")
# Результирующий URL: /api/wf__waste_site__waste_site/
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
from b3sdk.types.exceptions import ValidationError, NotFoundError

# Инициализация клиента
with B3Client.from_credentials(
    base_url="https://api.example.com",
    username="admin@example.com",
    password="secure-password"
) as client:
    
    # Получение репозитория
    territories = client.dataset("territories")
    
    try:
        # Создание новой записи
        new_city = territories.create({
            "name": "Инновационный",
            "type": "city",
            "population": 50000,
            "federal_district": "ЦФО"
        })
        print(f"Создан город с ID: {new_city['id']}")
        
        # Поиск городов
        big_cities = territories.filter(
            type="city",
            population__gte=1000000
        ).order_by("-population").limit(10).execute()
        
        print(f"Найдено {len(big_cities)} городов-миллионников")
        
        # Обновление данных
        territories.update(new_city['id'], {
            "population": 55000,
            "has_metro": False
        })
        
    except ValidationError as e:
        print(f"Ошибка валидации: {e.validation_errors}")
    except NotFoundError as e:
        print(f"Запись не найдена: {e}")
```

## Mock режим для тестирования

b3sdk автоматически включает mock режим для тестовых URL, содержащих "test":

```python
# Mock режим включится автоматически
client = B3Client.from_token("https://api.test.example.com", "test-token")

# Явное управление режимом
client = B3Client.from_token(
    "https://api.production.com",
    "token",
    use_mock=True  # Принудительно включить mock режим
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

## См. также

- [DatasetRepository API](dataset.md) — CRUD операции с данными
- [Query API](query.md) — построение сложных запросов
- [Быстрый старт](../getting-started/quickstart.md) — примеры использования

---

[← К оглавлению](../README.md) | [DatasetRepository API →](dataset.md)