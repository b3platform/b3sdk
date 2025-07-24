# Документация b3sdk

**b3sdk** — Python библиотека для интеграции с Платформой Б3.

## Разделы документации

### Для принятия решений
- [**Обзор возможностей**](executive-summary.md) — презентация решения для руководителей и клиентов

### Начало работы
- [**Введение**](introduction.md) — возможности и преимущества библиотеки
- [**Быстрый старт**](getting-started/quickstart.md) — создание первой интеграции

### Руководства
- [**Обнаружение наборов данных**](guides/dataset-discovery.md) — автоматическая валидация схем
- [**Имитационный режим**](guides/mock-mode.md) — тестирование без сервера
- [**Решение проблем**](guides/troubleshooting.md) — диагностика типичных ошибок

### Справочник API
- [**B3Client**](api-reference/client.md) — основной класс для работы с API
- [**DatasetRepository**](api-reference/dataset.md) — операции с данными и Platform Dataset API
- [**Query API**](api-reference/query.md) — запросы в Django-стиле

### Развитие продукта
- [**Roadmap**](roadmap.md) — планы развития и текущие ограничения

## Быстрый старт

### Установка
```bash
pip install b3sdk
```

### Пример использования
```python
from b3sdk import B3Client

client = B3Client.from_token("https://api.example.com", "your-token")

# Получить список доступных наборов данных на платформе
datasets = client.b3platform.list_datasets()
print(f"Доступно {len(datasets)} наборов данных")

# Работа с конкретным набором данных
territories = client.dataset("territories")

# Убедиться, что набор данных существует в Платформе Б3
if not territories.b3platform.exists():
    result = territories.b3platform.push()
    print(result.message)

# Создать объект
city = territories.create({
    "name": "Москва",
    "type": "city",
    "population": 12500000
})
```

## Системные требования

- Python 3.11 или выше
- Поддерживаемые ОС: Windows, Linux, macOS
- Архитектура: x86_64, ARM64

## Поддержка

Вопросы и предложения по документации направляйте через issue в репозитории проекта.