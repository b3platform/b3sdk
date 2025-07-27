# 🎯 Создание пользовательских наборов данных

Это руководство поможет вам быстро создать схему для своего набора данных с помощью ИИ-ассистента. Процесс занимает всего несколько минут.

## Что такое набор данных?

**Набор данных** в B3SDK — это аналог таблицы в базе данных. Прежде чем работать с данными, нужно создать схему, которая описывает:
- Какие поля есть в наборе данных
- Типы этих полей (текст, число, дата и т.д.)
- Правила валидации
- Возможные статусы и переходы между ними

## Шаблон схемы

Вот полный шаблон, на основе которого ИИ-ассистент создаст вашу схему:

<details>
<summary><b>📄 schema_template.json</b> (нажмите, чтобы развернуть)</summary>

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Universal Corporate Portal Schema",
  "type": "object",
  "properties": {
    "datasets": {
      "type": "array",
      "description": "Наборы данных",
      "items": {
        "type": "object",
        "properties": {
          "code": {
            "type": "string",
            "description": "Код набора данных (например, students, patients)"
          },
          "name": {
            "type": "string",
            "description": "Название набора данных"
          },
          "status_transitions": {
            "type": "array",
            "description": "Возможные переходы между статусами",
            "items": {
              "type": "object",
              "properties": {
                "status_from": {
                  "type": "string",
                  "description": "Код исходного статуса"
                },
                "status_to": {
                  "type": "string",
                  "description": "Код целевого статуса"
                },
                "name": {
                  "type": "string",
                  "description": "Название кнопки для перехода"
                },
                "form": {
                  "type": "string",
                  "description": "Код формы для перехода"
                },
                "code": {
                  "type": "string",
                  "description": "Произвольный код для перехода"
                },
                "color_theme": {
                  "type": "string",
                  "enum": [
                    null,
                    "info",
                    "warning",
                    "danger",
                    "success",
                    "brown",
                    "deep-orange",
                    "yellow",
                    "lime",
                    "light-green",
                    "cyan",
                    "light-blue",
                    "indigo",
                    "neutral",
                    "vinous",
                    "purple",
                    "teal",
                    "dark",
                    "white",
                    "default",
                    "primary",
                    "secondary"
                  ],
                  "description": "Цвет перехода статуса"
                }
              },
              "required": [
                "status_from",
                "code",
                "name",
                "status_to"
              ]
            }
          },
          "attributes": {
            "type": "array",
            "description": "Список полей в справочнике",
            "items": {
              "type": "object",
              "properties": {
                "name": {
                  "type": "string",
                  "description": "Название атрибута на русском языке"
                },
                "code": {
                  "type": "string",
                  "description": "Уникальный код атрибута"
                },
                "is_multiple": {
                  "type": "boolean",
                  "description": "Признак множественного значения. Только для типа fk и enum",
                  "default": false
                },
                "type": {
                  "type": [
                    "string",
                    "null"
                  ],
                  "enum": [
                    "text",
                    "bool",
                    "int",
                    "float",
                    "date",
                    "date_time",
                    "enum",
                    "json"
                  ],
                  "description": "Тип данных"
                },
                "enum_values": {
                  "type": [
                    "array",
                    "null"
                  ],
                  "description": "Значения перечисления, обязательно если тип enum!!",
                  "items": {
                    "type": "string",
                    "description": "Значения"
                  }
                },
                "ref": {
                  "type": [
                    "string",
                    "null"
                  ],
                  "description": "Справочник, на который ссылается (если object)"
                }
              },
              "required": [
                "name",
                "type"
              ]
            }
          },
          "default_status": {
            "type": [
              "string",
              "null"
            ],
            "description": "Статус по умолчанию для набора данных"
          },
          "forms": {
            "type": "array",
            "description": "Формы, связанные с набором данных",
            "items": {
              "type": "object",
              "properties": {
                "code": {
                  "type": "string",
                  "description": "Код формы"
                },
                "name": {
                  "type": "string",
                  "description": "Название формы"
                },
                "type": {
                  "type": "integer",
                  "enum": [
                    1,
                    2,
                    3,
                    4,
                    6,
                    7
                  ],
                  "description": "Тип формы",
                  "enumNames": [
                    "Форма элемента",
                    "Форма списка",
                    "Форма экспорта",
                    "Форма для операции",
                    "Лендинг",
                    "Форма сравнения"
                  ]
                }
              },
              "required": [
                "code",
                "name",
                "type"
              ]
            }
          }
        },
        "required": [
          "code",
          "name"
        ]
      }
    },
    "personal_offices": {
      "type": "array",
      "description": "Личные кабинеты",
      "items": {
        "type": "object",
        "properties": {
          "code": {
            "type": "string",
            "description": "Код личного кабинета"
          },
          "name": {
            "type": "string",
            "description": "Название личного кабинета"
          },
          "menu": {
            "type": "array",
            "description": "Пункты меню",
            "items": {
              "$ref": "#/$defs/menuItem"
            }
          }
        },
        "required": [
          "code",
          "name",
          "menu"
        ]
      }
    },
    "statuses": {
      "type": "array",
      "description": "Список всех доступных статусов в системе",
      "items": {
        "type": "object",
        "properties": {
          "code": {
            "type": "string",
            "description": "Код статуса"
          },
          "name": {
            "type": "string",
            "description": "Название статуса"
          },
          "color": {
            "type": [
              "string",
              "null"
            ],
            "enum": [
              "info",
              "warning",
              "danger",
              "success",
              "brown",
              "deep-orange",
              "yellow",
              "lime",
              "light-green",
              "cyan",
              "light-blue",
              "indigo",
              "neutral",
              "vinous",
              "purple",
              "teal",
              "dark",
              "white",
              "default",
              "primary",
              "secondary"
            ],
            "description": "Цвет статуса"
          },
          "icon": {
            "type": "string",
            "description": "Иконка статуса из Font Awesome Solid (fas), например, fas fa-check"
          }
        },
        "required": [
          "code",
          "name",
          "color",
          "icon"
        ]
      }
    }
  },
  "$defs": {
    "menuItem": {
      "type": "object",
      "properties": {
        "code": {
          "type": "string",
          "description": "Код пункта меню"
        },
        "name": {
          "type": "string",
          "description": "Название пункта меню"
        },
        "icon": {
          "type": "string",
          "description": "Иконка пункта меню"
        },
        "url": {
          "type": [
            "string",
            "null"
          ],
          "description": "URL личного кабинета"
        },
        "form_list_code": {
          "type": [
            "string",
            "null"
          ],
          "description": "Код формы списка для личного кабинета"
        },
        "form_landing_code": {
          "type": [
            "string",
            "null"
          ],
          "description": "Код формы лендинга для личного кабинета"
        },
        "sort_index": {
          "type": "integer",
          "description": "Порядок сортировки"
        },
        "children": {
          "type": "array",
          "description": "Подменю",
          "items": {
            "$ref": "#/$defs/menuItem"
          }
        }
      },
      "required": [
        "code",
        "name",
        "icon",
        "sort_index"
      ]
    }
  },
  "required": [
  ]
}
```

</details>

## Доступные типы данных

При создании схемы можно использовать следующие типы:

| Тип | Описание | Пример значения |
|-----|----------|-----------------|
| `text` | Текстовая строка | "Иван Иванов" |
| `int` | Целое число | 42 |
| `float` | Дробное число | 99.99 |
| `bool` | Логическое значение | true/false |
| `date` | Дата | "2024-01-15" |
| `date_time` | Дата и время | "2024-01-15T10:30:00Z" |
| `enum` | Выбор из списка | "active" |
| `json` | Произвольный JSON | {"key": "value"} |
| `object` | Ссылка на другой набор | ID записи |

## Пошаговая инструкция

### Шаг 1: Скопируйте шаблон

Скопируйте текст шаблона выше (развернув спойлер).

### Шаг 2: Откройте ИИ-ассистента

Используйте Claude, ChatGPT или другого ИИ-ассистента.

### Шаг 3: Создайте промпт

Вот пример детального промпта для создания схемы:

```
Создай схему набора данных для системы управления задачами на основе этого шаблона (переходы указывать не обязательно, статус можно добавить уже имеющийся в платформе, хотя бы один):
[вставьте сюда полный текст schema_template.json]

