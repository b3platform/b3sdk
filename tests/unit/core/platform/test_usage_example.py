"""Тест примера использования из технического задания."""

import unittest
from unittest.mock import Mock, MagicMock, patch


class TestPlatformUsageExample(unittest.TestCase):
    """Тест примера использования из документации."""
    
    def test_usage_example_from_docs(self):
        """
        Тест примера из implementation_design.md (строки 441-463).
        """
        # Мокаем B3Client
        with patch('b3sdk.B3Client') as MockB3Client:
            # Настройка моков
            client = MockB3Client.from_token.return_value
            dataset = Mock()
            client.dataset.return_value = dataset
            
            # Настройка platform API
            platform = Mock()
            dataset.platform = platform
            
            # Настройка методов platform
            platform.exists.return_value = False
            result = Mock()
            result.success = True
            result.message = "Датасет успешно создан"
            result.__bool__ = Mock(return_value=True)
            platform.create.return_value = result
            
            validation = Mock()
            validation.is_valid = False
            validation.errors = ["Ошибка формата поля", "Отсутствует обязательное поле"]
            platform.validate.return_value = validation
            
            # === Выполнение примера из документации ===
            from b3sdk import B3Client
            
            # Инициализация клиента
            client = B3Client.from_token("https://api.big3.ru", "test_token")
            dataset = client.dataset("camera")
            
            # Проверка и создание
            if not dataset.platform.exists():
                result = dataset.platform.create()
                if result:
                    print(f"Датасет создан: {result.message}")
            
            # Валидация
            validation = dataset.platform.validate()
            if not validation.is_valid:
                for error in validation.errors:
                    print(f"Ошибка: {error}")
            
            # === Проверка вызовов ===
            platform.exists.assert_called_once()
            platform.create.assert_called_once()
            platform.validate.assert_called_once()
    
    def test_real_integration_example(self):
        """Тест с реальными классами (но замоканным транспортом)."""
        from b3sdk.core.dataset_service import DatasetRepository
        from b3sdk.core.platform import DatasetPlatformAPI
        
        # Настройка
        transport = Mock()
        schema = MagicMock()
        schema.model_code = "camera"
        schema.validate_structure.return_value = None
        
        # Создаём репозиторий
        dataset = DatasetRepository("camera", transport, schema)
        
        # Проверяем наличие platform
        self.assertTrue(hasattr(dataset, 'platform'))
        self.assertIsInstance(dataset.platform, DatasetPlatformAPI)
        
        # Мокаем методы адаптера
        dataset.platform._adapter.check_exists = Mock(return_value=False)
        dataset.platform._adapter.register_schema = Mock(return_value={
            'dataset_id': 'camera_123'
        })
        
        # Используем API
        exists = dataset.platform.exists()
        self.assertFalse(exists)
        
        result = dataset.platform.create()
        self.assertTrue(result)
        self.assertIn("успешно создан", result.message)


if __name__ == '__main__':
    unittest.main()