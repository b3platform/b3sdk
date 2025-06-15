# 🧪 Тесты B3SDK

## 📍 Документация перемещена

Вся документация по тестированию теперь находится в:

→ **[wd/ai-context/tests/](../wd/ai-context/tests/)**

## ⚡ Быстрые ссылки

- **[Быстрый старт для ИИ](../wd/ai-context/tests/ai-quick-start.md)** - начни здесь
- **[Справочник команд](../wd/ai-context/tests/commands-reference.md)** - все команды
- **[Решение проблем](../wd/ai-context/tests/troubleshooting.md)** - если что-то сломалось
- **[Обзор для человека](../wd/ai-context/tests/human-overview.md)** - управление ИИ

## 📊 Структура тестов

```
tests/
├── unit/          # Модульные тесты (~96 тестов)
├── integration/   # Интеграционные тесты (~154 теста)  
├── scenarios/     # Сценарные тесты
├── fixtures/      # Фабрики данных
└── datasets/      # JSON схемы для mock режима
```

## 🚀 Минимальный набор команд

```bash
# Unit тесты (быстро, mock режим)
/big3envs/b3sdk_env/bin/python -m unittest discover -s tests -p "test_*.py" -t . -v

# Integration тесты (требуют .env)
/big3envs/b3sdk_env/bin/python -m unittest discover -s tests/integration -p "itest_*.py" -t . -v
```

---

📚 **Полная документация**: [wd/ai-context/tests/](../wd/ai-context/tests/)