Основные поля:
1. Код набора данных: tasks
2. Название набора данных: Задачи

Атрибуты:
- title (текст) - Название задачи
- description (текст) - Описание задачи  
- assignee (object, ссылка на users) - Исполнитель
- priority (enum: low, medium, high) - Приоритет
- created_at (date_time) - Дата создания
- due_date (date) - Срок выполнения
- estimated_hours (float) - Оценка времени в часах
- is_completed (bool) - Завершена ли задача
- tags (enum с множественным выбором: bug, feature, documentation, testing) - Теги
- attachments (json) - Прикрепленные файлы

Статусы и переходы:
- new (Новая) → in_progress (В работе) 
- in_progress → review (На проверке)
- review → done (Выполнена) или in_progress (если нужны доработки)
- Из любого статуса можно перейти в cancelled (Отменена)

Цвета статусов:
- new: info
- in_progress: warning  
- review: primary
- done: success
- cancelled: danger

Создай только секцию datasets, без personal_offices и общих statuses.
```

### Шаг 4: Получите результат

ИИ-ассистент создаст готовую схему. Пример результата:

```json
{
  "model": "tasks",
  "datasets": [
    {
      "code": "tasks",
      "name": "Задачи",
      "default_status": "new",
      "attributes": [
        {
          "code": "title",
          "name": "Название задачи",
          "type": "text"
        },
        {
          "code": "description",
          "name": "Описание задачи",
          "type": "text"
        },
        {
          "code": "assignee",
          "name": "Исполнитель",
          "type": "object",
          "ref": "users"
        },
        {
          "code": "priority",
          "name": "Приоритет",
          "type": "enum",
          "enum_values": ["low", "medium", "high"]
        },
        {
          "code": "created_at",
          "name": "Дата создания",
          "type": "date_time"
        },
        {
          "code": "due_date",
          "name": "Срок выполнения",
          "type": "date"
        },
        {
          "code": "estimated_hours",
          "name": "Оценка времени в часах",
          "type": "float"
        },
        {
          "code": "is_completed",
          "name": "Завершена ли задача",
          "type": "bool"
        },
        {
          "code": "tags",
          "name": "Теги",
          "type": "enum",
          "is_multiple": true,
          "enum_values": ["bug", "feature", "documentation", "testing"]
        },
        {
          "code": "attachments",
          "name": "Прикрепленные файлы",
          "type": "json"
        }
      ],
      "status_transitions": [
        {
          "status_from": "new",
          "status_to": "in_progress",
          "name": "Взять в работу",
          "code": "start_work",
          "color_theme": "primary"
        },
        {
          "status_from": "in_progress",
          "status_to": "review",
          "name": "Отправить на проверку",
          "code": "send_review",
          "color_theme": "info"
        },
        {
          "status_from": "review",
          "status_to": "done",
          "name": "Принять",
          "code": "approve",
          "color_theme": "success"
        },
        {
          "status_from": "review",
          "status_to": "in_progress",
          "name": "Вернуть на доработку",
          "code": "reject",
          "color_theme": "warning"
        },
        {
          "status_from": "new",
          "status_to": "cancelled",
          "name": "Отменить",
          "code": "cancel_new",
          "color_theme": "danger"
        },
        {
          "status_from": "in_progress",
          "status_to": "cancelled",
          "name": "Отменить",
          "code": "cancel_progress",
          "color_theme": "danger"
        },
        {
          "status_from": "review",
          "status_to": "cancelled",
          "name": "Отменить",
          "code": "cancel_review",
          "color_theme": "danger"
        }
      ]
    }
  ],
  "statuses": [
    {
      "code": "new",
      "name": "Новая",
      "color": "info",
      "icon": "fas fa-inbox"
    },
    {
      "code": "in_progress",
      "name": "В работе",
      "color": "warning",
      "icon": "fas fa-spinner"
    },
    {
      "code": "review",
      "name": "На проверке",
      "color": "primary",
      "icon": "fas fa-eye"
    },
    {
      "code": "done",
      "name": "Выполнена",
      "color": "success",
      "icon": "fas fa-check-circle"
    },
    {
      "code": "cancelled",
      "name": "Отменена",
      "color": "danger",
      "icon": "fas fa-times-circle"
    }
  ]
}
```

### Шаг 5: Сохраните схему

1. Создайте директорию `datasets/` в корне вашего проекта (если её ещё нет)
2. Сохраните полученную схему в файл `datasets/tasks_dataset.json`
3. Убедитесь, что имя файла соответствует шаблону: `{code}_dataset.json`

## 📝 Правила именования файлов схем

> **⚠️ Важно**: B3SDK автоматически ищет файлы схем по специальному паттерну. Несоблюдение правил именования приведёт к тому, что схема не будет найдена.

### Обязательный паттерн

Все файлы схем наборов данных должны следовать паттерну:

```
{dataset_code}_dataset.json
```

где `{dataset_code}` — это код вашего набора данных.

### Примеры правильного именования

| Код набора данных | Имя файла |
|-------------------|-----------|
| `tasks` | `tasks_dataset.json` |
| `users` | `users_dataset.json` |
| `example_dataset` | `example_dataset_dataset.json` |
| `participants` | `participants_dataset.json` |
| `waste_sites` | `waste_sites_dataset.json` |

### Типичные ошибки

```bash
# ❌ Неправильно
tasks.json              # Отсутствует суффикс _dataset
dataset_tasks.json      # Неверный порядок
tasks-dataset.json      # Использован дефис вместо подчёркивания
Tasks_dataset.json      # Регистр важен!

