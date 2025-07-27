# Примеры инициализации B3Client

Все способы создания экземпляра клиента для подключения к Платформе BIG3.

## Способ 1: С готовым токеном

```python
from b3sdk import B3Client

client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token-here"
)
```

**Когда использовать**: У вас уже есть готовый токен авторизации.

## Способ 2: С логином и паролем

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="your-password"
)
```

**Когда использовать**: У вас есть логин и пароль пользователя. Клиент автоматически получит токен.

## Способ 3: С JWT для сквозной авторизации

```python
from b3sdk import B3Client

jwt_payload = {
    "user": {"esiaId": "123", "email": "user@example.com"},
    "roles": ["admin"],
    "org": {"inn": "123456789"}
}

client = B3Client.from_jwt(
    base_url="https://api.example.com",
    jwt_payload=jwt_payload,
    private_key=private_key_content
)
```

**Когда использовать**: Для интеграций с внешними системами авторизации или microservice архитектуры.

## Дополнительные параметры

Все методы поддерживают дополнительные параметры:

```python
client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token",
    timeout=60,  # Таймаут запросов в секундах
    use_mock=False,  # Использовать mock режим
    verify_ssl=True  # Проверка SSL сертификатов (по умолчанию True)
)
```

### Работа с SSL сертификатами

Если вы сталкиваетесь с проблемами SSL сертификатов (часто на Windows или с тестовыми серверами):

```python
# Временное отключение проверки SSL для тестирования
client = B3Client.from_credentials(
    base_url="https://test-server.local",
    username="test@example.com",
    password="password",
    use_mock=False,  # Отключить mock режим для реальных запросов
    verify_ssl=False  # ⚠️ Только для разработки!
)

# Для production всегда используйте verify_ssl=True (по умолчанию)
client = B3Client.from_token(
    base_url="https://api.production.com",
    token="production-token"
    # verify_ssl=True по умолчанию
)
```

> **Безопасность**: Параметр `verify_ssl=False` отключает важную проверку безопасности. Используйте его только для локальной разработки или тестовых серверов с самоподписанными сертификатами.

## Контекстный менеджер

Для автоматического закрытия соединений:

```python
with B3Client.from_token("https://api.example.com", "token") as client:
    participants = client.dataset("participants")
    experts = participants.filter(role="expert").execute()
    # Соединение автоматически закроется при выходе из блока
```