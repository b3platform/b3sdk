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
B3SDK_MOCK_MODE=false
B3SDK_DATASET_PATHS=./datasets:./src/datasets

# Окружение
ENVIRONMENT=development
LOG_LEVEL=INFO
EOF
```

### 2.3 Создание виртуального окружения

```bash
# Создание виртуального окружения
python -m venv venv

# Активация
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Обновление pip
pip install --upgrade pip
```

## Шаг 3: Установка B3SDK

### 3.1 Создание requirements.txt

```bash
cat > requirements.txt << 'EOF'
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

### 3.2 Установка из корпоративного Nexus

```bash
# Установка с указанием Nexus репозитория
pip install -r requirements.txt --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple

# Или настройка pip для постоянного использования Nexus
mkdir -p ~/.pip
cat > ~/.pip/pip.conf << EOF
[global]
extra-index-url = https://nexus.big3.ru/repository/pypi-group/simple
trusted-host = nexus.big3.ru
timeout = 60
EOF

# После настройки pip.conf
pip install -r requirements.txt
```

## Шаг 4: Создание пользовательского набора данных

### 4.1 Понимание структуры схемы

B3SDK использует JSON схемы для определения структуры данных. Схема включает:
- **attributes** - поля данных с типами
- **statuses** - возможные статусы записей
- **status_transitions** - правила перехода между статусами

### 4.2 Создание схемы dataset

Создайте файл `datasets/product_catalog.json`:

```json
{
  "model": "product_catalog",
  "datasets": [
    {
      "code": "products",
      "name": "Каталог товаров",
      "default_status": "draft",
      "attributes": [
        {
          "code": "sku",
          "name": "Артикул",
          "type": "text",
          "required": true
        },
        {
          "code": "name",
          "name": "Название товара",
          "type": "text",
          "required": true
        },
        {
          "code": "description",
          "name": "Описание",
          "type": "text"
        },
        {
          "code": "price",
          "name": "Цена",
          "type": "float",
          "required": true
        },
        {
          "code": "quantity",
          "name": "Количество на складе",
          "type": "int",
          "default": 0
        },
        {
          "code": "category",
          "name": "Категория",
          "type": "enum",
          "enum_values": ["electronics", "clothing", "food", "books", "other"],
          "required": true
        },
        {
          "code": "tags",
          "name": "Теги",
          "type": "enum",
          "is_multiple": true,
          "enum_values": ["new", "sale", "popular", "limited", "exclusive"]
        },
        {
          "code": "specifications",
          "name": "Характеристики",
          "type": "json"
        },
        {
          "code": "is_available",
          "name": "Доступен для заказа",
          "type": "bool",
          "default": true
        },
        {
          "code": "supplier",
          "name": "Поставщик",
          "type": "object",
          "ref": "suppliers"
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
          "status_to": "review",
          "name": "На проверку",
          "code": "submit_review",
          "color_theme": "info"
        },
        {
          "status_from": "review",
          "status_to": "published",
          "name": "Опубликовать",
          "code": "publish",
          "color_theme": "success"
        },
        {
          "status_from": "review",
          "status_to": "draft",
          "name": "Вернуть на доработку",
          "code": "reject",
          "color_theme": "warning"
        },
        {
          "status_from": "published",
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
      "code": "review",
      "name": "На проверке",
      "color": "info",
      "icon": "fas fa-search"
    },
    {
      "code": "published",
      "name": "Опубликован",
      "color": "success",
      "icon": "fas fa-check-circle"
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

## Шаг 5: Разработка основного приложения

### 5.1 Создание модуля для работы с B3SDK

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

### 5.2 Создание основного приложения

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


class ProductCatalogManager:
    """Менеджер для работы с каталогом товаров"""
    
    def __init__(self):
        self.dataset_code = "products"
        
    def create_sample_products(self) -> List[Dict[str, Any]]:
        """Создать тестовые товары"""
        return [
            {
                "sku": "LAPTOP-001",
                "name": "Ноутбук Dell XPS 15",
                "description": "Высокопроизводительный ноутбук для профессионалов",
                "price": 125000.00,
                "quantity": 5,
                "category": "electronics",
                "tags": ["new", "popular"],
                "specifications": {
                    "cpu": "Intel Core i7-12700H",
                    "ram": "16GB DDR5",
                    "storage": "512GB NVMe SSD",
                    "display": "15.6\" 4K OLED"
                },
                "is_available": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            },
            {
                "sku": "PHONE-002",
                "name": "Смартфон Samsung Galaxy S23",
                "description": "Флагманский смартфон с отличной камерой",
                "price": 89990.00,
                "quantity": 12,
                "category": "electronics",
                "tags": ["popular", "sale"],
                "specifications": {
                    "display": "6.1\" Dynamic AMOLED 2X",
                    "camera": "50MP + 12MP + 10MP",
                    "battery": "3900 mAh",
                    "5g": True
                },
                "is_available": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            },
            {
                "sku": "BOOK-003",
                "name": "Python для профессионалов",
                "description": "Углубленное изучение Python для опытных разработчиков",
                "price": 1200.00,
                "quantity": 25,
                "category": "books",
                "tags": ["new"],
                "specifications": {
                    "author": "Лучано Рамальо",
                    "pages": 768,
                    "year": 2023,
                    "language": "Русский"
                },
                "is_available": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }
        ]
    
    def demonstrate_crud_operations(self, client):
        """Демонстрация CRUD операций"""
        dataset = client.dataset(self.dataset_code)
        
        # CREATE - Создание товаров
        logger.info("=== СОЗДАНИЕ ТОВАРОВ ===")
        products = self.create_sample_products()
        created, errors = dataset.bulk_create(products, ignore_errors=True)
        
        logger.info(f"Создано товаров: {len(created)}")
        if errors:
            logger.warning(f"Ошибки при создании: {errors}")
        
        # READ - Чтение данных
        logger.info("\n=== ЧТЕНИЕ ДАННЫХ ===")
        
        # Все товары
        all_products = dataset.all().limit(10).execute()
        logger.info(f"Всего товаров в каталоге: {dataset.count()}")
        
        # Фильтрация по категории
        electronics = dataset.filter(category="electronics").execute()
        logger.info(f"Товаров в категории 'electronics': {len(electronics)}")
        
        # Использование F expressions
        expensive_products = dataset.filter(
            F("price") > 50000,
            F("is_available") == True
        ).order_by("-price").execute()
        
        logger.info(f"Дорогих товаров (> 50000): {len(expensive_products)}")
        for product in expensive_products[:3]:
            logger.info(f"  - {product['name']}: {product['price']} руб.")
        
        # UPDATE - Обновление данных
        logger.info("\n=== ОБНОВЛЕНИЕ ДАННЫХ ===")
        
        # Обновить цены на книги (скидка 10%)
        books_updated = dataset.filter(
            category="books"
        ).update(
            tags=["sale"],
            updated_at=datetime.now().isoformat()
        )
        logger.info(f"Обновлено книг: {books_updated}")
        
        # DELETE - Удаление данных (осторожно!)
        # Обычно не удаляем, а архивируем
        logger.info("\n=== АРХИВИРОВАНИЕ ДАННЫХ ===")
        archived = dataset.filter(
            quantity=0
        ).update(
            is_available=False,
            status="archived"
        )
        logger.info(f"Архивировано товаров с нулевым остатком: {archived}")
    
    def demonstrate_advanced_queries(self, client):
        """Демонстрация продвинутых запросов"""
        dataset = client.dataset(self.dataset_code)
        
        logger.info("\n=== ПРОДВИНУТЫЕ ЗАПРОСЫ ===")
        
        # Поиск по тексту
        search_results = dataset.search("Samsung").execute()
        logger.info(f"Найдено по запросу 'Samsung': {len(search_results)}")
        
        # JSON поля - поиск по характеристикам
        gaming_laptops = dataset.filter(
            category="electronics",
            specifications__cpu__icontains="i7"
        ).execute()
        logger.info(f"Ноутбуков с процессором i7: {len(gaming_laptops)}")
        
        # Множественные теги
        popular_on_sale = dataset.filter(
            tags__in=["popular", "sale"]
        ).execute()
        logger.info(f"Популярных товаров или товаров со скидкой: {len(popular_on_sale)}")
        
        # Пагинация
        page_size = 5
        total_pages = (dataset.count() + page_size - 1) // page_size
        
        logger.info(f"\nПагинация (страница 1 из {total_pages}):")
        first_page = dataset.all().order_by("name").limit(page_size).offset(0).execute()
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
                dataset_code="territories",
                save_path="./downloaded_datasets/"
            )
            if result.success:
                logger.info(f"Dataset скачан: {result.absolute_path}")
        except Exception as e:
            logger.info(f"Dataset 'territories' недоступен: {e}")


def main():
    """Главная функция"""
    logger.info("🚀 Запуск демонстрации B3SDK")
    
    try:
        # Инициализация менеджера
        manager = ProductCatalogManager()
        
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

## Шаг 6: Создание тестов

### 6.1 Настройка тестового окружения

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

### 6.2 Создание unit тестов

Создайте файл `tests/test_product_catalog.py`:

```python
"""Тесты для каталога товаров"""
import unittest
from datetime import datetime

