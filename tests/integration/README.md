# 🌐 Интеграционные тесты B3SDK

## 🎯 Особенности интеграционных тестов

- Работают с **реальным API** (не mock)
- Требуют **сетевое подключение** и **валидные учетные данные**
- Могут выполняться **дольше 2 минут** (превышают лимит Claude Code)
- Все файлы начинаются с префикса **itest_**

## ⚙️ Настройка

### Обязательные переменные
```env
B3_TEST_URL=https://app.test.oc.big3.ru
B3_TEST_USERNAME=admin
B3_TEST_PASSWORD=yt45dEkQ
```

Полная документация: [→ wd/ai-context/testing/technical-guide.md](../../wd/ai-context/testing/technical-guide.md)

## 📊 Статус тестов

| Группа тестов | Количество | Фокус |
|--------------|------------|--------|
| Авторизация | 43 | Все методы аутентификации |
| CRUD операции | 27 | Создание, чтение, обновление, удаление |
| Dataset Discovery | 19 | Обнаружение и метаданные |
| E2E сценарии | 20 | Полные рабочие процессы |
| Граничные случаи | 13 | Лимиты, ошибки, валидация |
| Производительность | 13 | Нагрузка, параллельность |
| Waste Sites | 19 | Специфика МНО |
| **ИТОГО** | **154+** | **100% готовы** |

## 🔧 Базовые классы

### BaseIntegrationTestCase
```python
from tests.integration.utils.base_test_classes import BaseIntegrationTestCase

class TestMyIntegration(BaseIntegrationTestCase):
    """Наследуй от этого класса для интеграционных тестов."""
    
    def test_real_api_call(self):
        # self.client уже настроен с реальными credentials
        result = self.client.datasets("participants").list()
        self.assertIsNotNone(result)
```

### Вспомогательные утилиты
- `DataFactory` - создание тестовых данных на сервере
- `TestDataCleaner` - очистка после тестов
- `PerformanceMonitor` - замер производительности

## ⚠️ Важные особенности

### Формат endpoints
```python
# Автоматическое формирование URL
# /api/wf__<model>__<dataset>/
# Например: /api/wf__waste_site__waste_site/
```

### Очистка данных
```python
def tearDown(self):
    """Всегда очищай созданные тестовые данные."""
    super().tearDown()
    self.cleanup_test_data()
```

### Изоляция тестов
- Каждый тест создает свои данные
- Используй уникальные имена (timestamps, UUID)
- Не полагайся на данные из других тестов

## 📝 Примеры типовых задач

### Тест с реальной авторизацией
```python
def test_jwt_auth_flow(self):
    """Полный цикл JWT авторизации."""
    # 1. Получить токен
    token = self.client.auth.get_jwt_token()
    
    # 2. Использовать токен
    auth_client = B3Client.from_token(self.base_url, token)
    result = auth_client.datasets("participants").list()
    
    # 3. Проверить результат
    self.assertIn('results', result)
```

### Тест производительности
```python
def test_bulk_create_performance(self):
    """Проверка скорости bulk операций."""
    items = [self.factory.build_participant() for _ in range(100)]
    
    start_time = time.time()
    self.client.datasets("participants").bulk_create(items)
    duration = time.time() - start_time
    
    self.assertLess(duration, 5.0, "Bulk create должен выполняться < 5 сек")
```

### Тест граничных случаев
```python
def test_pagination_limits(self):
    """Проверка максимальных лимитов пагинации."""
    # API должен ограничивать максимальный limit
    result = self.client.datasets("participants").list(limit=10000)
    self.assertLessEqual(len(result['results']), 1000)
```

## 🐛 Частые проблемы

Решение проблем с:
- **Таймаутами** - увеличьте B3SDK_TIMEOUT в .env
- **Аутентификацией** - проверьте B3_TEST_USERNAME/PASSWORD
- **Rate limiting** - добавьте задержки между запросами
- **Сетевыми ошибками** - проверьте доступность B3_TEST_URL