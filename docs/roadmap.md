# Планы развития b3sdk

Этот документ описывает планируемые функции и улучшения b3sdk.

## ✅ **Что уже реализовано**
- **B3Client** с тремя способами авторизации (token, credentials, JWT)
- **CRUD операции** через DatasetRepository
- **F выражения** для построения фильтров (AND логика)
- **Автообнаружение схем** датасетов из конфигурационных файлов
- **19 Django lookups** для фильтрации данных
- **Mock режим** для тестирования
- **QuerySet API** с методами filter, search, all
- **Валидация данных** по схемам датасетов

---

## 📋 **Планируемые функции**

### **Что планируется реализовать**
- **Bulk операции** с настоящими батчами вместо циклов
- **Событийная модель** с декораторами @on_create, @on_update, @on_delete
- **Система конфигурации** с поддержкой .env файлов и Keycloak
- **Связанные наборы данных** для работы с отношениями между датасетами
- **Q объекты** для сложной логики запросов (исключая OR)
- **Расширенный exclude()** с поддержкой F выражений
- **Кастомная валидация** через декораторы @validator
- **Агрегация и группировка** (aggregate, annotate, values)
- **Кеширование** и оптимизация производительности

---

### **Детальное описание планируемых возможностей**

#### **Система конфигурации**
- **Статус:** ✅ *Готово к реализации*
- **Приоритет:** Критический

**Проблема, которую предотвращаем:**
Без системы конфигурации разработчики и тестировщики будут хардкодить credentials и URL серверов прямо в коде, что создаст риски безопасности и усложнит работу с множественными окружениями. Важно заложить правильные паттерны работы с самого начала.

**Что получат пользователи:**

#### **Событийная модель (EventBus)**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Высокий

Система событий для реакции на изменения данных:

```python
from b3sdk.events import on_create, on_update, on_delete

@on_create("participants")
def handle_participant_created(participant_data):
    print(f"Создан участник: {participant_data['name']}")

@on_update("participants", field="experience")  
def handle_experience_changed(old_value, new_value, participant_id):
    if new_value > 10:
        print(f"Участник {participant_id} стал сеньором!")

# Глобальные события
@on_delete(dataset="*")
def log_all_deletions(dataset_code, object_id):
    logger.info(f"Удален объект {object_id} из {dataset_code}")
```

**Ключевые возможности:**
- Декораторы `@on_create`, `@on_update`, `@on_delete`
- Фильтрация по полям и условиям  
- Асинхронное выполнение обработчиков
- Глобальные и специфичные для датасета события

#### **Q объекты для сложных запросов**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Планируемая система Q объектов для построения сложных запросов:

```python
# Планируемый синтаксис
from b3sdk import Q

# Q объекты для сложной логики
results = (
    participants
    .filter(
        Q(role="expert") & Q(experience__gt=10)
    )
    .execute()
)

# Вложенные условия
complex_query = (
    participants
    .filter(
        Q(role="expert") & Q(experience__gt=5) & Q(city="Москва")
    )
    .execute()
)
```

**Ограничения:** Требует изменений в универсальном эндпоинте платформы.

#### **Полная поддержка exclude() с F выражениями**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Расширение метода `exclude()` для поддержки F выражений и сложных условий:

```python
# Планируемый расширенный синтаксис exclude()
results = (
    participants
    .filter(
        role="expert"
    )
    .exclude(
        F("experience") < 3,  # F выражения в exclude
        F("status") == "inactive"
    )
    .execute()
)

# Комбинирование с Q объектами (только AND логика)
complex_exclude = (
    participants
    .exclude(
        Q(role="intern") & Q(status="inactive")
    )
    .execute()
)
```

**Ключевые улучшения:**
- Поддержка F выражений в `exclude()`
- Интеграция с Q объектами
- Сложные логические условия для исключения
- Единообразие с методом `filter()`

---


#### **Оптимизированные Bulk операции**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Настоящие bulk операции вместо циклов:

```python
# Планируемый синтаксис
example_dataset = client.dataset("example_dataset")

# Bulk create с батчами
created = example_dataset.bulk_create([
    {"name": "Объект 1", "type": "sample"},
    {"name": "Объект 2", "type": "test"},
    # ... до 1000 записей
], batch_size=100)

# Bulk update через QuerySet
updated_count = (
    example_dataset
    .filter(
        type="test",
        value__lt=100
    )
    .update(status="review_needed")
)

# Bulk delete
deleted_count = (
    example_dataset
    .filter(
        status="archived",
        updated_at__lt="2023-01-01"
    )
    .delete()
)
```

