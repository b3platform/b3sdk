# Структура тестовых данных B3SDK

Эта директория содержит JSON-схемы датасетов, используемые для тестирования и разработки B3SDK.

## 📋 Обзор

Тестовые схемы представляют собой полноценные описания структур данных платформы Big3, включая:
- Атрибуты и их типы
- Связи между датасетами  
- Статусы и переходы между ними
- Настройки личных кабинетов

## 📁 Доступные схемы

### 1. participant_dataset.json

**Описание**: Схема для работы с контрагентами и связанными сущностями.

**Датасеты**:
- `participants` - Контрагенты (основной)
- `type_company` - Типы компаний
- `employees` - Сотрудники
- `regions` - Регионы
- `boroughs` - Муниципалитеты
- `okved` - Коды ОКВЭД

**Основные поля контрагента**:
```json
{
  "name": "Наименование организации",
  "inn": "ИНН (10 или 12 цифр)",
  "kpp": "КПП (9 цифр, не для ИП)",
  "ownership_mode": "Форма собственности (ООО, ПАО, ИП и др.)",
  "is_active": true,
  "registration_date": "2020-01-15"
}
```

### 2. waste_sites_dataset.json

**Описание**: Схема для работы с местами накопления отходов (МНО).

**Датасеты**:
- `waste_site` - МНО (основной)
- `federal_subjects` - Субъекты федерации
- `districts` - Федеральные округа
- `doc_statuses` - Статусы документооборота

**Основные поля МНО**:
```json
{
  "address": "Адрес места накопления",
  "category": "2",  // Категория МНО (1-5)
  "container_quantity": 5,
  "waste_volume": 120.5,
  "lat": 55.7558,
  "lon": 37.6173,
  "is_deleted": false
}
```

## 🔗 Структура связей

### Схема участников
```
participants (Контрагенты)
├── type_company (N:M) - Типы компаний
├── root_company (N:1) - Головная организация  
├── regions (N:M) - Регионы присутствия
├── boroughs (N:M) - Муниципалитеты
├── okved (N:M) - Коды ОКВЭД
├── main_okved (N:1) - Основной ОКВЭД
├── chief (N:1) -> employees - Руководитель
├── accountant (N:1) -> employees - Главбух
└── waste_person (N:1) -> employees - Ответственный за отходы

employees (Сотрудники)
└── participant (N:1) - Контрагент работодатель

regions (Регионы)
└── boroughs (1:N) - Муниципалитеты региона
```

### Схема МНО
```
waste_site (МНО)
├── borough (N:1) -> boroughs - Муниципалитет
├── region (N:1) -> federal_subjects - Регион
└── status (N:1) -> doc_statuses - Статус

federal_subjects (Субъекты РФ)
└── district (N:1) -> districts - Федеральный округ
```

## 📊 Типы полей

### Базовые типы
- `text` - Текстовое поле
- `int` - Целое число
- `float` - Число с плавающей точкой
- `bool` - Булево значение
- `date` - Дата (YYYY-MM-DD)
- `date_time` - Дата и время
- `json` - JSON объект

### Специальные типы
- `enum` - Перечисление с фиксированными значениями
- `object` - Ссылка на другой датасет (через `ref`)

### Модификаторы
- `is_multiple: true` - Множественная связь (массив объектов)
- `required: true` - Обязательное поле (если не указано - необязательное)

## 🎭 Статусы и переходы

### Статусы контрагентов
- `active` - Активный ✅
- `inactive` - Неактивный ❌  
- `blocked` - Заблокирован 🚫
- `verification` - На проверке ⏳

### Переходы статусов контрагентов
```
inactive -> active (Активировать)
active -> inactive (Деактивировать)
active -> blocked (Заблокировать)
blocked -> verification (Разблокировать)
verification -> active (Завершить проверку)
```

### Статусы МНО
- `draft` - Черновик 📝
- `active` - Активный ✅
- `inactive` - Неактивный ⏸️
- `archive` - Архивный 📦

## 🧪 Использование в тестах

### Загрузка схем в тестах
```python
from b3sdk.core.dataset_registry import DatasetRegistry

# Схемы автоматически загружаются из tests/datasets/
schema = DatasetRegistry.get_schema("participants")
fields = schema.get_fields()
```

### Генерация тестовых данных по схеме
```python
from tests.fixtures.test_data_factories import ValidatedDataFactory

# Создание валидных данных
participant = ValidatedDataFactory.create_valid_participant(
    ownership_mode="ООО",
    with_details=True
)

waste_site = ValidatedDataFactory.create_valid_waste_site(
    category="3",
    with_coordinates=True
)
```

### Mock данные в HttpTransport
```python
# Mock режим автоматически использует схемы для генерации ответов
client = B3Client.from_token(url, token, use_mock=True)

# Возвращает данные согласно схеме
participant = client.dataset("participants").get(1)
# {
#   "id": 1,
#   "name": "ООО Московская компания",
#   "inn": "7707123456",
#   ...
# }
```

## 📝 Добавление новых схем

При добавлении новой схемы следуйте структуре:

```json
{
  "model": "model_code",
  "datasets": [
    {
      "code": "dataset_code",
      "name": "Человекочитаемое название",
      "default_status": "active",
      "attributes": [
        {
          "code": "field_code",
          "name": "Название поля",
          "type": "field_type",
          "required": true  // если обязательное
        }
      ],
      "status_transitions": [...]
    }
  ],
  "statuses": [...],
  "personal_offices": [...]
}
```

## ⚠️ Важные замечания

1. **Схемы должны соответствовать реальному API** - периодически синхронизируйте с продакшн схемами
2. **Mock данные генерируются на основе схем** - изменения в схемах влияют на mock режим
3. **Валидация использует эти схемы** - некорректные схемы приведут к ошибкам валидации
4. **Порядок датасетов важен** - зависимые датасеты должны идти после основных

## 🔍 Отладка

### Проверка загрузки схем
```python
from b3sdk.core.dataset_registry import DatasetRegistry

# Список всех загруженных датасетов
datasets = DatasetRegistry.list_datasets()
print(f"Загружено датасетов: {len(datasets)}")
print(datasets)

# Детали конкретной схемы
schema = DatasetRegistry.get_schema("waste_site")
if schema:
    print(f"Датасет: {schema.dataset_name}")
    print(f"Полей: {len(schema.get_fields())}")
```

### Валидация данных по схеме
```python
from b3sdk.core.validators import DataValidator

validator = DataValidator(schema)
errors = validator.validate(test_data)
if errors:
    print(f"Ошибки валидации: {errors}")
```

## 📚 См. также

- [Руководство по тестированию](../testing.md)
- [Mock режим](../../docs/guides/mock-mode.md)
- [Dataset Discovery](../../docs/guides/dataset-discovery.md)