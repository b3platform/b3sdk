# b3sdk

**Python SDK для интеграции с Платформой Б3** — превращает сложное API в простой и понятный код.

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: Active](https://img.shields.io/badge/Status-Active-success.svg)](docs/roadmap.md)

## Установка

Библиотека доступна в корпоративном репозитории:

```bash
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

## Зачем B3SDK?

Работа с универсальным API Big3 напрямую требует глубокого понимания его специфики. B3SDK решает эту проблему:

| Без B3SDK | С B3SDK |
|-----------|---------|
| Изучение документации API — дни | Начало работы — минуты |
| Ручное формирование URL и параметров | Django-style API |
| Самостоятельная обработка ошибок | Автоматическая валидация |
| Отладка методом проб и ошибок | Понятные сообщения об ошибках |

### Пример использования

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com", 
    "password"
)

# Работа с данными через Django-style API
participants = client.dataset("participants")
companies = participants.filter(
    is_active=True,
    ownership_mode="ООО"
).order_by("-registration_date").limit(10)

for company in companies:
    print(f"{company.name}: ИНН {company.inn}")
```

## Основные возможности

- **Django-style API** — знакомый синтаксис с поддержкой [19 Django lookups](docs/api-reference/query.md#field-lookups)
- **Автоматическая валидация** — проверка данных перед отправкой
- **Умная авторизация** — поддержка токенов, JWT и credentials
- **Имитационный режим** — разработка без подключения к серверу
- **F-выражения** — динамические запросы как `F("views") > F("likes")`
- **Массовые операции** — эффективная работа с большими объемами данных

## Документация

- 🚀 **[Быстрый старт](docs/getting-started/quickstart.md)** — первая интеграция за 5 минут
- 📊 **[Для руководителей](docs/executive-summary.md)** — презентация возможностей и выгод
- 🛠️ **[Для разработчиков](docs/README.md)** — техническая документация и примеры
- 🔍 **[Решение проблем](docs/guides/troubleshooting.md)** — диагностика типичных ошибок

## Требования

- Python 3.9+
- requests ≥ 2.25.0

## Поддержка

- 💬 **Контакты**: Нестеренко Михаил Васильевич — [@nesterenko_m_v](https://t.me/nesterenko_m_v)
- 🔧 **[Roadmap](docs/roadmap.md)** — текущие ограничения и планы развития

## Лицензия

MIT License — используйте свободно в своих проектах.

