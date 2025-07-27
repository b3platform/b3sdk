# Гайд для ИИ-ассистента
# Создание проекта B3SDK с нуля 

Это пошаговое руководство поможет создать полнофункциональный проект с использованием B3SDK, включая настройку окружения, создание пользовательских наборов данных и интеграцию с B3 Platform.

## Предварительные требования

- Python 3.11.0 или выше
- Доступ к корпоративному репозиторию Nexus
- Учетные данные для B3 Platform (токен или логин/пароль)
- Базовое понимание Python и работы с API

## Шаг 1: Создание структуры проекта

Создайте базовую структуру проекта:

```bash
# Создание директорий
mkdir -p my_b3_project/{datasets,src,tests,docs}
cd my_b3_project

# Создание виртуального окружения (рекомендуется)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Инициализация git (опционально)
git init
```

Итоговая структура:
```
my_b3_project/
├── datasets/           # JSON схемы наборов данных
├── src/               # Исходный код проекта
├── tests/             # Тесты
├── docs/              # Документация проекта
├── .env               # Переменные окружения (не коммитить!)
├── .gitignore         # Игнорируемые файлы
├── requirements.txt   # Зависимости Python
└── README.md          # Описание проекта
```

## Шаг 2: Настройка окружения

### 2.1 Создание .gitignore

```bash
cat > .gitignore << 'EOF'
# Окружение
.env
.env.local
venv/
env/
ENV/

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
*.egg-info/
dist/
build/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# Тесты
.pytest_cache/
.coverage
htmlcov/
.tox/

# Логи
*.log
logs/

# Данные
*.csv
*.xlsx
downloaded_datasets/
EOF
```

### 2.2 Настройка переменных окружения

Если у вас есть существующий проект с .env файлом:
```bash
# Копирование credentials из существующего .env
grep -E "B3_|USERNAME|PASSWORD|TOKEN" ../.env > .env

# Или создание нового .env файла
cat > .env << 'EOF'
# B3 Platform API
B3_API_URL=https://api.b3platform.ru
B3_API_TOKEN=your-token-here
# Альтернативная аутентификация (если нет токена)
# B3_USERNAME=your-username
# B3_PASSWORD=your-password

# B3SDK настройки
B3SDK_DATASET_PATHS=./datasets

# Окружение
ENVIRONMENT=development
LOG_LEVEL=INFO
EOF
```

### 2.3 Обновление pip

```bash
# Убедитесь, что виртуальное окружение активировано (создано в Шаге 1)
# Если нет, активируйте его:
# source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate     # Windows

# Обновление pip
pip install --upgrade pip
```

## Шаг 3: Установка B3SDK

### 3.1 Создание requirements.txt

```bash
cat > requirements.txt << 'EOF'
# Корпоративный репозиторий Nexus
--extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Core
b3sdk
python-dotenv>=1.0.0

# HTTP клиенты (используются B3SDK)
requests>=2.31.0
httpx>=0.24.0

# Утилиты
python-dateutil>=2.8.2
pytz>=2023.3

# Разработка (опционально)
# pytest>=7.4.0
# pytest-cov>=4.1.0
# black>=23.7.0
# flake8>=6.1.0
# mypy>=1.5.1
EOF
```

### 3.2 Установка зависимостей

```bash
# Установка из requirements.txt (Nexus уже указан в файле)
pip install -r requirements.txt

# Альтернатива: настройка pip глобально для всех проектов
mkdir -p ~/.pip
cat > ~/.pip/pip.conf << EOF
[global]
extra-index-url = https://nexus.big3.ru/repository/pypi-group/simple
trusted-host = nexus.big3.ru
timeout = 60
EOF
```

## Шаг 4: Создание пользовательского набора данных

### 4.1 Понимание структуры схемы

B3SDK использует JSON схемы для определения структуры данных. Схема включает:
- **attributes** - поля данных с типами
- **statuses** - возможные статусы записей
- **status_transitions** - правила перехода между статусами

### 4.2 Создание схемы dataset

Создайте файл `datasets/your_dataset.json` (замените `your_dataset` на нужное имя):

