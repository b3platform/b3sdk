# Интеграционные тесты B3SDK

Эта папка содержит интеграционные тесты, которые работают с реальными API endpoints и требуют внешних зависимостей.

## Требования

1. **Переменные окружения** в файле `.env`:
   ```
   B3_BASE_URL=https://app.test.oc.big3.ru
   B3_USERNAME=admin
   B3_PASSWORD=<password>
   ```

2. **Доступность тестового сервера** - тесты проверяют доступность перед запуском

3. **Сетевое подключение** - тесты выполняют реальные HTTP запросы

## Структура тестов

### UC-001: Авторизация по логину и паролю
- **Файл**: `itest_uc_001_credentials_auth.py`
- **Классы**:
  - `TestCredentialsAuthSuccess` - успешные сценарии авторизации
  - `TestCredentialsAuthFailure` - обработка ошибок
  - `TestTokenLifecycle` - управление жизненным циклом токена
  - `TestEdgeCases` - граничные случаи
- **Покрытие**: 17 тестовых сценариев

### UC-002: Автоматическое обновление токена
- **Файл**: `itest_uc_002_token_refresh.py`
- **Классы**:
  - `TestAutomaticTokenRefresh` - автоматическое обновление при истечении
  - `TestRefreshFallbackScenarios` - fallback на полную авторизацию
  - `TestTokenStateManagement` - управление состоянием токена
  - `TestConcurrentTokenRefresh` - конкурентные запросы
  - `TestRefreshErrorHandling` - обработка ошибок refresh
- **Покрытие**: 10 тестовых сценариев
- **Особенности**: 
  - Контроль времени через mock для предсказуемых тестов
  - Thread-safe обновление токенов
  - Fallback на reauth при ошибке refresh

### UC-003: Обработка ошибок авторизации
- **Файл**: `itest_uc_003_auth_errors.py`
- **Классы**:
  - `TestBasicAuthenticationErrors` - ошибки неверных credentials
  - `TestNetworkErrors` - сетевые проблемы (DNS, timeout, SSL)
  - `TestResponseFormatErrors` - невалидные форматы ответов
  - `TestRetryMechanisms` - проверка retry логики (заглушки)
- **Покрытие**: 15 тестовых сценариев
- **Особенности**:
  - Минимальное использование моков
  - Реальные HTTP запросы для проверки интеграции
  - Учитывает текущие ограничения SDK (см. комментарии в коде)

### UC-004: Метод filter() - фильтрация записей
- **Файл**: `itest_uc_004_filter_method.py`
- **Классы**:
  - `TestBasicFiltering` - базовая функциональность filter()
  - `TestAdvancedFiltering` - продвинутые сценарии (F expressions, chaining)
  - `TestFilterEdgeCases` - граничные случаи (Unicode, большие выборки)
  - `TestFilterErrors` - обработка ошибок
- **Покрытие**: 18 тестовых сценариев (12 активных, 6 пропущены)
- **Особенности**:
  - Реальные запросы к API dataset participants
  - Требуется использование .only() для получения полей
  - Некоторые Django lookups не поддерживаются API
  - Пропущенные тесты помечены @skip с описанием причин

## Запуск тестов

```bash
# Все интеграционные тесты
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests/integration -p "itest_*.py" -t . -v

# Конкретная история
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_001_credentials_auth -v

# UC-002 тесты
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_002_token_refresh -v

# UC-003 тесты
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_003_auth_errors -v

# Конкретный класс тестов
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_001_credentials_auth.TestCredentialsAuthSuccess -v

# Один тест
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.integration.itest_uc_001_credentials_auth.TestCredentialsAuthSuccess.test_successful_login_with_valid_credentials -v
```

## Соглашения

1. **Префикс `itest_`** для всех интеграционных тестов
2. **Базовый класс `IntegrationTestBase`** с общей логикой setUp/tearDown
3. **Информативные имена тестов** описывающие сценарий
4. **Минимум моков** - только для негативных сценариев
5. **Изоляция тестов** - каждый тест независим

## Отладка

При ошибках проверьте:
1. Правильность credentials в `.env`
2. Доступность тестового сервера
3. SSL сертификаты (для WSL используйте переменные из `.env`)
4. Таймауты при медленном соединении

## Производительность

- Среднее время выполнения: 1-2 секунды на тест
- Общее время для UC-001: ~20 секунд
- Общее время для UC-002: ~20 секунд  
- Общее время для UC-003: ~6 секунд (благодаря мокам для сетевых ошибок)
- Общее время для UC-004: ~60 секунд (18 тестов с реальными запросами)
- Используется connection pooling для оптимизации

## Известные проблемы

1. **ResourceWarning** о незакрытых SSL соединениях - это особенность httpx, не влияет на тесты
2. **"Path does not exist: ./datasets"** - предупреждение о схемах, не критично для интеграционных тестов