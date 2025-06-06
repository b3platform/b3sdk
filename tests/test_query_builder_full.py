#!/usr/bin/env python3
"""
Полные тесты Query Builder с F() объектами.

Проверяет все аспекты Query Builder:
- F() объекты и операторы
- Логические выражения (AND, OR)
- QuerySet и fluent API
- Интеграция с DatasetRepository
- Генерация filter expressions
- Обработка ошибок
"""
import unittest
import sys
from pathlib import Path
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


class TestLogicalExpressions(unittest.TestCase):
    """Тесты логических выражений (AND, OR)."""
    
    def test_and_expression(self):
        """Тест логического AND (&)."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("type") == "city") & (F("population") > 1000000)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.type == \"city\"", filter_str)
        self.assertIn("data.population > 1000000", filter_str)
        self.assertIn(" AND ", filter_str)
        # Проверяем скобки вокруг условий
        self.assertIn("(data.type == \"city\")", filter_str)
        self.assertIn("(data.population > 1000000)", filter_str)
    
    def test_or_expression(self):
        """Тест логического OR (|)."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("is_capital") == True) | (F("population") > 5000000)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.is_capital == True", filter_str)
        self.assertIn("data.population > 5000000", filter_str)
        self.assertIn(" OR ", filter_str)
    
    def test_complex_nested_expression(self):
        """Тест сложного вложенного выражения."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = ((F("type") == "city") & (F("population") > 500000)) | (F("is_capital") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("AND", filter_str)
        self.assertIn("OR", filter_str)
        self.assertIn("data.type == \"city\"", filter_str)
        self.assertIn("data.population > 500000", filter_str)
        self.assertIn("data.is_capital == True", filter_str)
        # Проверяем правильную группировку
        self.assertIn("((data.type", filter_str)
    
    def test_multiple_and_conditions(self):
        """Тест множественных AND условий."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("type") == "city") & (F("status") == "active") & (F("population") > 100000)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertEqual(filter_str.count("AND"), 2)
        self.assertIn("data.type == \"city\"", filter_str)
        self.assertIn("data.status == \"active\"", filter_str)
        self.assertIn("data.population > 100000", filter_str)


class TestQuerySet(unittest.TestCase):
    """Тесты QuerySet и fluent API."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_queryset_creation(self):
        """Тест создания QuerySet."""
        # Act
        qs = self.territories.all()
        
        # Assert
        self.assertEqual(qs.dataset_code, "territories")
        self.assertIsNotNone(qs.transport)
        self.assertEqual(len(qs._filters), 0)
        self.assertEqual(len(qs._excludes), 0)
    
    def test_queryset_immutability(self):
        """Тест неизменяемости QuerySet."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs1 = self.territories.filter(F("type") == "city")
        qs2 = qs1.filter(F("population") > 1000000)
        
        # Assert - это разные объекты
        self.assertIsNot(qs1, qs2)
        self.assertEqual(len(qs1._filters), 1)
        self.assertEqual(len(qs2._filters), 2)
    
    def test_filter_chaining(self):
        """Тест цепочки filter() вызовов."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.territories \
            .filter(F("type") == "city") \
            .filter(F("population") > 1000000) \
            .filter(F("status") == "active")
        
        # Assert
        self.assertEqual(len(qs._filters), 3)
        
        # Проверяем построение параметров
        params = qs._build_params()
        self.assertIn('filter_expression', params)
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('data.population > 1000000', filter_expr)
        self.assertIn('data.status == "active"', filter_expr)
    
    def test_exclude_functionality(self):
        """Тест exclude() функциональности."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.territories \
            .filter(F("type") == "city") \
            .exclude(F("is_deleted") == True)
        
        # Assert
        params = qs._build_params()
        filter_expr = params['filter_expression']
        self.assertIn('data.type == "city"', filter_expr)
        self.assertIn('NOT (data.is_deleted == True)', filter_expr)
    
    def test_field_selection_with_only(self):
        """Тест выборки полей через only()."""
        # Act
        qs = self.territories.all().only("id", "name", "population")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['query'], '{id,name,population}')
    
    def test_ordering(self):
        """Тест сортировки через order_by()."""
        # Act
        qs = self.territories.all().order_by("-population", "name")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['ordering'], '-population,name')
    
    def test_pagination(self):
        """Тест пагинации через limit() и offset()."""
        # Act
        qs = self.territories.all().limit(10).offset(20)
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['limit'], '10')
        self.assertEqual(params['offset'], '20')
    
    def test_search_functionality(self):
        """Тест текстового поиска через search()."""
        # Act
        qs = self.territories.search("Москва")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['search'], 'Москва')
    
    def test_complex_query_building(self):
        """Тест построения сложного запроса."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.territories \
            .filter((F("type") == "city") & (F("population") > 500000)) \
            .exclude(F("is_deleted") == True) \
            .search("центр") \
            .only("id", "name", "population", "type") \
            .order_by("-population") \
            .limit(20) \
            .offset(0)
        
        # Assert
        params = qs._build_params()
        self.assertIn('filter_expression', params)
        self.assertIn('search', params)
        self.assertIn('query', params)
        self.assertIn('ordering', params)
        self.assertIn('limit', params)
        
        # Проверяем значения
        self.assertEqual(params['search'], 'центр')
        self.assertEqual(params['query'], '{id,name,population,type}')
        self.assertEqual(params['ordering'], '-population')
        self.assertEqual(params['limit'], '20')


class TestQuerySetExecution(unittest.TestCase):
    """Тесты выполнения запросов QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_execute_returns_list(self):
        """Тест что execute() возвращает список."""
        # Arrange
        from b3sdk import F
        
        # Act
        results = self.territories.filter(F("type") == "city").execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_exists_returns_boolean(self):
        """Тест что exists() возвращает boolean."""
        # Arrange
        from b3sdk import F
        
        # Act
        exists = self.territories.filter(F("type") == "city").exists()
        
        # Assert
        self.assertIsInstance(exists, bool)
    
    def test_count_returns_integer(self):
        """Тест что count() возвращает integer."""
        # Arrange
        from b3sdk import F
        
        # Act
        count = self.territories.filter(F("type") == "city").count()
        
        # Assert
        self.assertIsInstance(count, int)
        self.assertGreaterEqual(count, 0)


