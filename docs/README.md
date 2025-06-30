# Документация b3sdk

Добро пожаловать в документацию **b3sdk** — Python библиотеки для интеграции с Платформой BIG3.

## 📚 Разделы документации

### Для руководителей
- [**Executive Summary**](executive-summary.md) — краткий обзор для руководства и презентаций клиентам

### Начало работы
- [**Введение**](introduction.md) — обзор возможностей и преимуществ библиотеки
- [**Быстрый старт**](getting-started/quickstart.md) — создание первой интеграции

### Руководства
- [**Dataset Discovery**](guides/dataset-discovery.md) — автоматическое обнаружение схем и валидация данных
- [**Mock режим**](guides/mock-mode.md) — тестирование без сервера
- [**Решение проблем**](guides/troubleshooting.md) — диагностика и устранение типичных ошибок

### Справочник API
- [**B3Client**](api-reference/client.md) — главный класс для работы с API платформы
- [**DatasetRepository**](api-reference/dataset.md) — CRUD операции с наборами данных
- [**Query API**](api-reference/query.md) — построение сложных запросов в Django-стиле

### Планы и развитие
- [**Roadmap**](roadmap.md) — планируемые функции и ограничения текущей версии

## 🚀 С чего начать?

Рекомендуемый порядок изучения документации:

1. Прочитайте [введение](introduction.md) для понимания основных возможностей библиотеки
2. Пройдите [быстрый старт](getting-started/quickstart.md) для создания первой интеграции
3. Изучите [Dataset Discovery](guides/dataset-discovery.md) для понимания автоматической валидации
4. Обратитесь к [справочнику API](api-reference/client.md) для углублённой работы с библиотекой
5. Ознакомьтесь с [планами развития](roadmap.md) для понимания ограничений и будущих возможностей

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

# Работа с данными (требуется схема в ./datasets/territories_dataset.json)
territories = client.dataset("territories")

# Создание записи с автоматической валидацией
city = territories.create({
    "name": "Москва",
    "type": "city",
    "population": 12500000
})
```

## 📋 Требования

- Python 3.11 или выше
- Библиотека requests

## 🤝 Обратная связь

Если у Вас возникли вопросы или предложения по улучшению документации, создайте issue в репозитории проекта.

---

*Версия документации: 1.0.0*