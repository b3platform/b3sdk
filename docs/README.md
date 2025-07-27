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

📖 **[Полное руководство по быстрому старту →](getting-started/quickstart.md)**

Руководство включает:
- Установку и настройку
- Три способа авторизации (credentials, token, JWT)
- Работу с наборами данных
- Django-style API для фильтрации
- Примеры использования и обработку ошибок

## Системные требования

- Python 3.11 или выше
- Поддерживаемые ОС: Windows, Linux, macOS
- Архитектура: x86_64, ARM64

## Поддержка

Вопросы и предложения по документации направляйте через issue в репозитории проекта.