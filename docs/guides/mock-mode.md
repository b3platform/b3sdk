# Имитационный режим в B3SDK

Имитационный режим позволяет разрабатывать и тестировать приложения без подключения к реальному серверу Big3. В этом режиме SDK возвращает предзаданные тестовые данные вместо выполнения реальных HTTP запросов.

## 🎯 Когда использовать имитационный режим

- **Unit тестирование** - изоляция тестов от внешних зависимостей
- **Разработка без доступа к серверу** - работа в офлайн режиме
- **Прототипирование** - проверка идей без настройки инфраструктуры
- **CI/CD пайплайны** - тесты не зависят от доступности внешних сервисов
- **Обучение и демонстрации** - безопасная среда для экспериментов

## 🚀 Быстрый старт

### Автоматическая активация (deprecated)

⚠️ **Внимание**: Автоматическая активация устарела и будет удалена в версии 2.0

```python
from b3sdk import B3Client

# Имитационный режим активируется автоматически для URL с 'test'
client = B3Client.from_token("https://app.test.big3.ru", "any_token")
```

### Явное управление режимом (рекомендуется)

```python
from b3sdk import B3Client

# Явно включить имитационный режим
client = B3Client.from_token(
    "https://api.big3.ru", 
    "token",
    use_mock=True
)

# Явно отключить имитационный режим (реальные запросы)
client = B3Client.from_credentials(
    "https://app.test.oc.big3.ru",
    "admin",
    "password", 
    use_mock=False  # Важно для интеграционных тестов!
)
```

## 📊 Поддерживаемые датасеты

Имитационный режим предоставляет тестовые данные для следующих датасетов:

| Датасет | Описание | Mock данные |
|---------|----------|-------------|
| `participants` | Контрагенты | ООО и ПАО компании с ИНН, КПП |
| `regions` | Регионы | Московская и Ленинградская области |
| `employees` | Сотрудники | Менеджер и директор |
| `boroughs` | Муниципалитеты | Москва и Санкт-Петербург |
| `type_company` | Типы компаний | Производственная компания |
| `okved` | ОКВЭД | Производство пищевых продуктов |

## 🔧 Поддерживаемые операции

### CRUD операции

```python
# CREATE - возвращает данные с добавленным ID
participant = client.dataset("participants").create({
    "name": "ООО Новая компания",
    "inn": "7707999999",
    "ownership_mode": "ООО"
})
print(participant['id'])  # 1

# READ - возвращает mock объект
participant = client.dataset("participants").get(1)
print(participant['name'])  # "ООО Московская компания"

# UPDATE - возвращает обновленные данные
updated = client.dataset("participants").update(1, {
    "name": "ООО Обновленная компания"
})
print(updated['name'])  # "ООО Обновленная компания"

# DELETE - возвращает успешный статус
client.dataset("participants").delete(1)  # Без ошибок
```

### Запросы к коллекциям

```python
# LIST - возвращает 2 mock объекта
participants = client.dataset("participants").all()
print(len(participants))  # 2
print(participants[0]['name'])  # "ООО Московская компания"
print(participants[1]['name'])  # "ПАО Российская компания"

# FILTER - возвращает те же данные (фильтрация не эмулируется)
filtered = (
    client.dataset("participants")
    .filter(
        ownership_mode="ООО"
    )
    .execute()
)
print(len(filtered))  # 2 (фильтрация игнорируется в имитационный режиме)
```

## 🧪 Использование в тестах

### Unit тесты с имитационный режимом

```python
import unittest
from b3sdk import B3Client

class TestParticipantService(unittest.TestCase):
    def setUp(self):
        # Имитационный режим включен автоматически для unit тестов
        self.client = B3Client.from_token(
            "https://test.api", 
            "test_token",
            use_mock=True
        )
        
    def test_create_participant(self):
        # Тест не зависит от реального сервера
        participant = self.client.dataset("participants").create({
            "name": "Тестовая компания",
            "inn": "1234567890",
            "ownership_mode": "ООО"
        })
        
        self.assertIsNotNone(participant['id'])
        self.assertEqual(participant['name'], "Тестовая компания")
```

