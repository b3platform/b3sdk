# Быстрый старт

Это руководство поможет Вам создать первую интеграцию с Платформой BIG3 за 10 минут.

## Установка

Установите b3sdk через pip:

```bash
pip install b3sdk
```

## Инициализация клиента

b3sdk поддерживает три способа авторизации. Выберите подходящий для Вашего случая:

### Способ 1: С готовым токеном

```python
from b3sdk import B3Client

client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token-here"
)
```

### Способ 2: С логином и паролем

```python
from b3sdk import B3Client

client = B3Client.from_credentials(
    base_url="https://api.example.com",
    username="user@example.com",
    password="your-password"
)
```

### Способ 3: С JWT для сквозной авторизации

```python
from b3sdk import B3Client

jwt_payload = {
    "user": {"esiaId": "123", "email": "user@example.com"},
    "roles": ["admin"],
    "org": {"inn": "123456789"}
}

client = B3Client.from_jwt(
    base_url="https://api.example.com",
    jwt_payload=jwt_payload,
    private_key=private_key_content
)
```

## Настройка схем датасетов

Перед работой с данными убедитесь, что SDK может найти схемы датасетов. По умолчанию схемы ищутся в директориях `./datasets/` и `~/datasets/`. 

### Настройка путей поиска схем

Если ваши схемы находятся в других местах, укажите пути через переменную окружения:

```bash
# .env файл
B3SDK_DATASET_PATHS=./datasets:./schemas:./tests/fixtures/datasets

# Для Windows используйте ; вместо :
B3SDK_DATASET_PATHS=.\datasets;C:\project\schemas
```

### Проверка конфигурации

```python
from b3sdk.core.dataset_registry import DatasetRegistry

# Проверить, какие схемы найдены
diagnostics = DatasetRegistry.get_diagnostics()
print("Найденные схемы:", list(diagnostics['discovered_schemas'].keys()))
```

## Базовые операции CRUD

После инициализации клиента Вы можете выполнять операции с данными. Рассмотрим на примере работы с территориями.

### Получение репозитория dataset

```python
# Получаем репозиторий для работы с территориями
territories = client.dataset("territories")
```

### Создание записи

```python
# Создаём новую территорию
new_territory = territories.create({
    "name": "Новосибирск",
    "type": "city",
    "population": 1625000,
    "area": 502.7,
    "federal_district": "СФО"
})

print(f"Создана территория с ID: {new_territory['id']}")
```

### Получение записи по ID

```python
# Получаем территорию по ID
territory = territories.get(123)
print(f"Название: {territory['name']}")
print(f"Население: {territory['population']}")

# Получение только определённых полей
territory_brief = territories.get(123, only=["id", "name", "type"])
```

### Обновление записи

```python
# Обновляем данные о населении
updated = territories.update(123, {
    "population": 1650000,
    "updated_at": "2024-01-01"
})
print(f"Население обновлено: {updated['population']}")
```

### Удаление записи

```python
# Удаляем территорию
territories.delete(123)
print("Территория удалена")
```

## Работа с фильтрами

b3sdk предоставляет мощный API для фильтрации данных, похожий на Django ORM.

### Простая фильтрация

```python
# Найти все города
cities = territories.filter(type="city").execute()

# Найти города с населением больше миллиона
big_cities = territories.filter(
    type="city",
    population__gte=1000000
).execute()

# Найти территории в определённых округах
cfo_territories = territories.filter(
    federal_district__in=["ЦФО", "СЗФО"]
).order_by("-population").execute()
```

### F-выражения для сложных условий

```python
from b3sdk import F

# Использование F-выражений для AND логики
results = territories.filter(
    F("type") == "city",
    F("population") > 500000
).execute()

# Комбинирование условий с AND оператором
metro_cities = territories.filter(
    (F("type") == "city") & 
    (F("population") > 1000000) & 
    (F("has_metro") == True)
).execute()

# OR логика через __in lookup
major_territories = territories.filter(
    type__in=["capital", "city"],
    population__gte=5000000
).execute()
```

### Django lookups

b3sdk поддерживает 18 различных lookups для фильтрации:

