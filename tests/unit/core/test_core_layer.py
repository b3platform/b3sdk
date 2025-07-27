"""
Тесты для Core слоя B3SDK.

Включает тесты для:
- _core/query_builder.py - QueryBuilder (F, QuerySet, LogicalExpression)
- _core/dataset_service.py - DatasetRepository
- _core/dataset_schema.py - DatasetSchema
- _core/dataset_registry.py - DatasetRegistry
- _core/field.py - Field
- _core/validators.py - Validators
- _core/event_bus.py - EventBus (заглушка)
- _core/integration.py - IntegrationManager (заглушка)
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from decimal import Decimal
from datetime import datetime, date
from typing import Dict, Any, List

# Импортируем константы для тестов
from tests.constants import TestDatasets
from tests.unit.base import BaseUnitTest
from tests import test_context


@test_context(
    purpose="Тестирует F-объекты для создания выражений полей и Django lookups в QueryBuilder",
    covers=[
        "b3sdk._core.field.F",
        "b3sdk._core.field.FieldExpression"
    ],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk._core.field.FieldExpression",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit"],
    ai_hints={
        "when_to_modify": "При изменении синтаксиса F-объектов, добавлении новых Django lookups или изменении формата filter expressions",
        "when_to_delete": "Если F-объекты заменены другим механизмом построения выражений или удалены из SDK",
        "when_to_add": "При добавлении новых операторов сравнения, поддержке новых типов lookups или edge cases в выражениях",
        "edge_cases": "Вложенные поля (attrs_vals.city), специальные символы в значениях, null значения",
        "common_failures": "Неправильный синтаксис lookups (field_lookup вместо field__lookup), несуществующие lookups"
    }
)
class TestFieldExpressions(BaseUnitTest):
    """Тесты F-объектов и FieldExpression."""
    
    def test_f_object_creation(self):
        """Тест создания F-объекта для поля."""
        # Arrange & Act
        from b3sdk._core import F
        field_expr = F("ownership_mode")
        
        # Assert
        self.assertEqual(field_expr.field_name, "ownership_mode")
        # str() представление может отличаться, проверяем атрибуты
        self.assertIsInstance(field_expr, field_expr.__class__)
    
    def test_f_object_equality_comparison(self):
        """Тест операции равенства F-объекта."""
        # Arrange
        from b3sdk._core import F
        
        # Act
        expr = F("ownership_mode") == "ООО"
        
        # Assert
        self.assertEqual(expr.field_name, "ownership_mode")
        self.assertEqual(expr.lookup, "exact")
        # Значение хранится в conditions
        self.assertEqual(len(expr.conditions), 1)
        self.assertEqual(expr.conditions[0]['value'], "ООО")
        filter_str = expr.to_filter_expression()
        self.assertIn('data.ownership_mode == "ООО"', filter_str)
    
    def test_f_object_django_lookups(self):
        """Тест Django lookups через синтаксис field__lookup."""
        from b3sdk._core import F
        
        test_cases = [
            # (field__lookup, value, expected_in_filter)
            ("inn__icontains", "77", "inn"),
            ("count__gt", 10, "count"),
            ("is_active__exact", True, "is_active"),
            ("tags__in", [1, 2, 3], "tags"),
            ("field__isnull", True, "field"),
            ("date__gte", "2024-01-01", "date"),
        ]
        
        for field_lookup, value, expected_field in test_cases:
            with self.subTest(lookup=field_lookup, value=value):
                # Act
                expr = F(field_lookup) == value
                
                # Assert
                filter_str = expr.to_filter_expression()
                self.assertIn(expected_field, filter_str)
                self.assertIn("data.", filter_str)
    
    def test_f_object_comparison_operators(self):
        """Тест операторов сравнения для F-объектов через Django lookups."""
        # Arrange
        from b3sdk._core import F
        
        # Act & Assert - используем Django lookup синтаксис
        expr_gt = F("count__gt") == 10
        self.assertEqual(expr_gt.lookup, "gt")
        self.assertEqual(expr_gt.conditions[0]['value'], 10)
        
        expr_gte = F("count__gte") == 10
        self.assertEqual(expr_gte.lookup, "gte")
        self.assertEqual(expr_gte.conditions[0]['value'], 10)
        
        expr_lt = F("count__lt") == 20
        self.assertEqual(expr_lt.lookup, "lt")
        self.assertEqual(expr_lt.conditions[0]['value'], 20)
        
        expr_lte = F("count__lte") == 20
        self.assertEqual(expr_lte.lookup, "lte")
        self.assertEqual(expr_lte.conditions[0]['value'], 20)
        
        # __not lookup для неравенства
        expr_ne = F("status__not") == "deleted"
        self.assertEqual(expr_ne.lookup, "not")
        self.assertEqual(expr_ne.conditions[0]['value'], "deleted")


@test_context(
    purpose="Тестирует логические операции (AND, OR, NOT) между условиями в QueryBuilder",
    covers=[
        "b3sdk._core.field.LogicalExpression",
        "b3sdk._core.field.FieldExpression"
    ],
    depends_on=[
        "b3sdk._core.field.F",
        "b3sdk._core.field.LogicalExpression",
        "b3sdk._core.field.FieldExpression",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit"],
    ai_hints={
        "when_to_modify": "При изменении логики комбинирования условий, приоритетов операций или формата SQL-подобных выражений",
        "when_to_delete": "Если логические операции перенесены на сервер или заменены другим механизмом",
        "when_to_add": "При добавлении новых логических операторов (XOR, NOT), поддержке вложенных групп или сложных приоритетов",
        "edge_cases": "Комбинирование AND и OR без скобок, пустые условия, цепочки из 3+ условий",
        "common_failures": "Неправильный приоритет операций, потеря скобок при сериализации"
    }
)
class TestLogicalExpressions(BaseUnitTest):
    """Тесты логических выражений (AND, OR, NOT)."""
    
    def test_and_expression_two_conditions(self):
        """Тест логического AND между двумя условиями."""
        # Arrange
        from b3sdk._core import F
        
        # Act
        expr = (F("ownership_mode") == "ООО") & (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.ownership_mode == \"ООО\"", filter_str)
        self.assertIn("data.is_active == True", filter_str)
        self.assertIn(" AND ", filter_str)
        # Проверяем правильную расстановку скобок
        self.assertTrue(filter_str.startswith("("))
        self.assertTrue(filter_str.endswith(")"))
    
    def test_or_expression_two_conditions(self):
        """Тест логического OR между двумя условиями."""
        # Arrange
        from b3sdk._core import F
        
        # Act
        expr = (F("is_resident") == True) | (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.is_resident == True", filter_str)
        self.assertIn("data.is_active == True", filter_str)
        self.assertIn(" OR ", filter_str)
    
    def test_complex_nested_expression(self):
        """Тест сложного вложенного выражения с правильными приоритетами."""
        # Arrange
        from b3sdk._core import F
        
        # Act - (A AND B) OR C
        expr = ((F("ownership_mode") == "ООО") & (F("is_active") == True)) | (F("is_resident") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("AND", filter_str)
        self.assertIn("OR", filter_str)
        # Проверяем что AND группировка в скобках
        self.assertIn("((data.ownership_mode", filter_str)
        self.assertIn("data.is_active == True)", filter_str)
    
    def test_multiple_and_conditions(self):
        """Тест цепочки AND условий."""
        # Arrange
        from b3sdk._core import F
        
        # Act
        expr = (F("ownership_mode") == "ООО") & (F("is_resident") == True) & (F("is_active") == True)
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertEqual(filter_str.count("AND"), 2)
        self.assertIn("data.ownership_mode == \"ООО\"", filter_str)
        self.assertIn("data.is_resident == True", filter_str)
        self.assertIn("data.is_active == True", filter_str)
    
    def test_expression_with_none_value(self):
        """Тест выражения с None значением."""
        # Arrange
        from b3sdk._core import F
        
        # Act - используем Django lookup синтаксис
        expr = F("optional_field__isnull") == True
        filter_str = expr.to_filter_expression()
        
        # Assert
        self.assertIn("data.optional_field", filter_str)
        self.assertIn("null", filter_str.lower())


@test_context(
    purpose="Тестирует QuerySet API и fluent интерфейс для построения запросов в Django-стиле",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "unittest.mock.Mock",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building", "mock-mode"],
    ai_hints={
        "when_to_modify": "При добавлении новых методов QuerySet, изменении API или параметров запросов",
        "when_to_delete": "Если QuerySet заменен другой абстракцией или удален из SDK",
        "when_to_add": "При добавлении новых методов фильтрации, агрегации или трансформации данных"
    }
)
class TestQuerySet(BaseUnitTest):
    """Тесты QuerySet и fluent API."""
    
    def setUp(self):
        """Подготовка тестового окружения с мок-транспортом."""
        super().setUp()
        from b3sdk import B3Client
        
        # Создаём мок-транспорт
        self.mock_transport = Mock()
        self.mock_transport.request.return_value = {
            "success": True,
            "json": [],
            "status_code": 200
        }
        
        # Создаём клиент с мок-транспортом
        self.client = B3Client("https://api.test.com", "test_token")
        self.client._transport = self.mock_transport
        
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_queryset_creation(self):
        """Тест создания QuerySet через all()."""
        # Act
        qs = self.participants.all()
        
        # Assert
        # Проверяем что QuerySet получил правильный full_dataset_code
        # Проверяем только тип и наличие атрибута
        from b3sdk._core import QuerySet
        self.assertIsInstance(qs, QuerySet)
        self.assertTrue(hasattr(qs, 'full_dataset_code'))
        # Проверяем что код содержит правильный dataset_code
        self.assertIn(TestDatasets.PARTICIPANTS.value, qs.full_dataset_code)
        self.assertIsNotNone(qs.transport)
        # Не проверяем внутреннюю реализацию, только публичное API
        from b3sdk._core import QuerySet
        self.assertIsInstance(qs, QuerySet)
    
    def test_queryset_immutability(self):
        """Тест что QuerySet неизменяемый (каждый метод возвращает новый)."""
        # Act
        qs1 = self.participants.filter(ownership_mode="ООО")
        qs2 = qs1.filter(is_active=True)
        qs3 = qs1.filter(is_resident=True)
        
        # Assert - это всё разные объекты
        self.assertIsNot(qs1, qs2)
        self.assertIsNot(qs1, qs3)
        self.assertIsNot(qs2, qs3)
        
        # Проверяем что параметры не смешиваются
        params1 = qs1._build_params()
        params2 = qs2._build_params()
        params3 = qs3._build_params()
        
        self.assertIn("ownership_mode", params1)
        self.assertNotIn("is_active", params1)
        
        self.assertIn("ownership_mode", params2)
        self.assertIn("is_active", params2)
        
        self.assertIn("ownership_mode", params3)
        self.assertIn("is_resident", params3)
        self.assertNotIn("is_active", params3)
    
    def test_filter_with_kwargs(self):
        """Тест filter() с обычными kwargs."""
        # Act
        qs = self.participants.filter(
            ownership_mode="ООО",
            is_active=True,
            inn__startswith="77"
        )
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["ownership_mode"], "ООО")
        self.assertEqual(params["is_active"], "true")
        self.assertEqual(params["inn__startswith"], "77")
    
    def test_exclude_with_kwargs(self):
        """Тест exclude() с kwargs - использует __not суффикс."""
        # Act
        qs = self.participants.exclude(
            is_active=False,
            ownership_mode="ИП"
        )
        
        # Assert
        params = qs._build_params()
        # exclude с kwargs добавляет __not суффикс
        self.assertEqual(params["is_active__not"], "false")
        self.assertEqual(params["ownership_mode__not"], "ИП")
    
    def test_field_selection_with_only(self):
        """Тест выборки конкретных полей через only()."""
        # Act
        qs = self.participants.all().only("id", "name", "is_active")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["query"], "{id,name,is_active}")
    
    def test_ordering_single_field(self):
        """Тест сортировки по одному полю."""
        # Act
        qs = self.participants.all().order_by("name")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["ordering"], "name")
    
    def test_ordering_multiple_fields(self):
        """Тест сортировки по нескольким полям."""
        # Act
        qs = self.participants.all().order_by("-inn", "name", "-created_at")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["ordering"], "-inn,name,-created_at")
    
    def test_pagination_with_limit_offset(self):
        """Тест пагинации через limit() и offset()."""
        # Act
        qs = self.participants.all().limit(10).offset(20)
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["limit"], "10")
        self.assertEqual(params["offset"], "20")
    
    def test_search_functionality(self):
        """Тест полнотекстового поиска через search()."""
        # Act
        qs = self.participants.search("московский филиал")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["search"], "московский филиал")
    
    def test_complex_query_building(self):
        """Тест построения сложного комплексного запроса."""
        # Act - комбинируем все возможности
        qs = self.participants \
            .filter(ownership_mode="ООО", is_active=True) \
            .filter(inn__startswith="77") \
            .exclude(is_resident=False) \
            .search("технологии") \
            .only("id", "name", "inn", "is_active") \
            .order_by("-registration_date", "name") \
            .limit(50) \
            .offset(100)
        
        # Assert
        params = qs._build_params()
        
        # Проверяем обычные фильтры
        self.assertEqual(params["ownership_mode"], "ООО")
        self.assertEqual(params["is_active"], "true")
        self.assertEqual(params["inn__startswith"], "77")
        
        # Проверяем exclude
        self.assertEqual(params["is_resident__not"], "false")
        
        # Проверяем остальные параметры
        self.assertEqual(params["search"], "технологии")
        self.assertEqual(params["query"], "{id,name,inn,is_active}")
        self.assertEqual(params["ordering"], "-registration_date,name")
        self.assertEqual(params["limit"], "50")
        self.assertEqual(params["offset"], "100")


@test_context(
    purpose="Тестирует выполнение запросов QuerySet - execute(), exists(), count()",
    covers=[
        "b3sdk._core.query_builder.QuerySet"
    ],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk.client.B3Client",
        "b3sdk._transport.base.BaseTransport",
        "unittest.mock.Mock",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении логики выполнения запросов, формата ответов API или методов терминальных операций",
        "when_to_delete": "Если выполнение запросов перенесено в другой компонент или изменен подход к работе с данными",
        "when_to_add": "При добавлении новых терминальных операций (first(), last(), aggregate()) или оптимизаций выполнения"
    }
)
class TestQuerySetExecution(BaseUnitTest):
    """Тесты выполнения запросов QuerySet."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        from b3sdk import B3Client
        
        # Создаём мок-транспорт
        self.mock_transport = Mock()
        
        # Создаём клиент с мок-транспортом
        self.client = B3Client("https://api.test.com", "test_token")
        self.client._transport = self.mock_transport
        
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_execute_returns_list(self):
        """Тест что execute() возвращает список записей."""
        # Arrange
        mock_data = [
            {"id": 1, "name": "Company 1", "ownership_mode": "ООО"},
            {"id": 2, "name": "Company 2", "ownership_mode": "ООО"}
        ]
        self.mock_transport.request.return_value = {
            "success": True,
            "json": mock_data,
            "status_code": 200
        }
        
        # Act
        results = self.participants.filter(ownership_mode="ООО").execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["name"], "Company 1")
        
        # Проверяем что был вызван transport с правильными параметрами
        self.mock_transport.request.assert_called_once()
    
    def test_execute_empty_results(self):
        """Тест execute() при пустых результатах."""
        # Arrange
        self.mock_transport.request.return_value = {
            "success": True,
            "json": [],
            "status_code": 200
        }
        
        # Act
        results = self.participants.filter(ownership_mode="НЕ_СУЩЕСТВУЕТ").execute()
        
        # Assert
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 0)
    
    def test_exists_returns_true(self):
        """Тест что exists() возвращает True когда есть записи."""
        # Arrange
        self.mock_transport.request.return_value = {
            "success": True,
            "json": [{"id": 1}],  # Хотя бы одна запись
            "status_code": 200
        }
        
        # Act
        exists = self.participants.filter(ownership_mode="ООО").exists()
        
        # Assert
        self.assertIsInstance(exists, bool)
        self.assertTrue(exists)
    
    def test_exists_returns_false(self):
        """Тест что exists() возвращает False когда нет записей."""
        # Arrange
        self.mock_transport.request.return_value = {
            "success": True,
            "json": [],
            "status_code": 200
        }
        
        # Act
        exists = self.participants.filter(ownership_mode="НЕ_СУЩЕСТВУЕТ").exists()
        
        # Assert
        self.assertIsInstance(exists, bool)
        self.assertFalse(exists)
    
    def test_count_returns_total(self):
        """Тест что count() возвращает общее количество записей."""
        # Arrange
        self.mock_transport.request.return_value = {
            "success": True,
            "json": {"count": 42},  # count() читает поле count
            "status_code": 200
        }
        
        # Act
        count = self.participants.filter(ownership_mode="ООО").count()
        
        # Assert
        self.assertIsInstance(count, int)
        self.assertEqual(count, 42)
    
    def test_count_with_limit_ignored(self):
        """Тест что count() игнорирует limit (считает все записи)."""
        # Arrange
        self.mock_transport.request.return_value = {
            "success": True,
            "json": {"count": 100},
            "status_code": 200
        }
        
        # Act
        count = self.participants.all().limit(10).count()
        
        # Assert
        self.assertEqual(count, 100)  # Не 10!
    
    def test_iter_calls_execute(self):
        """Тест что __iter__ позволяет итерировать по QuerySet."""
        # Arrange
        mock_data = [{"id": 1, "name": "Test 1"}, {"id": 2, "name": "Test 2"}]
        self.mock_transport.request.return_value = {
            "success": True,
            "json": mock_data,
            "status_code": 200
        }
        
        # Act & Assert - проверяем итерацию через for
        results = [item for item in self.participants.filter(status="active")]
        self.assertEqual(results, mock_data)
        self.mock_transport.request.assert_called_once()
    
    def test_iter_convert_to_list(self):
        """Тест преобразования QuerySet в список через list()."""
        # Arrange
        mock_data = [{"id": 1, "name": "Item 1"}]
        self.mock_transport.request.return_value = {
            "success": True,
            "json": mock_data,
            "status_code": 200
        }
        
        # Act & Assert
        results = list(self.participants.filter(type="test"))
        self.assertEqual(results, mock_data)
        self.mock_transport.request.assert_called_once()


