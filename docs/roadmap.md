# Планы развития b3sdk

Этот документ описывает планируемые функции и улучшения для будущих версий b3sdk.

## 🚀 Текущая версия: 0.1.dev1

### ✅ **Что уже реализовано**
- **B3Client** с тремя способами авторизации (token, credentials, JWT)
- **CRUD операции** через DatasetRepository
- **F выражения** для построения фильтров (AND логика)
- **Автообнаружение схем** с автоматическим обнаружением схем
- **18 Django lookups** для фильтрации данных
- **Mock режим** для тестирования
- **QuerySet API** с методами filter, search, all
- **Валидация данных** по схемам датасетов

---

## 📋 **Планируемые функции**

### 🎯 **Версия 1.0 (Q1 2024)**

#### **Событийная модель (EventBus)**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Высокий

Система событий для реакции на изменения данных:

```python
from b3sdk.events import on_create, on_update, on_delete

@on_create("territories")
def handle_territory_created(territory_data):
    print(f"Создана территория: {territory_data['name']}")

@on_update("territories", field="population")  
def handle_population_changed(old_value, new_value, territory_id):
    if new_value > 1000000:
        print(f"Город {territory_id} стал миллионником!")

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
results = territories.filter(
    Q(type="city") & Q(population__gt=1000000)
).execute()

# Вложенные условия
complex_query = territories.filter(
    Q(type="city") & Q(population__gt=500000) & Q(region="central")
).execute()
```

**Ограничения:** Требует изменений в универсальном эндпоинте платформы.

#### **Полная поддержка exclude() с F выражениями**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Расширение метода `exclude()` для поддержки F выражений и сложных условий:

```python
# Планируемый расширенный синтаксис exclude()
results = territories.filter(
    type="city"
).exclude(
    F("population") < 100000,  # F выражения в exclude
    F("status") == "inactive"
).execute()

# Комбинирование с Q объектами
complex_exclude = territories.exclude(
    Q(type="village") | Q(population__lt=5000)
).execute()
```

**Ключевые улучшения:**
- Поддержка F выражений в `exclude()`
- Интеграция с Q объектами
- Сложные логические условия для исключения
- Единообразие с методом `filter()`

---

### 🎯 **Версия 1.1 (Q2 2024)**

#### **Оптимизированные Bulk операции**
- **Статус:** 🔧 *В планах*
- **Приоритет:** Средний

Настоящие bulk операции вместо циклов:

```python
# Планируемый синтаксис
territories = client.dataset("territories")

# Bulk create с батчами
created = territories.bulk_create([
    {"name": "Город 1", "type": "city"},
    {"name": "Город 2", "type": "city"},
    # ... до 1000 записей
], batch_size=100)

# Bulk update через QuerySet
updated_count = territories.filter(
    type="village",
    population__lt=1000
).update(status="small_settlement")

# Bulk delete
deleted_count = territories.filter(
    status="archived",
    updated_at__lt="2023-01-01"
).delete()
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

@validator("territories", field="population")
def validate_population(value, context):
    if value < 0:
        raise ValidationError("Население не может быть отрицательным")
    if context.data.get("type") == "city" and value < 1000:
        raise ValidationError("Город должен иметь население > 1000")
```

---

### 🎯 **Версия 1.2 (Q3 2024)**

#### **Продвинутая работа с данными**
- **Статус:** 💭 *Идея*
- **Приоритет:** Низкий

```python
# Агрегация
stats = territories.filter(type="city").aggregate(
    avg_population=Avg("population"),
    max_area=Max("area"),
    city_count=Count("id")
)

# Группировка
by_district = territories.values("federal_district").annotate(
    total_population=Sum("population"),
    city_count=Count("id")
).order_by("-total_population")

# Подзапросы
big_cities = territories.filter(
    federal_district__in=Subquery(
        districts.filter(population_density__gt=100).values("code")
    )
)
```

#### **Кеширование и производительность**
- **Статус:** 💭 *Идея*
- **Приоритет:** Низкий

```python
# Автоматическое кеширование
territories = client.dataset("territories", cache=True)

# Prefetch для связанных данных
cities = territories.select_related("region", "federal_district").filter(
    type="city"
).execute()

# Lazy loading
queryset = territories.filter(type="city")  # Запрос не выполняется
count = len(queryset)  # Теперь выполняется
```

---

## 🚧 **Известные ограничения текущей версии**

### **Что НЕ работает сейчас:**

1. **Q объекты** — используйте `field__in=[]` для OR логики
2. **Сложные логические выражения в F** — только AND (&) поддерживается  
3. **Агрегация и группировка** — планируется в версии 1.2
4. **Кеширование запросов** — каждый execute() = новый HTTP запрос
5. **Транзакции** — каждая операция CRUD выполняется отдельно
6. **Bulk операции** — используют циклы instead of batch API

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
cities = territories.filter(type="city").execute()
big_areas = territories.filter(population__gt=1000000).execute()
# Объединение и дедупликация в Python
```

---

## 📊 **Статистика развития**

| Версия | Дата релиза | Основные функции | Статус |
|--------|-------------|------------------|---------|
| 0.1.dev1 | Текущая | CRUD, F выражения, автообнаружение схем | ✅ Готово |
| 1.0 | Q1 2024 | События, улучшенная OR логика | 🔧 В планах |
| 1.1 | Q2 2024 | Bulk операции, расширенная валидация | 🔧 В планах |
| 1.2 | Q3 2024 | Агрегация, кеширование | 💭 Идея |


---

## 🔄 **Обратная совместимость**

**Гарантии:**
- ✅ Все методы версии 0.1 будут работать в версии 1.x
- ✅ Добавление новых функций не ломает существующий код
- ✅ Deprecation warnings за 1 версию до удаления функций

**Breaking changes только в major версиях (2.0, 3.0, etc.)**

---

*Последнее обновление: 2024-06-29*  
*Документ актуализируется по мере развития проекта*