# ✅ Правильно
tasks_dataset.json
```

### Проверка именования

Если при вызове `client.dataset("tasks")` вы получаете ошибку "Схема не найдена", проверьте:

1. **Имя файла** точно соответствует паттерну `tasks_dataset.json`
2. **Расположение** файла в одной из директорий `B3SDK_DATASET_PATHS`
3. **Регистр букв** в имени файла (Linux/Mac чувствительны к регистру)

### Шаг 6: Проверьте работу

```python
from b3sdk import B3Client

# Инициализация клиента
client = B3Client.from_token(
    base_url="https://api.example.com",
    token="your-token"
)

# Получение набора данных
tasks = client.dataset("tasks")

# Создание первой задачи
new_task = tasks.create({
    "title": "Изучить B3SDK",
    "description": "Прочитать документацию и создать первый проект",
    "priority": "high",
    "assignee": 123,  # ID пользователя
    "due_date": "2024-12-31",
    "estimated_hours": 4.5,
    "is_completed": False,
    "tags": ["documentation", "feature"]
})

print(f"Создана задача: {new_task['title']}")
```

## Советы для создания хорошего промпта

1. **Будьте конкретны с типами данных**
   ```
   ❌ "поле для даты"
   ✅ "due_date (date) - Срок выполнения"
   ```

2. **Указывайте все значения для enum**
   ```
   ❌ "статус задачи"
   ✅ "status (enum: new, in_progress, done, cancelled) - Статус"
   ```

3. **Опишите связи между наборами**
   ```
   ❌ "пользователь"
   ✅ "assignee (object, ссылка на users) - Исполнитель"
   ```

4. **Детализируйте переходы статусов**
   ```
   ❌ "обычные статусы задачи"
   ✅ "new → in_progress → review → done"
   ```

## Частые вопросы

### Как добавить поле со множественным выбором?

Укажите в промпте `is_multiple: true`:
```
tags (enum с множественным выбором: bug, feature, test) - Теги задачи
```

### Как сделать поле обязательным?

B3SDK автоматически проверяет обязательность полей при операциях `create`. Укажите это в описании поля для ясности.

### Можно ли изменить схему после создания?

Да, просто отредактируйте JSON файл. Изменения применятся при следующем запуске.

## См. также

- [Автоматическое обнаружение схем](dataset-discovery.md) — детали работы системы валидации
- [Быстрый старт](../getting-started/quickstart.md) — начало работы с B3SDK
- [API Reference: DatasetRepository](../api-reference/dataset.md) — полный справочник по работе с данными

---

[← К руководствам](../README.md#руководства) | [К оглавлению](../README.md)