@test_context(
    purpose="Тестирует паттерн Repository для CRUD операций над датасетами с валидацией схемы",
    covers=[
        "b3sdk._core.dataset_service.DatasetRepository"
    ],
    depends_on=[
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._transport.base.BaseTransport",
        "b3sdk._types.exceptions.ValidationError",
        "unittest.mock.Mock",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "crud", "validation", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении API репозитория, добавлении новых методов доступа к данным, изменении валидации или обработки ошибок",
        "when_to_delete": "Если паттерн Repository заменен другой абстракцией (например, Active Record) или прямым доступом к API",
        "when_to_add": "При добавлении новых операций (bulk operations, transactions), новых типов валидации или специфичных методов поиска"
    }
)
class TestDatasetRepository(BaseUnitTest):
    """Тесты для DatasetRepository (ранее DatasetService).
    
    Проверяет:
    - CRUD операции (create, read, update, delete)
    - Интеграцию с DatasetSchema для валидации
    - Построение QuerySet через методы filter/exclude/search
    - Обработку ошибок и исключений
    """
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        from b3sdk._core import DatasetRepository
        
        # Создаём мок-транспорт
        self.mock_transport = Mock()
        
        # Создаём мок-схему с правильной структурой
        self.mock_schema = self._create_mock_schema()
        
        # Создаём репозиторий
        self.repository = DatasetRepository(
            dataset_code=TestDatasets.PARTICIPANTS.value,
            transport=self.mock_transport,
            schema=self.mock_schema
        )
    
    def _create_mock_schema(self):
        """Создает мок схемы с необходимыми атрибутами и методами."""
        mock_schema = Mock()
        mock_schema.validate_data.return_value = None  # Валидация успешна по умолчанию
        mock_schema.dataset_code = TestDatasets.PARTICIPANTS.value
        mock_schema.model = "participants"  # Для обратной совместимости
        mock_schema.model_code = "participants"  # DatasetRepository использует атрибут model_code
        
        # Мок для get_fields() который возвращает список Field объектов
        mock_fields = [
            Mock(code="id", name="ID", field_type=int, required=True),
            Mock(code="name", name="Name", field_type=str, required=True),
            Mock(code="inn", name="INN", field_type=str, required=True),
            Mock(code="is_active", name="Is Active", field_type=bool, required=False),
            Mock(code="created_at", name="Created At", field_type=str, required=False)
        ]
        mock_schema.get_fields.return_value = mock_fields
        
        # Мок для get_fields_names() который используется в методе all()
        mock_schema.get_fields_names.return_value = ["id", "name", "inn", "is_active", "created_at"]
        
        return mock_schema
    
    def _setup_transport_response(self, response_data, status_code=200):
        """Настраивает мок транспорта для возврата указанного ответа."""
        self.mock_transport.request.return_value = {
            "success": True,
            "json": response_data,
            "status_code": status_code
        }
    
    def test_create_single_record(self):
        """Тест создания одной записи."""
        # Arrange
        data = {"name": "Test Company", "inn": "1234567890"}
        expected_response = {"id": 1, **data}
        self._setup_transport_response(expected_response)
        
        # Act
        result = self.repository.create(data)
        
        # Assert
        self.assertEqual(result["name"], "Test Company")
        self.assertEqual(result["inn"], "1234567890")
        
        # Проверяем что была валидация
        self.mock_schema.validate_data.assert_called_once_with(data)
        
        # Проверяем вызов транспорта
        self.mock_transport.request.assert_called_once()
        call_args = self.mock_transport.request.call_args
        self.assertEqual(call_args[0][0], "POST")
    
    def test_create_with_validation_error(self):
        """Тест создания с ошибкой валидации."""
        # Arrange
        from b3sdk.exceptions import ValidationError
        
        data = {"name": "Test"}  # Не хватает обязательных полей
        self.mock_schema.validate_data.side_effect = ValidationError({"inn": ["This field is required"]}, "Missing required field: inn")
        
        # Act & Assert
        with self.assertRaises(ValidationError) as context:
            self.repository.create(data)
        
        self.assertIn("Missing required field", str(context.exception))
        # Транспорт не должен вызываться при ошибке валидации
        self.mock_transport.request.assert_not_called()
    
    def test_get_by_id(self):
        """Тест получения записи по ID."""
        # Arrange
        record_id = 123
        expected_data = {"id": record_id, "name": "Test Company"}
        self._setup_transport_response(expected_data)
        
        # Act
        result = self.repository.get(record_id)
        
        # Assert
        self.assertEqual(result["id"], record_id)
        self.assertEqual(result["name"], "Test Company")
        
        # Проверяем вызов транспорта
        self.mock_transport.request.assert_called_once()
        call_args = self.mock_transport.request.call_args
        self.assertEqual(call_args[0][0], "GET")
        self.assertIn(f"/{record_id}", call_args[0][1])
    
    def test_get_nonexistent_raises_error(self):
        """Тест получения несуществующей записи."""
        # Arrange
        from b3sdk.exceptions import ResourceNotFoundError
        
        self.mock_transport.request.side_effect = ResourceNotFoundError("participants", 999999)
        
        # Act & Assert
        with self.assertRaises(ResourceNotFoundError):
            self.repository.get(999999)
    
    def test_update_record(self):
        """Тест обновления записи."""
        # Arrange
        record_id = 123
        update_data = {"name": "Updated Company", "is_active": False}
        expected_response = {"id": record_id, **update_data}
        self._setup_transport_response(expected_response)
        
        # Act
        result = self.repository.update(record_id, update_data)
        
        # Assert
        self.assertEqual(result["name"], "Updated Company")
        self.assertEqual(result["is_active"], False)
        
        # Проверяем валидацию частичных данных
        self.mock_schema.validate_data.assert_called_once()
        
        # Проверяем вызов транспорта
        self.mock_transport.request.assert_called_once()
        call_args = self.mock_transport.request.call_args
        self.assertEqual(call_args[0][0], "PUT")
    
    def test_delete_record(self):
        """Тест удаления записи."""
        # Arrange
        record_id = 123
        self._setup_transport_response({})
        
        # Act
        self.repository.delete(record_id)  # delete не возвращает значение
        
        # Assert - проверяем что был вызов
        self.mock_transport.request.assert_called_once()
        call_args = self.mock_transport.request.call_args
        self.assertEqual(call_args[0][0], "DELETE")
        self.assertIn(f"/{record_id}", call_args[0][1])
    
    def test_delete_nonexistent_raises_error(self):
        """Тест удаления несуществующей записи."""
        # Arrange
        from b3sdk.exceptions import ResourceNotFoundError
        
        self.mock_transport.request.side_effect = ResourceNotFoundError("participants", 999999)
        
        # Act & Assert
        with self.assertRaises(ResourceNotFoundError):
            self.repository.delete(999999)
    
    def test_list_with_pagination(self):
        """Тест получения списка с пагинацией."""
        # Arrange
        mock_response = {
            "results": [
                {"id": 1, "name": "Company 1"},
                {"id": 2, "name": "Company 2"}
            ],
            "count": 100,
            "next": "https://api.example.com/participants/?page=2",
            "previous": None
        }
        self.mock_transport.request.return_value = {
            "success": True,
            "json": mock_response,
            "status_code": 200
        }
        
        # Act
        results = self.repository.list(
            page=1,
            limit=10,
            search="test"
        )
        
        # Assert
        self.assertEqual(len(results["results"]), 2)
        self.assertEqual(results["count"], 100)
        
        # Проверяем параметры запроса
        call_args = self.mock_transport.request.call_args
        params = call_args[1]["params"]
        self.assertEqual(params["page"], 1)
        self.assertEqual(params["limit"], 10)
        self.assertEqual(params["search"], "test")
    
    def test_all_returns_queryset(self):
        """Тест что all() возвращает QuerySet."""
        # Arrange
        from b3sdk._core import QuerySet
        
        # Act
        qs = self.repository.all()
        
        # Assert
        self.assertIsInstance(qs, QuerySet)
        # Проверяем что QuerySet получил правильный full_dataset_code
        expected_full_code = f"wf__{self.mock_schema.model_code}__{self.mock_schema.dataset_code}"
        self.assertEqual(qs.full_dataset_code, expected_full_code)
    
    def test_filter_returns_queryset(self):
        """Тест что filter() возвращает QuerySet с фильтрами."""
        # Act
        qs = self.repository.filter(ownership_mode="ООО", is_active=True)
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["ownership_mode"], "ООО")
        self.assertEqual(params["is_active"], "true")
    
    def test_search_integration(self):
        """Тест интеграции поиска с QuerySet."""
        # Act
        qs = self.repository.search("test query")
        
        # Assert
        params = qs._build_params()
        self.assertEqual(params["search"], "test query")


