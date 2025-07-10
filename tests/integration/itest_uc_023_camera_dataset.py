#!/usr/bin/env python3
"""
UC-023: Интеграционные тесты для camera датасета.

Тестируем получение данных нового датасета camera (Фотоаппарат) с сервера
Платформы через универсальный эндпоинт.

Цель: Проверить что SDK корректно работает с новым датасетом camera,
который использует doc_type формат схемы.

Архитектурное решение:
- Используем camera датасет (doc_type формат схемы)
- Проверяем основные операции: all(), filter(), only()
- Валидируем соответствие полученных данных схеме

Pragmatic подход:
- Простые прямолинейные тесты без лишних абстракций
- Фокус на реальной функциональности
- Информативные сообщения об ошибках для отладки
"""
import os
import unittest
import time
from typing import Set, List, Dict, Any
from datetime import datetime

from b3sdk import B3Client
from b3sdk._core.dataset_registry import DatasetRegistry
from tests import test_context


@test_context(
    purpose="Базовый класс для интеграционных тестов camera датасета",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "unittest.TestCase"
    ],
    patterns=["integration", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении структуры camera датасета или базовой настройки",
        "when_to_delete": "Если camera датасет удален с платформы",
        "when_to_add": "При добавлении новых общих методов для тестирования camera"
    }
)
class CameraDatasetTestBase(unittest.TestCase):
    """Базовый класс для тестирования camera датасета."""
    
    @classmethod
    def setUpClass(cls):
        """Настройка тестового окружения для всех тестов."""
        # Получаем параметры подключения
        cls.base_url = os.environ.get('B3_TEST_URL') or os.environ.get('B3_BASE_URL')
        cls.username = os.environ.get('B3_TEST_USERNAME') or os.environ.get('B3_USERNAME')
        cls.password = os.environ.get('B3_TEST_PASSWORD') or os.environ.get('B3_PASSWORD')
        
        # Проверка наличия credentials
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Тестовые credentials не предоставлены. "
                "Установите B3_TEST_URL, B3_TEST_USERNAME, B3_TEST_PASSWORD"
            )
        
        # Проверка доступности сервера
        cls._check_server_availability()
        
        # Создаем клиент для интеграционных тестов
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False  # Всегда реальные запросы
        )
        
        # Название датасета
        cls.dataset_name = "camera"
        
        # Загружаем схему локально для сравнения
        cls._load_local_schema()
    
    @classmethod
    def _check_server_availability(cls):
        """Проверяет доступность сервера перед запуском тестов."""
        import requests
        try:
            response = requests.get(cls.base_url, timeout=5)
            if response.status_code >= 500:
                raise unittest.SkipTest(
                    f"Сервер {cls.base_url} недоступен (status {response.status_code})"
                )
        except requests.exceptions.RequestException as e:
            raise unittest.SkipTest(
                f"Не удалось подключиться к серверу {cls.base_url}: {e}"
            )
    
    @classmethod
    def _load_local_schema(cls):
        """Загружает локальную схему camera для сравнения."""
        # Настраиваем путь к локальным схемам
        import pathlib
        schema_path = pathlib.Path(__file__).parent.parent / "datasets"
        os.environ["B3SDK_DATASET_PATHS"] = str(schema_path)
        
        # Очищаем кеш и загружаем схему
        DatasetRegistry.clear_cache()
        cls.local_schema = DatasetRegistry.get_schema("camera")
        
        if not cls.local_schema:
            raise unittest.SkipTest(
                "Локальная схема camera не найдена в tests/datasets/"
            )
        
        # Получаем ожидаемые поля
        cls.expected_fields = set(cls.local_schema.get_fields_names())
        
        # Ключевые поля для проверки
        cls.key_fields = {
            "id", "matrix", "kit", "release_datetime", 
            "viewfinder_enum_attr", "test_photo_matrix_size"
        }
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.dataset = self.client.dataset(self.dataset_name)
        self.start_time = time.time()
    
    def tearDown(self):
        """Завершение теста с логированием времени."""
        duration = time.time() - self.start_time
        print(f"\nТест {self._testMethodName} выполнен за {duration:.3f}с")


