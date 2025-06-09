# b3sdk

Python SDK для интеграции с Платформой BIG3.

## Установка

```bash
pip install b3sdk
```

## Быстрый старт

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token("https://api.example.com", "your-token-here")

# Работа с данными
territories = client.dataset("territories")

# Получение записи
territory = territories.get(123)

# Фильтрация с Django-style lookups
cities = territories.filter(
    type="city",
    population__gte=1000000
).execute()
```

## Основные возможности

- 🚀 Простая инициализация с различными методами авторизации
- 🔍 Django-совместимый Query API с поддержкой 18 lookups
- 📦 CRUD операции для всех datasets
- 🛡️ Автоматическая обработка ошибок и авторизации
- 🧪 Mock режим для тестирования

## Документация

Полная документация доступна в папке [docs/](docs/README.md):

- [Введение](docs/introduction.md) — обзор возможностей и преимуществ
- [Быстрый старт](docs/getting-started/quickstart.md) — создание первой интеграции
- [API Reference](docs/api-reference/client.md) — полный справочник

## Требования

- Python 3.11+
- requests

## Лицензия

MIT

