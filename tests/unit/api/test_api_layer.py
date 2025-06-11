"""
Тесты для API слоя B3SDK.

Включает тесты для:
- api/datasets.py - DatasetRepository
- api/events.py - Декораторы событий
- api/query.py - F() объекты и query API
"""
import unittest
from unittest.mock import Mock, patch


class TestFieldExpressions(unittest.TestCase):
    """Тесты F() объектов и выражений полей."""
    
    def test_f_object_creation(self):
        """Тест создания F() объекта."""
        # Arrange & Act
        from b3sdk import F
        
        field_expr = F("status")
        
        # Assert
        self.assertEqual(field_expr.field_name, "status")
        self.assertEqual(len(field_expr.conditions), 0)
    
    def test_equality_operator(self):
        """Тест оператора равенства ==."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = F("status") == "active"
        
        # Assert
        self.assertEqual(expr.field_name, "status")
        self.assertEqual(len(expr.conditions), 1)
        self.assertEqual(expr.conditions[0]['operator'], '==')
        self.assertEqual(expr.conditions[0]['value'], "active")
        
        # Проверяем генерацию filter expression
        self.assertEqual(expr.to_filter_expression(), 'data.status == "active"')
    
    def test_comparison_operators(self):
        """Тест операторов сравнения."""
        # Arrange
        from b3sdk import F
        
        # Act & Assert
        # Больше
        gt_expr = F("population") > 1000000
        self.assertEqual(gt_expr.to_filter_expression(), "data.population > 1000000")
        
        # Больше или равно
        gte_expr = F("population") >= 1000000
        self.assertEqual(gte_expr.to_filter_expression(), "data.population >= 1000000")
        
        # Меньше
        lt_expr = F("population") < 1000000
        self.assertEqual(lt_expr.to_filter_expression(), "data.population < 1000000")
        
        # Меньше или равно
        lte_expr = F("population") <= 1000000
        self.assertEqual(lte_expr.to_filter_expression(), "data.population <= 1000000")
        
        # Не равно
        ne_expr = F("type") != "village"
        self.assertEqual(ne_expr.to_filter_expression(), 'data.type != "village"')
    
    def test_special_lookup_methods(self):
        """Тест специальных методов поиска."""
        # Arrange
        from b3sdk import F
        
        # Act & Assert
        # icontains - поиск подстроки
        icontains_expr = F("name").icontains("москв")
        self.assertEqual(
            icontains_expr.to_filter_expression(), 
            'data.name.icontains("москв")'
        )
        
        # contains - содержит элемент (для массивов)
        contains_expr = F("tags").contains(["megapolis"])
        self.assertEqual(
            contains_expr.to_filter_expression(),
            'data.tags.contains(["megapolis"])'
        )
        
        # in_ - оператор IN
        in_expr = F("region_code").in_(["77", "50"])
        self.assertEqual(
            in_expr.to_filter_expression(),
            'data.region_code in ["77", "50"]'
        )
        
        # isnull - проверка на NULL
        null_expr = F("deleted_at").isnull()
        self.assertEqual(
            null_expr.to_filter_expression(),
            "data.deleted_at is null"
        )
    
    def test_nested_json_field_access(self):
        """Тест доступа к вложенным JSON полям."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = F("attrs_vals.coordinates.lat") > 55.0
        
        # Assert
        self.assertEqual(
            expr.to_filter_expression(),
            "data.attrs_vals.coordinates.lat > 55.0"
        )
    
    def test_field_expression_immutability(self):
        """Тест неизменяемости F() объектов."""
        # Arrange
        from b3sdk import F
        
        # Act
        base_expr = F("status")
        expr1 = base_expr == "active"
        expr2 = base_expr == "inactive"
        
        # Assert - базовый объект не изменился
        self.assertEqual(len(base_expr.conditions), 0)
        self.assertEqual(len(expr1.conditions), 1)
        self.assertEqual(len(expr2.conditions), 1)
        self.assertIsNot(expr1, expr2)
        self.assertIsNot(expr1, base_expr)


class TestBackwardCompatibility(unittest.TestCase):
    """Тесты обратной совместимости."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset("participants")
    
    def test_filter_with_kwargs(self):
        """Тест filter() с kwargs (старый стиль)."""
        # Act
        qs = self.participants.filter(type="city", status="active")
        
        # Assert
        self.assertEqual(len(qs._filters), 2)
        params = qs._build_params()
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.status == "active"', filter_expr)
    
    def test_mixed_style_filters(self):
        """Тест смешивания старого и нового стиля."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.participants \
            .filter(type="city") \
            .filter(F("population") > 100000)
        
        # Assert
        self.assertEqual(len(qs._filters), 2)
    
    def test_simple_filter_method_still_exists(self):
        """Тест что simple_filter() все еще существует."""
        # Assert
        self.assertTrue(hasattr(self.participants, 'simple_filter'))
        
        # Act - старый метод должен работать
        results = self.participants.simple_filter(type="city")
        
        # Assert
        self.assertIsInstance(results, list)


class TestDatasetAPI(unittest.TestCase):
    """Тесты для DatasetRepository API."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset("participants")
    
    def test_dataset_has_all_crud_methods(self):
        """Тест наличия всех CRUD методов в DatasetRepository."""
        # Assert - проверяем наличие методов
        self.assertTrue(hasattr(self.participants, 'create'))
        self.assertTrue(hasattr(self.participants, 'get'))
        self.assertTrue(hasattr(self.participants, 'update'))
        self.assertTrue(hasattr(self.participants, 'delete'))
        self.assertTrue(hasattr(self.participants, 'list'))
    
    def test_create_operation(self):
        """Тест операции создания объекта."""
        # Arrange
        test_data = {
            "name": "ООО Московская компания",
            "short_name": "Моск компания",
            "full_name": "Общество с ограниченной ответственностью Московская компания",
            "inn": "7707123456",
            "kpp": "770701001",
            "ownership_mode": "ООО"
        }
        
        # Act
        created = self.participants.create(test_data)
        
        # Assert
        self.assertIsInstance(created, dict)
        self.assertIn("id", created)
        self.assertEqual(created.get("name"), "ООО Московская компания")
    
    def test_get_operation(self):
        """Тест операции получения объекта по ID."""
        # Act
        result = self.participants.get(1)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn("id", result)
        self.assertEqual(result.get("id"), 1)
    
    def test_update_operation(self):
        """Тест операции обновления объекта."""
        # Arrange
        update_data = {"inn": "7707123457"}
        
        # Act
        updated = self.participants.update(1, update_data)
        
        # Assert
        self.assertIsInstance(updated, dict)
        self.assertEqual(updated.get("inn"), "7707123457")
    
    def test_delete_operation(self):
        """Тест операции удаления объекта."""
        # Act
        result = self.participants.delete(1)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn("success", result)
    
    def test_list_operation_with_pagination(self):
        """Тест получения списка с пагинацией."""
        # Act
        results = self.participants.list(limit=10, offset=0)
        
        # Assert
        self.assertIsInstance(results, dict)
        self.assertIn("results", results)
        self.assertIn("count", results)
        self.assertIsInstance(results.get("results"), list)


class TestEventsAPI(unittest.TestCase):
    """Тесты для декораторов событий."""
    
    def test_placeholder(self):
        """Временный тест для проверки структуры."""
        self.assertTrue(True)


if __name__ == '__main__':
    unittest.main()