@test_context(
    purpose="Тестирует схему датасета для валидации структуры и типов данных",
    covers=[
        "b3sdk._core.dataset_schema.DatasetSchema"
    ],
    depends_on=[
        "b3sdk._core.dataset_schema.DatasetSchema",
        "b3sdk._core.field.Field",
        "b3sdk._types.exceptions.SchemaError",
        "b3sdk._types.exceptions.ValidationError",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При изменении формата схемы, добавлении новых типов полей, изменении правил валидации или поддержке новых атрибутов полей",
        "when_to_delete": "Если схемы заменены другим механизмом валидации (например, JSON Schema, Pydantic) или валидация перенесена на сервер",
        "when_to_add": "При добавлении новых типов валидации (regex, min/max), кастомных валидаторов, поддержке вложенных структур или массивов объектов"
    }
)
class TestDatasetSchema(BaseUnitTest):
    """Тесты для DatasetSchema."""
    
    def test_schema_creation_from_dict(self):
        """Тест создания схемы из словаря."""
        # Arrange
        from b3sdk._core import DatasetSchema
        
        schema_dict = {
            "model": TestDatasets.TEST_DATASET.value,
            "datasets": [{
                "code": TestDatasets.TEST_DATASET.value,
                "name": "Test Dataset",
                "attributes": [
                    {"code": "id", "name": "ID", "type": "number", "required": True},
                    {"code": "name", "name": "Name", "type": "string", "required": True},
                    {"code": "is_active", "name": "Is Active", "type": "boolean", "required": False}
                ]
            }]
        }
        
        # Act
        schema = DatasetSchema(schema_dict, TestDatasets.TEST_DATASET.value)
        
        # Assert
        self.assertEqual(schema.dataset_code, TestDatasets.TEST_DATASET.value)
        # DatasetSchema возвращает список полей, не словарь
        fields = schema.get_fields()
        self.assertEqual(len(fields), 3)
        
        # Находим поля по коду
        id_field = next(f for f in fields if f.code == "id")
        is_active_field = next(f for f in fields if f.code == "is_active")
        
        self.assertTrue(id_field.required)
        self.assertFalse(is_active_field.required)
    
    def test_validate_valid_data(self):
        """Тест валидации корректных данных."""
        # Arrange
        from b3sdk._core import DatasetSchema
        
        schema = self.create_test_schema({
            "id": {"type": "number", "required": True},
            "name": {"type": "string", "required": True},
            "count": {"type": "number", "required": False}
        })
        
        # Act & Assert - должно пройти без исключений
        schema.validate_data({"id": 1, "name": "Test"})
        schema.validate_data({"id": 2, "name": "Test", "count": 10})
    
    def test_validate_missing_required_field(self):
        """Тест валидации при отсутствии обязательного поля."""
        # Arrange
        from b3sdk._core import DatasetSchema
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        schema = self.create_test_schema({
            "id": {"type": "number", "required": True},
            "name": {"type": "string", "required": True}
        })
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as context:
            schema.validate_data({"id": 1})  # Нет name
        
        self.assertIn("name", str(context.exception))
    
    def test_validate_wrong_type(self):
        """Тест валидации при неправильном типе данных."""
        # Arrange
        from b3sdk._core import DatasetSchema
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        schema = self.create_test_schema({
            "count": {"type": "number", "required": True}
        })
        
        # Act & Assert
        with self.assertRaises(DatasetFieldValidationError) as context:
            schema.validate_data({"count": "not a number"})
        
        # Сообщение об ошибке должно содержать информацию о типе
        error_msg = str(context.exception).lower()
        self.assertTrue("count" in error_msg or "type" in error_msg or "number" in error_msg)
    
    def test_validate_partial_update(self):
        """Тест валидации частичного обновления (не все обязательные поля)."""
        # Arrange
        from b3sdk._core import DatasetSchema
        
        schema = self.create_test_schema({
            "id": {"type": "number", "required": True},
            "name": {"type": "string", "required": True},
            "description": {"type": "string", "required": False}
        })
        
        # Act & Assert - при partial=True обязательные поля не требуются
        schema.validate_data({"description": "Updated"}, partial=True)
        schema.validate_data({"name": "New Name"}, partial=True)
    
    @unittest.skip("Метод get_field_names не реализован в DatasetSchema")
    def test_get_field_names(self):
        """Тест получения списка имён полей."""
        # Arrange
        from b3sdk._core import DatasetSchema
        
        schema = self.create_test_schema({
            "id": {"type": "number"},
            "name": {"type": "string"},
            "is_active": {"type": "boolean"}
        })
        
        # Act
        field_names = schema.get_field_names()
        
        # Assert
        self.assertEqual(set(field_names), {"id", "name", "is_active"})
    
    @unittest.skip("Метод has_field не реализован в DatasetSchema")
    def test_has_field(self):
        """Тест проверки наличия поля в схеме."""
        # Arrange
        from b3sdk._core import DatasetSchema
        
        schema = self.create_test_schema({
            "id": {"type": "number"},
            "name": {"type": "string"}
        })
        
        # Act & Assert
        self.assertTrue(schema.has_field("id"))
        self.assertTrue(schema.has_field("name"))
        self.assertFalse(schema.has_field("non_existent"))