```json
{
  "model": "your_model_name",
  "datasets": [
    {
      "code": "your_dataset_code",
      "name": "Название вашего набора данных",
      "default_status": "draft",
      "attributes": [
        {
          "code": "unique_id",
          "name": "Уникальный идентификатор",
          "type": "text",
          "required": true
        },
        {
          "code": "title",
          "name": "Название",
          "type": "text",
          "required": true
        },
        {
          "code": "description",
          "name": "Описание",
          "type": "text"
        },
        {
          "code": "amount",
          "name": "Сумма/Количество",
          "type": "float"
        },
        {
          "code": "date_field",
          "name": "Дата",
          "type": "date_time"
        },
        {
          "code": "status",
          "name": "Статус",
          "type": "enum",
          "enum_values": ["draft", "active", "completed", "archived"],
          "required": true
        },
        {
          "code": "tags",
          "name": "Теги",
          "type": "enum",
          "is_multiple": true,
          "enum_values": ["important", "urgent", "review", "follow_up"]
        },
        {
          "code": "metadata",
          "name": "Дополнительные данные",
          "type": "json"
        },
        {
          "code": "is_active",
          "name": "Активен",
          "type": "bool",
          "default": true
        },
        {
          "code": "related_object",
          "name": "Связанный объект",
          "type": "object",
          "ref": "related_dataset_code"
        },
        {
          "code": "created_at",
          "name": "Дата создания",
          "type": "date_time"
        },
        {
          "code": "updated_at",
          "name": "Дата обновления",
          "type": "date_time"
        }
      ],
      "status_transitions": [
        {
          "status_from": "draft",
          "status_to": "active",
          "name": "Активировать",
          "code": "activate",
          "color_theme": "success"
        },
        {
          "status_from": "active",
          "status_to": "completed",
          "name": "Завершить",
          "code": "complete",
          "color_theme": "info"
        },
        {
          "status_from": "completed",
          "status_to": "archived",
          "name": "В архив",
          "code": "archive",
          "color_theme": "secondary"
        }
      ]
    }
  ],
  "statuses": [
    {
      "code": "draft",
      "name": "Черновик",
      "color": "secondary",
      "icon": "fas fa-pencil-alt"
    },
    {
      "code": "active",
      "name": "Активный",
      "color": "success",
      "icon": "fas fa-check-circle"
    },
    {
      "code": "completed",
      "name": "Завершен",
      "color": "info",
      "icon": "fas fa-flag-checkered"
    },
    {
      "code": "archived",
      "name": "В архиве",
      "color": "warning",
      "icon": "fas fa-archive"
    }
  ]
}
```

## Шаг 5: Регистрация dataset на платформе

После создания JSON схемы, dataset нужно зарегистрировать на платформе B3. Это можно сделать двумя способами:

### Способ 1: Автоматическая регистрация при первом использовании

При первом обращении к dataset через `client.dataset("products")`, B3SDK автоматически попытается зарегистрировать схему на платформе, если она найдена локально.

### Способ 2: Явная регистрация (рекомендуется)

```python
from b3sdk import B3Client
from b3sdk.exceptions import ValidationError
import os
from dotenv import load_dotenv

load_dotenv()

# Инициализация клиента
client = B3Client.from_token(
    base_url=os.getenv("B3_API_URL"),
    token=os.getenv("B3_API_TOKEN")
)

# Для тестовых серверов с проблемами SSL (только для разработки!)
# client = B3Client.from_token(
#     base_url=os.getenv("B3_API_URL"),
#     token=os.getenv("B3_API_TOKEN"),
#     use_mock=False,    # Отключить mock режим
#     verify_ssl=False   # Отключить проверку SSL
# )

# Проверка и регистрация dataset
try:
    # Проверяем, существует ли dataset
    dataset_code = "your_dataset_code"  # Замените на ваш код
    datasets = client.b3platform.list_datasets()
    dataset_exists = any(ds['code'] == dataset_code for ds in datasets)
    
    if not dataset_exists:
        print(f"Dataset '{dataset_code}' не найден на платформе. Регистрация...")
        # Здесь будет вызов API для регистрации (когда будет реализован)
        # client.b3platform.register_dataset(f"./datasets/{dataset_code}.json")
    else:
        print(f"Dataset '{dataset_code}' уже зарегистрирован на платформе")
        
except Exception as e:
    print(f"Ошибка при проверке dataset: {e}")
```

