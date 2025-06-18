# 🧪 Тесты B3SDK

## 📍 Документация перемещена

Вся документация по тестированию теперь находится в:

→ **[wd/ai-context/testing/](../wd/ai-context/testing/)**

## ⚡ Быстрые ссылки

- **[Контекст для ИИ](../wd/ai-context/testing/README.md)** - оптимизированный контекст (< 50 строк)
- **[Полная документация](../wd/ai-context/testing/README-full.md)** - расширенная версия
- **[Техническое руководство](../wd/ai-context/testing/technical-guide.md)** - команды и отладка
- **[B3SDK паттерны](../wd/ai-context/testing/patterns.md)** - специфичные паттерны

## 📊 Структура тестов

```
tests/
├── unit/          # Модульные тесты
├── integration/   # Интеграционные тесты  
├── scenarios/     # Сценарные тесты
├── fixtures/      # Фабрики данных
└── datasets/      # JSON схемы для mock режима
```

## 🚀 Минимальный набор команд

```bash
# Unit тесты (быстро, mock режим)
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests -p "test_*.py" -t . -v

# Integration тесты (требуют .env)
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests/integration -p "itest_*.py" -t . -v

# Запуск конкретного интеграционного теста
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_001_credentials_auth -v
```

---

📚 **Полная документация**: [wd/ai-context/testing/](../wd/ai-context/testing/)