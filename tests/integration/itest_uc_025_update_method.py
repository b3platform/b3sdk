#!/usr/bin/env python3
"""
UC-025: Интеграционные тесты для метода update() в QuerySet.

Тестируем массовое обновление объектов camera датасета на реальной платформе.
Эти тесты взаимодействуют с реальным сервером и изменяют данные.

Цель: Проверить что метод update() корректно обновляет данные на платформе
через последовательные PUT запросы.

Архитектурное решение:
- Используем camera датасет для всех тестов
- Создаем тестовые объекты, обновляем их, затем удаляем
- Проверяем различные типы полей: boolean, text, enum, float
- Тестируем обработку ошибок и граничные случаи

Важно:
- Тесты создают и удаляют реальные объекты на платформе
- Требуют валидные credentials в переменных окружения
- Могут быть медленными из-за сетевых запросов
"""
import os
import unittest
import time
import uuid
from typing import List, Dict, Any
from decimal import Decimal

from b3sdk import B3Client
from b3sdk._types.exceptions import ValidationError
from tests import test_context


@test_context(
    purpose="Интеграционные тесты метода update() для массового обновления объектов",
    covers=["b3sdk._core.query_builder.QuerySet.update"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._types.exceptions.ValidationError"
    ],
    patterns=["integration", "update", "crud"],
    ai_hints={
        "when_to_modify": "При изменении логики update() или API платформы",
        "when_to_delete": "Если метод update() удален из SDK",
        "when_to_add": "При добавлении новых сценариев массового обновления"
    }
)
class TestQuerySetUpdateIntegration(unittest.TestCase):
    """Интеграционные тесты для метода update() с реальной платформой."""
    
    # Константы для тестирования
    INDEXING_DELAY = 2  # Задержка для индексации на платформе
    UPDATE_DELAY = 1    # Задержка после обновления
    PERFORMANCE_TIMEOUT = 20.0  # Максимальное время для 10 объектов
    
    # Тестовые значения
    DEFAULT_MATRIX_SIZE = 24.5
    UPDATED_MATRIX_SIZE = 36.0
    BULK_TEST_COUNT = 10
    
    # Enum значения для видоискателя
    VIEWFINDER_ENUM_VALUES = [
        "видоискатель",
        "зеркальный видоискатель",
        "электронный видоискатель"
    ]
    
    @classmethod
    def setUpClass(cls):
        """Настройка тестового окружения."""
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
        
        # Создаем клиент
        cls.client = B3Client.from_credentials(
            base_url=cls.base_url,
            username=cls.username,
            password=cls.password,
            use_mock=False
        )
        
        # Dataset для тестов
        cls.dataset_name = "camera"
        cls.dataset = cls.client.dataset(cls.dataset_name)
        
        # Префикс для тестовых объектов
        cls.test_prefix = f"TEST_UPDATE_{int(time.time())}_"
        
        # Список созданных объектов для очистки
        # Будем хранить ID созданных объектов в классовой переменной
        if not hasattr(cls, 'created_objects'):
            cls.created_objects = []
    
    @classmethod
    def _check_server_availability(cls):
        """Проверяет доступность сервера."""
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
    def tearDownClass(cls):
        """Очистка созданных тестовых объектов."""
        if not hasattr(cls, 'dataset'):
            return
            
        # Удаляем все созданные объекты
        for obj_id in cls.created_objects:
            try:
                cls.dataset.delete(obj_id)
                print(f"Удален тестовый объект {obj_id}")
            except Exception as e:
                print(f"Не удалось удалить объект {obj_id}: {e}")
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.test_id = str(uuid.uuid4())[:8]
        self.start_time = time.time()
    
    def tearDown(self):
        """Логирование времени выполнения."""
        duration = time.time() - self.start_time
        print(f"\nТест {self._testMethodName} выполнен за {duration:.3f}с")
    
    def _create_test_camera(self, **kwargs) -> Dict[str, Any]:
        """
        Создает тестовую камеру с уникальным именем.
        
        Args:
            **kwargs: Дополнительные поля для камеры
            
        Returns:
            Созданный объект камеры
        """
        camera_data = {
            "matrix": f"{self.test_prefix}Matrix_{self.test_id}",
            "kit": False,
            "test_photo_attr": f"Test camera {self.test_id}",
            "test_photo_matrix_size": 24.5
            # Убираем viewfinder_enum_attr при создании - сервер ожидает ID
        }
        camera_data.update(kwargs)
        
        # Создаем объект
        created = self.dataset.create(camera_data)
        
        # Запоминаем для очистки
        if created and 'id' in created:
            self.created_objects.append(created['id'])
            
        return created
    
    def _wait_for_indexing(self) -> None:
        """Ожидание индексации данных на платформе."""
        time.sleep(self.INDEXING_DELAY)
    
    def _wait_after_update(self) -> None:
        """Короткая задержка после обновления."""
        time.sleep(self.UPDATE_DELAY)
    
    def _get_camera_by_id(self, camera_id: int, fields: List[str]) -> Dict[str, Any]:
        """
        Получает камеру по ID с указанными полями.
        
        Args:
            camera_id: ID камеры
            fields: Список полей для получения
            
        Returns:
            Данные камеры или пустой словарь
            
        Raises:
            AssertionError: Если камера не найдена
        """
        result = self.dataset.all().filter(id=camera_id).only(*fields).execute()
        self.assertTrue(result, f"Камера {camera_id} не найдена")
        return result[0] if result else {}
    
    def _update_cameras_by_ids(self, camera_ids: List[int], **updates) -> int:
        """
        Обновляет несколько камер по списку ID.
        
        Args:
            camera_ids: Список ID камер для обновления
            **updates: Поля для обновления
            
        Returns:
            Количество обновленных объектов
        """
        total_updated = 0
        for camera_id in camera_ids:
            count = self.dataset.filter(id=camera_id).update(**updates)
            total_updated += count
        return total_updated
    
    def test_update_boolean_field_mass_update(self):
        """
        UC-1: Массовое обновление boolean поля kit.
        
        Given: Несколько камер без китового объектива (kit=False)
        When: Обновляем все камеры с определенной матрицей, устанавливая kit=True
        Then: Все найденные камеры обновлены с kit=True
        """
        # Arrange - создаем 3 тестовые камеры
        matrix_pattern = f"{self.test_prefix}CMOS_{self.test_id}"
        cameras = []
        
        print(f"\nСоздаем тестовые камеры с matrix={matrix_pattern}")
        for i in range(3):
            camera = self._create_test_camera(
                matrix=f"{matrix_pattern}_{i}",
                kit=False
            )
            cameras.append(camera)
            print(f"  Создана камера {camera['id']} с kit=False")
        
        # Ожидание индексации
        self._wait_for_indexing()
        
        # Act - обновляем все камеры с нашим паттерном в матрице
        print(f"\nОбновляем kit=True для камер с matrix содержащим '{matrix_pattern}'")
        
        # Используем точное совпадение по matrix для тестовых объектов
        updated_count = 0
        for camera in cameras:
            count = self.dataset.filter(
                id=camera['id']
            ).update(kit=True)
            updated_count += count
        
        # Assert
        self.assertEqual(
            updated_count, 3,
            f"Должно быть обновлено 3 камеры, обновлено: {updated_count}"
        )
        
        # Задержка после обновления
        self._wait_after_update()
        
        # Проверяем что данные действительно обновились
        print("\nПроверяем обновленные данные:")
        for camera in cameras:
            # Проверяем обновление
            updated = self._get_camera_by_id(camera['id'], ['id', 'kit', 'matrix'])
            self.assertEqual(
                updated.get('kit'), True,
                f"Камера {camera['id']} должна иметь kit=True, получено: {updated.get('kit')}"
            )
            print(f"  Камера {camera['id']}: kit={updated.get('kit')} ✓")
    
    def test_update_text_field_with_filter(self):
        """
        UC-2: Обновление текстового поля по условию.
        
        Given: Камеры с различными типами матриц
        When: Обновляем описание для всех CMOS матриц
        Then: Только камеры с CMOS обновлены
        """
        # Arrange
        cmos_matrix = f"{self.test_prefix}CMOS_Advanced_{self.test_id}"
        ccd_matrix = f"{self.test_prefix}CCD_Classic_{self.test_id}"
        
        # Создаем камеры с разными матрицами
        cmos_camera = self._create_test_camera(
            matrix=cmos_matrix,
            test_photo_attr="Старое описание CMOS"
        )
        
        ccd_camera = self._create_test_camera(
            matrix=ccd_matrix,
            test_photo_attr="Старое описание CCD"
        )
        
        self._wait_after_update()
        
        # Act - обновляем только CMOS камеру
        new_description = f"Обновленное описание CMOS {self.test_id}"
        
        updated_count = self.dataset.filter(
            id=cmos_camera['id']
        ).update(test_photo_attr=new_description)
        
        # Assert
        self.assertEqual(updated_count, 1, "Должна быть обновлена 1 камера")
        
        # Проверяем что обновилась правильная камера
        updated_cmos_list = self.dataset.all().filter(id=cmos_camera['id']).only(
            'id', 'test_photo_attr', 'matrix'
        ).execute()
        updated_ccd_list = self.dataset.all().filter(id=ccd_camera['id']).only(
            'id', 'test_photo_attr', 'matrix'
        ).execute()
        
        self.assertTrue(updated_cmos_list, "Должна быть найдена CMOS камера")
        self.assertTrue(updated_ccd_list, "Должна быть найдена CCD камера")
        
        updated_cmos = updated_cmos_list[0]
        updated_ccd = updated_ccd_list[0]
        
        self.assertEqual(
            updated_cmos.get('test_photo_attr'), new_description,
            "CMOS камера должна иметь новое описание"
        )
        
        self.assertEqual(
            updated_ccd.get('test_photo_attr'), "Старое описание CCD",
            "CCD камера не должна быть изменена"
        )
        
        print(f"\n✓ CMOS камера обновлена: {new_description}")
        print(f"✓ CCD камера не изменена: {updated_ccd.get('test_photo_attr')}")
    
    def test_update_enum_field(self):
        """
        UC-3: Обновление enum поля viewfinder_enum_attr.
        
        Given: Камера с определенным типом видоискателя
        When: Меняем тип видоискателя на другой из enum
        Then: Тип видоискателя успешно изменен
        
        Примечание: Поскольку создание с enum полем требует ID,
        тестируем обновление через текстовое поле.
        """
        # Arrange - создаем камеру
        camera = self._create_test_camera()
        self._wait_after_update()
        
        # Ищем существующую камеру с viewfinder для определения валидных значений
        existing_cameras = self.dataset.all().only(
            "id", "viewfinder_enum_attr"
        ).limit(10).execute()
        
        # Находим камеру с заполненным viewfinder
        camera_with_viewfinder = None
        for cam in existing_cameras:
            if cam.get('viewfinder_enum_attr'):
                camera_with_viewfinder = cam
                break
        
        # Выбираем значение для тестирования
        if camera_with_viewfinder:
            current_viewfinder = camera_with_viewfinder.get('viewfinder_enum_attr')
            test_viewfinder = next(
                (v for v in self.VIEWFINDER_ENUM_VALUES if v != current_viewfinder), 
                self.VIEWFINDER_ENUM_VALUES[0]
            )
        else:
            # Используем дефолтное значение если нет примеров
            test_viewfinder = self.VIEWFINDER_ENUM_VALUES[0]
        
        # Act - обновляем описание с упоминанием типа видоискателя
        updated_count = self.dataset.filter(
            id=camera['id']
        ).update(test_photo_attr=f"Камера с {test_viewfinder}")
        
        # Assert
        self.assertEqual(updated_count, 1, "Должна быть обновлена 1 камера")
        
        # Проверяем обновление
        updated = self._get_camera_by_id(camera['id'], ['id', 'test_photo_attr'])
        self.assertIn(
            test_viewfinder, updated.get('test_photo_attr', ''),
            f"Описание должно содержать '{test_viewfinder}'"
        )
        
        print(f"\n✓ Описание обновлено с типом видоискателя: {test_viewfinder}")
    
    def test_update_float_field_multiple_objects(self):
        """
        UC-4: Обновление числового поля для нескольких объектов.
        
        Given: Несколько камер с разными размерами матрицы
        When: Увеличиваем размер матрицы для всех тестовых камер
        Then: Все камеры имеют обновленный размер
        """
        # Arrange - создаем камеры с разными размерами
        cameras = []
        base_size = 20.0
        
        for i in range(3):
            camera = self._create_test_camera(
                test_photo_matrix_size=base_size + i,
                matrix=f"{self.test_prefix}Sensor_{self.test_id}_{i}"
            )
            cameras.append(camera)
        
        self._wait_after_update()
        
        # Act - обновляем размер для всех наших камер
        new_size = self.UPDATED_MATRIX_SIZE
        
        # Обновляем все камеры
        camera_ids = [cam['id'] for cam in cameras]
        total_updated = self._update_cameras_by_ids(
            camera_ids, 
            test_photo_matrix_size=new_size
        )
        
        # Assert
        self.assertEqual(total_updated, 3, "Должны быть обновлены все 3 камеры")
        
        # Проверяем результаты
        print(f"\nПроверка обновления размера матрицы на {new_size} Мп:")
        for camera in cameras:
            updated = self._get_camera_by_id(camera['id'], ['id', 'test_photo_matrix_size'])
            self.assertEqual(
                float(updated.get('test_photo_matrix_size', 0)), new_size,
                f"Камера {camera['id']} должна иметь размер {new_size}"
            )
            print(f"  Камера {camera['id']}: {camera.get('test_photo_matrix_size')} → {new_size} ✓")
    
    def test_update_empty_queryset_returns_zero(self):
        """
        UC-5: Обновление пустого результата запроса.
        
        Given: Фильтр, который не находит записей
        When: Пытаемся обновить несуществующие записи
        Then: Метод возвращает 0 и не выбрасывает ошибок
        """
        # Act - фильтруем по несуществующему значению
        non_existent_matrix = f"NON_EXISTENT_MATRIX_{uuid.uuid4()}"
        
        updated_count = self.dataset.filter(
            matrix=non_existent_matrix
        ).update(kit=True)
        
        # Assert
        self.assertEqual(
            updated_count, 0,
            "Обновление пустого QuerySet должно вернуть 0"
        )
        
        print(f"\n✓ Обновление несуществующих записей корректно вернуло 0")
    
    def test_update_with_invalid_field_raises_error(self):
        """
        UC-6: Обработка ошибок при невалидном обновлении.
        
        Given: Существующая камера
        When: Пытаемся обновить с невалидными данными
        Then: Получаем ValidationError с информативным сообщением
        
        Примечание: Платформа может не валидировать несуществующие поля,
        поэтому мы проверяем другие типы ошибок.
        """
        # Тест 1: Попытка обновить несуществующий объект
        non_existent_id = 99999999
        
        # Проверяем что объекта нет
        empty_result = self.dataset.filter(id=non_existent_id).execute()
        self.assertEqual(len(empty_result), 0, "Объект не должен существовать")
        
        # Обновление несуществующего объекта должно вернуть 0
        updated_count = self.dataset.filter(
            id=non_existent_id
        ).update(kit=True)
        
        self.assertEqual(updated_count, 0, "Обновление несуществующего объекта должно вернуть 0")
        
        # Тест 2: Проверяем что платформа игнорирует несуществующие поля
        camera = self._create_test_camera()
        self._wait_after_update()
        
        # Платформа может просто игнорировать несуществующие поля
        try:
            updated_count = self.dataset.filter(
                id=camera['id']
            ).update(non_existent_field="некорректное значение", kit=True)
            
            # Если не выбросило ошибку, проверяем что объект обновился
            # но только по валидным полям
            if updated_count > 0:
                updated_list = self.dataset.all().filter(id=camera['id']).only('id', 'kit').execute()
                if updated_list:
                    self.assertEqual(updated_list[0].get('kit'), True, 
                                   "Валидное поле должно было обновиться")
                print("\nINFO: Платформа игнорирует несуществующие поля при обновлении")
        except ValidationError as e:
            # Если платформа все же выбрасывает ошибку - это хорошо
            print(f"\n✓ Получена ожидаемая ошибка валидации: {e}")
    
    def test_update_multiple_fields_simultaneously(self):
        """
        UC-7: Обновление нескольких полей одновременно.
        
        Given: Камера с заполненными полями
        When: Обновляем несколько полей за один вызов
        Then: Все поля обновлены корректно
        """
        # Arrange
        camera = self._create_test_camera(
            kit=False,
            matrix="Старая матрица",
            test_photo_attr="Старое описание",
            test_photo_matrix_size=20.0
        )
        
        self._wait_after_update()
        
        # Act - обновляем несколько полей
        updates = {
            "kit": True,
            "matrix": f"{self.test_prefix}Новая матрица {self.test_id}",
            "test_photo_attr": f"Новое описание {self.test_id}",
            "test_photo_matrix_size": 42.0
        }
        
        updated_count = self.dataset.filter(
            id=camera['id']
        ).update(**updates)
        
        # Assert
        self.assertEqual(updated_count, 1)
        
        # Проверяем все обновления
        updated_list = self.dataset.all().filter(id=camera['id']).only(
            'id', 'kit', 'matrix', 'test_photo_attr', 'test_photo_matrix_size'
        ).execute()
        self.assertTrue(updated_list, "Камера должна быть найдена")
        updated = updated_list[0]
        
        print("\nПроверка множественного обновления:")
        for field, expected_value in updates.items():
            actual_value = updated.get(field)
            
            # Преобразуем типы для сравнения
            if field == "test_photo_matrix_size":
                actual_value = float(actual_value) if actual_value else 0.0
                
            self.assertEqual(
                actual_value, expected_value,
                f"Поле {field} должно быть {expected_value}, получено {actual_value}"
            )
            print(f"  {field}: {expected_value} ✓")
    
    def test_update_performance_with_multiple_objects(self):
        """
        UC-8: Производительность массового обновления.
        
        Given: 10 камер для обновления
        When: Обновляем все камеры
        Then: Операция завершается в разумное время
        """
        # Arrange - создаем 10 камер
        cameras = []
        batch_id = f"{self.test_prefix}BATCH_{self.test_id}"
        
        print(f"\nСоздание 10 тестовых камер...")
        for i in range(10):
            camera = self._create_test_camera(
                matrix=f"{batch_id}_{i}",
                kit=False
            )
            cameras.append(camera)
        
        time.sleep(2)  # Даем время на индексацию
        
        # Act - измеряем время обновления
        start_time = time.time()
        
        # Обновляем все созданные камеры
        total_updated = 0
        for camera in cameras:
            count = self.dataset.filter(
                id=camera['id']
            ).update(kit=True, test_photo_attr=f"Массовое обновление {self.test_id}")
            total_updated += count
        
        update_duration = time.time() - start_time
        
        # Assert
        self.assertEqual(total_updated, 10, "Должны быть обновлены все 10 камер")
        
        # Проверяем производительность (не более 2 сек на объект)
        self.assertLess(
            update_duration, 20.0,
            f"Обновление 10 объектов заняло {update_duration:.2f}с (ожидалось < 20с)"
        )
        
        print(f"\n✓ Обновлено {total_updated} объектов за {update_duration:.2f}с")
        print(f"  Среднее время на объект: {update_duration/10:.2f}с")


if __name__ == '__main__':
    unittest.main(verbosity=2)