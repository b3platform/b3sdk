# b3sdk

**Python SDK для интеграции с платформой Big3** — превращает сложное API в простой и понятный код.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Установка

```bash
pip install b3sdk
```

## Быстрый старт

```python
from b3sdk import B3Client

# Простая инициализация
client = B3Client.from_token("https://api.big3.ru", "your-token")

# Работа с данными через Django-style API
territories = client.dataset("territories")

# Находим города-миллионники и сортируем по населению
cities = territories.filter(
    type="city",
    population__gte=1_000_000
).order_by("-population").limit(10)

for city in cities:
    print(f"{city.name}: {city.population:,} жителей")
```

Вот и всё! B3SDK автоматически обработает аутентификацию, валидацию данных и пагинацию.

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

- **Django-style API** — знакомый синтаксис с поддержкой 19 Django-style lookups
- **Автоматическая валидация** — проверка данных перед отправкой
- **Умная авторизация** — поддержка токенов, JWT и credentials
- **Имитационный режим** — разработка без подключения к серверу
- **F-выражения** — динамические запросы как `F("views") > F("likes")`
- **Массовые операции** — эффективная работа с большими объемами данных

## Документация

📊 **[Презентация возможностей](docs/executive-summary.md)** — обзор для руководителей и архитекторов

📚 **[Техническая документация](docs/README.md)** — руководства, примеры и справочник API

## Требования

- Python 3.11+
- requests ≥ 2.25.0

## Поддержка

- 🐛 [Сообщить об ошибке](https://github.com/big3/b3sdk/issues)
- 💬 [Обсуждения](https://github.com/big3/b3sdk/discussions)
- 📧 [Связаться с командой](mailto:support@big3.ru)

## Лицензия

MIT License — используйте свободно в своих проектах.

