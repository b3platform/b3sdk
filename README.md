# b3sdk

**Python SDK для интеграции с Платформой Б3** — превращает сложное API в простой и понятный код.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: Active](https://img.shields.io/badge/Status-Active-success.svg)](docs/roadmap.md)

## Установка

Библиотека доступна в корпоративном репозитории:

```bash
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

## Быстрый старт

```python
from b3sdk import B3Client

# Простая инициализация
client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com", 
    "password"
)

# Работа с данными через Django-style API
territories = client.dataset("territories")

# Используем Django lookups для фильтрации (поддерживается 19 операторов)
cities = territories.filter(
    type="city",
    population__gte=1_000_000,  # больше или равно
    name__icontains="град"      # содержит текст (без учета регистра)
).order_by("-population").limit(10)

for city in cities:
    print(f"{city.name}: {city.population:,} жителей")
```

Вот и всё! B3SDK автоматически обработает аутентификацию, валидацию данных и пагинацию.

### 🧪 Попробуйте прямо сейчас

```python
# Используйте mock режим для тестирования без сервера
client = B3Client.from_credentials(
    "https://api.example.com",
    "test@example.com", 
    "password",
    use_mock=True  # 👈 включает имитационный режим
)
```

📖 **[Полное руководство по быстрому старту →](docs/getting-started/quickstart.md)**

## Зачем B3SDK?

Работа с универсальным API Big3 напрямую требует глубокого понимания его специфики. B3SDK решает эту проблему:

| Без B3SDK | С B3SDK |
|-----------|---------|
| Изучение документации API — дни | Начало работы — минуты |
| Ручное формирование URL и параметров | Django-style API |
| Самостоятельная обработка ошибок | Автоматическая валидация |
| Отладка методом проб и ошибок | Понятные сообщения об ошибках |

## Основные возможности

- **Django-style API** — знакомый синтаксис с поддержкой [19 Django lookups](docs/api-reference/query.md#field-lookups)
- **Автоматическая валидация** — проверка данных перед отправкой
- **Умная авторизация** — поддержка токенов, JWT и credentials
- **Имитационный режим** — разработка без подключения к серверу
- **F-выражения** — динамические запросы как `F("views") > F("likes")`
- **Массовые операции** — эффективная работа с большими объемами данных

## Документация

### 🚀 Быстрый доступ
- [**Часто используемые возможности**](docs/README.md#часто-используемые-возможности) — фильтрация, авторизация, CRUD
- [**Быстрый старт**](docs/getting-started/quickstart.md) — первая интеграция за 5 минут
- [**Справочник API**](docs/README.md#справочник-api) — подробная документация всех методов

### 📚 Для разных задач
- 📊 **[Для руководителей](docs/executive-summary.md)** — презентация возможностей и выгод
- 🛠️ **[Для разработчиков](docs/README.md)** — техническая документация и примеры
- 🔍 **[Решение проблем](docs/guides/troubleshooting.md)** — диагностика типичных ошибок

## Требования

- Python 3.11+
- requests ≥ 2.25.0

## Поддержка

Вопросы и предложения направляйте Нестеренко Михаилу Васильевичу через Телеграм: [@nesterenko_m_v](https://t.me/nesterenko_m_v)

- 📖 [Документация проекта](docs/README.md)
- 🔧 [Текущие ограничения и планы](docs/roadmap.md)

## Лицензия

MIT License — используйте свободно в своих проектах.