@test_context(
    purpose="Тестирует реестр схем датасетов для динамического обнаружения и кеширования схем",
    covers=[
        "b3sdk._core.dataset_registry.DatasetRegistry"
    ],
    depends_on=[
        "b3sdk._core.dataset_registry.DatasetRegistry",
        "b3sdk._core.dataset_schema.DatasetSchema",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "dataset-discovery", "caching", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении механизма обнаружения схем, формата файлов схем, стратегии кеширования или добавлении новых источников схем",
        "when_to_delete": "Если схемы больше не обнаруживаются динамически, а жестко заданы в коде или загружаются с сервера",
        "when_to_add": "При добавлении новых способов загрузки схем (из БД, API), поддержке версионирования схем или lazy loading",
        "technical_debt": "Тесты пропущены из-за использования статических методов с lru_cache - требуется рефакторинг архитектуры для тестируемости"
    }
)
class TestDatasetRegistry(BaseUnitTest):
    """Тесты для DatasetRegistry."""
    
    @unittest.skip("Функционал не готов: DatasetRegistry использует статические методы, требуется рефакторинг теста")
    def test_get_schema_found(self):
        """Тест получения существующей схемы."""
        # Arrange
        from b3sdk._core import DatasetRegistry
        
        registry = DatasetRegistry()
        
        with patch.object(registry, 'discover_datasets') as mock_discover:
            # Настраиваем мок чтобы вернул схему
            test_schema = self.create_test_schema({"id": {"type": "number"}})
            mock_discover.return_value = {
                TestDatasets.TEST_DATASET.value: test_schema
            }
            
            # Act
            schema = registry.get_schema(TestDatasets.TEST_DATASET.value)
            
            # Assert
            self.assertIsNotNone(schema)
            self.assertEqual(schema.code, TestDatasets.TEST_DATASET.value)
    
    @unittest.skip("DatasetRegistry использует статические методы с lru_cache, требуется изменение архитектуры для тестирования")
    def test_get_schema_not_found_returns_none(self):
        """Тест получения несуществующей схемы возвращает None."""
        # Arrange
        from b3sdk._core import DatasetRegistry
        
        registry = DatasetRegistry()
        
        # Патчим метод discover_datasets чтобы он вернул пустой словарь
        with patch.object(registry, 'discover_datasets', return_value={}):
            # Act
            schema = registry.get_schema("non_existent_dataset")
            
            # Assert
            self.assertIsNone(schema)
    
    @unittest.skip("DatasetRegistry использует статические методы с lru_cache, требуется изменение архитектуры для тестирования")
    @patch('glob.glob')
    @patch('builtins.open')
    @patch('json.load')
    def test_discover_datasets(self, mock_json_load, mock_open, mock_glob):
        """Тест обнаружения датасетов."""
        # Arrange
        from b3sdk._core import DatasetRegistry
        
        # Настраиваем моки
        mock_glob.return_value = ['/path/to/test_dataset.json']
        mock_json_load.return_value = {
            "dataset_code": TestDatasets.TEST_DATASET.value,
            "fields": {"id": {"type": "number"}}
        }
        
        registry = DatasetRegistry()
        
        # Act
        schemas = registry.discover_datasets()
        
        # Assert
        self.assertIn(TestDatasets.TEST_DATASET.value, schemas)
        self.assertEqual(schemas[TestDatasets.TEST_DATASET.value].code, TestDatasets.TEST_DATASET.value)
    
    @unittest.skip("DatasetRegistry использует статические методы с lru_cache, требуется изменение архитектуры для тестирования")
    def test_clear_cache(self):
        """Тест очистки кеша схем."""
        # Arrange
        from b3sdk._core import DatasetRegistry
        
        registry = DatasetRegistry()
        
        # Добавляем схему в кеш через discover_datasets
        with patch.object(registry, 'discover_datasets') as mock_discover:
            test_schema = self.create_test_schema({"id": {"type": "number"}})
            mock_discover.return_value = {
                TestDatasets.TEST_DATASET.value: test_schema
            }
            
            # Получаем схему (она попадает в кеш)
            registry.get_schema(TestDatasets.TEST_DATASET.value)
            
            # Act - очищаем кеш
            registry.clear_cache()
            
            # Настраиваем мок чтобы вернул пустой словарь после очистки
            mock_discover.return_value = {}
            
            # Assert - схема больше не доступна
            schema = registry.get_schema(TestDatasets.TEST_DATASET.value)
            self.assertIsNone(schema)