**Примечание:** В текущей версии B3SDK автоматическая регистрация происходит при первом использовании dataset. В будущих версиях будет добавлен явный метод для регистрации.

## Шаг 6: Разработка основного приложения

### 6.1 Создание модуля для работы с B3SDK

Создайте файл `src/b3_client.py`:

```python
"""Модуль для работы с B3 Platform через SDK"""
import os
import logging
from contextlib import contextmanager
from typing import Optional, Dict, Any

from dotenv import load_dotenv
from b3sdk import B3Client
from b3sdk.exceptions import AuthenticationError

# Загрузка переменных окружения
load_dotenv()

# Настройка логирования
logger = logging.getLogger(__name__)


class B3Connection:
    """Менеджер подключения к B3 Platform"""
    
    def __init__(self):
        self.base_url = os.getenv("B3_API_URL")
        self.token = os.getenv("B3_API_TOKEN")
        self.username = os.getenv("B3_USERNAME")
        self.password = os.getenv("B3_PASSWORD")
        self._client: Optional[B3Client] = None
    
    def get_client(self) -> B3Client:
        """Получить экземпляр клиента B3SDK"""
        if self._client is None:
            self._client = self._create_client()
        return self._client
    
    def _create_client(self) -> B3Client:
        """Создать новый экземпляр клиента"""
        if not self.base_url:
            raise ValueError("B3_API_URL не установлен в переменных окружения")
        
        if self.token:
            logger.info("Подключение к B3 Platform через токен")
            return B3Client.from_token(
                base_url=self.base_url,
                token=self.token
            )
        elif self.username and self.password:
            logger.info("Подключение к B3 Platform через логин/пароль")
            return B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=self.password
            )
        else:
            raise AuthenticationError(
                "Не найдены данные для аутентификации. "
                "Установите B3_API_TOKEN или B3_USERNAME/B3_PASSWORD"
            )
    
    @contextmanager
    def client_context(self):
        """Контекстный менеджер для работы с клиентом"""
        client = self.get_client()
        try:
            yield client
        finally:
            # Очистка ресурсов при необходимости
            pass


# Глобальный экземпляр для удобства
b3_connection = B3Connection()
```

### 6.2 Создание основного приложения

Создайте файл `src/main.py`:

