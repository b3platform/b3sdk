# Решение проблем

Руководство по диагностике и решению частых проблем при работе с b3sdk.

## Установка и настройка

### Ошибки установки pip

**Проблема**: `pip install b3sdk` завершается с ошибкой

**Решения**:
```bash
# Обновите pip до последней версии
pip install --upgrade pip

# Используйте явную версию Python
python3.11 -m pip install b3sdk

# Установка с игнорированием кеша
pip install --no-cache-dir b3sdk
```

### Конфликты зависимостей

**Проблема**: Ошибки совместимости библиотек

**Решения**:
```bash
# Создайте изолированное окружение
python -m venv b3sdk_env
source b3sdk_env/bin/activate  # Linux/Mac
# или
b3sdk_env\Scripts\activate  # Windows

pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

### Настройка путей к схемам

**Проблема**: `SchemaNotFoundError` при инициализации датасетов

**Диагностика**:
```python
from b3sdk._core.dataset_registry import DatasetRegistry

diagnostics = DatasetRegistry.get_diagnostics()
print("Настроенные пути:", diagnostics['configured_paths'])
print("Найденные схемы:", list(diagnostics['discovered_schemas'].keys()))
```

**Решения**:
1. Убедитесь, что схемы находятся в `./datasets/` или `~/datasets/`
2. Настройте переменную окружения:
   ```bash
   # .env файл
   B3SDK_DATASET_PATHS=./datasets:./schemas
   ```
3. Проверьте формат файлов схем: `*_dataset.json`

## Подключение к API

### Ошибки авторизации

**Проблема**: `AuthenticationError` или `401 Unauthorized`

**Диагностика**:
```python
try:
    client = B3Client.from_token(url, token)
    # Тестовый запрос
    schemas = client.discover_datasets()
except AuthenticationError as e:
    print(f"Ошибка авторизации: {e}")
```

**Решения**:
1. **Проверьте токен**: убедитесь, что токен действителен и не истёк
2. **Проверьте URL**: убедитесь в корректности base_url
3. **Обновите токен**: для `from_credentials()` попробуйте переинициализировать клиент

### Проблемы с сетью/proxy

**Проблема**: Таймауты или ошибки подключения

**Решения**:
```python
# Увеличьте таймаут
client = B3Client.from_token(url, token, timeout=60)

# Настройка proxy (если требуется)
import os
os.environ['HTTPS_PROXY'] = 'http://proxy.company.com:8080'
```

### Проблемы с SSL сертификатами

**Проблема**: `SSLError` или ошибки проверки сертификата

**Симптомы**:
- `ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED]`
- `requests.exceptions.SSLError: HTTPSConnectionPool`
- Ошибки подключения к серверам с самоподписанными сертификатами
- Проблемы на Windows с корневыми сертификатами

**Диагностика**:
```python
# Проверка SSL соединения
try:
    client = B3Client.from_token(url, token)
    schemas = client.discover_datasets()
except Exception as e:
    if "SSL" in str(e) or "certificate" in str(e).lower():
        print("Проблема с SSL сертификатом")
```

**Решения**:

1. **Временное отключение проверки SSL (только для тестирования!)**:
   ```python
   # ВНИМАНИЕ: Использовать только для разработки и тестирования!
   client = B3Client.from_token(
       base_url="https://test.example.com",
       token="your-token",
       use_mock=False,  # Отключить mock режим для реальных запросов
       verify_ssl=False
   )
   
   # Или для credentials
   client = B3Client.from_credentials(
       base_url="https://localhost:8443",
       username="admin@test.com",
       password="password",
       use_mock=False,  # Отключить mock режим для реальных запросов
       verify_ssl=False
   )
   ```

2. **Для самоподписанных сертификатов в production**:
   - Добавьте сертификат в доверенные на уровне системы
   - Никогда не отключайте `verify_ssl` в production!

**Когда использовать `verify_ssl=False`**:
- ✅ Локальная разработка с `localhost`
- ✅ Тестовые сервера с самоподписанными сертификатами
- ✅ Первоначальная настройка и проверка подключения
- ❌ Production окружение
- ❌ Работа с реальными данными
- ❌ Публичные API

**Безопасная альтернатива**:
Вместо отключения проверки, добавьте сертификат в доверенные на уровне системы.

### Таймауты подключений

**Проблема**: `TimeoutError` при выполнении запросов

**Решения**:
1. Увеличьте таймаут при инициализации клиента
2. Используйте pagination для больших запросов:
   ```python
   # Вместо получения всех записей сразу
   all_data = []
   offset = 0
   limit = 100
   
   while True:
       batch = (
           participants
           .filter()
           .limit(limit)
           .offset(offset)
           .execute()
       )
       if not batch:
           break
       all_data.extend(batch)
       offset += limit
   ```

## Валидация данных

### SchemaNotFoundError

**Проблема**: Схема для датасета не найдена

**Решения**:
1. Загрузите схему из Платформы Б3 (если она там настроена):
   ```python
   # Проверить доступные схемы
   datasets = client.b3platform.list_datasets()
   available_codes = {ds.code for ds in datasets}
   
   if "your_dataset_code" in available_codes:
       result = client.b3platform.get_dataset("your_dataset_code")
       print(f"Схема загружена: {result.saved_path}")
   ```

2. Создайте файл схемы вручную в папке `datasets/` с суффиксом `_dataset.json` (рекомендуется использовать код набора данных в названии для удобства)

3. Убедитесь в корректности JSON синтаксиса

4. Проверьте структуру схемы:
   ```json
   {
     "model": "your_model",
     "datasets": [{
       "code": "your_dataset_code",
       "name": "Your Dataset Name",
       "attributes": [...]
     }]
   }
   ```

### DatasetFieldValidationError

**Проблема**: Ошибки валидации полей при создании/обновлении

**Диагностика**:
```python
try:
    participants.create(data)
