# Документация b3sdk

**b3sdk** — Python библиотека для интеграции с Платформой Б3.

## Часто используемые возможности

- **Фильтрация данных** → [Django lookups в Query API](api-reference/query.md#field-lookups)
- **Авторизация** → [Методы подключения B3Client](api-reference/client.md#методы-инициализации)
- **Работа с данными** → [CRUD операции](api-reference/dataset.md#основные-операции)
- **Первые шаги** → [Быстрый старт](getting-started/quickstart.md)

## Разделы документации

### Для принятия решений
- [**Обзор возможностей**](executive-summary.md) — презентация решения для руководителей и клиентов

### Начало работы
- [**Введение**](introduction.md) — возможности и преимущества библиотеки
- [**Быстрый старт**](getting-started/quickstart.md) — создание первой интеграции

### Руководства
- [**Обнаружение наборов данных**](guides/dataset-discovery.md) — автоматическая валидация схем и готовые наборы данных
- [**Создание пользовательских наборов данных**](guides/creating-custom-datasets.md) — быстрое создание схем с помощью ИИ
- [**Имитационный режим**](guides/mock-mode.md) — тестирование без сервера
- [**Решение проблем**](guides/troubleshooting.md) — диагностика типичных ошибок

### Справочник API
- [**B3Client**](api-reference/client.md) — основной класс для работы с API
  - Методы авторизации (credentials, token, JWT)
  - Управление соединением и настройками
  - B3Platform API для работы с платформой
- [**DatasetRepository**](api-reference/dataset.md) — операции с данными и Platform Dataset API
  - CRUD операции (create, read, update, delete)
  - Пакетные операции (create_many, update_many)
  - Интеграция с платформой через dataset.b3platform
- [**Query API**](api-reference/query.md) — запросы в Django-стиле
  - Фильтрация данных: 19 Django lookups (exact, contains, gt, in и др.)
  - F-выражения для сложных условий
  - Методы запросов: filter(), exclude(), order_by(), only()

### Развитие продукта
- [**Roadmap**](roadmap.md) — планы развития и текущие ограничения

## Быстрый старт

### Установка

Библиотека доступна в корпоративном репозитории Nexus:

```bash
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

Для добавления в `requirements.txt`:
```txt
--extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
b3sdk
```

### Пример использования
```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    "https://api.example.com",
    "user@example.com",
    "your-password",
    use_mock=True  # Для примеров в документации
)

# 1. Обзор доступных наборов данных (уровень клиента)
datasets = client.b3platform.list_datasets()
print(f"Доступно {len(datasets)} наборов данных")

# 2. Получение репозитория для работы с конкретным набором
example_dataset = client.dataset("example_dataset")  # требуется локальная схема

# 3. Проверка и создание структуры в БД платформы (уровень репозитория)
if not example_dataset.b3platform.exists():
    result = example_dataset.b3platform.push()
    print(result.message)

# 4. Работа с данными
record = example_dataset.create({
    "name": "Пример записи",
    "type": "sample",
    "value": 100
})

# 5. Фильтрация (поддерживается 19 Django lookups)
filtered = (
    example_dataset
    .filter(
        type="sample",
        value__gte=50  # value больше или равно 50
    )
    .execute()
)
```

> **Примечание**: b3sdk предоставляет два уровня B3Platform API:
> - `client.b3platform` - для обзора и загрузки схем
> - `dataset.b3platform` - для управления конкретным набором данных
>
> Подробнее см. [B3Client API Reference](api-reference/client.md#b3platform)

## Системные требования

- Python 3.11 или выше
- Поддерживаемые ОС: Windows, Linux, macOS
- Архитектура: x86_64, ARM64

## Поддержка

Вопросы и предложения по документации направляйте через issue в репозитории проекта.