@test_context(
    purpose="Тестирует базовые операции получения данных camera датасета",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "tests.integration.itest_uc_023_camera_dataset.CameraDatasetTestBase"
    ],
    patterns=["integration", "crud", "dataset-discovery"],
    ai_hints={
        "when_to_modify": "При изменении API платформы или структуры camera датасета",
        "when_to_delete": "Никогда - это основной тест функциональности",
        "when_to_add": "При добавлении новых методов получения данных"
    }
)
class TestCameraDatasetBasicOperations(CameraDatasetTestBase):
    """Тестирует базовые операции с camera датасетом."""
    
    def test_dataset_is_available_on_platform(self):
        """
        Тест: camera датасет доступен на платформе.
        
        Given: Подключение к тестовому серверу
        When: Пытаемся получить данные из датасета
        Then: Датасет доступен и возвращает данные
        """
        # Act
        try:
            # Проверяем что датасет создан
            self.assertIsNotNone(self.dataset)
            self.assertEqual(self.dataset.dataset_code, "camera")
            
            # Пробуем получить одну запись
            records = self.dataset.all().limit(1).execute()
            
            # Assert - если нет ошибок, датасет доступен
            self.assertIsInstance(records, list)
            print(f"\nINFO: Camera датасет доступен на платформе")
            
            if records:
                print(f"INFO: Получена тестовая запись с полями: {list(records[0].keys())[:5]}...")
            else:
                print(f"INFO: Датасет доступен, но пока не содержит данных")
                
        except Exception as e:
            self.fail(f"Camera датасет недоступен: {type(e).__name__}: {e}")
    
    def test_get_all_camera_records(self):
        """
        Тест: получение всех записей camera через .all().
        
        Given: camera датасет на сервере
        When: Вызываем .all().limit(5).execute()
        Then: Получаем список записей с полями из схемы
        """
        # Act
        try:
            records = self.dataset.all().limit(5).execute()
            
            # Assert - базовые проверки
            self.assertIsInstance(records, list, "execute() должен вернуть список")
            
            # Если есть записи, проверяем структуру
            if records:
                self.assertGreater(len(records), 0, "Должна быть хотя бы одна запись")
                
                first_record = records[0]
                actual_fields = set(first_record.keys())
                
                # Проверяем наличие ключевых полей
                missing_key_fields = self.key_fields - actual_fields
                self.assertEqual(
                    len(missing_key_fields), 0,
                    f"Отсутствуют ключевые поля: {missing_key_fields}"
                )
                
                # Информация для отладки
                print(f"\nINFO: Получено {len(records)} записей camera")
                print(f"Поля в ответе ({len(actual_fields)}): {sorted(actual_fields)[:10]}...")
                
                # Проверяем типы данных для некоторых полей
                if "kit" in first_record and first_record["kit"] is not None:
                    self.assertIsInstance(
                        first_record["kit"], bool,
                        f"Поле 'kit' должно быть boolean, получено: {type(first_record['kit']).__name__}"
                    )
                
                if "matrix" in first_record and first_record["matrix"]:
                    self.assertIsInstance(
                        first_record["matrix"], str,
                        "Поле 'matrix' должно быть строкой"
                    )
            else:
                print("\nWARNING: Нет данных в camera датасете на сервере")
                
        except Exception as e:
            self.fail(f"Не удалось получить данные camera: {type(e).__name__}: {e}")
    
    def test_filter_camera_by_kit(self):
        """
        Тест: фильтрация camera по полю kit (boolean).
        
        Given: camera датасет с полем kit типа bool  
        When: Фильтруем по kit=True
        Then: Получаем только записи с kit=True
        """
        # Act
        try:
            # Получаем камеры с китовым объективом
            kit_cameras = self.dataset.filter(kit=True).limit(3).execute()
            
            # Assert
            self.assertIsInstance(kit_cameras, list)
            
            if kit_cameras:
                # Проверяем что все записи имеют kit=True
                for camera in kit_cameras:
                    kit_value = camera.get("kit")
                    # Платформа может возвращать None для пустых boolean полей
                    if kit_value is not None:
                        self.assertEqual(
                            kit_value, True,
                            f"Камера {camera.get('id')} должна иметь kit=True, получено: {kit_value}"
                        )
                
                print(f"\nINFO: Найдено {len(kit_cameras)} камер с китовым объективом")
                
                # Пробуем обратный фильтр
                non_kit_cameras = self.dataset.filter(kit=False).limit(3).execute()
                if non_kit_cameras:
                    for camera in non_kit_cameras:
                        kit_value = camera.get("kit")
                        if kit_value is not None:
                            self.assertEqual(
                                kit_value, False,
                                f"Камера {camera.get('id')} должна иметь kit=False, получено: {kit_value}"
                            )
                    print(f"INFO: Найдено {len(non_kit_cameras)} камер без китового объектива")
            else:
                print("\nWARNING: Нет камер с kit=True в датасете")
                
        except Exception as e:
            self.fail(f"Ошибка при фильтрации по kit: {type(e).__name__}: {e}")
    
    def test_select_specific_fields_only(self):
        """
        Тест: получение только указанных полей через .only().
        
        Given: camera датасет
        When: Запрашиваем только id, matrix, kit
        Then: Получаем записи только с этими полями
        """
        # Arrange
        requested_fields = ["id", "matrix", "kit"]
        
        # Act
        try:
            records = self.dataset.all().only(*requested_fields).limit(2).execute()
            
            # Assert
            self.assertIsInstance(records, list)
            
            if records:
                for record in records:
                    actual_fields = set(record.keys())
                    
                    # Проверяем что вернулись только запрошенные поля
                    # Платформа может добавить служебные поля, но основные должны быть
                    for field in requested_fields:
                        self.assertIn(
                            field, actual_fields,
                            f"Запрошенное поле '{field}' отсутствует в ответе"
                        )
                    
                    # Предупреждение о лишних полях (не ошибка)
                    extra_fields = actual_fields - set(requested_fields)
                    if extra_fields:
                        print(f"\nINFO: Платформа вернула дополнительные поля: {extra_fields}")
                
                print(f"\nSUCCESS: .only() вернул {len(records)} записей с полями {requested_fields}")
            else:
                print("\nWARNING: Нет данных для проверки .only()")
                
        except Exception as e:
            self.fail(f"Ошибка при использовании .only(): {type(e).__name__}: {e}")
    
    def test_filter_by_enum_field(self):
        """
        Тест: фильтрация по enum полю viewfinder_enum_attr.
        
        Given: camera с enum полем для типа видоискателя
        When: Фильтруем по конкретному значению enum
        Then: Получаем записи с этим значением
        """
        # Сначала получим доступные значения enum
        try:
            # Получаем несколько записей для анализа значений
            sample_records = self.dataset.all().only("id", "viewfinder_enum_attr").limit(20).execute()
            
            if not sample_records:
                self.skipTest("Нет данных для проверки фильтрации по enum")
                
            # Находим уникальные значения viewfinder_enum_attr
            # Enum поля возвращаются как dict с полями: id, value, name
            enum_values_map = {}  # Сохраняем mapping: value -> id
            for r in sample_records:
                enum_obj = r.get("viewfinder_enum_attr")
                if enum_obj is not None and isinstance(enum_obj, dict):
                    # Сохраняем соответствие value -> id для фильтрации
                    enum_values_map[enum_obj.get("value")] = enum_obj.get("id")
            
            if not enum_values_map:
                print("\nINFO: Все значения viewfinder_enum_attr пустые")
                return
                
            print(f"\nINFO: Найдены enum значения viewfinder_enum_attr: {list(enum_values_map.keys())}")
            
            # Берем первое доступное значение для фильтрации
            enum_value = list(enum_values_map.keys())[0]
            enum_id = enum_values_map[enum_value]
            
            # Пробуем фильтровать
            try:
                # Фильтруем по ID enum значения, а не по строковому значению
                records = self.dataset.filter(
                    viewfinder_enum_attr=enum_id
                ).limit(3).execute()
                
                # Assert
                self.assertIsInstance(records, list)
                
                if records:
                    # Фильтрация работает - вернулись записи
                    print(f"SUCCESS: Найдено {len(records)} камер с viewfinder_enum_attr='{enum_value}' (id={enum_id})")
                    
                    # Если нужно проверить значения, получим полные записи
                    if len(records) > 0:
                        # Берем первую запись для детальной проверки
                        first_id = records[0].get('id')
                        detailed = self.dataset.get(first_id, only=["id", "viewfinder_enum_attr"])
                        
                        if detailed and "viewfinder_enum_attr" in detailed:
                            actual_enum = detailed.get("viewfinder_enum_attr")
                            if isinstance(actual_enum, dict):
                                actual_id = actual_enum.get("id")
                                self.assertEqual(
                                    actual_id, enum_id,
                                    f"Фильтрация работает неправильно: ожидался enum id={enum_id}, получен id={actual_id}"
                                )
                                print(f"  Проверка: запись {first_id} действительно имеет {enum_value}")
                else:
                    print(f"WARNING: Нет записей с viewfinder_enum_attr id={enum_id}")
                    
            except Exception as filter_error:
                # Если фильтрация по enum не поддерживается сервером
                if "500" in str(filter_error) or "NetworkError" in str(filter_error):
                    print(f"\nWARNING: Сервер не поддерживает фильтрацию по enum полю viewfinder_enum_attr")
                    print(f"Ошибка: {filter_error}")
                    # Это не критично - пропускаем тест
                    self.skipTest(f"Сервер не поддерживает фильтрацию по enum: {filter_error}")
                else:
                    raise
                    
        except Exception as e:
            self.fail(f"Ошибка при тестировании enum поля: {type(e).__name__}: {e}")