except DatasetFieldValidationError as e:
    print(f"Поле: {e.field_name}")
    print(f"Ошибка: {e.message}")
    print(f"Значение: {e.value}")
```

**Частые причины**:
1. **Неверный тип данных**: `"население": "много"` вместо числа
2. **Обязательное поле отсутствует**: проверьте `required: true` в схеме
3. **Enum значение не из списка**: проверьте `enum_values` в схеме
4. **Неверный формат даты**: используйте ISO формат `"2024-01-01T10:00:00Z"`

### Отладка схем датасетов

**Проверка схемы**:
```python
# Получите информацию о схеме
participants = client.dataset("participants")
schema = participants.get_schema()

# Посмотрите все поля
for field in schema.get_fields():
    print(f"Поле: {field.code}")
    print(f"Тип: {field.type_string}")
    print(f"Обязательное: {field.required}")
    if field.type_string == "enum":
        print(f"Возможные значения: {field.metadata.get('enum_values', [])}")
    print("---")
```

## Производительность

### Оптимизация запросов

**Проблема**: Медленные запросы к API

**Решения**:
1. **Используйте only() для выборки полей**:
   ```python
   # Плохо - загружаются все поля
   experts = participants.filter(role="expert").execute()
   
   # Хорошо - только нужные поля
   experts = (
       participants
       .filter(role="expert")
       .only("id", "name", "experience")
       .execute()
   )
   ```

2. **Используйте pagination**:
   ```python
   # Для больших наборов данных
   page1 = (
       participants
       .filter()
       .limit(100)
       .execute()
   )
   page2 = (
       participants
       .filter()
       .limit(100)
       .offset(100)
       .execute()
   )
   ```

3. **Кеширование схем**:
   ```python
   # Схемы кешируются автоматически внутри SDK
   # Для принудительного обновления схем переинициализируйте клиент:
   client = B3Client.from_token(url, token)
   # Или пересоздайте объект датасета:
   participants = client.dataset("participants")
   ```

### Ограничения памяти

**Проблема**: `MemoryError` при обработке больших данных

**Решения**:
```python
# Обработка по частям
def process_large_dataset(dataset, batch_size=1000):
    offset = 0
    while True:
        batch = (
            dataset
            .filter()
            .limit(batch_size)
            .offset(offset)
            .execute()
        )
        if not batch:
            break
        
        # Обрабатывайте batch
        for item in batch:
            process_item(item)
        
        offset += batch_size
        # Освобождение памяти
        del batch
```

### Batch операции

**Проблема**: Медленное создание множества записей

**Решения**:
```python
# Используйте bulk_create для множественного создания
data_list = [
    {"name": "Иван Петров", "role": "expert", "experience": 10},
    {"name": "Мария Сидорова", "role": "manager", "experience": 8},
    # ... больше данных
]

# Batch создание (если поддерживается API)
result = participants.bulk_create(data_list)

# Или создание по частям
for chunk in chunks(data_list, 100):  # по 100 записей
    for data in chunk:
        participants.create(data)
```

## Получение помощи

### Логирование и отладка

**Включение debug режима**:
```python
import logging

# Включить подробное логирование
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger('b3sdk')
logger.setLevel(logging.DEBUG)

# Теперь все HTTP запросы будут логироваться
client = B3Client.from_token(url, token)
```

**Анализ HTTP запросов**:
```python
# Включить детальное логирование запросов
import requests
import logging

# Логирование всех HTTP запросов
requests_log = logging.getLogger("urllib3")
requests_log.setLevel(logging.DEBUG)
requests_log.propagate = True
```

### Обращение в поддержку

При обращении в поддержку приложите:

1. **Версию b3sdk**: `pip show b3sdk`
2. **Код воспроизведения ошибки**
3. **Логи с DEBUG уровнем**
4. **Конфигурацию схем** (без чувствительных данных)
5. **Переменные окружения** (без токенов)

**Шаблон отчёта об ошибке**:
```
Версия b3sdk: 1.0.0
Python: 3.11.5
ОС: Ubuntu 22.04

Описание проблемы:
[Краткое описание]

Код для воспроизведения:
```python
# Ваш код
```

Ошибка:
```
# Полный traceback
```

Диагностика:
```python
# Результат DatasetRegistry.get_diagnostics()
```

## См. также

- [Автообнаружение схем наборов данных](dataset-discovery.md) — настройка схем и диагностика
- [Быстрый старт](../getting-started/quickstart.md) — основы работы с библиотекой  
- [B3Client API Reference](../api-reference/client.md) — полная документация API
- [Имитационный режим](mock-mode.md) — тестирование без сервера

---

[← К руководствам](../README.md#руководства) | [К оглавлению](../README.md) | [Автообнаружение схем →](dataset-discovery.md)