```python
#!/usr/bin/env python3
"""
Демонстрация работы с B3SDK - создание и управление каталогом товаров
"""
import logging
import sys
from datetime import datetime
from typing import List, Dict, Any

from b3sdk import F
from b3sdk.exceptions import (
    ValidationError, ResourceNotFoundError, 
    SchemaNotFoundError, NetworkError
)

from b3_client import b3_connection

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DataManager:
    """Универсальный менеджер для работы с данными"""
    
    def __init__(self, dataset_code: str):
        self.dataset_code = dataset_code
        
    def create_sample_records(self) -> List[Dict[str, Any]]:
        """Создать тестовые записи"""
        return [
            {
                "unique_id": "REC-001",
                "title": "Первая запись",
                "description": "Описание первой тестовой записи",
                "amount": 1000.00,
                "date_field": datetime.now().isoformat(),
                "status": "draft",
                "tags": ["important", "review"],
                "metadata": {
                    "source": "b3sdk",
                    "version": "1.0",
                    "extra_field": "value1"
                },
                "is_active": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            },
            {
                "unique_id": "REC-002",
                "title": "Вторая запись",
                "description": "Описание второй тестовой записи",
                "amount": 2500.50,
                "date_field": datetime.now().isoformat(),
                "status": "active",
                "tags": ["urgent"],
                "metadata": {
                    "source": "b3sdk",
                    "priority": "high",
                    "category": "A"
                },
                "is_active": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            },
            {
                "unique_id": "REC-003",
                "title": "Третья запись",
                "description": "Архивная запись для демонстрации",
                "amount": 750.25,
                "date_field": datetime.now().isoformat(),
                "status": "archived",
                "tags": ["follow_up"],
                "metadata": {
                    "archived_reason": "completed",
                    "final_notes": "Successfully processed"
                },
                "is_active": False,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }
        ]
    
    def demonstrate_crud_operations(self, client):
        """Демонстрация CRUD операций"""
        dataset = client.dataset(self.dataset_code)
        
        # CREATE - Создание записей
        logger.info("=== СОЗДАНИЕ ЗАПИСЕЙ ===")
        records = self.create_sample_records()
        created, errors = dataset.bulk_create(records, ignore_errors=True)
        
        logger.info(f"Создано записей: {len(created)}")
        if errors:
            logger.warning(f"Ошибки при создании: {errors}")
        
        # READ - Чтение данных
        logger.info("\n=== ЧТЕНИЕ ДАННЫХ ===")
        
        # Все записи
        all_records = (
            dataset
            .all()
            .limit(10)
            .execute()
        )
        logger.info(f"Всего записей: {dataset.count()}")
        
        # Фильтрация по статусу
        active_records = dataset.filter(status="active").execute()
        logger.info(f"Активных записей: {len(active_records)}")
        
        # Использование F expressions
        high_amount_records = (
            dataset
            .filter(
                F("amount") > 1000,
                F("is_active") == True
            )
            .order_by("-amount")
            .execute()
        )
        
        logger.info(f"Записей с суммой > 1000: {len(high_amount_records)}")
        for record in high_amount_records[:3]:
            logger.info(f"  - {record['title']}: {record['amount']}")
        
        # UPDATE - Обновление данных
        logger.info("\n=== ОБНОВЛЕНИЕ ДАННЫХ ===")
        
        # Обновить статус черновиков
        drafts_updated = (
            dataset
            .filter(
                status="draft"
            )
            .update(
                status="active",
                updated_at=datetime.now().isoformat()
            )
        )
        logger.info(f"Активировано черновиков: {drafts_updated}")
        
        # DELETE - Удаление данных (осторожно!)
        # Обычно не удаляем, а архивируем
        logger.info("\n=== АРХИВИРОВАНИЕ ДАННЫХ ===")
        archived = (
            dataset
            .filter(
                is_active=False
            )
            .update(
                status="archived",
                updated_at=datetime.now().isoformat()
            )
        )
        logger.info(f"Архивировано неактивных записей: {archived}")
    
    def demonstrate_advanced_queries(self, client):
        """Демонстрация продвинутых запросов"""
        dataset = client.dataset(self.dataset_code)
        
        logger.info("\n=== ПРОДВИНУТЫЕ ЗАПРОСЫ ===")
        
        # Поиск по тексту
        search_results = dataset.search("запись").execute()
        logger.info(f"Найдено по запросу 'запись': {len(search_results)}")
        
        # JSON поля - поиск по метаданным
        priority_records = (
            dataset
            .filter(
                metadata__priority="high"
            )
            .limit(100)
            .execute()
        )
        logger.info(f"Записей с высоким приоритетом: {len(priority_records)}")
        
        # Множественные теги
        important_records = (
            dataset
            .filter(
                tags__in=["important", "urgent"]
            )
            .limit(100)
            .execute()
        )
        logger.info(f"Важных или срочных записей: {len(important_records)}")
        
        # Пагинация
        page_size = 5
        total_pages = (dataset.count() + page_size - 1) // page_size
        
        logger.info(f"\nПагинация (страница 1 из {total_pages}):")
        first_page = (
            dataset
            .all()
            .order_by("name")
            .limit(page_size)
            .offset(0)
            .execute()
        )
        for idx, product in enumerate(first_page, 1):
            logger.info(f"{idx}. {product['name']} - {product['price']} руб.")
    
    def demonstrate_platform_integration(self, client):
        """Интеграция с B3 Platform"""
        logger.info("\n=== ИНТЕГРАЦИЯ С B3 PLATFORM ===")
        
        # Список доступных datasets
        try:
            datasets = client.b3platform.list_datasets()
            logger.info(f"Доступно datasets на платформе: {len(datasets)}")
            
            # Показать первые 5
            for ds in datasets[:5]:
                logger.info(f"  - {ds['code']}: {ds['name']}")
        except Exception as e:
            logger.error(f"Ошибка при получении списка datasets: {e}")
        
        # Попытка скачать dataset
        try:
            result = client.b3platform.get_dataset(
                dataset_code="example_dataset",
                save_path="./downloaded_datasets/"
            )
            if result.success:
                logger.info(f"Dataset скачан: {result.absolute_path}")
        except Exception as e:
            logger.info(f"Dataset 'example_dataset' недоступен: {e}")


def main():
    """Главная функция"""
    logger.info("🚀 Запуск демонстрации B3SDK")
    
    # Укажите код вашего dataset
    DATASET_CODE = "your_dataset_code"  # Замените на реальный код
    
    try:
        # Инициализация менеджера
        manager = DataManager(DATASET_CODE)
        
        # Работа с клиентом через контекстный менеджер
        with b3_connection.client_context() as client:
            # Основные операции
            manager.demonstrate_crud_operations(client)
            
            # Продвинутые запросы
            manager.demonstrate_advanced_queries(client)
            
            # Интеграция с платформой
            manager.demonstrate_platform_integration(client)
            
        logger.info("\n✅ Демонстрация успешно завершена!")
        
    except SchemaNotFoundError as e:
        logger.error(f"❌ Dataset '{e.dataset_code}' не найден!")
        logger.error("Проверьте:")
        logger.error("1. Наличие файла схемы в ./datasets/")
        logger.error("2. Правильность кода dataset в схеме")
        logger.error("3. Переменную B3SDK_DATASET_PATHS в .env")
        sys.exit(1)
        
    except ValidationError as e:
        logger.error(f"❌ Ошибка валидации данных: {e.message}")
        if hasattr(e, 'validation_errors'):
            for field, error in e.validation_errors.items():
                logger.error(f"  - {field}: {error}")
        sys.exit(1)
        
    except NetworkError as e:
        logger.error(f"❌ Ошибка сети: {e.message}")
        logger.error("Проверьте подключение к интернету и доступность API")
        sys.exit(1)
        
    except Exception as e:
        logger.error(f"❌ Непредвиденная ошибка: {type(e).__name__}: {e}")
        logger.exception("Подробности:")
        sys.exit(1)


if __name__ == "__main__":
    main()
```