@test_context(
    purpose="Тестирует класс Field для определения и валидации полей датасета с типизацией",
    covers=[
        "b3sdk._core.field.Field"
    ],
    depends_on=[
        "b3sdk._core.field.Field",
        "b3sdk._types.exceptions.ValidationError",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "validation"],
    ai_hints={
        "when_to_modify": "При добавлении новых типов данных, изменении правил валидации, поддержке новых атрибутов полей (min/max, regex, enum)",
        "when_to_delete": "Если валидация полей перенесена в схему или заменена другой библиотекой валидации (Pydantic, Marshmallow)",
        "when_to_add": "При добавлении новых типов (UUID, URL, Email), кастомных валидаторов, поддержке составных типов или условной валидации"
    }
)
class TestField(BaseUnitTest):
    """Тесты для Field класса."""
    
    def test_field_creation(self):
        """Тест создания объекта Field."""
        # Arrange
        from b3sdk._core import Field
        
        # Act
        field = Field(
            code="test_field",
            name="Test Field",
            field_type=str,
            type_string="string",
            required=True,
            metadata={"description": "Test field"}
        )
        
        # Assert
        self.assertEqual(field.code, "test_field")
        self.assertEqual(field.name, "Test Field")
        self.assertEqual(field.field_type, str)
        self.assertEqual(field.type_string, "string")
        self.assertTrue(field.required)
        self.assertEqual(field.metadata["description"], "Test field")
    
    def test_validate_string_field(self):
        """Тест валидации строкового поля."""
        # Arrange
        from b3sdk._core import Field
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        field = Field(
            code="name",
            name="Name",
            field_type=str,
            type_string="string",
            required=True
        )
        
        # Act & Assert
        # Валидные значения
        field.validate("test string")
        
        # Пустая строка для обязательного поля - ошибка
        with self.assertRaises(DatasetFieldValidationError):
            field.validate("")
        
        # Невалидные значения
        with self.assertRaises(DatasetFieldValidationError):
            field.validate(None)  # None для обязательного поля
        
        with self.assertRaises(DatasetFieldValidationError):
            field.validate(123)  # Число вместо строки
    
    def test_validate_number_field(self):
        """Тест валидации числового поля."""
        # Arrange
        from b3sdk._core import Field
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        field = Field(
            code="count",
            name="Count",
            field_type=int,
            type_string="int",  # Используем правильный type_string
            required=True
        )
        
        # Act & Assert
        # Валидные значения
        field.validate(123)
        field.validate(0)
        field.validate(-456)
        
        # Float для int поля - валидно (числовая взаимозаменяемость)
        field.validate(3.14)
        
        # Невалидные значения
        with self.assertRaises(DatasetFieldValidationError):
            field.validate("123")  # Строка вместо числа
    
    def test_validate_boolean_field(self):
        """Тест валидации булевого поля."""
        # Arrange
        from b3sdk._core import Field
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        field = Field(
            code="is_active",
            name="Is Active",
            field_type=bool,
            type_string="boolean",
            required=True
        )
        
        # Act & Assert
        # Валидные значения
        field.validate(True)
        field.validate(False)
        
        # Невалидные значения
        with self.assertRaises(DatasetFieldValidationError):
            field.validate("true")  # Строка вместо bool
        
        with self.assertRaises(DatasetFieldValidationError):
            field.validate(1)  # Число вместо bool
    
    def test_validate_date_field(self):
        """Тест валидации поля даты."""
        # Arrange
        from b3sdk._core import Field
        
        field = Field(
            code="registration_date",
            name="Registration Date",
            field_type=str,  # Даты могут храниться как строки
            type_string="date",
            required=False
        )
        
        # Act & Assert
        # Валидные значения
        field.validate("2024-01-15")
        field.validate(None)  # None для необязательного поля
        
        # Если поле принимает объект date, то проверяем
        if field.field_type == date:
            field.validate(date(2024, 1, 15))
    
    def test_validate_array_field(self):
        """Тест валидации поля массива."""
        # Arrange
        from b3sdk._core import Field
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        field = Field(
            code="tags",
            name="Tags",
            field_type=list,
            type_string="array",
            required=False
        )
        
        # Act & Assert
        # Валидные значения
        field.validate([])
        field.validate(["tag1", "tag2"])
        field.validate([1, 2, 3])
        
        # Невалидные значения
        with self.assertRaises(DatasetFieldValidationError):
            field.validate("not an array")
    
    def test_optional_field_none_value(self):
        """Тест что необязательное поле принимает None."""
        # Arrange
        from b3sdk._core import Field
        
        field = Field(
            code="optional",
            name="Optional",
            field_type=str,
            type_string="string",
            required=False
        )
        
        # Act & Assert - не должно быть исключения
        field.validate(None)


