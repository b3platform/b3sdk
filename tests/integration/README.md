# Интеграционные тесты B3SDK

## Обзор

Интеграционные тесты проверяют работу B3SDK с реальным API. Они требуют:
- Доступа к сети
- Валидных учетных данных
- Работающего тестового сервера
- Схем datasets в директории `./datasets/`

## Структура папки

```
tests/integration/
├── __init__.py                              # Инициализация пакета
├── README.md                                # Эта документация
├── INTEGRATION_TESTS_REVIEW.md              # Отчет по рефакторингу
├── .env.example                             # Пример конфигурации
├── base_test_classes.py                     # Базовые классы для тестов
├── test_auth_integration.py                 # Тесты авторизации (24 теста)
├── test_auth_comprehensive.py               # Комплексные тесты авторизации (19 тестов)
├── test_data_integration.py                 # Тесты работы с данными (27 тестов)
├── test_dataset_discovery_integration.py    # Тесты обнаружения datasets (19 тестов)
├── test_e2e_workflows.py                    # End-to-end тесты (20 тестов)
├── test_edge_cases_comprehensive.py         # Тесты граничных случаев (13 тестов)
├── test_infrastructure.py                   # Инфраструктурные компоненты
├── test_performance_stress_comprehensive.py # Тесты производительности (13 тестов)
├── test_waste_sites_integration.py          # Тесты waste sites (19 тестов)
├── test_data_factory.py                     # Фабрика тестовых данных
├── test_helpers.py                          # Вспомогательные функции
└── utils.py                                 # Утилиты (legacy)
```

## Конфигурация

### Переменные окружения

```bash
# URL тестового сервера
export B3_TEST_URL="https://app.test.oc.big3.ru"

# Учетные данные
export B3_TEST_USERNAME="admin"
export B3_TEST_PASSWORD="yt45dEkQ"

# JWT приватный ключ (опционально)
export B3_TEST_JWT_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----..."

# Пропуск интеграционных тестов
export SKIP_INTEGRATION_TESTS="false"

# Дополнительные настройки
export B3_TEST_TIMEOUT="30.0"
export B3_TEST_API_VERSION="v1"
```

### Файл .env (рекомендуется)

Скопируйте `.env.example` в `.env` и заполните значения:

```bash
cp tests/integration/.env.example tests/integration/.env
```

**Важно**: `.env` уже добавлен в `.gitignore`!

## Запуск тестов

### Быстрый старт

```bash
# Запуск всех интеграционных тестов
/big3envs/b3sdk_env/bin/python -m unittest discover tests/integration -v

# Запуск конкретного модуля
/big3envs/b3sdk_env/bin/python -m unittest tests.integration.test_auth_integration -v

# Запуск конкретного теста
/big3envs/b3sdk_env/bin/python -m unittest tests.integration.test_auth_integration.TestCredentialsAuthentication.test_valid_credentials_create_client_successfully -v
```

### Рекомендуемый подход (по модулям)

Из-за большого количества тестов (~154) рекомендуется запускать их по модулям:

```bash
# 1. Тесты авторизации (быстрые, стабильные)
/big3envs/b3sdk_env/bin/python -m unittest tests.integration.test_auth_integration -v

# 2. Тесты waste sites (требуют схемы)
/big3envs/b3sdk_env/bin/python -m unittest tests.integration.test_waste_sites_integration -v

# 3. E2E тесты (комплексные сценарии)
/big3envs/b3sdk_env/bin/python -m unittest tests.integration.test_e2e_workflows -v
```

## Статус тестов

| Модуль | Количество | Статус | Примечание |
|--------|------------|--------|------------|
| test_auth_integration.py | 24 | ✅ Работает | Базовая авторизация |
| test_waste_sites_integration.py | 19 | ✅ Работает | Требует схему waste_sites |
| test_e2e_workflows.py | 20 | ✅ Работает | End-to-end сценарии |
| test_auth_comprehensive.py | 19 | ✅ Работает | Расширенная авторизация |
| test_data_integration.py | 27 | ⚠️ Частично | Неверные endpoints |
| test_dataset_discovery_integration.py | 19 | ⚠️ Требует схемы | SchemaNotFoundError |
| test_edge_cases_comprehensive.py | 13 | ⚠️ Требует схемы | Граничные случаи |
| test_performance_stress_comprehensive.py | 13 | ⚠️ Требует схемы | Нагрузочные тесты |
| **ИТОГО** | **~154** | **~70% готовы** | |

