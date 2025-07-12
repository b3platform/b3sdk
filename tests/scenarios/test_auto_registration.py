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
        
        # Mock для DatasetRegistry
        self.patcher = patch('b3sdk.client.DatasetRegistry')
        self.mock_registry_class = self.patcher.start()
        
        # Настройка mock схемы
        self.mock_schema = Mock()
        self.mock_schema.model_code = "waste_site"
        self.mock_schema.dataset_name = "Фотоаппарат"
        self.mock_schema.get_fields_names.return_value = ["matrix", "kit"]
        self.mock_schema.validate_data = Mock()
        
        # Возвращаем схему через registry
        self.mock_registry_class.get_schema.return_value = self.mock_schema
    
    def tearDown(self):
        """Очистка после теста."""
        self.patcher.stop()
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_current_behavior_404_on_unregistered_dataset(self, mock_request):
        """Текущее поведение: 404 при обращении к незарегистрированному датасету."""
        # Arrange
        # Эмулируем 404 ошибку от сервера
        mock_request.side_effect = ResourceNotFoundError(
            resource_type="Dataset",
            resource_id="wf__waste_site__camera"
        )
        
        # Создаем клиент
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act & Assert
        # При попытке получить все записи должна возникнуть 404 ошибка
        with self.assertRaises(ResourceNotFoundError) as context:
            camera_dataset.all().execute()
        
        self.assertIn("wf__waste_site__camera", str(context.exception))
    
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
        responses = [
            # 1. Первый all() - 404 ошибка
            ResourceNotFoundError("Dataset", "wf__waste_site__camera"),
            # 2. Валидация схемы при регистрации
            {"success": True, "status_code": 200, "json": {"valid": True}, "headers": {}},
            # 3. Регистрация схемы
            {"success": True, "status_code": 200, "json": {"success": True, "created": ["camera"]}, "headers": {}},
            # 4. Второй all() - пустой список
            {"success": True, "status_code": 200, "json": {"results": []}, "headers": {}}
        ]
        
        response_iter = iter(responses)
        def side_effect(*args, **kwargs):
            response = next(response_iter)
            if isinstance(response, Exception):
                raise response
            return response
        
        mock_request.side_effect = side_effect
        
        # Создаем клиент
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act & Assert
        # 1. Первый вызов all() должен дать 404
        with self.assertRaises(ResourceNotFoundError):
            camera_dataset.all().execute()
        
        # 2. Регистрируем датасет
        # Сейчас это делается через register_schema, но должно быть register()
        result = camera_dataset.register_schema(schema_path=self.camera_schema_path)
        self.assertTrue(result["success"])
        self.assertEqual(result["created"], ["camera"])
        
        # 3. Теперь all() должен вернуть пустой список
        results = camera_dataset.all().execute()
        self.assertEqual(results, [])
    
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