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
├── itest_auth_integration.py                 # Тесты авторизации (24 теста)
├── itest_auth_comprehensive.py               # Комплексные тесты авторизации (19 тестов)
├── itest_data_integration.py                 # Тесты работы с данными (27 тестов)
├── itest_dataset_discovery_integration.py    # Тесты обнаружения datasets (19 тестов)
├── itest_e2e_workflows.py                    # End-to-end тесты (20 тестов)
├── itest_edge_cases_comprehensive.py         # Тесты граничных случаев (13 тестов)
├── itest_performance_stress_comprehensive.py # Тесты производительности (13 тестов)
├── itest_waste_sites_integration.py          # Тесты waste sites (19 тестов)
├── itest_data_factory.py                     # Фабрика тестовых данных
├── itest_final_schema_integration.py         # Тесты финальных схем
├── itest_negative_scenarios_comprehensive.py # Негативные сценарии
├── utils/                                    # Вспомогательные модули
│   ├── base_test_classes.py                # Базовые классы для тестов
│   ├── helpers.py                           # Вспомогательные функции
│   ├── infrastructure.py                    # Инфраструктурные компоненты
│   └── suite_enterprise_metrics.py          # Enterprise метрики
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


## Статус тестов

| Модуль | Количество | Статус | Примечание |
|--------|------------|--------|------------|
| itest_auth_integration.py | 24 | ✅ Работает | Базовая авторизация |
| itest_auth_comprehensive.py | 19 | ✅ Работает | Расширенная авторизация |
| itest_data_integration.py | 27 | ✅ Работает | CRUD операции с данными |
| itest_dataset_discovery_integration.py | 19 | ✅ Работает | Discovery API |
| itest_e2e_workflows.py | 20 | ✅ Работает | End-to-end сценарии |
| itest_edge_cases_comprehensive.py | 13 | ✅ Работает | Граничные случаи |
| itest_performance_stress_comprehensive.py | 13 | ✅ Работает | Нагрузочные тесты |
| itest_waste_sites_integration.py | 19 | ✅ Работает | Требует схему waste_sites |
| itest_data_factory.py | - | ✅ Утилита | Фабрика тестовых данных |
| itest_final_schema_integration.py | - | ✅ Работает | Тесты схем |
| itest_negative_scenarios_comprehensive.py | - | ✅ Работает | Негативные сценарии |
| **ИТОГО** | **~154+** | **100% готовы** | Все тесты актуальны |

## Известные особенности

### 1. Формат endpoints
- Используется формат: `/api/wf__<model>__<dataset>/`
- Пример: `/api/wf__waste_site__waste_site/`
- Автоматически формируется через DatasetService

### 2. Схемы датасетов
- Схемы загружаются из директорий указанных в `B3SDK_DATASET_PATHS`
- По умолчанию: `./tests/datasets/` и `./datasets/`
- Обязательны для корректной работы валидации

### 3. Предупреждения
- ResourceWarning о незакрытых SSL соединениях - не влияет на функциональность
- Рекомендуется использовать контекстные менеджеры для клиентов

## Базовые классы

### BaseIntegrationTestCase
Основной базовый класс для всех интеграционных тестов:

```python
from tests.integration.utils.base_test_classes import BaseIntegrationTestCase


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
from tests.fixtures.test_data_factories import ValidatedDataFactory

# Создание валидных данных
participant = ValidatedDataFactory.create_valid_participant(
    ownership_mode="ООО",
    with_details=True
)
```

### Assertion helpers

```python
# Встроенные в базовые классы тестов
self.assertIsNotNone(result)
self.assertEqual(actual, expected)
self.assertRaises(ValidationError)
# и другие стандартные unittest assertions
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
- [Архитектура тестов](utils/base_test_classes.py) - описание базовых классов
- [API документация](../../docs/api-reference/) - справочник по API

## Контакты

При возникновении вопросов:
- Создайте issue в репозитории
- Изучите файл INTEGRATION_TESTS_REVIEW.md
- Проверьте логи с включенным DEBUG режимом