## Известные проблемы

### 1. Несуществующие endpoints
- Тесты используют `/api/datasets/` который возвращает 404
- Правильный формат: `/api/wf__<model>__<dataset>/`
- Пример: `/api/wf__waste_site__waste_site/`

### 2. Отсутствующие схемы
- Многие тесты требуют схемы datasets
- Схемы должны быть в `./datasets/` или `~/datasets/`
- Критично для: `wf__waste_site__waste_site`

### 3. ResourceWarning
- Незакрытые SSL соединения
- Не влияет на функциональность
- Планируется исправление в базовых классах

## Базовые классы

### BaseIntegrationTestCase
Основной базовый класс для всех интеграционных тестов:

```python
from tests.integration.base_test_classes import BaseIntegrationTestCase

class MyIntegrationTest(BaseIntegrationTestCase):
    def test_something(self):
        # Доступ к конфигурации через self.test_config
        url = self.test_config['B3_TEST_URL']
        username = self.test_config['B3_TEST_USERNAME']
```

### Специализированные классы
- `AuthTestCase` - для тестов авторизации
- `DataTestCase` - для тестов работы с данными
- `QueryTestCase` - для тестов Query API
- `EdgeCaseTestCase` - для граничных случаев
- `PerformanceTestCase` - для тестов производительности

## Фабрики и хелперы

### TestDataFactory
Создание тестовых данных:

```python
from tests.integration.test_data_factory import TestDataFactory, DatasetType

factory = TestDataFactory()
users = factory.create_sample_data(DatasetType.USERS, count=5)
```

### Assertion helpers
```python
from tests.integration.test_helpers import (
    assert_api_call_succeeds,
    assert_validation_error,
    assert_not_found_error,
    assert_data_structure_valid
)
```

## Рекомендации по написанию тестов

### DO:
- ✅ Используйте AAA паттерн (Arrange-Act-Assert)
- ✅ Один тест = одна проверка
- ✅ Изолируйте тесты друг от друга
- ✅ Используйте assertions вместо print
- ✅ Закрывайте ресурсы в tearDown

### DON'T:
- ❌ Не используйте time.sleep() - используйте mock
- ❌ Не подавляйте исключения без необходимости
- ❌ Не создавайте тесты > 30 строк
- ❌ Не полагайтесь на порядок выполнения
- ❌ Не коммитьте credentials

## CI/CD интеграция

Для автоматизации запуска тестов можно использовать:
- Cron задачи на сервере
- GitLab CI/CD
- Jenkins
- Другие системы непрерывной интеграции

### Пример cron задачи

```bash
# Ежедневный запуск в 2:00
0 2 * * * cd /path/to/b3sdk && /big3envs/b3sdk_env/bin/python -m unittest discover tests/integration -v >> /var/log/b3sdk-tests.log 2>&1
```

## Отладка

### SSL сертификаты
Если возникают проблемы с самоподписанными сертификатами:

```python
# В тестовом окружении допустимо:
import ssl
ssl._create_default_https_context = ssl._create_unverified_context
```

### Включение debug логов
```python
import logging
logging.basicConfig(level=logging.DEBUG)
logging.getLogger('b3sdk.transport').setLevel(logging.DEBUG)
```

### Проверка доступности
```bash
# Проверка сервера
curl -I https://app.test.oc.big3.ru

# Проверка авторизации
curl -X POST https://app.test.oc.big3.ru/api/token-auth/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"yt45dEkQ"}'
```

## Метрики производительности

### Целевые показатели
- Авторизация: < 3 секунды
- Кэшированный токен: < 0.001 секунды
- API запрос: < 2 секунды
- Параллельные запросы: < 5 секунд для 10 запросов

## Дополнительная документация

- [Отчет по рефакторингу](отчёты/INTEGRATION_TESTS_REVIEW.md) - детальный анализ состояния тестов
- [Архитектура тестов](./base_test_classes.py) - описание базовых классов
- [API документация](../../docs/api-reference/) - справочник по API

## Контакты

При возникновении вопросов:
- Создайте issue в репозитории
- Изучите файл INTEGRATION_TESTS_REVIEW.md
- Проверьте логи с включенным DEBUG режимом