```python
# Поиск по подстроке (без учёта регистра)
moscow_region = territories.filter(
    name__icontains="москов"
).execute()

# Поиск по началу строки
new_cities = territories.filter(
    name__istartswith="новый"
).execute()

# Диапазон значений
medium_cities = territories.filter(
    population__range=[100000, 500000]
).execute()

# Проверка на NULL
active_territories = territories.filter(
    deleted_at__isnull=True
).execute()

# Исключение значений (через exclude)
territories.exclude(
    status__in=["deleted", "archived"]
).execute()

# Или через filter с not_in lookup
territories.filter(
    status__not_in=["deleted", "archived"]
).execute()
```

## Продвинутые возможности

### Цепочки вызовов (Fluent API)

```python
# Комбинируйте методы для построения сложных запросов
results = territories.filter(
    type="city"
).exclude(
    status="deleted"
).only(
    "id", "name", "population"
).order_by(
    "-population", "name"
).limit(10).offset(20).execute()
```

### Проверка существования и подсчёт

```python
# Проверить, есть ли города с населением > 10 млн
has_megapolis = territories.filter(
    population__gt=10000000
).exists()

# Подсчитать количество городов
city_count = territories.filter(
    type="city"
).count()

print(f"Всего городов: {city_count}")
```

### Полнотекстовый поиск

```python
# Поиск по всем текстовым полям
search_results = territories.search("Санкт").execute()

# Комбинирование поиска с фильтрами
big_search_results = territories.search("Санкт").filter(
    population__gte=100000
).execute()
```

## Обработка ошибок

```python
from b3sdk.types.exceptions import (
    ValidationError, 
    NotFoundError, 
    DatasetFieldValidationError,
    SchemaNotFoundError
)

try:
    # Попытка создать территорию с некорректными данными
    territories.create({"name": ""})  # Пустое имя
except DatasetFieldValidationError as e:
    print(f"Ошибка валидации поля '{e.field_name}': {e.message}")
except ValidationError as e:
    print(f"Ошибка валидации: {e.validation_errors}")

try:
    # Попытка получить несуществующую запись
    territories.get(999999)
except NotFoundError as e:
    print(f"Запись не найдена: {e.message}")

try:
    # Попытка работы с датасетом без схемы
    unknown = client.dataset("unknown_dataset")
except SchemaNotFoundError as e:
    print(f"Схема не найдена: {e.dataset_code}")
```

## Использование контекстного менеджера

Для автоматического закрытия соединений используйте контекстный менеджер:

```python
from b3sdk import B3Client

with B3Client.from_token("https://api.example.com", "token") as client:
    territories = client.dataset("territories")
    cities = territories.filter(type="city").execute()
    # Соединение автоматически закроется при выходе из блока
```

## Что дальше?

Теперь Вы знаете основы работы с b3sdk. Для углублённого изучения рекомендуем:

1. Изучить [полный справочник по B3Client](../api-reference/client.md)
2. Узнать больше о [CRUD операциях](../api-reference/dataset.md)
3. Освоить все возможности [Query API](../api-reference/query.md)

## Полезные советы

1. **Используйте type hints** для лучшей поддержки IDE:
   ```python
   from b3sdk import B3Client
   from typing import Dict, Any
   
   def get_city_info(client: B3Client, city_id: int) -> Dict[str, Any]:
       territories = client.dataset("territories")
       return territories.get(city_id)
   ```

2. **Группируйте фильтры** для читаемости:
   ```python
   # Вместо длинной строки
   results = territories.filter(type="city", population__gte=100000, federal_district="ЦФО", has_metro=True).execute()
   
   # Используйте многострочную запись
   results = territories.filter(
       type="city",
       population__gte=100000,
       federal_district="ЦФО",
       has_metro=True
   ).execute()
   ```

3. **Кешируйте dataset репозитории** для повторного использования:
   ```python
   class TerritoryService:
       def __init__(self, client: B3Client):
           self.territories = client.dataset("territories")
       
       def get_cities(self):
           return self.territories.filter(type="city").execute()
   ```

---

[← Введение](../introduction.md) | [К оглавлению](../README.md) | [B3Client API →](../api-reference/client.md)