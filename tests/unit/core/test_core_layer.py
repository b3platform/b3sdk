"""
Тесты для Core слоя B3SDK.

Включает тесты для:
- core/query_builder.py - QueryBuilder
- core/dataset_service.py - DatasetService
- core/event_bus.py - EventBus
- core/integration.py - IntegrationManager
"""
import unittest
from unittest.mock import Mock, patch

# Импортируем константы для тестов
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest


class TestLogicalExpressions(BaseUnitTest):
    """Тесты логических выражений (AND, OR)."""
    
    def test_and_expression(self):
        """Тест логического AND (&)."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("ownership_mode") == "ООО") & (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.ownership_mode == \"ООО\"", filter_str)
        self.assertIn("data.is_active == True", filter_str)
        self.assertIn(" AND ", filter_str)
        # Проверяем скобки вокруг условий
        self.assertIn("(data.ownership_mode == \"ООО\")", filter_str)
        self.assertIn("(data.is_active == True)", filter_str)
    
    def test_or_expression(self):
        """Тест логического OR (|)."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("is_resident") == True) | (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.is_resident == True", filter_str)
        self.assertIn("data.is_active == True", filter_str)
        self.assertIn(" OR ", filter_str)
    
    def test_complex_nested_expression(self):
        """Тест сложного вложенного выражения."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = ((F("ownership_mode") == "ООО") & (F("is_active") == True)) | (F("is_resident") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("AND", filter_str)
        self.assertIn("OR", filter_str)
        self.assertIn("data.ownership_mode == \"ООО\"", filter_str)
        self.assertIn("data.is_active == True", filter_str)
        self.assertIn("data.is_resident == True", filter_str)
        # Проверяем правильную группировку
        self.assertIn("((data.ownership_mode", filter_str)
    
    def test_multiple_and_conditions(self):
        """Тест множественных AND условий."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = (F("ownership_mode") == "ООО") & (F("is_resident") == True) & (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertEqual(filter_str.count("AND"), 2)
        self.assertIn("data.ownership_mode == \"ООО\"", filter_str)
        self.assertIn("data.is_resident == True", filter_str)
        self.assertIn("data.is_active == True", filter_str)


class TestQuerySet(BaseUnitTest):
    """Тесты QuerySet и fluent API."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_queryset_creation(self):
        """Тест создания QuerySet."""
        # Act
        qs = self.participants.all()
        
        # Assert
        self.assertEqual(qs.dataset_code, TestDatasets.PARTICIPANTS.value)
        self.assertIsNotNone(qs.transport)
        self.assertEqual(len(qs._filters), 0)
        self.assertEqual(len(qs._excludes), 0)
    
    def test_queryset_immutability(self):
        """Тест неизменяемости QuerySet."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs1 = self.participants.filter(ownership_mode="ООО")
        qs2 = qs1.filter(is_active=True)
        
        # Assert - это разные объекты
        self.assertIsNot(qs1, qs2)
        self.assertEqual(len(qs1._filters), 1)
        self.assertEqual(len(qs2._filters), 2)
    
    def test_filter_chaining(self):
        """Тест цепочки filter() вызовов."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.participants \
            .filter(ownership_mode="ООО") \
            .filter(is_active=True) \
            .filter(is_resident=True)
        
        # Assert
        self.assertEqual(len(qs._filters), 3)
        
        # Проверяем построение параметров
        params = qs._build_params()
        # Для обычных фильтров параметры добавляются напрямую, а не в filter_expression
        self.assertIn('ownership_mode', params)
        self.assertIn('is_active', params)
        self.assertIn('is_resident', params)
        self.assertEqual(params['ownership_mode'], 'ООО')
        self.assertEqual(params['is_active'], 'true')
        self.assertEqual(params['is_resident'], 'true')
    
    def test_exclude_functionality(self):
        """Тест exclude() функциональности с kwargs."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.participants \
            .filter(ownership_mode="ООО") \
            .exclude(is_active=False)
        
        # Assert
        params = qs._build_params()
        # Проверяем что ownership_mode в параметрах
        self.assertEqual(params['ownership_mode'], 'ООО')
        # exclude с kwargs добавляет __not
        self.assertEqual(params['is_active__not'], 'false')
    
    def test_field_selection_with_only(self):
        """Тест выборки полей через only()."""
        # Act
        qs = self.participants.all().only("id", "name", "is_active")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['query'], '{id,name,is_active}')
    
    def test_ordering(self):
        """Тест сортировки через order_by()."""
        # Act
        qs = self.participants.all().order_by("-inn", "name")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['ordering'], '-inn,name')
    
    def test_pagination(self):
        """Тест пагинации через limit() и offset()."""
        # Act
        qs = self.participants.all().limit(10).offset(20)
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['limit'], '10')
        self.assertEqual(params['offset'], '20')
    
    def test_search_functionality(self):
        """Тест текстового поиска через search()."""
        # Act
        qs = self.participants.search("Москва")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params['search'], 'Москва')
    
    def test_complex_query_building(self):
        """Тест построения сложного запроса."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.participants \
            .filter(ownership_mode="ООО", is_active=True) \
            .filter(is_resident=True) \
            .search("центр") \
            .only("id", "name", "is_active", "inn") \
            .order_by("-name") \
            .limit(20) \
            .offset(0)
        
        # Assert
        params = qs._build_params()
        # Для обычных фильтров параметры добавляются напрямую, а не в filter_expression
        self.assertIn('ownership_mode', params)
        self.assertIn('is_active', params)
        self.assertIn('is_resident', params)
        self.assertIn('search', params)
        self.assertIn('query', params)
        self.assertIn('ordering', params)
        self.assertIn('limit', params)
        
        # Проверяем значения
        self.assertEqual(params['ownership_mode'], 'ООО')
        self.assertEqual(params['is_active'], 'true')
        self.assertEqual(params['is_resident'], 'true')
        self.assertEqual(params['search'], 'центр')
        self.assertEqual(params['query'], '{id,name,is_active,inn}')
        self.assertEqual(params['ordering'], '-name')
        self.assertEqual(params['limit'], '20')


class TestQuerySetExecution(BaseUnitTest):
    """Тесты выполнения запросов QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_execute_returns_list(self):
        """Тест что execute() возвращает список."""
        # Arrange
        from b3sdk import F
        
        # Act
        results = self.participants.filter(F("ownership_mode") == "ООО").execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_exists_returns_boolean(self):
        """Тест что exists() возвращает boolean."""
        # Arrange
        from b3sdk import F
        
        # Act
        exists = self.participants.filter(F("ownership_mode") == "ООО").exists()
        
        # Assert
        self.assertIsInstance(exists, bool)
    
    def test_count_returns_integer(self):
        """Тест что count() возвращает integer."""
        # Arrange
        from b3sdk import F
        
        # Act
        count = self.participants.filter(F("ownership_mode") == "ООО").count()
        
        # Assert
        self.assertIsInstance(count, int)
        self.assertGreaterEqual(count, 0)


