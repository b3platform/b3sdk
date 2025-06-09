# Универсальный эндпоинт: Примеры использования лукапов

Документация по всем доступным лукапам для универсального эндпоинта CraftHub.

## Базовый формат URL
```
/api/wf__<model>__<doc_type>/?<field>__<lookup>=<value>
```

## Доступные лукапы

### 1. exact - Точное совпадение (по умолчанию)
```
# Без указания лукапа (exact по умолчанию)
/api/wf__waste_site__waste_sites/?id=123
/api/wf__waste_site__waste_sites/?status=active

# С явным указанием exact
/api/wf__waste_site__waste_sites/?status__exact=active
/api/wf__waste_site__waste_sites/?category__exact=4
```

### 2. iexact - Точное совпадение без учета регистра
```
/api/wf__waste_site__waste_sites/?name__iexact=площадка
/api/wf__waste_site__waste_sites/?address__iexact=МОСКВА
/api/wf__waste_site__waste_sites/?participant__name__iexact=ооо рога
```

### 3. contains - Содержит подстроку (с учетом регистра)
```
/api/wf__waste_site__waste_sites/?address__contains=Москва
/api/wf__waste_site__waste_sites/?name__contains=площадка
/api/wf__waste_site__waste_sites/?description__contains=контейнер
```

### 4. icontains - Содержит подстроку (без учета регистра)
```
/api/wf__waste_site__waste_sites/?address__icontains=москва
/api/wf__waste_site__waste_sites/?name__icontains=ПЛОЩАДКА
/api/wf__waste_site__waste_sites/?participant__inn__icontains=123
```

### 5. in - Входит в список значений
```
/api/wf__waste_site__waste_sites/?id__in=1,2,3,4,5
/api/wf__waste_site__waste_sites/?status__in=active,pending,draft
/api/wf__waste_site__waste_sites/?category__in=1,3,5
/api/wf__waste_site__waste_sites/?borough__id__in=10,20,30
```

### 6. gt - Больше
```
/api/wf__waste_site__waste_sites/?container_quantity__gt=5
/api/wf__waste_site__waste_sites/?waste_volume__gt=100.5
/api/wf__waste_site__waste_sites/?datetime_create__gt=2023-01-01T00:00:00Z
/api/wf__waste_site__waste_sites/?id__gt=1000
```

### 7. gte - Больше или равно
```
/api/wf__waste_site__waste_sites/?container_quantity__gte=1
/api/wf__waste_site__waste_sites/?waste_volume__gte=50
/api/wf__waste_site__waste_sites/?datetime_create__gte=2023-01-01
/api/wf__waste_site__waste_sites/?participant__id__gte=100
```

### 8. lt - Меньше
```
/api/wf__waste_site__waste_sites/?container_quantity__lt=10
/api/wf__waste_site__waste_sites/?waste_volume__lt=500
/api/wf__waste_site__waste_sites/?datetime_create__lt=2024-01-01T00:00:00Z
/api/wf__waste_site__waste_sites/?id__lt=5000
```

### 9. lte - Меньше или равно
```
/api/wf__waste_site__waste_sites/?container_quantity__lte=20
/api/wf__waste_site__waste_sites/?waste_volume__lte=1000
/api/wf__waste_site__waste_sites/?datetime_create__lte=2023-12-31
/api/wf__waste_site__waste_sites/?participant__id__lte=999
```

### 10. startswith - Начинается с подстроки
```
/api/wf__waste_site__waste_sites/?address__startswith=Москва
/api/wf__waste_site__waste_sites/?name__startswith=Площадка
/api/wf__waste_site__waste_sites/?participant__inn__startswith=77
```

### 11. istartswith - Начинается с подстроки (без учета регистра)
```
/api/wf__waste_site__waste_sites/?address__istartswith=москва
/api/wf__waste_site__waste_sites/?name__istartswith=ПЛОЩАДКА
/api/wf__waste_site__waste_sites/?description__istartswith=контейнер
```

### 12. endswith - Заканчивается подстрокой
```
/api/wf__waste_site__waste_sites/?address__endswith=область
/api/wf__waste_site__waste_sites/?name__endswith=№1
/api/wf__waste_site__waste_sites/?participant__name__endswith=ООО
```

### 13. iendswith - Заканчивается подстрокой (без учета регистра)
```
/api/wf__waste_site__waste_sites/?address__iendswith=ОБЛАСТЬ
/api/wf__waste_site__waste_sites/?name__iendswith=№1
/api/wf__waste_site__waste_sites/?description__iendswith=ПЛОЩАДКА
```

