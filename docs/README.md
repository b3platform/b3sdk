# Документация b3sdk

Добро пожаловать в документацию **b3sdk** — Python библиотеки для интеграции с Платформой BIG3.

## 📚 Разделы документации

### Начало работы
- [**Введение**](introduction.md) — обзор возможностей и преимуществ библиотеки
- [**Быстрый старт**](getting-started/quickstart.md) — создание первой интеграции за 10 минут

### Справочник API
- [**B3Client**](api-reference/client.md) — главный класс для работы с API платформы
- [**DatasetRepository**](api-reference/dataset.md) — CRUD операции с наборами данных
- [**Query API**](api-reference/query.md) — построение сложных запросов в Django-стиле

## 🚀 С чего начать?

Рекомендуемый порядок изучения документации:

1. Прочитайте [введение](introduction.md) для понимания основных возможностей библиотеки
2. Пройдите [быстрый старт](getting-started/quickstart.md) для создания первой интеграции
3. Изучите [справочник API](api-reference/client.md) для углублённой работы с библиотекой

## 💡 Быстрые ссылки

### Установка
```bash
pip install b3sdk
```

### Минимальный пример
```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token("https://api.example.com", "your-token-here")

# Работа с данными
territories = client.dataset("territories")
moscow = territories.get(123)
```

## 📋 Требования

- Python 3.11 или выше
- Библиотека requests

## 🤝 Обратная связь

Если у Вас возникли вопросы или предложения по улучшению документации, создайте issue в репозитории проекта.

---

*Версия документации: 1.0.0*