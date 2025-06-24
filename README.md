# b3sdk

Python SDK для интеграции с Платформой BIG3.

## Установка

```bash
pip install b3sdk
```

## Быстрый старт

### 1. Конфигурация (опционально)

Создайте файл `.env` для настройки путей поиска схем:

```bash
# Включить тестовые схемы для разработки
B3SDK_DATASET_PATHS=./datasets:./tests/datasets
```

### 2. Создайте схему датасета

**datasets/territories_dataset.json**
```json
{
  "model": "territories",
  "datasets": [{
    "code": "territories",
    "name": "Территории",
    "attributes": [
      {"code": "name", "name": "Название", "type": "text", "required": true},
      {"code": "type", "name": "Тип", "type": "enum", 
       "enum_values": ["city", "town", "village"], "required": true},
      {"code": "population", "name": "Население", "type": "int", "required": true}
    ]
  }]
}
```

### 3. Используйте SDK с автоматической валидацией

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token("https://api.example.com", "your-token-here")

# SDK автоматически загружает схему и валидирует данные
territories = client.dataset("territories")

# Создание записи с валидацией
territory = territories.create({
    "name": "Москва",
    "type": "city",  # Проверяется по enum
    "population": 12500000  # Проверяется тип
})

# Фильтрация с Fluent Query API
cities = territories.filter(
    type="city",
    population__gte=1000000
).execute()

# Массовое обновление объектов
updated_count = territories.filter(
    status="draft"
).update(
    status="published",
    published_at="2024-06-24"
)
print(f"Обновлено записей: {updated_count}")
```

## Основные возможности

- 🚀 Простая инициализация с различными методами авторизации
- 📋 Автоматическое обнаружение схем датасетов (Dataset Discovery)
- ✅ Валидация данных перед отправкой на сервер
- 🔍 Fluent Query API с Django-friendly синтаксисом (18 lookups)
- 📦 CRUD операции для всех datasets
- 🛡️ Автоматическая обработка ошибок и авторизации
- 🧪 Mock режим для тестирования

## Документация

Полная документация доступна в папке [docs/](docs/README.md):

- [Введение](docs/introduction.md) — обзор возможностей и преимуществ
- [Быстрый старт](docs/getting-started/quickstart.md) — создание первой интеграции
- [Dataset Discovery](docs/guides/dataset-discovery.md) — автоматическое обнаружение схем
- [API Reference](docs/api-reference/client.md) — полный справочник

## Требования

- Python 3.11+
- requests

## Лицензия

MIT

