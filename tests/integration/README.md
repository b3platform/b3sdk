# Интеграционные тесты B3SDK

## Обзор

Интеграционные тесты проверяют работу B3SDK с реальным API. Они требуют:
- Доступа к сети
- Валидных учетных данных
- Работающего тестового сервера

## Структура папки

```
tests/integration/
├── __init__.py                 # Инициализация пакета
├── README.md                   # Эта документация
├── conftest.py                 # Pytest fixtures и конфигурация
├── utils.py                    # Вспомогательные функции
├── run_tests.py                # Скрипт запуска тестов
└── test_auth_integration.py    # Тесты авторизации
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

Создайте файл `.env` в корне проекта:

```env
B3_TEST_URL=https://app.test.oc.big3.ru
B3_TEST_USERNAME=admin
B3_TEST_PASSWORD=yt45dEkQ
```

**Важно**: Добавьте `.env` в `.gitignore`!

## Запуск тестов

### Из папки integration

```bash
cd tests/integration

# Все тесты
python run_tests.py

# С подробным выводом
python run_tests.py --verbose

# Конкретный тест
python run_tests.py --test test_auth_integration.py

# Проверка окружения
python run_tests.py --check-only
```

### Из корня проекта через unittest

```bash
# Все интеграционные тесты
python -m unittest discover -s tests/integration -v

# Конкретный тест
python -m unittest tests.integration.test_auth_integration -v
```

### Через pytest (если установлен)

```bash
# Все интеграционные тесты
pytest tests/integration/ -v -m integration

# Только тесты авторизации
pytest tests/integration/ -v -m auth

# Быстрые тесты (без медленных)
pytest tests/integration/ -v -m "not slow"
```

## Описание тестов

### test_auth_integration.py

**TestAuthenticationIntegration** - Основные тесты авторизации:
- `test_credentials_auth_success` - Успешная авторизация через логин/пароль
- `test_credentials_auth_with_wrong_password` - Обработка неверного пароля
- `test_token_refresh_mechanism` - Автоматическое обновление токенов
- `test_concurrent_requests` - Параллельные запросы с одним клиентом
- `test_jwt_auth_success` - JWT авторизация (требует приватный ключ)
- `test_error_handling_network_timeout` - Обработка таймаутов
- `test_real_dataset_operations` - Реальные операции с datasets

**TestAuthenticationPerformance** - Тесты производительности:
- `test_token_caching_performance` - Кэширование токенов

## Утилиты

### utils.py

Содержит вспомогательные функции:
- `is_network_available()` - Проверка доступности сервера
- `check_required_dependencies()` - Проверка зависимостей
- `setup_test_environment()` - Настройка переменных окружения
- `validate_test_config()` - Валидация конфигурации
- `find_available_dataset()` - Поиск доступного dataset
- `TestReporter` - Класс для красивого вывода результатов

### conftest.py

Pytest fixtures:
- `test_config` - Конфигурация тестов
- `test_dependencies` - Проверка зависимостей
- `network_availability` - Проверка сети
- `b3_client_credentials` - Клиент с credentials авторизацией
- `b3_client_jwt` - Клиент с JWT авторизацией
- `sample_dataset_name` - Доступный dataset для тестов

## Безопасность

### ⚠️ НЕ ДЕЛАЙТЕ:
- ❌ Не коммитьте реальные credentials в репозиторий
- ❌ Не используйте production credentials для тестов
- ❌ Не логируйте пароли и токены
- ❌ Не запускайте тесты на production серверах

### ✅ ДЕЛАЙТЕ:
- ✅ Используйте переменные окружения
- ✅ Храните credentials в защищенном хранилище
- ✅ Используйте отдельные тестовые учетные записи
- ✅ Регулярно меняйте тестовые пароли
- ✅ Проверяйте URL перед запуском тестов

## CI/CD интеграция

### GitHub Actions

```yaml
name: Integration Tests

on:
  schedule:
    - cron: '0 2 * * *'  # Ежедневно в 2:00 UTC
  workflow_dispatch:

jobs:
  integration-tests:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install httpx PyJWT pytest
    
    - name: Run integration tests
      env:
        B3_TEST_URL: ${{ secrets.B3_TEST_URL }}
        B3_TEST_USERNAME: ${{ secrets.B3_TEST_USERNAME }}
        B3_TEST_PASSWORD: ${{ secrets.B3_TEST_PASSWORD }}
      run: |
        cd tests/integration
        python run_tests.py --verbose
```

### Secrets в GitHub

Добавьте в Settings → Secrets → Actions:
- `B3_TEST_URL`
- `B3_TEST_USERNAME`
- `B3_TEST_PASSWORD`
- `B3_TEST_JWT_PRIVATE_KEY` (опционально)

## Отладка

### Проверка connectivity

```bash
# Проверка доступности сервера
curl -I https://app.test.oc.big3.ru

# Тестирование авторизации
curl -X POST https://app.test.oc.big3.ru/api/token-auth/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"yt45dEkQ"}'
```

### Включение отладочной информации

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Или для конкретных модулей
logging.getLogger('b3sdk.transport').setLevel(logging.DEBUG)
logging.getLogger('httpx').setLevel(logging.DEBUG)
```

### Частые проблемы

1. **SSL сертификаты**
   ```python
   # Только для тестов!
   import httpx
   client = httpx.Client(verify=False)
   ```

2. **Таймауты**
   ```bash
   export B3_TEST_TIMEOUT=60.0
   ```

3. **Прокси**
   ```bash
   export HTTP_PROXY=http://proxy.example.com:8080
   export HTTPS_PROXY=http://proxy.example.com:8080
   ```

## Метрики производительности

### Пороговые значения
- Авторизация: < 3 секунды
- Получение токена из кэша: < 0.001 секунды
- Обновление токена: < 5 секунд
- API запрос: < 2 секунды

### Мониторинг

```python
# Измерение времени
from tests.integration.utils import measure_request_time

result, elapsed = measure_request_time(
    client.transport.request, 
    "GET", 
    "/api/me/"
)
print(f"Запрос выполнен за {elapsed:.3f}с")
```

## Расширение

### Добавление нового теста

```python
import unittest
from tests.integration.utils import is_network_available

class TestMyFeature(unittest.TestCase):
    
    @unittest.skipIf(not is_network_available("https://app.test.oc.big3.ru"), 
                     "Сервер недоступен")
    def test_my_feature(self):
        """Тест моей функции."""
        # Arrange
        from b3sdk import B3Client
        client = B3Client.from_credentials(...)
        
        # Act
        result = client.my_method()
        
        # Assert
        self.assertIsNotNone(result)
```

### Добавление pytest теста

```python
import pytest

@pytest.mark.integration
@pytest.mark.auth
def test_new_auth_feature(b3_client_credentials):
    """Тест новой функции авторизации."""
    # Используем fixture
    client = b3_client_credentials
    
    # Тест
    result = client.new_auth_method()
    assert result is not None
```

## Контакты

При возникновении вопросов:
- Создайте issue в репозитории
- Обратитесь к команде разработки
- Проверьте документацию API
- Изучите логи тестов для диагностики