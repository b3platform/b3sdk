# 📊 Тестовые схемы данных B3SDK

## 🎯 Назначение

JSON-схемы в этой директории автоматически загружаются в mock режиме для unit тестов.
Полное описание структуры датасетов: [→ Контекстная документация](../../wd/ai-context/shared/datasets-structure.md)

## 📁 Файлы схем

### participant_dataset.json
- **Контрагенты** - участники проекта (ООО, ПАО, ИП)
- **Сотрудники** - руководители, бухгалтеры, ответственные
- **Справочники** - регионы, ОКВЭД, типы компаний

### waste_sites_dataset.json  
- **МНО** - места накопления отходов
- **Территории** - федеральные округа, субъекты РФ
- **Статусы** - статусы документооборота

## 🔧 Использование в тестах

### Автоматическая загрузка в mock режиме
```python
# Mock режим включен по умолчанию для unit тестов
client = Client()  # Схемы загружены автоматически

# Работа с данными из схем
participants = client.dataset("participants").list()
waste_sites = client.dataset("waste_site").list()
```

### Создание тестовых данных через фабрики
```python
from tests.fixtures.test_data_factories import (
    ParticipantFactory, 
    WasteSiteFactory
)

# Фабрики используют структуру из схем
participant = ParticipantFactory(
    ownership_mode="ООО",
    is_active=True
)
```

### Валидация по схеме
```python
def test_participant_structure(self):
    """Проверяем что созданный объект соответствует схеме."""
    participant = self.client.dataset("participants").create({
        "name": "ООО Тест",
        "inn": "7707123456"
    })
    
    # Проверяем обязательные поля из схемы
    self.assertIn('id', participant)
    self.assertIn('name', participant)
    self.assertIn('inn', participant)
```

## ⚠️ Важные особенности для тестов

### Статусы и переходы
```python
# Контрагенты
PARTICIPANT_STATUSES = ["active", "inactive", "blocked"]

# МНО  
WASTE_SITE_STATUSES = ["draft", "active", "archived"]
```

### Связи между датасетами
```python
# Пример теста со связанными данными
def test_participant_with_employees(self):
    # Создаем сотрудника
    employee = self.factory.create_employee()
    
    # Создаем контрагента со ссылкой на сотрудника
    participant = self.client.dataset("participants").create({
        "name": "ООО Компания",
        "inn": "7707123456",
        "chief_id": employee['id']  # Связь N:1
    })
```

### Особенности валидации
- **ИНН**: 10 цифр для юрлиц, 12 для ИП
- **КПП**: только для юрлиц (не ИП)
- **Категория МНО**: от 1 до 5
- **Координаты**: lat/lon в формате float

## 🔄 Обновление схем

При изменении схем на платформе:
1. Обнови JSON файлы в этой директории
2. Запусти тесты чтобы проверить совместимость
3. Обнови фабрики данных если нужно

## 📝 Примеры для частых задач

### Создать контрагента с полным набором данных
```python
participant = self.factory.build_participant(
    with_employees=True,
    with_regions=True,
    with_okved=True
)
```

### Создать МНО в конкретном регионе
```python
moscow_region = self.get_region_by_name("Москва")
waste_site = self.factory.create_waste_site(
    region_id=moscow_region['id'],
    category=2
)
```

### Проверить обязательные поля
```python
# Схема определяет какие поля обязательны
required_fields = self.get_required_fields("participants")
for field in required_fields:
    self.assertIn(field, created_object)
```