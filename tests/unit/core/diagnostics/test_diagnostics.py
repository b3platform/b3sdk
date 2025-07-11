"""
Тесты для диагностического модуля B3SDK.

TDD подход: сначала тесты, потом реализация.
"""
import unittest
from unittest.mock import patch, MagicMock
from typing import Dict, Any

from tests.test_context import test_context


@test_context(
    purpose="Проверяет функциональность диагностического модуля",
    covers=["b3sdk.diagnostics", "b3sdk._core.dataset_registry"],
    patterns=["unit", "diagnostics", "public_api"],
    ai_hints={
        "when_to_modify": "При изменении диагностического API или DatasetRegistry",
        "test_importance": "high",
        "mock_strategy": "Mock DatasetRegistry.get_diagnostics() для изоляции"
    }
)
class TestDiagnostics(unittest.TestCase):
    """Тесты для модуля b3sdk.diagnostics."""
    
    def setUp(self):
        """Подготовка тестовых данных."""
        # Эталонная структура диагностических данных
        self.mock_diagnostics_data = {
            "configured_paths": ["./datasets", "~/datasets"],
            "valid_paths": ["/home/user/datasets"],
            "discovered_schemas": {
                "territories": "/home/user/datasets/territories_dataset.json",
                "cities": "/home/user/datasets/cities_dataset.json"
            },
            "load_time_ms": 45.2,
            "conflicts": {},
            "env_value": "not set",
            "max_paths": 20,
            "max_path_length": 500,
            "path_check_timeout": 5.0
        }
    
    def test_import_diagnostics_module(self):
        """Тест: модуль diagnostics должен быть доступен для импорта."""
        # RED: Модуль еще не существует, импорт должен упасть
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            # Если импорт прошел успешно, тест пройден
            self.assertTrue(callable(get_registry_diagnostics))
        except ImportError:
            self.fail("Не удалось импортировать b3sdk.diagnostics")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics')
    def test_get_registry_diagnostics_returns_dict(self, mock_get_diagnostics):
        """Тест: get_registry_diagnostics должна возвращать словарь с диагностикой."""
        # Arrange
        mock_get_diagnostics.return_value = self.mock_diagnostics_data
        
        # RED: Функция еще не существует
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            
            # Act
            result = get_registry_diagnostics()
            
            # Assert
            self.assertIsInstance(result, dict)
            self.assertEqual(result, self.mock_diagnostics_data)
            mock_get_diagnostics.assert_called_once()
            
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics')
    def test_get_registry_diagnostics_structure(self, mock_get_diagnostics):
        """Тест: проверка структуры возвращаемых данных."""
        # Arrange
        mock_get_diagnostics.return_value = self.mock_diagnostics_data
        
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            
            # Act
            result = get_registry_diagnostics()
            
            # Assert - проверяем наличие всех ключей
            expected_keys = [
                "configured_paths", "valid_paths", "discovered_schemas",
                "load_time_ms", "conflicts", "env_value",
                "max_paths", "max_path_length", "path_check_timeout"
            ]
            
            for key in expected_keys:
                self.assertIn(key, result, f"Отсутствует ключ '{key}' в диагностике")
            
            # Проверяем типы данных
            self.assertIsInstance(result["configured_paths"], list)
            self.assertIsInstance(result["valid_paths"], list)
            self.assertIsInstance(result["discovered_schemas"], dict)
            self.assertIsInstance(result["load_time_ms"], (int, float))
            self.assertIsInstance(result["conflicts"], dict)
            self.assertIsInstance(result["env_value"], str)
            
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics')
    def test_get_registry_diagnostics_empty_schemas(self, mock_get_diagnostics):
        """Тест: функция корректно работает когда схемы не найдены."""
        # Arrange - пустая диагностика
        empty_diagnostics = {
            "configured_paths": ["./datasets"],
            "valid_paths": [],
            "discovered_schemas": {},
            "load_time_ms": 10.5,
            "conflicts": {},
            "env_value": "not set",
            "max_paths": 20,
            "max_path_length": 500,
            "path_check_timeout": 5.0
        }
        mock_get_diagnostics.return_value = empty_diagnostics
        
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            
            # Act
            result = get_registry_diagnostics()
            
            # Assert
            self.assertEqual(result["discovered_schemas"], {})
            self.assertEqual(result["valid_paths"], [])
            self.assertGreater(result["load_time_ms"], 0)
            
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics')
    def test_get_registry_diagnostics_with_conflicts(self, mock_get_diagnostics):
        """Тест: функция корректно возвращает информацию о конфликтах."""
        # Arrange - диагностика с конфликтами
        diagnostics_with_conflicts = self.mock_diagnostics_data.copy()
        diagnostics_with_conflicts["conflicts"] = {
            "territories": [
                "/home/user/datasets/territories_dataset.json",
                "/home/user/projects/territories_dataset.json"
            ]
        }
        mock_get_diagnostics.return_value = diagnostics_with_conflicts
        
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            
            # Act
            result = get_registry_diagnostics()
            
            # Assert
            self.assertIn("conflicts", result)
            self.assertIn("territories", result["conflicts"])
            self.assertEqual(len(result["conflicts"]["territories"]), 2)
            
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")
    
    @patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics')
    def test_get_registry_diagnostics_error_handling(self, mock_get_diagnostics):
        """Тест: функция обрабатывает ошибки gracefully."""
        # Arrange - симулируем ошибку в DatasetRegistry
        mock_get_diagnostics.side_effect = Exception("Ошибка загрузки схем")
        
        try:
            from b3sdk.diagnostics import get_registry_diagnostics
            
            # Act & Assert
            # Функция не должна падать, даже если произошла ошибка
            result = get_registry_diagnostics()
            
            # Проверяем что вернулась какая-то структура
            self.assertIsInstance(result, dict)
            
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")
        except Exception as e:
            self.fail(f"Функция не обработала исключение: {e}")
    
    def test_diagnostics_usage_example(self):
        """Тест: примеры использования из docstring должны работать."""
        try:
            # Имитируем использование как в примере из ТЗ
            from b3sdk.diagnostics import get_registry_diagnostics
            
            with patch('b3sdk._core.dataset_registry.DatasetRegistry.get_diagnostics') as mock:
                mock.return_value = self.mock_diagnostics_data
                
                # Пример 1: Получение информации о найденных схемах
                info = get_registry_diagnostics()
                schemas_count = len(info['discovered_schemas'])
                self.assertEqual(schemas_count, 2)
                
                # Пример 2: Проверка путей поиска
                valid_paths = info['valid_paths']
                self.assertIsInstance(valid_paths, list)
                self.assertEqual(len(valid_paths), 1)
                
                # Пример 3: Проверка наличия датасета
                if 'my_dataset' not in info['discovered_schemas']:
                    # Датасет не найден - это ожидаемо в тесте
                    self.assertNotIn('my_dataset', info['discovered_schemas'])
                    
        except ImportError:
            self.fail("Модуль b3sdk.diagnostics не найден")


if __name__ == '__main__':
    unittest.main()