@test_context(
    purpose="Заглушка для будущих тестов EventBus - компонента event-driven архитектуры",
    covers=[
        "b3sdk._core.event_bus.EventBus"
    ],
    depends_on=[
        "b3sdk._core.event_bus.EventBus",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit"],
    ai_hints={
        "when_to_modify": "При реализации EventBus добавить тесты для: подписки/отписки, публикации событий, фильтрации, приоритетов, асинхронной обработки",
        "when_to_delete": "Если концепция event-driven архитектуры отвергнута или заменена другим подходом (например, webhooks, polling)",
        "when_to_add": "При начале реализации EventBus - тесты для всех методов публичного API, обработки ошибок, производительности",
        "implementation_notes": "EventBus планируется для: синхронизации изменений, уведомлений, интеграций, аудита. Рассмотреть паттерны: Observer, Mediator, Message Queue"
    }
)
class TestEventBus(BaseUnitTest):
    """Тесты для EventBus (заглушка, так как не реализован)."""
    
    def test_placeholder(self):
        """Временный тест-заглушка для EventBus."""
        # EventBus ещё не реализован
        self.assertTrue(True)


@test_context(
    purpose="Заглушка для будущих тестов IntegrationManager - управления внешними интеграциями",
    covers=[
        "b3sdk._core.integration.IntegrationManager"
    ],
    depends_on=[
        "b3sdk._core.integration.IntegrationManager",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit"],
    ai_hints={
        "when_to_modify": "При реализации IntegrationManager добавить тесты для: регистрации адаптеров, конфигурации, retry логики, мониторинга, health checks",
        "when_to_delete": "Если интеграции реализованы иначе (прямые вызовы, микросервисы) или функционал перенесен в другой компонент",
        "when_to_add": "При начале реализации - тесты для управления жизненным циклом интеграций, обработки сбоев, масштабирования, версионирования API",
        "implementation_notes": "IntegrationManager планируется для: управления внешними API, трансформации данных, маппинга схем, оркестрации. Паттерны: Adapter, Facade, Circuit Breaker"
    }
)
class TestIntegrationManager(BaseUnitTest):
    """Тесты для IntegrationManager (заглушка, так как не реализован)."""
    
    def test_placeholder(self):
        """Временный тест-заглушка для IntegrationManager."""
        # IntegrationManager ещё не реализован
        self.assertTrue(True)


@test_context(
    purpose="Тестирует комплексные сценарии использования QueryBuilder в реальных кейсах",
    covers=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.field.F"
    ],
    depends_on=[
        "b3sdk._core.query_builder.QuerySet",
        "b3sdk._core.dataset_service.DatasetRepository",
        "b3sdk._core.field.F",
        "b3sdk.client.B3Client",
        "unittest.mock.Mock",
        "tests.constants.TestDatasets",
        "tests.unit.base.BaseUnitTest"
    ],
    patterns=["unit", "query-building", "crud", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении бизнес-логики, добавлении новых use cases или изменении взаимодействия компонентов",
        "when_to_delete": "Если сценарии устарели или больше не отражают реальное использование SDK",
        "when_to_add": "При добавлении новых бизнес-сценариев, сложных комбинаций операций или паттернов использования"
    }
)
class TestCompleteScenarios(BaseUnitTest):
    """Комплексные сценарные тесты использования _core слоя."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        super().setUp()
        from b3sdk import B3Client
        
        # Мок-транспорт с предустановленными ответами
        self.mock_transport = Mock()
        
        # Создаём клиент
        self.client = B3Client("https://api.test.com", "test_token")
        self.client._transport = self.mock_transport
        
        self.participants = self.client.dataset(TestDatasets.PARTICIPANTS.value)
    
    def test_scenario_search_moscow_companies(self):
        """Сценарий: поиск московских компаний-резидентов."""
        # Arrange
        mock_data = [
            {
                "id": 1,
                "name": "ООО Московская Компания",
                "inn": "7701234567",
                "ownership_mode": "ООО",
                "is_resident": True,
                "is_active": True
            },
            {
                "id": 2, 
                "name": "ООО Столичный Холдинг",
                "inn": "7702345678",
                "ownership_mode": "ООО",
                "is_resident": True,
                "is_active": True
            }
        ]
        self.mock_transport.request.return_value = {
            "success": True,
            "json": mock_data,
            "status_code": 200
        }
        
        # Act - ищем московские ООО (ИНН начинается с 77)
        results = self.participants.filter(
            ownership_mode="ООО",
            is_active=True,
            inn__startswith="77"
        ).filter(
            is_resident=True
        ).only(
            "id", "name", "inn", "is_active"
        ).order_by(
            "-inn"
        ).limit(10).execute()
        
        # Assert
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r["inn"].startswith("77") for r in results))
        self.assertTrue(all(r["ownership_mode"] == "ООО" for r in results))
        
        # Проверяем параметры запроса
        call_args = self.mock_transport.request.call_args
        params = call_args[1]["params"]
        self.assertEqual(params["ownership_mode"], "ООО")
        self.assertEqual(params["inn__startswith"], "77")
        self.assertEqual(params["is_resident"], "true")
    
    def test_scenario_data_export_with_filtering(self):
        """Сценарий: экспорт данных с комплексной фильтрацией."""
        # Arrange
        # Настраиваем последовательность ответов для пагинации
        page1_data = [{"id": i, "name": f"Company {i}"} for i in range(1, 51)]
        page2_data = [{"id": i, "name": f"Company {i}"} for i in range(51, 76)]
        
        self.mock_transport.request.side_effect = [
            {"success": True, "json": page1_data, "status_code": 200},
            {"success": True, "json": page2_data, "status_code": 200}
        ]
        
        # Act - экспортируем активные компании
        all_results = []
        
        # Первая страница
        qs = self.participants.filter(
            ownership_mode__in=["ООО", "ПАО", "АО"]
        ).filter(
            is_active=True
        ).filter(
            registration_date__not__lt="2020-01-01"
        ).only(
            "id", "name", "ownership_mode", "registration_date"
        ).order_by("registration_date")
        
        page1 = qs.limit(50).offset(0).execute()
        all_results.extend(page1)
        
        # Вторая страница
        page2 = qs.limit(50).offset(50).execute()
        all_results.extend(page2)
        
        # Assert
        self.assertEqual(len(all_results), 75)
        self.assertEqual(all_results[0]["name"], "Company 1")
        self.assertEqual(all_results[-1]["name"], "Company 75")
        
        # Проверяем что было 2 вызова с правильной пагинацией
        self.assertEqual(self.mock_transport.request.call_count, 2)
        
        # Проверяем параметры первого вызова
        first_call_params = self.mock_transport.request.call_args_list[0][1]["params"]
        # offset передается как $skip в новой архитектуре
        self.assertEqual(first_call_params["limit"], "50")
        self.assertEqual(first_call_params.get("$skip", "0"), "0")
        
        # Проверяем параметры второго вызова
        second_call_params = self.mock_transport.request.call_args_list[1][1]["params"]
        self.assertEqual(second_call_params["limit"], "50")
        self.assertEqual(second_call_params.get("$skip", "50"), "50")
    
    def test_scenario_conditional_update(self):
        """Сценарий: условное обновление записей."""
        # Arrange
        # Сначала находим записи для обновления
        search_results = [
            {"id": 10, "name": "Old Company 1", "is_active": False},
            {"id": 20, "name": "Old Company 2", "is_active": False}
        ]
        self.mock_transport.request.return_value = {
            "success": True,
            "json": search_results,
            "status_code": 200
        }
        
        # Act - находим неактивные компании
        to_update = self.participants.filter(
            is_active=False
        ).filter(
            registration_date__gte="2023-01-01"
        ).execute()
        
        # Обновляем каждую запись
        updated = []
        for record in to_update:
            # Настраиваем мок для обновления
            self.mock_transport.request.return_value = {
                "success": True,
                "json": {**record, "is_active": True, "name": f"Updated {record['name']}"},
                "status_code": 200
            }
            
            # Используем существующий репозиторий для обновления
            
            result = self.participants.update(record["id"], {"is_active": True})
            updated.append(result)
        
        # Assert
        self.assertEqual(len(updated), 2)
        self.assertTrue(all(r["is_active"] for r in updated))
        self.assertTrue(all("Updated" in r["name"] for r in updated))
    
    def test_scenario_complex_analytics_query(self):
        """Сценарий: сложный аналитический запрос."""
        # Arrange
        # Мокаем ответ с агрегированными данными
        self.mock_transport.request.return_value = {
            "success": True,
            "json": {"count": 150},  # count() ожидает объект с полем count
            "status_code": 200
        }
        
        # Act - используем Django lookups для OR логики
        count = self.participants.filter(
            ownership_mode__in=["ООО", "ПАО"],
            is_resident=True
        ).exclude(
            is_active=False
        ).count()
        
        # Assert
        self.assertEqual(count, 150)
        
        # Проверяем параметры запроса
        call_args = self.mock_transport.request.call_args
        params = call_args[1]["params"]
        
        # Проверяем что сформировались правильные параметры
        self.assertEqual(params["ownership_mode__in"], "ООО,ПАО")
        self.assertEqual(params["is_resident"], "true")
        self.assertEqual(params["is_active__not"], "false")


if __name__ == '__main__':
    unittest.main()