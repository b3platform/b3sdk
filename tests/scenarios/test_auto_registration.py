"""
Исследование возможности автоматической регистрации датасета при 404 ошибке.

Кейс:
    camera_dataset = client.dataset("camera")
    camera_dataset.all()  # ошибка 404 или похожая
    camera_dataset.register()  # создаёт схему в платформе
    camera_dataset.all()  # получили пустой список

Анализ:
1. При dataset.all() возникает ошибка 404 если датасет не зарегистрирован
2. Нужен метод dataset.register() который использует локальную схему
3. После регистрации dataset.all() должен работать
"""
import unittest
import json
import os
from unittest.mock import Mock, patch, MagicMock

from b3sdk.client import B3Client
from b3sdk._types.exceptions import ResourceNotFoundError, SchemaNotFoundError
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._core.platform import PlatformOperationResult


class TestAutoRegistration(unittest.TestCase):
    """Исследование автоматической регистрации датасета."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        # Путь к схеме камеры
        self.camera_schema_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "datasets",
            "camera_dataset.json"
        )
    
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_current_behavior_404_on_unregistered_dataset(self, mock_request):
        """Текущее поведение: 404 при обращении к незарегистрированному датасету."""
        # Arrange
        # Эмулируем 404 ошибку от сервера
        mock_request.side_effect = ResourceNotFoundError(
            resource_type="Dataset",
            resource_id="wf__doc_item__camera"
        )
        
        # Создаем клиент
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act & Assert
        # При попытке получить все записи должна возникнуть 404 ошибка
        with self.assertRaises(ResourceNotFoundError) as context:
            camera_dataset.all().execute()
        
        self.assertIn("wf__doc_item__camera", str(context.exception))
    
    def test_proposed_register_method_concept(self):
        """Концепция предлагаемого метода register()."""
        # Анализ требований:
        # 1. Метод должен быть в DatasetRepository 
        # 2. Должен использовать локальную схему из DatasetRegistry
        # 3. Должен вызывать DatasetRegistrator для регистрации
        
        # Проблемы текущей архитектуры:
        # - DatasetRepository уже знает свой dataset_code и schema
        # - register_schema() требует передачи схемы, что избыточно
        # - Нужен метод register() без параметров
        
        # Предлагаемая реализация:
        """
        class DatasetRepository:
            def register(self) -> dict:
                '''
                Регистрирует текущий датасет в платформе используя локальную схему.
                
                Returns:
                    Результат регистрации от Portal Builder API
                    
                Raises:
                    RuntimeError: Если DatasetRegistrator не настроен
                    SchemaValidationError: При ошибках валидации
                '''
                if not self._registrator:
                    raise RuntimeError("DatasetRegistrator not configured")
                
                # Загружаем схему из реестра
                schema_path = DatasetRegistry._find_schema_file(self.dataset_code)
                if not schema_path:
                    raise SchemaNotFoundError(f"Schema file not found for dataset: {self.dataset_code}")
                
                # Загружаем и регистрируем
                with open(schema_path, 'r', encoding='utf-8') as f:
                    schema_dict = json.load(f)
                
                # Регистрируем схему
                return self._registrator.register_schema(schema_dict)
        """
        
        # Преимущества:
        # - Простой API: dataset.register() без параметров
        # - Использует локальную схему автоматически
        # - Консистентность с остальными методами репозитория
        
        self.assertTrue(True, "Концепция описана в комментариях")
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_ideal_workflow_simulation(self, mock_request):
        """Симуляция идеального workflow с автоматической регистрацией."""
        # Arrange
        # Настраиваем последовательность ответов
        def side_effect(method, path, *args, **kwargs):
            # Определяем ответ в зависимости от запроса
            if method == "GET" and "wf__" in path and "__camera" in path:
                # Первый вызов all() - 404 ошибка
                if not hasattr(side_effect, 'all_called'):
                    side_effect.all_called = True
                    raise ResourceNotFoundError("Dataset", "wf__doc_item__camera")
                # Второй вызов all() - пустой список
                else:
                    return {"success": True, "status_code": 200, "json": {"results": []}, "headers": {}}
            
            elif method == "POST" and "validate_schema" in path:
                # Валидация схемы при регистрации
                return {"success": True, "status_code": 200, "json": {"warnings": [], "existing_objects": {"datasets": []}}, "headers": {}}
            
            elif method == "POST" and "import_schema" in path:
                # Регистрация схемы
                return {"success": True, "status_code": 200, "json": {"success": True, "created": {"datasets": ["camera"]}}, "headers": {}}
            
            # Для остальных запросов
            return {"success": True, "status_code": 200, "json": {}, "headers": {}}
        
        mock_request.side_effect = side_effect
        
        # Создаем клиент с переменной окружения для мокирования
        import os as os_module
        os_module.environ['B3SDK_MOCK_MODE'] = 'true'
        
        try:
            client = B3Client("https://api.test.com", token="test_token")
            camera_dataset = client.dataset("camera")
            
            # Act & Assert
            # 1. Первый вызов all() должен дать 404
            with self.assertRaises(ResourceNotFoundError):
                camera_dataset.all().execute()
            
            # 2. Регистрируем датасет через Platform API
            # Используем метод push() для отправки схемы на платформу
            result = camera_dataset.b3platform.push()
            self.assertTrue(result.success)
            self.assertIn("Фотоаппарат", result.message)  # Проверяем по названию из схемы
            
            # 3. Теперь all() должен вернуть пустой список
            results = camera_dataset.all().execute()
            self.assertEqual(results, [])
            
        finally:
            # Очищаем переменную окружения
            os_module.environ.pop('B3SDK_MOCK_MODE', None)
    
    def test_implementation_requirements(self):
        """Требования к реализации метода register()."""
        requirements = {
            "location": "DatasetRepository класс",
            "method_name": "register",
            "parameters": "без параметров (использует self._schema и self.dataset_code)",
            "returns": "dict с результатом регистрации",
            "behavior": [
                "1. Находит файл схемы через DatasetRegistry._find_schema_file()",
                "2. Загружает схему из файла",
                "3. Вызывает self._registrator.register_schema()",
                "4. Возвращает результат регистрации"
            ],
            "error_handling": [
                "RuntimeError если registrator не настроен",
                "SchemaNotFoundError если схема не найдена",
                "SchemaValidationError при ошибках валидации"
            ],
            "advantages": [
                "Простое API: dataset.register() без параметров",
                "Автоматическое использование локальной схемы",
                "Консистентность с другими методами репозитория",
                "Меньше шансов на ошибки (не нужно указывать путь)"
            ]
        }
        
        # Вывод анализа
        print("\n=== Требования к реализации ===")
        for key, value in requirements.items():
            print(f"\n{key}:")
            if isinstance(value, list):
                for item in value:
                    print(f"  - {item}")
            else:
                print(f"  {value}")
        
        self.assertTrue(True, "Требования описаны")


if __name__ == '__main__':
    unittest.main()