### 14. range - В диапазоне [от, до]
```
/api/wf__waste_site__waste_sites/?container_quantity__range=1,10
/api/wf__waste_site__waste_sites/?waste_volume__range=50.5,150.5
/api/wf__waste_site__waste_sites/?datetime_create__range=2023-01-01,2023-12-31
/api/wf__waste_site__waste_sites/?id__range=100,200
```

### 15. isnull - Является NULL или NOT NULL
```
# IS NULL (пустые значения)
/api/wf__waste_site__waste_sites/?description__isnull=true
/api/wf__waste_site__waste_sites/?uploaded_file__isnull=true
/api/wf__waste_site__waste_sites/?participant__isnull=true

# IS NOT NULL (заполненные значения)
/api/wf__waste_site__waste_sites/?description__isnull=false
/api/wf__waste_site__waste_sites/?uploaded_file__isnull=false
/api/wf__waste_site__waste_sites/?participant__isnull=false
```

### 16. not - НЕ равно (отрицание)
```
/api/wf__waste_site__waste_sites/?status__not=deleted
/api/wf__waste_site__waste_sites/?category__not=4
/api/wf__waste_site__waste_sites/?is_active__not=false
/api/wf__waste_site__waste_sites/?participant__id__not=123
```

### 17. date - Фильтр по дате (без времени)
```
/api/wf__waste_site__waste_sites/?datetime_create__date=2023-05-15
/api/wf__waste_site__waste_sites/?inspection_date__date=2023-12-01
/api/wf__waste_site__waste_sites/?date_add__date=2023-06-30
```

### 18. not_in - НЕ входит в список значений
```
/api/wf__waste_site__waste_sites/?status__not_in=deleted,archived
/api/wf__waste_site__waste_sites/?category__not_in=1,2,3
/api/wf__waste_site__waste_sites/?id__not_in=100,200,300
/api/wf__waste_site__waste_sites/?participant__id__not_in=1,5,10
```

## Фильтрация по связанным полям

### Связанные модели через ForeignKey
```
/api/wf__waste_site__waste_sites/?participant__name__icontains=ООО
/api/wf__waste_site__waste_sites/?participant__inn__startswith=77
/api/wf__waste_site__waste_sites/?participant__kpp__exact=123456789
/api/wf__waste_site__waste_sites/?borough__name=Центральный
/api/wf__waste_site__waste_sites/?borough__population__gte=100000
/api/wf__waste_site__waste_sites/?region__district__id=8
/api/wf__waste_site__waste_sites/?region__district__name__icontains=федеральный
```

### Многоуровневые связи
```
/api/wf__waste_site__waste_sites/?borough__federal_subject__name__icontains=московская
/api/wf__waste_site__waste_sites/?region__district__name__exact=Центральный
/api/wf__waste_site__waste_sites/?participant__organization__type__exact=ООО
```

## Фильтрация по EAV атрибутам

### EAV поля (динамические атрибуты)
```
/api/wf__waste_site__waste_sites/?yards_id__icontains=123
/api/wf__waste_site__waste_sites/?is_deleted__exact=false
/api/wf__waste_site__waste_sites/?ag_exists__exact=true
/api/wf__waste_site__waste_sites/?waste_source_quantity__gte=1
/api/wf__waste_site__waste_sites/?volume_difference__range=0,50
```

## Специальные случаи

### Работа с NULL в списках
```
# Включить NULL значения в список
/api/wf__waste_site__waste_sites/?status__in=active,null
/api/wf__waste_site__waste_sites/?category__in=1,2,null

# Исключить NULL значения из списка
/api/wf__waste_site__waste_sites/?status__not_in=deleted,null
/api/wf__waste_site__waste_sites/?category__not_in=1,2,null
```

### Экранирование специальных символов в списках
```
# Если значение содержит запятую, экранируйте её
/api/wf__waste_site__waste_sites/?description__in=значение1\,с\,запятыми,значение2
```

### Булевые значения
```
/api/wf__waste_site__waste_sites/?is_active=true
/api/wf__waste_site__waste_sites/?is_active=false
/api/wf__waste_site__waste_sites/?is_deleted__not=true
/api/wf__waste_site__waste_sites/?ag_exists__exact=1  # true
/api/wf__waste_site__waste_sites/?ag_exists__exact=0  # false
```

## Комбинирование фильтров

