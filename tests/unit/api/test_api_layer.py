"""
Тесты для API слоя B3SDK.

Включает тесты для:
- api/datasets.py - DatasetRepository
- api/events.py - Декораторы событий
- api/query.py - F() объекты и query API
"""
import unittest
from unittest.mock import Mock, patch

# Импортируем константы и базовый класс
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует F() объекты и field expressions для Django-style фильтрации",
    covers=["b3sdk.core.field.F"],
    depends_on=[
        "b3sdk.core.field.F",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении API F() объектов или добавлении новых операторов сравнения",
        "when_to_delete": "Если F() объекты заменены другой реализацией query expressions",
        "when_to_add": "При добавлении новых Django-style lookups или операторов фильтрации"
    }
)
class TestFieldExpressions(BaseUnitTest):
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
        gt_expr = F("registration_date") > "2020-01-01"
        self.assertEqual(gt_expr.to_filter_expression(), 'data.registration_date > 2020-01-01')
        
        # Больше или равно
        gte_expr = F("registration_date") >= "2020-01-01"
        self.assertEqual(gte_expr.to_filter_expression(), 'data.registration_date >= 2020-01-01')
        
        # Меньше
        lt_expr = F("registration_date") < "2020-01-01"
        self.assertEqual(lt_expr.to_filter_expression(), 'data.registration_date < 2020-01-01')
        
        # Меньше или равно
        lte_expr = F("registration_date") <= "2020-01-01"
        self.assertEqual(lte_expr.to_filter_expression(), 'data.registration_date <= 2020-01-01')
        
        # Не равно
        ne_expr = F("ownership_mode") != "ООО"
        self.assertEqual(ne_expr.to_filter_expression(), 'data.ownership_mode != "ООО"')
    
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
        contains_expr = F("regions").contains(["77"])
        self.assertEqual(
            contains_expr.to_filter_expression(),
            'data.regions.contains(["77"])'
        )
        
        # in_ - оператор IN
        in_expr = F("ownership_mode").in_(["ООО", "ПАО"])
        self.assertEqual(
            in_expr.to_filter_expression(),
            'data.ownership_mode in ["ООО", "ПАО"]'
        )
        
        # isnull - проверка на NULL
        null_expr = F("kpp").isnull()
        self.assertEqual(
            null_expr.to_filter_expression(),
            "data.kpp is null"
        )
    
    def test_nested_json_field_access(self):
        """Тест доступа к вложенным JSON полям."""
        # Arrange
        from b3sdk import F
        
        # Act
        expr = F("legal_address.postal_code") == "125009"
        
        # Assert
        self.assertEqual(
            expr.to_filter_expression(),
            'data.legal_address.postal_code == "125009"'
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


@test_context(
    purpose="Тестирует обратную совместимость смешивания kwargs и F() фильтров",
    covers=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository"
    ],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.core.field.F",
        "b3sdk.api.datasets.DatasetRepository",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building"],
    ai_hints={
        "when_to_modify": "При изменении логики смешивания kwargs и F() фильтров",
        "when_to_delete": "Если поддержка kwargs фильтров удалена из API",
        "when_to_add": "При добавлении новых стилей фильтрации или изменении API совместимости"
    }
)
class TestBackwardCompatibility(BaseUnitTest):
    """Тесты обратной совместимости."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()  # Вызываем базовую настройку моков
        
        import os
        from b3sdk import B3Client
        
        # Включаем mock транспорт для тестов
        os.environ['B3SDK_USE_MOCK_TRANSPORT'] = 'true'
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_filter_with_kwargs(self):
        """Тест filter() с kwargs (старый стиль)."""
        # Act
        qs = self.participants.filter(ownership_mode="ООО", is_active=True)
        
        # Assert
        self.assertEqual(len(qs._filters), 2)
        params = qs._build_params()
        # При использовании kwargs, параметры добавляются напрямую
        self.assertIn('ownership_mode', params)
        self.assertIn('is_active', params)
        self.assertEqual(params['ownership_mode'], 'ООО')
        self.assertEqual(params['is_active'], 'true')
    
    def test_mixed_style_filters(self):
        """Тест смешивания старого и нового стиля."""
        # Arrange
        from b3sdk import F
        
        # Act
        qs = self.participants \
            .filter(ownership_mode="ООО") \
            .filter(F("registration_date") > "2020-01-01")
        
        # Assert
        self.assertEqual(len(qs._filters), 2)
    
    def test_simple_filter_method_still_exists(self):
        """Тест что simple_filter() все еще существует."""
        # Assert
        self.assertTrue(hasattr(self.participants, 'simple_filter'))
        
        # Act - старый метод должен работать
        results = self.participants.simple_filter(ownership_mode="ООО")
        
        # Assert
        self.assertIsInstance(results, list)


@test_context(
    purpose="Тестирует CRUD операции DatasetRepository API",
    covers=["b3sdk.api.datasets.DatasetRepository"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.api.datasets.DatasetRepository",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "crud"],
    ai_hints={
        "when_to_modify": "При изменении CRUD операций DatasetRepository или добавлении новых методов",
        "when_to_delete": "Если DatasetRepository заменен другой реализацией",
        "when_to_add": "При добавлении новых операций с датасетами или изменении API"
    }
)
class TestDatasetAPI(BaseUnitTest):
    """Тесты для DatasetRepository API."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()  # Вызываем базовую настройку моков
        
        import os
        from b3sdk import B3Client
        
        # Включаем mock транспорт для тестов
        os.environ['B3SDK_USE_MOCK_TRANSPORT'] = 'true'
        
        self.client = B3Client("https://api.test.com", "test_token")
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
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
        # Метод delete ничего не возвращает (void)
        self.assertIsNone(result)
    
    def test_list_operation_with_pagination(self):
        """Тест получения списка с пагинацией."""
        # Act
        results = self.participants.list(page=1, limit=10)
        
        # Assert
        self.assertIsInstance(results, dict)
        # В mock транспорте данные возвращаются как есть
        self.assertIsInstance(results, (dict, list))
        if isinstance(results, dict):
            # Проверяем что есть данные
            self.assertTrue(len(results) > 0 or 'data' in results or 'results' in results)


@test_context(
    purpose="Тестирует декораторы событий API (placeholder)",
    covers=["b3sdk.api.events"],
    depends_on=[
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "events"],
    ai_hints={
        "when_to_modify": "При реализации декораторов событий и EventBus",
        "when_to_delete": "Если событийная модель не будет реализована",
        "when_to_add": "При добавлении конкретных тестов для @on_create, @on_update декораторов"
    }
)
class TestEventsAPI(BaseUnitTest):
    """Тесты для декораторов событий."""
    
    def test_placeholder(self):
        """Временный тест для проверки структуры."""
        self.assertTrue(True)


if __name__ == '__main__':
    unittest.main()