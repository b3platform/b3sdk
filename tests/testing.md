# Руководство по тестированию B3SDK

Это руководство описывает принципы и практики написания тестов для B3SDK.

## 📋 Содержание

1. [Обзор тестовой инфраструктуры](#обзор-тестовой-инфраструктуры)
2. [Типы тестов](#типы-тестов)
3. [Написание unit тестов](#написание-unit-тестов)
4. [Написание интеграционных тестов](#написание-интеграционных-тестов)
5. [Написание сценарных тестов](#написание-сценарных-тестов)
6. [Запуск тестов](#запуск-тестов)
7. [Best practices](#best-practices)
8. [Troubleshooting](#troubleshooting)

## 🏗️ Обзор тестовой инфраструктуры

### Структура тестов

```
tests/
├── unit/              # Изолированные тесты компонентов
│   ├── api/          # Тесты API слоя
│   ├── core/         # Тесты бизнес-логики
│   ├── transport/    # Тесты транспортного слоя
│   └── base.py       # Базовый класс для unit тестов
├── integration/       # Тесты с реальным API
│   ├── itest_*.py    # Интеграционные тесты (префикс itest_)
│   └── utils/        # Утилиты и базовые классы
├── scenarios/         # Сквозные сценарии использования
│   ├── test_*.py     # Сценарные тесты
│   └── base.py       # Базовый класс для сценариев
├── datasets/          # Тестовые схемы датасетов
├── fixtures/          # Фабрики тестовых данных
└── constants.py       # Константы для тестов
```

### Используемые инструменты

- **unittest** - основной фреймворк (не pytest!)
- **unittest.mock** - для изоляции компонентов
- **factory-boy** - генерация тестовых данных
- **python-dotenv** - управление конфигурацией

## 🧪 Типы тестов

### 1. Unit тесты

**Цель**: Проверка изолированной работы отдельных компонентов

**Характеристики**:
- Используют mock режим по умолчанию
- Не требуют внешних зависимостей
- Быстрые (< 0.1s на тест)
- Проверяют контракты, не реализацию

### 2. Интеграционные тесты

**Цель**: Проверка взаимодействия с реальным API

**Характеристики**:
- Требуют .env конфигурацию
- Префикс `itest_` в названии файла
- Могут быть медленными (> 5 минут)
- Проверяют реальные сценарии

### 3. Сценарные тесты

**Цель**: Проверка полных workflow пользователя

**Характеристики**:
- Комбинируют несколько операций
- Могут использовать как mock, так и реальный API
- Фокус на бизнес-логике

## 📝 Написание unit тестов

### Базовый шаблон

```python
import unittest
from b3sdk.core.dataset_registry import DatasetRegistry
from tests.unit.base import BaseUnitTestCase

class TestDatasetRegistry(BaseUnitTestCase):
    """Тесты для DatasetRegistry."""
    
    def test_get_schema_returns_valid_schema(self):
        """Получение схемы должно возвращать валидный объект."""
        # Arrange
        dataset_code = "participants"
        
        # Act
        schema = DatasetRegistry.get_schema(dataset_code)
        
        # Assert
        self.assertIsNotNone(schema)
        self.assertEqual(schema.dataset_code, dataset_code)
        self.assertGreater(len(schema.get_fields()), 0)
```

### Тестирование с mock объектами

```python
from unittest.mock import Mock, patch

class TestDatasetService(BaseUnitTestCase):
    """Тесты для DatasetService с mock транспортом."""
    
    def setUp(self):
        super().setUp()
        self.mock_transport = Mock()
        self.schema = self.get_test_schema("participants")
        
    def test_create_sends_correct_request(self):
        """Create должен отправлять POST запрос с данными."""
        # Arrange
        from b3sdk.core.dataset_service import DatasetRepository
        repo = DatasetRepository(
            dataset_code="participants",
            transport=self.mock_transport,
            schema=self.schema
        )
        
        test_data = {
            "name": "ООО Тест",
            "inn": "7707123456",
            "ownership_mode": "ООО"
        }
        
        self.mock_transport.request.return_value = {
            'success': True,
            'status_code': 201,
            'json': {**test_data, 'id': 1}
        }
        
        # Act
        result = repo.create(test_data)
        
        # Assert
        self.mock_transport.request.assert_called_once_with(
            'POST',
            '/wf__participant__participants/',
            json=test_data
        )
        self.assertEqual(result['id'], 1)
```

### Тестирование исключений

```python
class TestValidation(BaseUnitTestCase):
    """Тесты валидации данных."""
    
    def test_invalid_data_raises_validation_error(self):
        """Невалидные данные должны вызывать ValidationError."""
        from b3sdk.types.exceptions import ValidationError
        
        # Arrange
        repo = self.create_test_repository("participants")
        invalid_data = {
            "name": "Без ИНН"  # Отсутствует обязательное поле inn
        }
        
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            repo.create(invalid_data)
        
        self.assertIn("inn", str(context.exception))
```

## 🌐 Написание интеграционных тестов

### Настройка окружения

Создайте файл `.env` в корне проекта:

```env
B3_TEST_URL=https://app.test.oc.big3.ru
B3_TEST_USERNAME=admin
B3_TEST_PASSWORD=yt45dEkQ
SKIP_INTEGRATION_TESTS=false
```

### Базовый интеграционный тест

```python
from tests.integration.utils.base_test_classes import DataTestCase

class TestParticipantIntegration(DataTestCase):
    """Интеграционные тесты для работы с контрагентами."""
    
    def setUp(self):
        super().setUp()
        self.skip_if_no_network()  # Пропустить если нет сети
        
    def test_full_crud_cycle(self):
        """Полный цикл CRUD операций с реальным API."""
        # Arrange
        client = self.create_client(use_mock=False)
        test_data = self.factory.create_valid_participant(
            name="Интеграционный тест"
        )
        
        # Act - Create
        created = client.dataset("participants").create(test_data)
        self.assertIsNotNone(created['id'])
        
        # Act - Read
        retrieved = client.dataset("participants").get(created['id'])
        self.assertEqual(retrieved['name'], test_data['name'])
        
        # Act - Update
        updated = client.dataset("participants").update(
            created['id'],
            {"name": "Обновленное название"}
        )
        self.assertEqual(updated['name'], "Обновленное название")
        
        # Act - Delete
        client.dataset("participants").delete(created['id'])
        
        # Assert - проверяем что удалено
        with self.assertRaises(NotFoundError):
            client.dataset("participants").get(created['id'])
```

### Тестирование с различными типами авторизации

```python
from tests.integration.utils.base_test_classes import AuthTestCase

class TestAuthMethods(AuthTestCase):
    """Тесты различных методов авторизации."""
    
    def test_credentials_auth(self):
        """Авторизация через логин/пароль."""
        client = B3Client.from_credentials(
            self.test_config['B3_TEST_URL'],
            self.test_config['B3_TEST_USERNAME'],
            self.test_config['B3_TEST_PASSWORD'],
            use_mock=False
        )
        
        self.assertAuthenticationSuccess(client)
        
    def test_token_auth(self):
        """Авторизация через готовый токен."""
        # Сначала получаем токен
        creds_client = self.create_client(use_mock=False)
        token = creds_client._auth_provider.get_auth_header()['Authorization']
        
        # Используем токен для создания нового клиента
        token_client = B3Client.from_token(
            self.test_config['B3_TEST_URL'],
            token.replace('Bearer ', ''),
            use_mock=False
        )
        
        self.assertAuthenticationSuccess(token_client)
```

## 🎭 Написание сценарных тестов

### Комплексный сценарий

```python
from tests.scenarios.base import BaseScenarioTestCase

class TestCompanyRegistrationScenario(BaseScenarioTestCase):
    """Сценарий регистрации новой компании."""
    
    def test_complete_company_registration(self):
        """Полный процесс регистрации компании с сотрудниками."""
        # 1. Создаем компанию
        company = self.client.dataset("participants").create({
            "name": "ООО Новая компания",
            "inn": "7707999999",
            "kpp": "770701001",
            "ownership_mode": "ООО",
            "is_active": True
        })
        
        # 2. Добавляем сотрудников
        employees = []
        for i in range(3):
            employee = self.client.dataset("employees").create({
                "name": f"Сотрудник {i+1}",
                "position": ["Менеджер", "Бухгалтер", "Директор"][i],
                "participant": company['id'],
                "email": f"employee{i+1}@company.ru"
            })
            employees.append(employee)
        
        # 3. Проверяем связи
        company_employees = self.client.dataset("employees").filter(
            participant=company['id']
        ).execute()
        
        self.assertEqual(len(company_employees), 3)
        
        # 4. Обновляем статус компании
        self.client.dataset("participants").update(
            company['id'],
            {"is_active": True}
        )
        
        # 5. Проверяем финальное состояние
        final_company = self.client.dataset("participants").get(company['id'])
        self.assertTrue(final_company['is_active'])
```

## 🚀 Запуск тестов

### Все тесты

```bash
# Модульные тесты (unit tests) с .env из корня проекта
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests -p "test_*.py" -t . -v

# Интеграционные тесты (integration tests) с .env из корня проекта
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests/integration -p "itest_*.py" -t . -v

# Сценарные тесты
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest discover -s tests/scenarios -p "test_*.py" -t . -v
```

### Конкретный тест

```bash
# Один файл
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.unit.core.test_dataset_registry -v

# Один класс
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.unit.core.test_dataset_registry.TestDatasetRegistry -v

# Один метод
/big3envs/b3sdk_env/bin/python -m dotenv -f .env run /big3envs/b3sdk_env/bin/python -m unittest tests.unit.core.test_dataset_registry.TestDatasetRegistry.test_get_schema_returns_valid_schema -v
```

## 💡 Best Practices

### 1. Изоляция тестов

```python
def setUp(self):
    """Каждый тест начинает с чистого состояния."""
    super().setUp()
    DatasetRegistry.clear_cache()  # Очистка кешей
    self.test_data = []  # Для отслеживания созданных объектов
    
def tearDown(self):
    """Очистка после теста."""
    # Удаляем созданные объекты
    for item in self.test_data:
        try:
            self.client.dataset(item['dataset']).delete(item['id'])
        except:
            pass
    super().tearDown()
```

### 2. Использование фабрик данных

```python
from tests.fixtures.test_data_factories import ValidatedDataFactory

def test_with_factory_data(self):
    """Используем фабрику для генерации валидных данных."""
    # Генерация данных с гарантированной валидностью
    valid_participant = ValidatedDataFactory.create_valid_participant(
        ownership_mode="ПАО",
        with_email=True,
        with_details=True
    )
    
    result = self.client.dataset("participants").create(valid_participant)
    self.assertIsNotNone(result['id'])
```

### 3. Параметризованные тесты

```python
def test_multiple_ownership_modes(self):
    """Тестируем разные формы собственности."""
    test_cases = [
        ("ООО", "7707123456", "770701001"),
        ("ИП", "770712345678", None),  # ИП без КПП
        ("ПАО", "7707654321", "770701001"),
    ]
    
    for ownership_mode, inn, kpp in test_cases:
        with self.subTest(ownership_mode=ownership_mode):
            data = {
                "name": f"Тест {ownership_mode}",
                "inn": inn,
                "ownership_mode": ownership_mode
            }
            if kpp:
                data["kpp"] = kpp
                
            result = self.client.dataset("participants").create(data)
            self.assertEqual(result['ownership_mode'], ownership_mode)
```

### 4. Проверка граничных условий

```python
def test_edge_cases(self):
    """Тестируем граничные случаи."""
    # Максимальная длина поля
    long_name = "А" * 255
    result = self.client.dataset("participants").create({
        "name": long_name,
        "inn": "7707123456",
        "ownership_mode": "ООО"
    })
    self.assertEqual(len(result['name']), 255)
    
    # Пустые необязательные поля
    minimal = self.client.dataset("participants").create({
        "name": "Минимум",
        "inn": "7707123456",
        "ownership_mode": "ООО"
    })
    self.assertIsNone(minimal.get('email'))
```

## 🐛 Troubleshooting

### Проблема: Тесты падают с `ResourceWarning`

**Решение**: Убедитесь, что закрываете клиенты:

```python
def test_with_context_manager(self):
    """Используйте контекстный менеджер."""
    with self.create_managed_client() as client:
        # Клиент автоматически закроется
        result = client.dataset("participants").all()
```

### Проблема: Mock режим включается неожиданно

**Решение**: Явно указывайте режим:

```python
# Всегда явно указывайте use_mock
client = B3Client.from_token(url, token, use_mock=False)
```

### Проблема: Интеграционные тесты медленные

**Решение**: Используйте пропуск для локальной разработки:

```bash
# Пропустить интеграционные тесты
export SKIP_INTEGRATION_TESTS=true
python -m unittest discover
```

### Проблема: Не находятся схемы датасетов

**Решение**: Убедитесь, что схемы в правильной директории:

```python
# Проверьте пути поиска схем
from b3sdk.core.dataset_registry import DatasetRegistry
print(DatasetRegistry._get_search_paths())
```

## 📚 Дополнительные ресурсы

- [Mock режим](../docs/guides/mock-mode.md) - детали работы mock режима
- [Структура тестовых данных](datasets/README.md) - описание тестовых схем
- [API Reference](../docs/api-reference/client.md) - полное описание API

## 🤝 Вклад в тестирование

При добавлении новой функциональности:

1. **Сначала напишите тест** (TDD подход)
2. **Покройте основные сценарии** unit тестами
3. **Добавьте интеграционный тест** для критичной функциональности
4. **Обновите документацию** если меняется поведение

Помните: хороший тест - это документация и страховка одновременно!