## Шаг 7: Создание тестов

### 7.1 Настройка тестового окружения

Создайте файл `tests/conftest.py`:

```python
"""Конфигурация для pytest"""
import os
import sys
from pathlib import Path

# Добавляем src в путь Python
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Включаем mock режим для тестов
os.environ["B3SDK_MOCK_MODE"] = "true"
```

### 7.2 Создание unit тестов

Создайте файл `tests/test_product_catalog.py`:

```python
"""Тесты для универсального менеджера данных"""
import unittest
from datetime import datetime

from b3sdk import B3Client
from src.main import DataManager


class TestDataManager(unittest.TestCase):
    """Тесты менеджера данных"""
    
    def setUp(self):
        """Подготовка к тестам"""
        self.manager = DataManager("test_dataset")
        self.client = B3Client.from_token(
            base_url="http://mock.api",
            token="mock-token"
        )
    
    def test_create_sample_records(self):
        """Тест создания примеров записей"""
        records = self.manager.create_sample_records()
        
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["unique_id"], "REC-001")
        self.assertEqual(records[0]["status"], "draft")
        self.assertIn("metadata", records[0])
    
    def test_record_validation(self):
        """Тест валидации записей"""
        records = self.manager.create_sample_records()
        
        for record in records:
            # Обязательные поля
            self.assertIn("unique_id", record)
            self.assertIn("title", record)
            self.assertIn("status", record)
            
            # Типы данных
            self.assertIsInstance(record["amount"], (int, float))
            self.assertIsInstance(record["is_active"], bool)
            self.assertIsInstance(record["metadata"], dict)


if __name__ == "__main__":
    unittest.main()
```

## Шаг 8: Документация проекта

### 8.1 Создание README.md