### Интеграционные тесты с реальным API

```python
class TestRealAPI(unittest.TestCase):
    def setUp(self):
        # Явно отключаем mock для интеграционных тестов
        self.client = B3Client.from_credentials(
            "https://app.test.oc.big3.ru",
            "admin",
            "password",
            use_mock=False  # Важно!
        )
        
    def test_real_participant_creation(self):
        # Этот тест работает с реальным API
        participant = self.client.dataset("participants").create({
            "name": "Реальная компания",
            "inn": "7707123456",
            "ownership_mode": "ООО"
        })
        
        # Проверяем реальный ответ сервера
        self.assertIsNotNone(participant['id'])
```

## ⚙️ Расширенная настройка

### Создание собственного mock транспорта

Для более сложных сценариев можно создать свой mock транспорт:

```python
from b3sdk._transport.base import Transport


class CustomMockTransport(Transport):
    def request(self, method, path, **kwargs):
        # Кастомная логика mock ответов
        if path.startswith("/api/custom/"):
            return {
                'success': True,
                'status_code': 200,
                'json': {'custom': 'data'},
                'headers': {}
            }
        # Делегируем остальное базовому классу
        return super().request(method, path, **kwargs)


# Использование
client = B3Client(
    "https://api.big3.ru",
    auth_provider=TokenAuthProvider("token"),
    transport=CustomMockTransport()
)
```

## 📝 Особенности и ограничения

### Что работает

- ✅ Все CRUD операции (create, read, update, delete)
- ✅ Запросы к спискам (all, limit, offset)
- ✅ Базовая структура ответов соответствует реальному API
- ✅ Схемы датасетов из DatasetRegistry
- ✅ Валидация данных по схемам

### Ограничения

- ❌ Фильтрация не эмулируется (filter возвращает все данные)
- ❌ Сортировка не эмулируется
- ❌ Пагинация всегда возвращает 2 объекта
- ❌ Связи между объектами не эмулируются
- ❌ Bulk операции возвращают упрощенные ответы

## 🎯 Best Practices

1. **Явно указывайте режим**
   ```python
   # ✅ Хорошо - явное управление
   client = B3Client.from_token(url, token, use_mock=True)
   
   # ❌ Плохо - полагаться на автоопределение
   client = B3Client.from_token("https://test.api", token)
   ```

2. **Используйте разные клиенты для разных типов тестов**
   ```python
   # Unit тесты - mock клиент
   mock_client = B3Client.from_token(url, token, use_mock=True)
   
   # Интеграционные тесты - реальный клиент  
   real_client = B3Client.from_token(url, token, use_mock=False)
   ```

3. **Проверяйте режим в коде**
   ```python
   # Можно определить режим по типу транспорта
   if hasattr(client.transport, '_force_real_requests'):
       is_mock = not client.transport._force_real_requests
   ```

## 🔄 Миграция с автоматического на явный режим

Если ваш код использует автоматическое определение имитационный режима:

```python
# Старый код (deprecated)
client = B3Client.from_token("https://app.test.big3.ru", token)
# Имитационный режим включается автоматически из-за 'test' в URL

# Новый код (рекомендуется)
client = B3Client.from_token(
    "https://app.test.big3.ru", 
    token,
    use_mock=True  # Явно указываем режим
)
```

## 📚 См. также

- [Быстрый старт](../getting-started/quickstart.md) - основы работы с b3sdk
- [API Reference: B3Client](../api-reference/client.md) - полное описание клиента
- [Решение проблем](troubleshooting.md) - диагностика и устранение ошибок
- [Обнаружение наборов данных](dataset-discovery.md) - работа со схемами

---

[← К руководствам](../README.md#руководства) | [К оглавлению](../README.md) | [Решение проблем →](troubleshooting.md)