**Ключевые улучшения:**
- Реальные bulk эндпоинты вместо циклов
- Настраиваемые размеры батчей
- Прогресс-бары для длительных операций
- Откат транзакций при ошибках

#### **Расширенная валидация**
- **Статус:** 🔧 *В планах*  
- **Приоритет:** Низкий

```python
# Кастомная валидация
from b3sdk.validation import validator

@validator("participants", field="experience")
def validate_experience(value, context):
    if value < 0:
        raise ValidationError("Опыт не может быть отрицательным")
    if context.data.get("role") == "expert" and value < 5:
        raise ValidationError("Эксперт должен иметь опыт > 5 лет")
```

---


#### **Продвинутая работа с данными**
- **Статус:** 💭 *Идея*
- **Приоритет:** Низкий

```python
# Агрегация
stats = participants.filter(role="expert").aggregate(
    avg_experience=Avg("experience"),
    max_projects=Max("projects_count"),
    expert_count=Count("id")
)

# Группировка
by_city = participants.values("city").annotate(
    total_experts=Sum("experience"),
    participant_count=Count("id")
).order_by("-total_experts")

# Подзапросы
experienced_experts = (
    participants
    .filter(
        city__in=Subquery(
            offices.filter(rating__gt=4.5).values("city")
        )
    )
)
```

#### **Кеширование и производительность**
- **Статус:** 💭 *Идея*
- **Приоритет:** Низкий

```python
# Автоматическое кеширование
participants = client.dataset("participants", cache=True)

# Prefetch для связанных данных
experts = (
    participants
    .select_related("office", "department")
    .filter(
        role="expert"
    )
    .execute()
)

# Lazy loading
queryset = participants.filter(role="expert")  # Запрос не выполняется
count = len(queryset)  # Теперь выполняется
```

---

## 🚧 **Известные ограничения**

### **Что НЕ работает сейчас:**

1. **Q объекты** — используйте `field__in=[]` для OR логики
2. **Сложные логические выражения в F** — только AND (&) поддерживается  
3. **Агрегация и группировка** — планируется в будущем
4. **Кеширование запросов** — каждый execute() = новый HTTP запрос
5. **Транзакции** — каждая операция CRUD выполняется отдельно
6. **Bulk операции** — используют циклы вместо пакетного API

### **Обходные решения:**

**OR логика:**
```python
# ❌ НЕ работает (Q объекты не реализованы)

# ✅ Используйте
filter(type__in=["city", "town"])

# ✅ Или отдельные запросы
cities = filter(type="city").execute()
towns = filter(type="town").execute()
result = list(cities) + list(towns)
```

**Сложные условия:**
```python
# ✅ Разделите на запросы
experts = (
    participants
    .filter(role="expert")
    .limit(100)
    .execute()
)
seniors = (
    participants
    .filter(experience__gt=10)
    .limit(100)
    .execute()
)
# Объединение и дедупликация в Python
```

---


## 🔄 **Обратная совместимость**

**Гарантии:**
- ✅ Все методы, реализованные сейчас, будут продолжать работать
- ✅ Добавление новых функций не ломает существующий код
- ✅ Предупреждения об устаревании функций до их удаления

**Критические изменения будут анонсироваться заранее**

---


##### **1. Простая работа с .env файлами**
```python
# .env файл в корне проекта
B3_PLATFORM_URL=https://api.big3.ru
B3_AUTH_TOKEN=secret_token_123
B3_TIMEOUT=60

# Код разработчика - одна строка вместо хардкода
client = B3Client.from_env()  # Автоматически читает .env
```

**Мотивация**: Стандарт индустрии, знакомый каждому разработчику. Секреты больше не попадают в git.

##### **2. Поддержка Keycloak для корпоративной авторизации**
```python
# Для работы с проектом ФАС (Федеральная антимонопольная служба)
client = B3Client.from_keycloak(
    base_url="https://fas.big3.ru",
    keycloak_provider=KeycloakAuthProvider.from_env()
)
```

**Мотивация**: Проект ФАС требует корпоративную авторизацию через Keycloak.

##### **3. Работа с множественными сервисами Б3**
```python
# Когда в проекте несколько сервисов Платформы Б3
configs = B3Configs.from_env_prefixes({
    "main": "B3_",           # Основной API
    "analytics": "B3_ANALYTICS_",  # Аналитический сервис
    "reporting": "B3_REPORTING_"   # Сервис отчётов
})

# Явный контроль над методом авторизации
main_client = configs.get_token_client("main")
analytics_client = configs.get_credentials_client("analytics")
```