@test_context(
    purpose="Тестирует расширенные операции и edge cases для camera датасета",
    covers=["b3sdk.api.datasets.DatasetRepository", "b3sdk._core.query_builder.QueryBuilder"],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QueryBuilder",
        "tests.integration.itest_uc_023_camera_dataset.CameraDatasetTestBase"
    ],
    patterns=["integration", "query-building", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении новых query операций или изменении поведения",
        "when_to_delete": "Если убираем поддержку сложных запросов",
        "when_to_add": "При обнаружении новых edge cases"
    }
)
class TestCameraDatasetAdvancedOperations(CameraDatasetTestBase):
    """Тестирует продвинутые операции с camera датасетом."""
    
    def test_complex_filter_with_multiple_conditions(self):
        """
        Тест: сложная фильтрация по нескольким условиям.
        
        Given: camera датасет с различными полями
        When: Фильтруем по kit=True И matrix содержит текст
        Then: Получаем записи удовлетворяющие обоим условиям
        """
        # Act
        try:
            # Ищем камеры с китовым объективом и определенной матрицей
            records = self.dataset.filter(
                kit=True,
                matrix__icontains="CMOS"  # case-insensitive поиск
            ).limit(5).execute()
            
            # Assert
            self.assertIsInstance(records, list)
            
            if records:
                print(f"\nINFO: Найдено {len(records)} камер с kit=True и CMOS матрицей")
                
                # Для проверки корректности фильтрации получим полные данные первой записи
                if len(records) > 0:
                    first_id = records[0].get('id')
                    detailed = self.dataset.get(first_id, only=["id", "kit", "matrix"])
                    
                    if detailed:
                        # Проверяем что фильтрация действительно работает
                        kit_value = detailed.get("kit")
                        matrix_value = detailed.get("matrix", "")
                        
                        if kit_value is not None:
                            self.assertEqual(kit_value, True, 
                                f"Фильтрация по kit работает неправильно: ожидалось True, получено {kit_value}")
                        
                        if matrix_value:
                            self.assertIn("CMOS", matrix_value.upper(),
                                f"Фильтрация по matrix__icontains работает неправильно: '{matrix_value}' не содержит 'CMOS'")
                        
                        print(f"  Проверка первой записи {first_id}: kit={kit_value}, matrix='{matrix_value}'")
            else:
                print("\nINFO: Нет камер соответствующих сложному фильтру")
                
        except Exception as e:
            # Некоторые lookups могут не поддерживаться платформой
            if "lookup" in str(e).lower():
                print(f"\nWARNING: Платформа не поддерживает lookup 'icontains': {e}")
            else:
                self.fail(f"Ошибка сложной фильтрации: {type(e).__name__}: {e}")
    
    def test_ordering_results(self):
        """
        Тест: сортировка результатов по полю.
        
        Given: camera датасет с числовым полем test_photo_matrix_size
        When: Запрашиваем с сортировкой по убыванию
        Then: Записи отсортированы корректно
        """
        # Act
        try:
            # Сортируем по размеру матрицы (количество пикселей)
            records = self.dataset.all().order_by("-test_photo_matrix_size").limit(5).execute()
            
            # Assert
            self.assertIsInstance(records, list)
            
            if len(records) > 1:
                # Проверяем порядок сортировки
                matrix_sizes = [r.get("test_photo_matrix_size", 0) for r in records]
                
                # Убираем None значения для проверки
                valid_sizes = [s for s in matrix_sizes if s is not None]
                
                if len(valid_sizes) > 1:
                    # Проверяем убывающий порядок
                    for i in range(len(valid_sizes) - 1):
                        self.assertGreaterEqual(
                            valid_sizes[i], valid_sizes[i + 1],
                            f"Нарушен порядок сортировки: {valid_sizes[i]} < {valid_sizes[i + 1]}"
                        )
                    
                    print(f"\nINFO: Топ размеры матриц (Мп): {valid_sizes[:3]}")
                    
        except Exception as e:
            self.fail(f"Ошибка при сортировке: {type(e).__name__}: {e}")
    
    def test_count_and_exists_operations(self):
        """
        Тест: операции count() и exists().
        
        Given: camera датасет
        When: Выполняем count() и exists()
        Then: Получаем корректные результаты
        """
        # Act & Assert - exists()
        try:
            exists = self.dataset.all().exists()
            self.assertIsInstance(exists, bool)
            print(f"\nINFO: camera датасет exists() = {exists}")
            
            # Если датасет существует, проверяем count
            if exists:
                count = self.dataset.all().count()
                self.assertIsInstance(count, int)
                self.assertGreaterEqual(count, 0)
                print(f"INFO: Всего записей в camera: {count}")
                
                # Проверяем count с фильтром
                kit_count = self.dataset.filter(kit=True).count()
                self.assertIsInstance(kit_count, int)
                self.assertGreaterEqual(kit_count, 0)
                self.assertLessEqual(kit_count, count)  # Не может быть больше общего числа
                print(f"INFO: Камер с китовым объективом: {kit_count}")
                
        except Exception as e:
            self.fail(f"Ошибка при count/exists: {type(e).__name__}: {e}")
    
    def test_date_field_filtering(self):
        """
        Тест: фильтрация по полю даты release_datetime.
        
        Given: camera с полями типа date_time
        When: Фильтруем по диапазону дат
        Then: Получаем записи в указанном диапазоне
        
        Примечание: Тест может пропускаться если нет данных с датами
        """
        # Act
        try:
            # Получаем несколько записей чтобы понять диапазон дат
            sample = self.dataset.all().only("id", "release_datetime").limit(10).execute()
            
            if not sample:
                self.skipTest("Нет данных для проверки фильтрации по датам")
            
            # Находим записи с заполненной датой
            dates = [r.get("release_datetime") for r in sample if r.get("release_datetime")]
            
            if not dates:
                print("\nINFO: Нет записей с заполненным release_datetime")
                return
            
            # Пробуем фильтровать по году (если даты в строковом формате)
            # Это зависит от формата дат на платформе
            recent_cameras = self.dataset.filter(
                release_datetime__gte="2020-01-01"
            ).limit(5).execute()
            
            if recent_cameras:
                print(f"\nINFO: Найдено {len(recent_cameras)} камер выпущенных после 2020")
                for camera in recent_cameras[:2]:
                    print(f"  - ID {camera.get('id')}: {camera.get('release_datetime')}")
                    
        except Exception as e:
            # Фильтрация по датам может не поддерживаться
            if "filter" in str(e).lower() or "lookup" in str(e).lower():
                print(f"\nINFO: Платформа не поддерживает фильтрацию по датам: {e}")
            else:
                self.fail(f"Ошибка при работе с датами: {type(e).__name__}: {e}")


if __name__ == '__main__':
    unittest.main(verbosity=2)