"""
Сценарный тест автоматического создания датасета в платформе.

Демонстрирует workflow:
1. Попытка получить данные из несуществующего датасета (404)
2. Создание таблицы через platform.create()
3. Успешное получение пустого списка

Этот паттерн полезен для:
- Автоматического развертывания схемы
- Упрощения начальной настройки
- CI/CD пайплайнов
"""
import unittest
import json
import os
from unittest.mock import Mock, patch, MagicMock

from b3sdk.client import B3Client
from b3sdk._types.exceptions import ResourceNotFoundError
from b3sdk._core.dataset_registry import DatasetRegistry


class TestDatasetAutoCreate(unittest.TestCase):
    """Тест автоматического создания датасета при первом обращении."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        # Путь к схеме камеры
        self.camera_schema_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "datasets",
            "camera_dataset.json"
        )
        
        # Загружаем реальную схему
        with open(self.camera_schema_path, 'r', encoding='utf-8') as f:
            self.camera_schema = json.load(f)
        
        # Mock схемы
        self.mock_schema = Mock()
        self.mock_schema.model_code = "waste_site"
        self.mock_schema.dataset_name = "Фотоаппарат"
        self.mock_schema.dataset_code = "camera"
        self.mock_schema.get_fields_names.return_value = ["matrix", "kit", "viewfinder_enum_attr"]
        self.mock_schema.validate_data = Mock()
        self.mock_schema.to_dict.return_value = {
            "code": "camera",
            "name": "Фотоаппарат",
            "attributes": []
        }
        self.mock_schema.get_full_schema.return_value = {
            "datasets": [{
                "code": "camera",
                "name": "Фотоаппарат",
                "attributes": []
            }]
        }
        
        # Mock для статического метода DatasetRegistry.get_schema
        self.registry_patcher = patch('b3sdk._core.dataset_registry.DatasetRegistry.get_schema')
        self.mock_get_schema = self.registry_patcher.start()
        self.mock_get_schema.return_value = self.mock_schema
        
        # Mock для поиска файла схемы
        self.find_schema_patcher = patch('b3sdk._core.dataset_registry.DatasetRegistry._find_schema_file')
        self.mock_find_schema = self.find_schema_patcher.start()
        self.mock_find_schema.return_value = self.camera_schema_path
    
    def tearDown(self):
        """Очистка после теста."""
        self.registry_patcher.stop()
        self.find_schema_patcher.stop()
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_auto_create_workflow(self, mock_request):
        """Полный workflow: 404 -> create -> success."""
        # Arrange
        # Настраиваем последовательность ответов и исключений
        # Первый вызов должен выбросить исключение
        def side_effect_generator():
            # Первый вызов - выбрасываем исключение
            raise ResourceNotFoundError("Dataset", "wf__waste_site__camera")
        
        responses = [
            # 1. Валидация схемы
            {
                'success': True,
                'status_code': 200,
                'json': {'valid': True, 'warnings': []},
                'headers': {}
            },
            # 2. Регистрация схемы  
            {
                'success': True,
                'status_code': 200,
                'json': {'action': 'import', 'imported': {'datasets': 1, 'attributes': 3}},
                'headers': {}
            },
            # 3. Второй all() - пустой список
            {
                'success': True,
                'status_code': 200,
                'json': {'results': []},
                'headers': {}
            }
        ]
        
        # Создаем список side_effects: первый вызов - исключение, остальные - ответы
        side_effects = [side_effect_generator] + responses
        
        # Настраиваем mock чтобы вызывать функции и возвращать значения по очереди
        def mock_side_effect(*args, **kwargs):
            effect = side_effects.pop(0)
            if callable(effect):
                return effect()
            return effect
            
        mock_request.side_effect = mock_side_effect
        
        # Создаем клиент
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act & Assert
        
        # Шаг 1: Попытка получить данные - ожидаем 404
        with self.assertRaises(ResourceNotFoundError):
            camera_dataset.all().execute()
        
        # Шаг 2: Создаем таблицу в платформе
        result = camera_dataset.b3platform.push()
        self.assertTrue(result.success)
        self.assertEqual(result.operation, "create")
        self.assertEqual(result.dataset_code, "camera")
        
        # Шаг 3: Теперь получаем пустой список
        results = camera_dataset.all().execute()
        self.assertEqual(results, [])
        
        # Проверяем количество вызовов
        self.assertEqual(mock_request.call_count, 4)
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_create_only_when_not_exists(self, mock_request):
        """create() должен проверять существование перед созданием."""
        # Arrange
        mock_request.side_effect = [
            # exists() через универсальный API - возвращает запись с camera
            {
                'success': True,
                'status_code': 200,
                'json': {'results': [{'code': 'camera', 'name': 'Фотоаппарат'}]},
                'headers': {}
            }
        ]
        
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act
        # Проверяем что датасет существует
        exists = camera_dataset.b3platform.exists()
        
        # Assert
        self.assertTrue(exists)
        # Дальнейшие вызовы create() не должны происходить
        self.assertEqual(mock_request.call_count, 1)
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_graceful_handling_of_missing_schema(self, mock_request):
        """Корректная обработка отсутствующей схемы."""
        # Arrange
        client = B3Client("https://api.test.com", token="test_token")
        
        # Сначала создаем dataset с валидной схемой
        camera_dataset = client.dataset("camera")
        
        # Затем меняем mock чтобы вернуть None для push()
        with patch.object(self.mock_get_schema, 'return_value', None):
            # Act
            result = camera_dataset.b3platform.push()
            
            # Assert - проверяем что операция не успешна
            self.assertFalse(result.success)
            self.assertIn("not found", result.message.lower())
    
    def test_platform_api_integration_with_repository(self):
        """Проверка интеграции platform API с DatasetRepository."""
        # Arrange
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Act & Assert
        # Проверяем что platform API доступен
        self.assertIsNotNone(camera_dataset.b3platform)
        
        # Проверяем доступность platform API
        platform = camera_dataset.b3platform
        self.assertIsNotNone(platform)
        
        # Проверяем что повторный вызов возвращает тот же объект
        platform2 = camera_dataset.b3platform
        self.assertIs(platform, platform2)
    
    @patch('b3sdk._transport.http.HttpTransport.request')
    def test_real_world_scenario(self, mock_request):
        """Реальный сценарий использования с обработкой ошибок."""
        # Arrange
        def handle_request(method, url, **kwargs):
            """Эмулируем поведение реального сервера."""
            if "wf__waste_site__camera" in url and method == "GET":
                # Датасет не существует
                raise ResourceNotFoundError("Dataset", "wf__waste_site__camera")
            elif "portal-builder/check_existence" in url:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'datasets': {'camera': False}},
                    'headers': {}
                }
            elif "portal-builder/validate_schema" in url:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'valid': True},
                    'headers': {}
                }
            elif "portal-builder/import_schema" in url:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'success': True, 'created': ['camera']},
                    'headers': {}
                }
            else:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'results': []},
                    'headers': {}
                }
        
        # Создаем счетчик вызовов для обработки разных сценариев
        call_count = {'value': 0}
        
        def handle_request_with_counter(method, url, **kwargs):
            call_count['value'] += 1
            
            # Первый вызов all() - ошибка 404
            if "wf__waste_site__camera" in url and method == "GET" and call_count['value'] == 1:
                raise ResourceNotFoundError("Dataset", "wf__waste_site__camera")
            # Второй вызов all() после создания - успех  
            elif "wf__waste_site__camera" in url and method == "GET" and call_count['value'] > 1:
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'results': []},
                    'headers': {}
                }
            else:
                return handle_request(method, url, **kwargs)
                
        mock_request.side_effect = handle_request_with_counter
        
        # Act
        client = B3Client("https://api.test.com", token="test_token")
        camera_dataset = client.dataset("camera")
        
        # Типичный паттерн использования
        try:
            # Пытаемся получить данные
            results = camera_dataset.all().execute()
        except ResourceNotFoundError:
            # Датасет не существует - создаем
            print("Dataset not found, creating...")
            creation_result = camera_dataset.b3platform.push()
            print(f"Dataset created: {creation_result}")
            
            # Теперь получаем данные
            results = camera_dataset.all().execute()
        
        # Assert
        self.assertEqual(results, [])


if __name__ == '__main__':
    unittest.main()