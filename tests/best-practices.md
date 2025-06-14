# Best Practices для тестирования B3SDK

## 🎯 Принципы написания хороших тестов

### 1. Один тест - одна проверка

```python
# ❌ Плохо - тестируем сразу несколько вещей
def test_participant_operations(self):
    # Создание
    created = self.client.dataset("participants").create(data)
    self.assertIsNotNone(created['id'])
    
    # Обновление
    updated = self.client.dataset("participants").update(created['id'], new_data)
    self.assertEqual(updated['name'], new_data['name'])
    
    # Удаление
    self.client.dataset("participants").delete(created['id'])

# ✅ Хорошо - каждый аспект в отдельном тесте
def test_create_participant_returns_object_with_id(self):
    created = self.client.dataset("participants").create(data)
    self.assertIsNotNone(created['id'])

def test_update_participant_changes_name(self):
    participant = self.create_test_participant()
    updated = self.client.dataset("participants").update(
        participant['id'], 
        {"name": "Новое имя"}
    )
    self.assertEqual(updated['name'], "Новое имя")
```

### 2. Описательные имена

```python
# ❌ Плохо - непонятно что тестируем
def test_filter(self):
def test_error(self):
def test_1(self):

# ✅ Хорошо - сразу понятна цель теста
def test_filter_by_status_returns_only_active_participants(self):
def test_create_without_required_field_raises_validation_error(self):
def test_bulk_create_with_100_items_completes_under_5_seconds(self):
```

### 3. Изоляция через фабрики и builders

```python
# ❌ Плохо - дублирование данных
def test_one(self):
    data = {
        "name": "ООО Компания",
        "inn": "7707123456",
        "kpp": "770701001",
        "ownership_mode": "ООО",
        "is_active": True,
        "registration_date": "2020-01-01"
    }

# ✅ Хорошо - используем фабрику
def test_one(self):
    data = self.factory.create_participant(is_active=True)
    
# Или builder pattern для сложных случаев
def test_complex(self):
    participant = (ParticipantBuilder()
        .with_ownership_mode("ПАО")
        .with_employees(3)
        .with_region("Москва")
        .build())
```

## 🧪 Паттерны тестирования

### Given-When-Then (Behavior-Driven)

```python
def test_discount_calculation(self):
    # Given - контекст
    customer = self.create_vip_customer()
    order = self.create_order(amount=1000)
    
    # When - действие
    discount = self.calculator.calculate_discount(customer, order)
    
    # Then - ожидаемый результат
    self.assertEqual(discount, 100)  # 10% для VIP
```

### Параметризованные тесты

```python
def test_multiple_ownership_modes(self):
    """Проверяем валидацию для разных форм собственности."""
    test_cases = [
        # (ownership_mode, inn_length, has_kpp, expected_valid)
        ("ООО", 10, True, True),
        ("ИП", 12, False, True),
        ("ПАО", 10, True, True),
        ("ИП", 10, True, False),  # ИП не должен иметь КПП
    ]
    
    for ownership_mode, inn_length, has_kpp, expected_valid in test_cases:
        with self.subTest(ownership_mode=ownership_mode):
            data = self.build_participant_data(
                ownership_mode=ownership_mode,
                inn_length=inn_length,
                has_kpp=has_kpp
            )
            
            if expected_valid:
                result = self.validator.validate(data)
                self.assertTrue(result.is_valid)
            else:
                with self.assertRaises(ValidationError):
                    self.validator.validate(data)
```

### Test Data Builders

```python
class ParticipantBuilder:
    def __init__(self):
        self.data = {
            "name": "Тестовая компания",
            "inn": "7707123456",
            "ownership_mode": "ООО"
        }
    
    def with_name(self, name):
        self.data['name'] = name
        return self
    
    def with_inn(self, inn):
        self.data['inn'] = inn
        return self
    
    def but_without(self, field):
        self.data.pop(field, None)
        return self
    
    def build(self):
        return self.data.copy()

# Использование
def test_validation(self):
    invalid_data = (ParticipantBuilder()
        .but_without('inn')
        .build())
    
    with self.assertRaises(ValidationError):
        self.service.create(invalid_data)
```

## 🔍 Тестирование граничных случаев