**Мотивация**: У разработчиков часто несколько микросервисов Б3 в одном проекте, каждый со своими настройками.

##### **4. Параметризованные тесты для множества стендов**
```python
# Структура тестового проекта:
# .envs/
#   .env.crafthub        # Основной сервер разработки
#   .env.crafthub_local  # Локальная версия для разработки
#   .env.crafthub_dev    # Dev стенд с последними изменениями
#   .env.tsoo_test       # Тестовый стенд для ТСОО

# Автозагрузка всех конфигураций
configs = B3Configs.from_directory(".envs/")

# Один тест для всех окружений
@pytest.mark.parametrize("env", ["crafthub", "crafthub_local", "crafthub_dev", "tsoo_test"])
def test_integration_scenario(env):
    client = configs.get_client(env)
    # Тест автоматически проходит по всем стендам
    assert client.health_check().is_healthy
```

**Мотивация**: Тестировщики работают с 5-10 стендами. Сейчас приходится копировать тесты или хардкодить окружения.

##### **5. Типизированная конфигурация для автодополнения**
```python
from b3sdk import ClientConfig

# IDE подсказывает все доступные параметры
config = ClientConfig(
    platform_url="https://api.big3.ru",
    auth_token="...",
    timeout=60.0,
    use_mock=True,  # Для разработки без сервера
    dataset_paths=["./schemas", "./datasets"]  
)

client = B3Client.from_config(config)
```

**Мотивация**: Type hints улучшают developer experience, снижают количество ошибок.

##### **6. Явный контроль при неоднозначности авторизации**
```python
# Проблема: в одном .env файле могут быть разные методы авторизации
# B3_PLATFORM_URL=https://crafthub.big3.ru
# B3_AUTH_TOKEN=readonly_token_for_monitoring
# B3_USERNAME=admin
# B3_PASSWORD=admin_password

configs = B3Configs.from_directory()

# ❌ Это вызовет ошибку - неоднозначность!
try:
    client = configs.get_client("crafthub") 
except ValueError as e:
    print(e)  # "Multiple auth methods found: ['token', 'credentials']"

# ✅ Решение: явно указываем нужный метод
monitoring_client = configs.get_token_client("crafthub")     # Для мониторинга
admin_client = configs.get_credentials_client("crafthub")    # Для администрирования

# ✅ Или указываем тип при создании
client = configs.get_client("crafthub", auth_type="credentials")
```

**Мотивация**: "Explicit is better than implicit" (Zen of Python). Автоматический выбор метода авторизации может привести к использованию неправильных прав доступа. Разработчик должен явно контролировать, какой метод использовать.

#### **Почему это критично именно сейчас:**

1. **Безопасность**: Токены и пароли в коде = инцидент безопасности
2. **Масштабирование**: Команда растёт, нужна стандартизация работы с окружениями  
3. **Keycloak**: Просьба от тестировщика из ФАС
4. **CI/CD**: Без переменных окружения невозможна нормальная автоматизация

#### **Ключевые принципы реализации:**

- **Нулевые зависимости**: Не требует pydantic или python-dotenv
- **Обратная совместимость**: Старый код продолжает работать
- **Прогрессивное раскрытие**: От простого `from_env()` до управления десятками конфигураций
- **Явность при конфликтах**: Если есть и токен, и логин/пароль - требуем явного выбора

---

#### **Связанные наборы данных**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Механизм для работы с отношениями между наборами данных, аналогичный ForeignKey в Django ORM:

```python
# Определение связей между датасетами
class ParticipantDataset(DatasetRepository):
    office = RelatedField("offices", field="office_code")
    
# Использование связей
participant = participants.get(id=123)

# Автоматическая загрузка связанного объекта
office = participant.office  # Автоматически загружает офис по office_code

# Prefetch для оптимизации
participants_with_offices = (
    participants
    .filter(
        role="expert"
    )
    .select_related("office")
    .execute()
)

# Обратные связи
office = offices.get(code="msk-01")
experts_in_office = (
    office.participants
    .filter(role="expert")
    .limit(100)
    .execute()
)
```

**Ключевые возможности:**
- Декларативное описание связей через `RelatedField`
- Автоматическая загрузка связанных объектов
- Оптимизация через `select_related()` и `prefetch_related()`
- Поддержка обратных связей
- Кеширование загруженных объектов

**Ограничения:** Платформа должна поддерживать связи между датасетами на уровне API.

---

[← К оглавлению](README.md) | [API Reference →](api-reference/client.md)

---

*Документ актуализируется по мере развития проекта*