class TestBackwardCompatibility(unittest.TestCase):
    """Тесты обратной совместимости."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_filter_with_kwargs(self):
        """Тест filter() с kwargs (старый стиль)."""
        # Act
        qs = self.territories.filter(type="city", status="active")
        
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
        qs = self.territories \
            .filter(type="city") \
            .filter(F("population") > 100000)
        
        # Assert
        self.assertEqual(len(qs._filters), 2)
    
    def test_simple_filter_method_still_exists(self):
        """Тест что simple_filter() все еще существует."""
        # Assert
        self.assertTrue(hasattr(self.territories, 'simple_filter'))
        
        # Act - старый метод должен работать
        results = self.territories.simple_filter(type="city")
        
        # Assert
        self.assertIsInstance(results, list)


class TestCompleteScenarios(unittest.TestCase):
    """Тесты полных сценариев использования Query Builder."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.territories = self.client.dataset("territories")
    
    def test_city_search_scenario(self):
        """Сценарий поиска городов по критериям."""
        # Arrange
        from b3sdk import F
        
        # Act - поиск крупных городов в центральном регионе
        results = self.territories.filter(
            (F("type") == "city") &
            (F("population") > 500000) &
            (F("attrs_vals.federal_district") == "ЦФО")
        ).exclude(
            F("is_deleted") == True
        ).only(
            "id", "name", "population"
        ).order_by(
            "-population"
        ).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_data_analysis_scenario(self):
        """Сценарий анализа данных с агрегацией."""
        # Arrange
        from b3sdk import F
        
        # Act - получаем все столицы
        capitals = self.territories.filter(
            F("attrs_vals.is_capital") == True
        ).execute()
        
        # Получаем города-миллионники
        big_cities = self.territories.filter(
            (F("type") == "city") & (F("population") >= 1000000)
        ).execute()
        
        # Assert
        self.assertIsInstance(capitals, list)
        self.assertIsInstance(big_cities, list)
    
    def test_migration_scenario(self):
        """Сценарий миграции данных с фильтрацией."""
        # Arrange
        from b3sdk import F
        
        # Act - выбираем данные для миграции
        to_migrate = self.territories.filter(
            F("attrs_vals.needs_migration") == True
        ).exclude(
            F("attrs_vals.migration_completed") == True
        ).only(
            "id", "name", "attrs_vals"
        ).execute()
        
        # Assert
        self.assertIsInstance(to_migrate, list)


if __name__ == '__main__':
    unittest.main(verbosity=2)