### Проверка границ

```python
def test_field_length_boundaries(self):
    """Тестируем граничные значения длины полей."""
    # Ровно на границе
    max_length_name = "А" * 255
    result = self.service.create({"name": max_length_name})
    self.assertEqual(len(result['name']), 255)
    
    # За границей
    too_long_name = "А" * 256
    with self.assertRaises(ValidationError) as ctx:
        self.service.create({"name": too_long_name})
    self.assertIn("exceeds maximum length", str(ctx.exception))
```

### Null и пустые значения

```python
def test_optional_fields_handling(self):
    """Необязательные поля должны корректно обрабатывать null."""
    test_cases = [
        (None, None),          # null -> null
        ("", None),            # пустая строка -> null
        ("  ", None),          # только пробелы -> null
        ("value", "value"),    # значение -> значение
    ]
    
    for input_val, expected in test_cases:
        with self.subTest(input=input_val):
            result = self.service.create({
                "name": "Тест",
                "email": input_val
            })
            self.assertEqual(result.get('email'), expected)
```

## 🚀 Производительность и асинхронность

### Тестирование тайм-аутов

```python
def test_request_timeout(self):
    """Запрос должен прерываться по таймауту."""
    with patch('requests.get') as mock_get:
        # Симулируем долгий ответ
        mock_get.side_effect = requests.Timeout()
        
        with self.assertRaises(TimeoutError):
            self.client.dataset("participants").all()
        
        # Проверяем что был правильный таймаут
        mock_get.assert_called_with(ANY, timeout=30)
```

### Массовые операции

```python
def test_bulk_create_performance(self):
    """Массовое создание должно быть эффективным."""
    items = [self.factory.create_participant() for _ in range(100)]
    
    start_time = time.time()
    results = self.client.dataset("participants").bulk_create(items)
    duration = time.time() - start_time
    
    self.assertEqual(len(results), 100)
    self.assertLess(duration, 5.0, "Bulk create took too long")
```

## 🛡️ Безопасность в тестах

### Не коммитьте секреты

```python
# ❌ Плохо - реальные credentials в коде
def test_auth(self):
    client = B3Client.from_credentials(
        "https://api.big3.ru",
        "admin@company.ru",
        "MyRealPassword123!"
    )

# ✅ Хорошо - используем переменные окружения или mock
def test_auth(self):
    client = B3Client.from_credentials(
        os.getenv('TEST_URL', 'https://test.api'),
        os.getenv('TEST_USER', 'test@test.com'),
        os.getenv('TEST_PASS', 'test_password'),
        use_mock=True
    )
```

### Очистка чувствительных данных

```python
def tearDown(self):
    """Очищаем чувствительные данные после теста."""
    # Очищаем токены из памяти
    if hasattr(self, 'client'):
        self.client._auth_provider._token = None
    
    # Очищаем временные файлы
    for temp_file in self.temp_files:
        if os.path.exists(temp_file):
            os.remove(temp_file)
```

## 📝 Документирование тестов

### Docstrings для контекста

```python
def test_concurrent_updates_handle_conflicts(self):
    """
    Проверяем обработку конфликтов при одновременном обновлении.
    
    Сценарий:
    1. Два клиента получают один объект
    2. Оба пытаются его обновить
    3. Второй должен получить ошибку конфликта
    
    Это важно для предотвращения потери данных в 
    многопользовательской среде.
    """
    # Реализация теста...
```

### Комментарии для сложной логики

```python
def test_retry_mechanism(self):
    # Настраиваем mock для симуляции сетевых ошибок
    # Первые 2 вызова - ошибка, третий - успех
    self.mock_transport.request.side_effect = [
        NetworkError("Connection failed"),
        NetworkError("Connection failed"),
        {"success": True, "data": {"id": 1}}
    ]
    
    # SDK должен автоматически повторить запрос
    result = self.client.dataset("participants").get(1)
    
    # Проверяем что было ровно 3 попытки
    self.assertEqual(self.mock_transport.request.call_count, 3)
    self.assertEqual(result['id'], 1)
```

## 🔄 Поддержка и рефакторинг

### Хрупкие тесты

