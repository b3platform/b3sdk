# 🧪 Тесты B3SDK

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