from b3sdk import B3Client
from src.main import ProductCatalogManager


class TestProductCatalog(unittest.TestCase):
    """Тесты менеджера каталога товаров"""
    
    def setUp(self):
        """Подготовка к тестам"""
        self.manager = ProductCatalogManager()
        self.client = B3Client.from_token(
            base_url="http://mock.api",
            token="mock-token"
        )
    
    def test_create_sample_products(self):
        """Тест создания примеров товаров"""
        products = self.manager.create_sample_products()
        
        self.assertEqual(len(products), 3)
        self.assertEqual(products[0]["sku"], "LAPTOP-001")
        self.assertEqual(products[0]["category"], "electronics")
        self.assertIn("specifications", products[0])
    
    def test_product_validation(self):
        """Тест валидации товаров"""
        products = self.manager.create_sample_products()
        
        for product in products:
            # Обязательные поля
            self.assertIn("sku", product)
            self.assertIn("name", product)
            self.assertIn("price", product)
            self.assertIn("category", product)
            
            # Типы данных
            self.assertIsInstance(product["price"], (int, float))
            self.assertIsInstance(product["quantity"], int)
            self.assertIsInstance(product["is_available"], bool)


if __name__ == "__main__":
    unittest.main()
```

## Шаг 7: Документация проекта

### 7.1 Создание README.md

```bash
cat > README.md << 'EOF'
# My B3 Project

Проект для работы с B3 Platform через B3SDK.

## Возможности

- ✅ Управление каталогом товаров
- ✅ CRUD операции с данными
- ✅ Поиск и фильтрация
- ✅ Работа с JSON полями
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
   pip install -r requirements.txt --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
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

## Шаг 8: Запуск и проверка

### 8.1 Финальная проверка структуры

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

### 8.2 Запуск проекта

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

### 8.3 Проверка работоспособности

Успешный запуск должен показать:
- ✅ Создание товаров в каталоге
- ✅ Чтение и фильтрация данных
- ✅ Обновление записей
- ✅ Работа с JSON полями
- ✅ Интеграция с B3 Platform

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

# Переустановите с указанием Nexus
pip uninstall b3sdk -y
pip install b3sdk --extra-index-url https://nexus.big3.ru/repository/pypi-group/simple
```

### Dataset не найден

1. Проверьте наличие файла схемы в `./datasets/`
2. Убедитесь, что код dataset в схеме совпадает с используемым в коде
3. Проверьте переменную `B3SDK_DATASET_PATHS` в `.env`

### Ошибки аутентификации

1. Проверьте правильность токена или логина/пароля в `.env`
2. Убедитесь, что `B3_API_URL` указывает на правильный сервер
3. Проверьте срок действия токена

---

*Этот гайд создан для B3SDK версии 0.1.dev1*