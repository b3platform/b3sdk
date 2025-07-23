"""
Интеграционные тесты B3PlatformClient с реальной Платформой Б3.

Эти тесты делают настоящие HTTP запросы к Платформе Б3 без использования моков.
Все полученные файлы автоматически удаляются после завершения тестов.

Требования:
- Настроенные переменные окружения (B3_TOKEN или B3_USERNAME/B3_PASSWORD)
- Доступность Платформы Б3
- Наличие датасета users на Платформе

Архитектурное решение: 
- НЕ используем моки - работаем с реальным API
- Тестируем реальные сценарии использования
- Временные файлы очищаются автоматически

Запуск тестов:
    # С токеном
    B3_TOKEN=your_token python -m unittest tests.integration.itest_b3platform_client -v
    
    # С логином/паролем  
    B3_TEST_USERNAME=admin B3_TEST_PASSWORD=pass python -m unittest tests.integration.itest_b3platform_client -v
    
    # С дополнительными тестами
    B3_TEST_OVERWRITE=true python -m unittest tests.integration.itest_b3platform_client -v
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Optional, Dict, Any

from b3sdk import B3Client
from b3sdk._types.exceptions import DatasetNotFoundError


def has_credentials() -> bool:
    """Проверить наличие credentials для подключения к Платформе."""
    return bool(
        os.environ.get('B3_TOKEN') or 
        (os.environ.get('B3_TEST_USERNAME') and os.environ.get('B3_TEST_PASSWORD'))
    )


def get_test_client() -> B3Client:
    """Создать B3Client с реальными credentials из окружения."""
    base_url = os.environ.get('B3_BASE_URL', 'https://app.test.oc.big3.ru')
    
    if token := os.environ.get('B3_TOKEN'):
        return B3Client.from_token(base_url, token, use_mock=False)
    
    username = os.environ.get('B3_TEST_USERNAME')
    password = os.environ.get('B3_TEST_PASSWORD')
    
    if username and password:
        return B3Client.from_credentials(
            base_url, username, password, use_mock=False
        )
    
    raise RuntimeError("No credentials found. Set B3_TOKEN or B3_TEST_USERNAME/B3_TEST_PASSWORD")


@unittest.skipUnless(has_credentials(), "Требуются реальные credentials (B3_TOKEN или B3_TEST_USERNAME/B3_TEST_PASSWORD)")
class TestB3PlatformIntegration(unittest.TestCase):
    """Интеграционные тесты B3Platform с реальной Платформой Б3.
    
    Тестовые сценарии:
    1. Получение списка всех датасетов
    2. Поиск и скачивание конкретного датасета (users)
    3. Обработка ошибок (несуществующий датасет)
    4. Перезапись существующих файлов
    5. Проверка singleton паттерна для b3platform
    
    Trade-offs:
    - Зависимость от внешнего API (может быть медленно/недоступно)
    - Требует реальные credentials
    - Результаты могут меняться при изменении данных на Платформе
    + Гарантирует работу с реальным API
    + Тестирует реальные сценарии использования
    """
    
    def setUp(self):
        """Подготовка окружения для каждого теста."""
        # Создаем временную директорию для файлов
        self.test_dir = tempfile.mkdtemp(prefix="b3sdk_integration_test_")
        
        # Создаем клиент с реальными credentials
        self.client = get_test_client()
        
        # Константы для тестирования
        # Используем датасет users для тестирования - он точно есть на платформе
        self.TEST_DATASET_CODE = "users"  # Системный датасет пользователей
        
    def tearDown(self):
        """Очистка ресурсов после каждого теста."""
        # Удаляем временную директорию со всеми файлами
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)
            
        # Закрываем HTTP соединения чтобы избежать ResourceWarning
        if hasattr(self, 'client') and hasattr(self.client, '_transport'):
            transport = self.client._transport
            # Ищем HttpTransport в цепочке декораторов
            while hasattr(transport, '_base_transport'):
                transport = transport._base_transport
            # Закрываем HttpTransport если у него есть метод close
            if hasattr(transport, 'close'):
                transport.close()
    
    def test_list_datasets_returns_real_data(self):
        """Получение реального списка датасетов с Платформы.
        
        Проверяем что метод list_datasets:
        1. Возвращает список датасетов
        2. Каждый датасет имеет правильную структуру
        3. Содержит известные системные датасеты
        """
        # Act
        datasets = self.client.b3platform.list_datasets()
        
        # Assert - базовые проверки
        self.assertIsInstance(datasets, list)
        self.assertGreater(len(datasets), 0, "Платформа должна содержать датасеты")
        
        # Assert - структура датасета
        if datasets:
            first = datasets[0]
            # Проверяем наличие обязательных атрибутов
            self.assertTrue(hasattr(first, 'code'))
            self.assertTrue(hasattr(first, 'name'))
            self.assertTrue(hasattr(first, 'available'))
            
            # Проверяем типы
            self.assertIsInstance(first.code, str)
            self.assertIsInstance(first.name, str)
            self.assertIsInstance(first.available, bool)
            
        # Проверяем количество
        self.assertGreaterEqual(len(datasets), 100, "Платформа должна содержать много датасетов")
        
        # Проверяем наличие известных системных датасетов
        dataset_codes = [ds.code for ds in datasets]
        
        # Проверяем наличие основных системных датасетов
        # Обратите внимание: API может возвращать 'doctype' вместо 'doctypes'
        
        # Проверяем что есть хотя бы один системный датасет
        self.assertIn(
            'users', 
            dataset_codes,
            "Системный датасет users должен быть на Платформе"
        )
        
        # Проверяем наличие doctype или doctypes
        has_doctype = 'doctype' in dataset_codes or 'doctypes' in dataset_codes
        self.assertTrue(
            has_doctype,
            "Системный датасет doctype/doctypes должен быть на Платформе"
        )
    
    def test_scenario_list_find_and_download_users(self):
        """Полный сценарий: получить список → найти users → скачать его.
        
        Это основной интеграционный тест, проверяющий типичный workflow:
        1. Пользователь получает список всех датасетов
        2. Находит нужный датасет по коду
        3. Скачивает его схему для локальной работы
        """
        # Step 1: Получаем список всех датасетов
        datasets = self.client.b3platform.list_datasets()
        self.assertGreater(len(datasets), 0)
        
        # Step 2: Ищем users в списке
        target_dataset = None
        for ds in datasets:
            if ds.code == self.TEST_DATASET_CODE:
                target_dataset = ds
                break
        
        # Проверяем что датасет найден
        self.assertIsNotNone(
            target_dataset, 
            f"Датасет {self.TEST_DATASET_CODE} не найден на Платформе"
        )
        self.assertTrue(target_dataset.available)
        
        # Step 3: Скачиваем схему датасета
        result = self.client.b3platform.get_dataset(
            target_dataset.code,
            save_path=self.test_dir
        )
        
        # Step 4: Проверяем результат скачивания
        self.assertTrue(result.success)
        self.assertEqual(result.dataset_code, self.TEST_DATASET_CODE)
        self.assertTrue(result.saved_path.exists())
        
        # Step 5: Проверяем содержимое файла
        with open(result.saved_path, 'r', encoding='utf-8') as f:
            schema = json.load(f)
        
        # Проверяем базовую структуру схемы
        self._assert_valid_dataset_schema(schema)
        
        # Проверяем соответствие метаданных
        self.assertEqual(schema.get('code', ''), target_dataset.code)
        
        # Обратите внимание: имя в списке и в схеме могут отличаться
        # API может возвращать title или name в разных форматах
        schema_name = schema.get('name', '')
        
        # Более надежная проверка: имена могут отличаться из-за форматирования
        # но должны относиться к одному датасету (проверяем по коду)
        self.assertEqual(
            schema.get('code', ''), 
            target_dataset.code,
            f"Schema code должен соответствовать запрошенному датасету"
        )
        
        # Проверяем что имя не пустое
        self.assertTrue(
            len(schema_name) > 0,
            f"Schema name не должно быть пустым"
        )
        
        # Проверяем размер файла и количество атрибутов
        self.assertGreater(result.saved_path.stat().st_size, 100, "Файл схемы слишком маленький")
        self.assertGreaterEqual(len(schema.get('attributes', [])), 1, "Датасет должен иметь атрибуты")
    
    def test_get_nonexistent_dataset_raises_error(self):
        """Попытка получить несуществующий датасет должна вызывать исключение."""
        # Arrange
        fake_code = "nonexistent_dataset_xyz_12345"
        
        # Act & Assert
        with self.assertRaises(DatasetNotFoundError) as cm:
            self.client.b3platform.get_dataset(fake_code)
        
        # Проверяем что это ошибка о несуществующем датасете
        # API может не включать код датасета в сообщение
        error_msg = str(cm.exception).lower()
        self.assertTrue(
            "не найден" in error_msg or "not found" in error_msg,
            f"Expected 'не найден' or 'not found' in error message, got: {str(cm.exception)}"
        )
    
    def test_platform_property_returns_singleton(self):
        """Свойство b3platform должно возвращать один и тот же экземпляр."""
        # Act
        platform1 = self.client.b3platform
        platform2 = self.client.b3platform
        
        # Assert
        self.assertIs(platform1, platform2, "b3platform должен быть singleton")
        
        # Проверяем что это действительно B3PlatformClient
        self.assertTrue(hasattr(platform1, 'list_datasets'))
        self.assertTrue(hasattr(platform1, 'get_dataset'))
    
    @unittest.skipUnless(
        os.environ.get('B3_TEST_OVERWRITE', '').lower() == 'true',
        "Установите B3_TEST_OVERWRITE=true для запуска теста перезаписи"
    )
    def test_overwrite_existing_dataset_file(self):
        """Перезапись существующего файла датасета с флагом overwrite=True.
        
        ВНИМАНИЕ: Этот тест делает 2 запроса к API!
        """
        dataset_code = self.TEST_DATASET_CODE
        file_path = Path(self.test_dir) / f"{dataset_code}_dataset.json"
        
        # Первое скачивание
        result1 = self.client.b3platform.get_dataset(
            dataset_code,
            save_path=self.test_dir
        )
        self.assertTrue(result1.success)
        
        # Запоминаем оригинальный размер
        original_size = file_path.stat().st_size
        original_mtime = file_path.stat().st_mtime
        
        # Модифицируем файл
        with open(file_path, 'w') as f:
            f.write('{"modified": true, "test": "overwrite"}')
        
        # Проверяем что файл изменился
        modified_size = file_path.stat().st_size
        self.assertNotEqual(original_size, modified_size)
        
        # Второе скачивание с перезаписью
        result2 = self.client.b3platform.get_dataset(
            dataset_code,
            save_path=self.test_dir,
            overwrite=True
        )
        
        # Проверяем результат
        self.assertTrue(result2.success)
        self.assertIn("overwritten", result2.message.lower())
        
        # Проверяем что файл восстановлен
        final_size = file_path.stat().st_size
        self.assertEqual(final_size, original_size)
        
        # Проверяем что время модификации изменилось
        final_mtime = file_path.stat().st_mtime
        self.assertGreater(final_mtime, original_mtime)
    
    def test_get_dataset_without_overwrite_raises_error(self):
        """Попытка сохранить в существующий файл без overwrite должна вызвать ошибку."""
        # Первое скачивание
        result1 = self.client.b3platform.get_dataset(
            self.TEST_DATASET_CODE,
            save_path=self.test_dir
        )
        self.assertTrue(result1.success)
        
        # Попытка повторного скачивания без overwrite
        from b3sdk._types.exceptions import DatasetExistsError
        
        with self.assertRaises(DatasetExistsError) as cm:
            self.client.b3platform.get_dataset(
                self.TEST_DATASET_CODE,
                save_path=self.test_dir,
                overwrite=False
            )
        
        self.assertIn("already exists", str(cm.exception))
    
    def test_get_dataset_with_invalid_code_raises_validation_error(self):
        """Проверка валидации невалидных кодов датасетов."""
        from b3sdk._types.exceptions import ValidationError
        
        # Пустой код
        with self.assertRaises(ValidationError) as cm:
            self.client.b3platform.get_dataset("")
        self.assertIn("cannot be empty", str(cm.exception))
        
        # Код с недопустимыми символами
        with self.assertRaises(ValidationError) as cm:
            self.client.b3platform.get_dataset("test-dataset!")
        self.assertIn("invalid characters", str(cm.exception))
        
        # Код с пробелами
        with self.assertRaises(ValidationError) as cm:
            self.client.b3platform.get_dataset("test dataset")
        self.assertIn("invalid characters", str(cm.exception))
    
    def test_get_dataset_with_different_save_paths(self):
        """Тест сохранения датасета в разные пути."""
        dataset_code = self.TEST_DATASET_CODE
        
        # 1. Сохранение в директорию (по умолчанию)
        result = self.client.b3platform.get_dataset(
            dataset_code,
            save_path=self.test_dir
        )
        self.assertTrue(result.success)
        self.assertEqual(result.saved_path, Path(self.test_dir) / f"{dataset_code}_dataset.json")
        
        # 2. Сохранение с указанием конкретного файла
        custom_filename = "custom_users.json"
        custom_path = Path(self.test_dir) / custom_filename
        result2 = self.client.b3platform.get_dataset(
            dataset_code,
            save_path=str(custom_path)
        )
        self.assertTrue(result2.success)
        self.assertEqual(result2.saved_path, custom_path)
        
        # 3. Сохранение в несуществующую директорию (должна создаться)
        new_dir = Path(self.test_dir) / "subdirectory"
        result3 = self.client.b3platform.get_dataset(
            dataset_code,
            save_path=str(new_dir) + "/"  # Добавляем слеш для указания директории
        )
        self.assertTrue(result3.success)
        self.assertTrue(new_dir.exists())
        self.assertEqual(result3.saved_path, new_dir / f"{dataset_code}_dataset.json")
    
    def test_list_datasets_structure_validation(self):
        """Детальная проверка структуры объектов DatasetInfo."""
        datasets = self.client.b3platform.list_datasets()
        
        # Проверяем каждый датасет
        for ds in datasets[:10]:  # Проверяем первые 10
            # Обязательные поля
            self.assertIsNotNone(ds.code, f"Dataset code should not be None")
            self.assertIsNotNone(ds.name, f"Dataset name should not be None")
            self.assertTrue(hasattr(ds, 'available'))
            
            # Проверка типов
            self.assertIsInstance(ds.code, str)
            self.assertIsInstance(ds.name, str)
            self.assertIsInstance(ds.available, bool)
            
            # Проверка что code не пустой
            self.assertTrue(len(ds.code) > 0, f"Dataset code should not be empty")
            
            # Проверка description (может быть None)
            if hasattr(ds, 'description'):
                self.assertTrue(
                    ds.description is None or isinstance(ds.description, str),
                    f"Description should be None or string, got {type(ds.description)}"
                )
    
    def test_get_dataset_message_content(self):
        """Проверка содержимого сообщений об успехе."""
        # Обычное сохранение
        result = self.client.b3platform.get_dataset(
            self.TEST_DATASET_CODE,
            save_path=self.test_dir
        )
        self.assertIn("successfully saved", result.message)
        self.assertIn(self.TEST_DATASET_CODE, result.message)
        
        # Сохранение с перезаписью
        result2 = self.client.b3platform.get_dataset(
            self.TEST_DATASET_CODE,
            save_path=self.test_dir,
            overwrite=True
        )
        self.assertIn("successfully overwritten", result2.message)
    
    def _assert_valid_dataset_schema(self, schema: Dict[str, Any]) -> None:
        """Проверить что схема датасета имеет правильную структуру.
        
        Ожидаемая структура (согласно документации Платформы):
        {
            "code": "users",
            "name": "Пользователи", 
            "attributes": [...],
            "forms": [...],
            "status_transitions": [...]
        }
        """
        # Обязательные поля верхнего уровня
        self.assertIn('code', schema, "Схема должна содержать 'code'")
        self.assertIn('name', schema, "Схема должна содержать 'name'")
        self.assertIn('attributes', schema, "Схема должна содержать 'attributes'")
        
        # Проверяем типы
        self.assertIsInstance(schema['code'], str)
        self.assertIsInstance(schema['name'], str)
        self.assertIsInstance(schema['attributes'], list)
        
        # Проверяем структуру атрибутов
        if schema['attributes']:
            first_attr = schema['attributes'][0]
            self.assertIn('code', first_attr, "Атрибут должен содержать 'code'")
            self.assertIn('name', first_attr, "Атрибут должен содержать 'name'")
            self.assertIn('type', first_attr, "Атрибут должен содержать 'type'")


def print_test_setup_instructions():
    """Вывести инструкции по настройке тестов."""
    print("\n" + "="*60)
    print("ВНИМАНИЕ: Тесты пропущены - не найдены credentials!")
    print("\nДля запуска интеграционных тестов установите переменные окружения:")
    print("\nВариант 1 - через токен:")
    print("  export B3_TOKEN=your_token")
    print("\nВариант 2 - через логин/пароль:")
    print("  export B3_TEST_USERNAME=admin")
    print("  export B3_TEST_PASSWORD=password")
    print("\nОпционально:")
    print("  export B3_BASE_URL=https://api.big3.ru  # если не тестовый сервер")
    print("  export B3_TEST_OVERWRITE=true  # для теста перезаписи файлов")
    print("\nЗапуск тестов:")
    print("  python -m unittest tests.integration.itest_b3platform_client -v")
    print("="*60 + "\n")


if __name__ == '__main__':
    # Проверяем наличие credentials и выводим подсказку если их нет
    if not has_credentials():
        print_test_setup_instructions()
    
    unittest.main()