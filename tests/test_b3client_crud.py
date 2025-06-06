#!/usr/bin/env python3
"""
Тесты CRUD операций для B3Client.

Проверяет полный цикл CRUD операций через DatasetRepository:
- Create: создание объектов
- Read: получение по ID и списков
- Update: обновление объектов
- Delete: удаление объектов

Также проверяет дополнительную функциональность:
- Пагинация
- Фильтрация
- Выборка полей
"""
import unittest
import sys
from pathlib import Path
from unittest.mock import Mock, patch


class TestDatasetRepositoryCRUD(unittest.TestCase):
    """Тесты CRUD операций DatasetRepository."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        # Создаем клиент с тестовым URL (активирует mock режим)
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_dataset_has_all_crud_methods(self):
        """Тест наличия всех CRUD методов в DatasetRepository."""
        # Assert - проверяем наличие методов
        self.assertTrue(hasattr(self.territories, 'create'))
        self.assertTrue(hasattr(self.territories, 'get'))
        self.assertTrue(hasattr(self.territories, 'update'))
        self.assertTrue(hasattr(self.territories, 'delete'))
        self.assertTrue(hasattr(self.territories, 'list'))
    
    def test_create_operation(self):
        """Тест операции создания объекта."""
        # Arrange
        test_data = {
            "name": "Московская область",
            "type": "region",
            "attrs_vals": {
                "code": "MO",
                "population": 8000000
            }
        }
        
        # Act
        result = self.territories.create(test_data)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn('id', result)
        # В mock режиме возвращается {'id': 1, 'name': 'test'}
        self.assertEqual(result['id'], 1)
    
    def test_get_operation(self):
        """Тест операции получения объекта по ID."""
        # Act
        result = self.territories.get(123)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn('id', result)
    
    def test_get_with_field_selection(self):
        """Тест получения объекта с выборкой полей."""
        # Act
        result = self.territories.get(123, only=['id', 'name', 'type'])
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn('id', result)
    
    def test_update_operation(self):
        """Тест операции обновления объекта."""
        # Arrange
        update_data = {
            "name": "Московская область (обновлено)",
            "attrs_vals": {"population": 8500000}
        }
        
        # Act
        result = self.territories.update(123, update_data)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn('id', result)
    
    def test_delete_operation(self):
        """Тест операции удаления объекта."""
        # Act & Assert - не должно выбрасывать исключение
        self.territories.delete(123)
    
    def test_list_operation(self):
        """Тест операции получения списка объектов."""
        # Act
        result = self.territories.list(page=1, limit=20)
        
        # Assert
        self.assertIsInstance(result, dict)
    
    def test_list_with_pagination(self):
        """Тест пагинации при получении списка."""
        # Act
        result = self.territories.list(page=2, limit=10)
        
        # Assert
        self.assertIsInstance(result, dict)
    
    def test_list_with_search(self):
        """Тест текстового поиска при получении списка."""
        # Act
        result = self.territories.list(search="Москва", limit=5)
        
        # Assert
        self.assertIsInstance(result, dict)
    
    def test_list_with_field_selection(self):
        """Тест выборки полей при получении списка."""
        # Act
        result = self.territories.list(only=['id', 'name'], limit=10)
        
        # Assert
        self.assertIsInstance(result, dict)
    
    def test_dataset_prefix_handling(self):
        """Тест обработки префикса wf__ для dataset."""
        # Assert
        self.assertEqual(self.territories.dataset_code, "territories")
        self.assertEqual(self.territories.full_dataset_code, "wf__territories")


class TestDatasetRepositoryFilter(unittest.TestCase):
    """Тесты фильтрации в DatasetRepository."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_simple_filter_returns_queryset(self):
        """Тест что filter() возвращает QuerySet."""
        # Act
        qs = self.territories.filter(status="active")
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        self.assertTrue(hasattr(qs, 'filter'))
        self.assertTrue(hasattr(qs, 'limit'))
    
    def test_filter_with_f_objects(self):
        """Тест фильтрации с F() объектами."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.territories.filter(F("population") > 1000000)
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        # Проверяем что фильтр добавлен
        self.assertEqual(len(qs._filters), 1)
    
    def test_filter_backward_compatibility(self):
        """Тест обратной совместимости filter() с kwargs."""
        # Act
        qs = self.territories.filter(type="city", status="active")
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        # Должно быть 2 фильтра
        self.assertEqual(len(qs._filters), 2)
    
    def test_search_method(self):
        """Тест метода search()."""
        # Act
        qs = self.territories.search("Москва")
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        self.assertEqual(qs._search_query, "Москва")
    
    def test_all_method(self):
        """Тест метода all()."""
        # Act
        qs = self.territories.all()
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        self.assertEqual(len(qs._filters), 0)  # Без фильтров
    
    def test_exclude_method(self):
        """Тест метода exclude()."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.territories.exclude(F("is_deleted") == True)
        
        # Assert
        self.assertTrue(hasattr(qs, 'execute'))
        self.assertEqual(len(qs._excludes), 1)


class TestB3ClientIntegration(unittest.TestCase):
    """Интеграционные тесты B3Client."""
    
    def test_full_crud_cycle(self):
        """Тест полного цикла CRUD операций."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        territories = client.dataset("territories")
        
        test_data = {
            "name": "Тестовая территория",
            "type": "test",
            "attrs_vals": {"test": True}
        }
        
        # Act - полный цикл CRUD
        # Create
        created = territories.create(test_data)
        self.assertIn('id', created)
        
        # Read
        retrieved = territories.get(created['id'])
        self.assertIsNotNone(retrieved)
        
        # Update
        updated = territories.update(created['id'], {"name": "Обновленное название"})
        self.assertIsNotNone(updated)
        
        # Delete
        territories.delete(created['id'])
        
        # List
        items = territories.list()
        self.assertIsInstance(items, dict)
    
    def test_query_builder_integration(self):
        """Тест интеграции с Query Builder."""
        # Arrange
        from b3sdk import B3Client, F
        
        client = B3Client("https://api.test.com", "test_token")
        territories = client.dataset("territories")
        
        # Act - используем Query Builder
        results = territories.filter(
            F("type") == "city"
        ).filter(
            F("population") > 100000
        ).only(
            "id", "name", "population"
        ).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_multiple_datasets(self):
        """Тест работы с несколькими datasets."""
        # Arrange
        from b3sdk import B3Client
        
        client = B3Client("https://api.test.com", "test_token")
        
        # Act
        territories = client.dataset("territories")
        users = client.dataset("users")
        organizations = client.dataset("organizations")
        
        # Assert - все должны быть разными объектами
        self.assertIsNot(territories, users)
        self.assertIsNot(users, organizations)
        self.assertIsNot(territories, organizations)
        
        # Но с правильными кодами
        self.assertEqual(territories.dataset_code, "territories")
        self.assertEqual(users.dataset_code, "users")
        self.assertEqual(organizations.dataset_code, "organizations")


if __name__ == '__main__':
    unittest.main(verbosity=2)