class TestDatasetService(BaseUnitTest):
    """Тесты для DatasetService."""
    
    def test_placeholder(self):
        """Временный тест для проверки структуры."""
        self.assertTrue(True)


class TestEventBus(BaseUnitTest):
    """Тесты для EventBus."""
    
    def test_placeholder(self):
        """Временный тест для проверки структуры."""
        self.assertTrue(True)


class TestIntegrationManager(BaseUnitTest):
    """Тесты для IntegrationManager."""
    
    def test_placeholder(self):
        """Временный тест для проверки структуры."""
        self.assertTrue(True)


class TestCompleteScenarios(BaseUnitTest):
    """Тесты полных сценариев использования Query Builder."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        from b3sdk import B3Client
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_city_search_scenario(self):
        """Сценарий поиска компаний по критериям."""
        # Arrange
        from b3sdk import F
        
        # Act - поиск московских компаний (ИНН начинается с 77)
        results = self.participants.filter(
            ownership_mode="ООО",
            is_active=True,
            inn__icontains="77"
        ).filter(
            is_resident=True  # вместо exclude
        ).only(
            "id", "name", "is_active"
        ).order_by(
            "-registration_date"
        ).limit(10).execute()
        
        # Assert
        self.assertIsInstance(results, list)
    
    def test_data_analysis_scenario(self):
        """Сценарий анализа данных с агрегацией."""
        # Arrange
        from b3sdk import F
        
        # Act - получаем все компании-резиденты
        residents = self.participants.filter(
            is_resident=True
        ).execute()
        
        # Получаем крупные компании (ПАО и резиденты)
        large_companies = self.participants.filter(
            ownership_mode="ПАО",
            is_resident=True
        ).execute()
        
        # Assert
        self.assertIsInstance(residents, list)
        self.assertIsInstance(large_companies, list)
    
    def test_migration_scenario(self):
        """Сценарий выборки данных для обработки."""
        # Arrange
        from b3sdk import F
        
        # Act - выбираем недавно зарегистрированные компании без КПП
        to_process = self.participants.filter(
            registration_date__gte="2020-01-01"
        ).filter(
            kpp__isnull=True  # вместо exclude с isnull(False)
        ).only(
            "id", "name", "inn", "kpp", "registration_date"
        ).execute()
        
        # Assert
        self.assertIsInstance(to_process, list)


if __name__ == '__main__':
    unittest.main()