### Множественные условия (AND)
```
/api/wf__waste_site__waste_sites/?address__icontains=москва&status=active&container_quantity__gte=1
/api/wf__waste_site__waste_sites/?participant__inn__startswith=77&is_active=true&datetime_create__gte=2023-01-01
```

### С сортировкой и пагинацией
```
/api/wf__waste_site__waste_sites/?status=active&ordering=-datetime_create&limit=20&offset=0
/api/wf__waste_site__waste_sites/?address__icontains=москва&ordering=participant__name&limit=50
```

### С поиском
```
/api/wf__waste_site__waste_sites/?search=площадка&status=active
/api/wf__waste_site__waste_sites/?search=123&participant__inn__isnull=false
```

### С выборкой полей (RestQL)
```
/api/wf__waste_site__waste_sites/?query={id,name,address}&status=active
/api/wf__waste_site__waste_sites/?query={id,participant{name,inn}}&address__icontains=москва
```

## Работа с датами

### Различные форматы дат
```
# Полная дата и время
/api/wf__waste_site__waste_sites/?datetime_create__gte=2023-01-01T00:00:00Z

# Только дата
/api/wf__waste_site__waste_sites/?datetime_create__gte=2023-01-01

# Год-месяц
/api/wf__waste_site__waste_sites/?datetime_create__gte=2023-01

# Только год
/api/wf__waste_site__waste_sites/?datetime_create__gte=2023
```

### Диапазоны дат
```
/api/wf__waste_site__waste_sites/?datetime_create__range=2023-01-01,2023-12-31
/api/wf__waste_site__waste_sites/?inspection_date__range=2023-06-01T00:00:00Z,2023-06-30T23:59:59Z
```

## Работа с числами

### Целые числа
```
/api/wf__waste_site__waste_sites/?id__exact=123
/api/wf__waste_site__waste_sites/?container_quantity__in=1,2,3,4,5
/api/wf__waste_site__waste_sites/?participant__id__range=100,200
```

### Дробные числа
```
/api/wf__waste_site__waste_sites/?waste_volume__gte=10.5
/api/wf__waste_site__waste_sites/?volume_difference__lte=50.25
/api/wf__waste_site__waste_sites/?waste_volume__range=10.5,100.75
```

## Резервированные параметры (не используются для фильтрации)

Следующие параметры зарезервированы и НЕ используются как фильтры:
- `search` - полнотекстовый поиск
- `limit` - лимит записей
- `offset` - смещение для пагинации
- `pagination` - настройки пагинации
- `query` - RestQL запрос для выборки полей
- `count` - подсчет записей
- `ordering` - сортировка

## Примеры сложных запросов

### Поиск активных площадок в Москве с контейнерами
```
/api/wf__waste_site__waste_sites/?address__icontains=москва&status=active&container_quantity__gte=1&is_deleted__not=true&ordering=-datetime_create&limit=10
```

### Площадки без владельца, созданные в 2023 году
```
/api/wf__waste_site__waste_sites/?participant__isnull=true&datetime_create__gte=2023-01-01&datetime_create__lt=2024-01-01
```

### Площадки определенных категорий с фото
```
/api/wf__waste_site__waste_sites/?category__in=1,2,3&uploaded_file__isnull=false&status__not_in=deleted,archived
```

### Поиск по INN участника и адресу
```
/api/wf__waste_site__waste_sites/?participant__inn__startswith=77&address__icontains=центральная&borough__name__isnull=false
```

## Заметки по производительности

1. **Индексация**: Используйте индексы для часто фильтруемых полей
2. **LIMIT**: Всегда используйте `limit` для больших наборов данных
3. **Связанные поля**: Фильтрация по связанным полям может быть медленнее
4. **EAV атрибуты**: Фильтрация по EAV полям требует дополнительных JOIN-ов
5. **Текстовый поиск**: `icontains` медленнее `exact` или `in`

## Обработка ошибок

### Неверные лукапы
```
# Ошибка: неизвестный лукап
/api/wf__waste_site__waste_sites/?name__invalid_lookup=test
```

### Неверные типы данных
```
# Ошибка: строка вместо числа
/api/wf__waste_site__waste_sites/?id__gt=abc

# Ошибка: неверный формат даты
/api/wf__waste_site__waste_sites/?datetime_create__gte=invalid-date
```

### Несуществующие поля
```
# Ошибка: поле не существует
/api/wf__waste_site__waste_sites/?nonexistent_field=value
```