```bash
cat > README.md << 'EOF'
# My B3 Integration Project

Проект интеграции с B3 Platform через B3SDK.

## Возможности

- ✅ Управление пользовательскими наборами данных
- ✅ CRUD операции с записями
- ✅ Поиск и фильтрация данных
- ✅ Работа с JSON полями и метаданными
- ✅ Интеграция с B3 Platform API

## Установка

1. Клонируйте репозиторий
2. Создайте виртуальное окружение:
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```
3. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
4. Настройте переменные окружения в `.env`

## Использование

```bash
python src/main.py
```

## Тестирование

```bash
python -m pytest tests/
```

## Структура проекта

- `datasets/` - JSON схемы наборов данных
- `src/` - исходный код
- `tests/` - тесты
- `docs/` - документация

## Лицензия

Proprietary
EOF
```

## Шаг 9: Запуск и проверка

### 9.1 Финальная проверка структуры

```bash
# Проверка структуры проекта
tree -I 'venv|__pycache__|*.pyc'

# Должно выглядеть так:
# .
# ├── datasets/
# │   └── product_catalog.json
# ├── docs/
# ├── src/
# │   ├── b3_client.py
# │   └── main.py
# ├── tests/
# │   ├── conftest.py
# │   └── test_product_catalog.py
# ├── .env
# ├── .gitignore
# ├── README.md
# └── requirements.txt
```

### 9.2 Запуск проекта

```bash
# Активация виртуального окружения
source venv/bin/activate

# Запуск основного приложения
python src/main.py

# Запуск в режиме отладки
python -m pdb src/main.py

# Запуск с повышенным логированием
LOG_LEVEL=DEBUG python src/main.py
```

### 9.3 Проверка работоспособности

Успешный запуск должен показать:
- ✅ Создание записей в наборе данных
- ✅ Чтение и фильтрация данных
- ✅ Обновление статусов записей
- ✅ Работа с JSON метаданными
- ✅ Интеграция с B3 Platform API

## Следующие шаги

После успешного создания базового проекта можно:

1. **Добавить API слой** - создать REST API с FastAPI или Flask
2. **Настроить CI/CD** - автоматические тесты и деплой
3. **Добавить мониторинг** - логирование и метрики
4. **Создать веб-интерфейс** - для управления данными
5. **Расширить схему** - добавить связи между datasets

## Полезные ссылки

- [Официальная документация B3SDK](https://git.big3.ru/b3integrations/b3sdk)
- [AI Assistant Guide](https://git.big3.ru/b3integrations/b3sdk/-/blob/main/docs/guides/ai-assistant-guide.md)
- [Примеры JSON схем](https://git.big3.ru/b3integrations/b3sdk/-/tree/main/b3sdk/datasets_schemas)

## Устранение проблем

### Ошибка импорта B3SDK

```bash
# Проверьте установку
pip list | grep b3sdk

# Переустановите из requirements.txt
pip uninstall b3sdk -y
pip install -r requirements.txt
```

### Dataset не найден

1. Проверьте наличие файла схемы в `./datasets/`
2. Убедитесь, что код dataset в схеме совпадает с используемым в коде
3. Проверьте переменную `B3SDK_DATASET_PATHS` в `.env`

### Ошибки аутентификации

1. Проверьте правильность токена или логина/пароля в `.env`
2. Убедитесь, что `B3_API_URL` указывает на правильный сервер
3. Проверьте срок действия токена

### Проблемы с SSL сертификатами

Если возникают ошибки типа `SSLError` или `CERTIFICATE_VERIFY_FAILED`:

**Для тестовых серверов** - временно отключите проверку SSL:
```python
# ⚠️ ТОЛЬКО для разработки и тестирования!
client = B3Client.from_credentials(
    base_url="https://test-server.local",
    username=os.getenv("B3_USERNAME"),
    password=os.getenv("B3_PASSWORD"),
    use_mock=False,    # Реальные запросы
    verify_ssl=False   # Отключить проверку SSL
)
```

**Важно**: Параметр `verify_ssl=False` использовать только для локальной разработки или тестовых серверов с самоподписанными сертификатами. Никогда не используйте в production!

---

*Этот гайд создан для B3SDK версии 0.1.dev1*