```python
# ❌ Плохо - тест зависит от порядка полей
def test_response(self):
    response = self.client.get_info()
    self.assertEqual(
        str(response),
        "{'id': 1, 'name': 'Test', 'status': 'active'}"
    )

# ✅ Хорошо - проверяем только важное
def test_response(self):
    response = self.client.get_info()
    self.assertEqual(response['id'], 1)
    self.assertEqual(response['status'], 'active')
```

### DRY в тестах

```python
# Выносим общую логику в helper методы
class TestParticipants(unittest.TestCase):
    def _create_active_participant(self, **kwargs):
        """Helper для создания активного контрагента."""
        defaults = {
            "name": "Тестовая компания",
            "inn": "7707123456",
            "ownership_mode": "ООО",
            "is_active": True
        }
        defaults.update(kwargs)
        return self.client.dataset("participants").create(defaults)
    
    def test_filter_active(self):
        # Используем helper
        active = self._create_active_participant()
        inactive = self._create_active_participant(is_active=False)
        
        results = self.client.dataset("participants").filter(
            is_active=True
        ).execute()
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], active['id'])
```

## 🎭 Mock стратегии

### Mock только внешние зависимости

```python
# ❌ Плохо - мокаем внутренние компоненты
@patch('b3sdk.core.dataset_service.DatasetService._validate')
def test_create(self, mock_validate):
    mock_validate.return_value = True
    # Тест теряет смысл - мы не проверяем реальную валидацию

# ✅ Хорошо - мокаем только внешние вызовы
@patch('requests.post')
def test_create(self, mock_post):
    mock_post.return_value.json.return_value = {"id": 1}
    # Вся внутренняя логика работает, только HTTP вызов замокан
```

### Использование mock side_effect

```python
def test_pagination(self):
    """Тестируем автоматическую пагинацию."""
    # Настраиваем mock для возврата страниц
    self.mock_transport.request.side_effect = [
        {
            'results': [{'id': 1}, {'id': 2}],
            'next': '/api/participants/?page=2'
        },
        {
            'results': [{'id': 3}],
            'next': None
        }
    ]
    
    # SDK должен автоматически загрузить все страницы
    all_results = list(self.client.dataset("participants").all())
    
    self.assertEqual(len(all_results), 3)
    self.assertEqual(self.mock_transport.request.call_count, 2)
```

## 📊 Метрики и мониторинг тестов

### Измерение покрытия

```bash
# Запуск с измерением покрытия
coverage run -m unittest discover
coverage report
coverage html  # Генерирует HTML отчет
```

### Профилирование медленных тестов

```python
import cProfile
import pstats

def test_performance_critical_operation(self):
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Критичная операция
    result = self.service.process_large_dataset(items)
    
    profiler.disable()
    stats = pstats.Stats(profiler)
    stats.sort_stats('cumulative')
    
    # Проверяем что нет неожиданно медленных вызовов
    slow_calls = [
        call for call in stats.stats.items()
        if call[1][3] > 0.1  # Вызовы дольше 100ms
    ]
    self.assertEqual(len(slow_calls), 0, 
                    f"Found slow calls: {slow_calls}")
```

## 🚨 Антипаттерны

### 1. Тесты без assertions
```python
# ❌ Бесполезный тест
def test_create(self):
    self.client.dataset("participants").create({"name": "Test"})
    # Нет проверок!
```

### 2. Слепое следование DRY
```python
# ❌ Избыточная абстракция
def _test_crud_operations(self, dataset_name, valid_data, invalid_data):
    # 50 строк обобщенного кода...

# Лучше явные отдельные тесты для каждого датасета
```

### 3. Зависимость от порядка выполнения
```python
# ❌ Тесты зависят друг от друга
def test_1_create(self):
    self.shared_id = create_item()['id']

def test_2_update(self):
    update_item(self.shared_id)  # Упадет если test_1 не выполнился
```

## 💡 Финальные советы

1. **Пишите тесты как документацию** - они должны объяснять как использовать код
2. **Не бойтесь удалять тесты** - устаревшие тесты хуже их отсутствия
3. **Рефакторите тесты** - они тоже код и требуют поддержки
4. **Слушайте тесты** - если тест сложно написать, возможно API нужно улучшить