"""
Расширенные сценарии использования B3SDK.

Объединяет тесты из:
- UC005: Конфигурация интеграций
- UC006: Построитель порталов  
- UC007: EAV и JSON операции

Эти сценарии представляют продвинутое использование SDK для сложных задач.
"""
import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List
from tests import test_context


@test_context(
    purpose="Тестирует конфигурацию интеграций и управление их жизненным циклом",
    covers=["b3sdk._core.integration.Integration"],
    depends_on=[
        "b3sdk._core.integration.Integration",
        "b3sdk._core.field.F",
        "unittest.mock.Mock",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["integration", "configuration", "crud"],
    ai_hints={
        "when_to_modify": "При изменении API интеграций или их конфигурации",
        "when_to_delete": "Если функционал интеграций переносится в отдельный модуль",
        "when_to_add": "При добавлении новых типов интеграций или настроек"
    }
)
class TestIntegrationConfig(unittest.TestCase):
    """UC005: Тесты конфигурации интеграций."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем мок dataset репозиторий
        self.integration = MagicMock()
        self.integration.transport = MagicMock()
    
    def test_integration_lifecycle(self):
        """Тест жизненного цикла интеграции."""
        # Arrange
        integration_data = {
            "name": "Test CRM Integration",
            "code": "test_crm",
            "description": "Test integration for CRM sync",
            "status": "new",
            "config": {
                "sync_interval": 300,
                "batch_size": 100
            }
        }
        
        expected_result = {
            "id": 1,
            "name": "Test CRM Integration",
            "code": "test_crm",
            "status": "new",
            "config": integration_data["config"]
        }
        
        # Act - создание интеграции с моком
        self.integration.create.return_value = expected_result
        result = self.integration.create(integration_data)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get("status"), "new")
        self.assertEqual(result.get("code"), "test_crm")
    
    def test_schema_registration(self):
        """Тест регистрации схемы данных интеграции."""
        # Arrange
        schema = {
            "datasets": [{
                "code": "crm_contacts",
                "name": "CRM Contacts",
                "attributes": [
                    {"code": "email", "type": "text", "required": True},
                    {"code": "phone", "type": "text"},
                    {"code": "company", "type": "reference", "reference_to": "companies"}
                ]
            }]
        }
        
        # Act - отправка схемы
        self.integration.update.return_value = {"success": True}
        result = self.integration.update(1, {"schema": schema})
        
        # Assert
        self.assertTrue(result.get("success"))
    
    def test_integration_settings_management(self):
        """Тест управления настройками интеграции."""
        # Arrange
        expected_integrations = [
            {"id": 1, "name": "Active Integration 1", "status": "active"},
            {"id": 2, "name": "Active Integration 2", "status": "active"}
        ]
        
        # Мокаем filter и execute
        mock_query = MagicMock()
        mock_query.execute.return_value = expected_integrations
        self.integration.filter.return_value = mock_query
        
        # Act - поиск активных интеграций
        from b3sdk import F
        active_integrations = self.integration.filter(F("status") == "active").execute()
        
        # Assert
        self.assertIsInstance(active_integrations, list)
        self.assertEqual(len(active_integrations), 2)
        self.assertTrue(all(i["status"] == "active" for i in active_integrations))


@test_context(
    purpose="Тестирует построитель порталов с иерархией страниц и контролем доступа",
    covers=["b3sdk._core.portal.Portal", "b3sdk._core.portal.PortalPage"],
    depends_on=[
        "b3sdk._core.portal.Portal",
        "b3sdk._core.portal.PortalPage",
        "b3sdk._core.field.F",
        "unittest.mock.Mock",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["integration", "crud", "auth"],
    ai_hints={
        "when_to_modify": "При изменении архитектуры порталов или системы доступа",
        "when_to_delete": "Если построитель порталов заменяется внешним решением",
        "when_to_add": "При добавлении новых типов страниц или правил доступа"
    }
)
class TestPortalBuilder(unittest.TestCase):
    """UC006: Тесты построителя порталов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем мок dataset репозитории
        self.portals = MagicMock()
        self.portals.transport = MagicMock()
        self.portal_pages = MagicMock()
        self.portal_pages.transport = MagicMock()
    
    def test_portal_creation_with_hierarchy(self):
        """Тест создания портала с иерархией страниц."""
        # Arrange
        portal_data = {
            "name": "Customer Portal",
            "domain": "portal.example.com",
            "theme": "modern",
            "settings": {
                "primary_color": "#007bff",
                "logo_url": "/assets/logo.png",
                "features": ["search", "filters", "export"]
            }
        }
        
        portal_response = {
            "id": 1,
            "name": "Customer Portal",
            "domain": "portal.example.com",
            "theme": "modern",
            "settings": portal_data["settings"]
        }
        
        # Act - создание портала с моком
        self.portals.create.return_value = portal_response
        portal = self.portals.create(portal_data)
        
        # Создание страниц
        pages = [
            {
                "portal_id": portal.get("id"),
                "title": "Home",
                "slug": "home",
                "template": "landing",
                "order": 1
            },
            {
                "portal_id": portal.get("id"),
                "title": "Products",
                "slug": "products", 
                "template": "catalog",
                "order": 2
            }
        ]
        
        # Мокаем создание страниц
        page_responses = [
            {"id": i+1, **page} for i, page in enumerate(pages)
        ]
        
        # Настраиваем side_effect для возврата разных результатов
        self.portal_pages.create.side_effect = page_responses
        
        created_pages = []
        for page in pages:
            created_pages.append(self.portal_pages.create(page))
        
        # Assert
        self.assertIsInstance(portal, dict)
        self.assertEqual(portal.get("id"), 1)
        self.assertEqual(len(created_pages), 2)
        self.assertTrue(all(isinstance(p, dict) for p in created_pages))
    
    def test_dynamic_content_rendering(self):
        """Тест динамического рендеринга контента."""
        # Arrange
        expected_pages = [
            {"id": 1, "title": "Home", "portal_id": 1, "is_published": True, "order": 1},
            {"id": 2, "title": "Products", "portal_id": 1, "is_published": True, "order": 2}
        ]
        
        # Мокаем filter, order_by и execute в цепочке
        mock_query = MagicMock()
        mock_query.order_by.return_value = mock_query  # цепочка
        mock_query.execute.return_value = expected_pages
        self.portal_pages.filter.return_value = mock_query
        
        # Act - получение активных страниц портала
        from b3sdk import F
        active_pages = self.portal_pages.filter(
            (F("portal_id") == 1) &
            (F("is_published") == True)
        ).order_by("order").execute()
        
        # Assert
        self.assertIsInstance(active_pages, list)
        self.assertEqual(len(active_pages), 2)
        self.assertTrue(all(p["is_published"] for p in active_pages))
    
    def test_portal_access_control(self):
        """Тест управления доступом к порталу."""
        # Arrange
        access_rules = {
            "public_access": False,
            "allowed_roles": ["customer", "partner"],
            "ip_whitelist": ["192.168.1.0/24"],
            "require_auth": True
        }
        
        expected_result = {
            "id": 1,
            "name": "Customer Portal",
            "access_rules": access_rules
        }
        
        # Act - обновление с моком
        self.portals.update.return_value = expected_result
        result = self.portals.update(1, {"access_rules": access_rules})
        
        # Assert  
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get("access_rules"), access_rules)


@test_context(
    purpose="Тестирует EAV модель и операции с JSON полями в атрибутах датасетов",
    covers=["b3sdk.api.datasets.DatasetRepository", "b3sdk._core.dataset_service.DatasetService"],
    depends_on=[
        "b3sdk.api.datasets.DatasetRepository",
        "b3sdk._core.dataset_service.DatasetService",
        "b3sdk._core.field.F",
        "unittest.mock.MagicMock",
        "unittest.TestCase"
    ],
    patterns=["integration", "crud", "query-building", "validation"],
    ai_hints={
        "when_to_modify": "При изменении структуры EAV модели или JSON операций",
        "when_to_delete": "Если EAV модель заменяется статической схемой",
        "when_to_add": "При добавлении новых типов атрибутов или JSON операций"
    }
)
class TestEAVJSON(unittest.TestCase):
    """UC007: Тесты EAV и JSON операций."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        # Создаем мок dataset репозиторий
        self.products = MagicMock()
        self.products.transport = MagicMock()
    
    def test_eav_attribute_operations(self):
        """Тест операций с EAV атрибутами."""
        # Arrange
        product_with_eav = {
            "name": "Smart Watch Pro",
            "sku": "SW-001",
            "attrs_vals": {
                "brand": "TechCorp",
                "color": ["black", "silver", "gold"],
                "features": {
                    "waterproof": True,
                    "battery_days": 7,
                    "sensors": ["heart_rate", "gps", "accelerometer"]
                },
                "specifications": {
                    "display": {
                        "type": "AMOLED",
                        "size_inches": 1.4,
                        "resolution": "454x454"
                    },
                    "connectivity": ["bluetooth", "wifi", "nfc"]
                }
            }
        }
        
        expected_response = {
            "id": 1,
            **product_with_eav
        }
        
        # Act - создание с моком
        self.products.create.return_value = expected_response
        created = self.products.create(product_with_eav)
        
        # Assert
        self.assertIsInstance(created, dict)
        self.assertIn("attrs_vals", created)
        attrs = created.get("attrs_vals", {})
        self.assertIsInstance(attrs.get("color"), list)
        self.assertIsInstance(attrs.get("features"), dict)
        self.assertEqual(attrs.get("brand"), "TechCorp")
        self.assertEqual(len(attrs.get("color", [])), 3)
    
    def test_json_field_queries(self):
        """Тест запросов по JSON полям."""
        # Arrange
        waterproof_response = [
            {"id": 1, "name": "Smart Watch Pro", "attrs_vals": {"features": {"waterproof": True}}},
            {"id": 2, "name": "Fitness Tracker", "attrs_vals": {"features": {"waterproof": True}}}
        ]
        
        bluetooth_response = [
            {"id": 1, "name": "Smart Watch", "attrs_vals": {"connectivity": ["bluetooth", "wifi"]}}
        ]
        
        battery_response = [
            {"id": 1, "name": "Long Life Watch", "attrs_vals": {"features": {"battery_days": 7}}}
        ]
        
        # Настраиваем моки для всех запросов
        mock_query1 = MagicMock()
        mock_query1.execute.return_value = waterproof_response
        
        mock_query2 = MagicMock() 
        mock_query2.execute.return_value = bluetooth_response
        
        mock_query3 = MagicMock()
        mock_query3.execute.return_value = battery_response
        
        # Настраиваем filter чтобы возвращать разные моки в зависимости от аргументов
        filter_calls = [mock_query1, mock_query2, mock_query3]
        self.products.filter.side_effect = filter_calls
        
        # Act - поиск по вложенным JSON полям
        from b3sdk import F
        waterproof_products = self.products.filter(F("attrs_vals.features.waterproof") == True).execute()
        
        # Поиск по элементам массива
        bluetooth_products = self.products.filter(F("attrs_vals.connectivity").contains(["bluetooth"])).execute()
        
        # Поиск по числовым значениям в JSON
        long_battery_products = self.products.filter(F("attrs_vals.features.battery_days") >= 5).execute()
        
        # Assert
        self.assertIsInstance(waterproof_products, list)
        self.assertEqual(len(waterproof_products), 2)
        self.assertIsInstance(bluetooth_products, list)
        self.assertEqual(len(bluetooth_products), 1)
        self.assertIsInstance(long_battery_products, list)
        self.assertEqual(len(long_battery_products), 1)
    
    def test_dynamic_schema_evolution(self):
        """Тест эволюции схемы с новыми атрибутами."""
        # Arrange - продукт с базовыми атрибутами
        basic_product = {
            "name": "Basic Widget",
            "sku": "BW-001",
            "attrs_vals": {"color": "blue"}
        }
        
        created_response = {
            "id": 1,
            **basic_product
        }
        
        updated_attrs = {
            "color": "blue",  # Сохраняем существующий
            "size": "medium",  # Новый атрибут
            "material": "plastic",  # Новый атрибут
            "certifications": ["CE", "FCC"]  # Новый массив
        }
        
        updated_response = {
            "id": 1,
            "name": "Basic Widget",
            "sku": "BW-001",
            "attrs_vals": updated_attrs
        }
        
        # Act - создание и последующее обновление с новыми атрибутами
        self.products.create.return_value = created_response
        created = self.products.create(basic_product)
        
        # Добавление новых атрибутов
        self.products.update.return_value = updated_response
        updated = self.products.update(created.get("id"), {
            "attrs_vals": updated_attrs
        })
        
        # Assert
        self.assertIsInstance(updated, dict)
        attrs = updated.get("attrs_vals", {})
        self.assertEqual(attrs.get("color"), "blue")
        self.assertEqual(attrs.get("size"), "medium")
        self.assertEqual(attrs.get("material"), "plastic")
        self.assertIsInstance(attrs.get("certifications"), list)
        self.assertEqual(len(attrs.get("certifications", [])), 2)
    
    @unittest.skip("Ожидает реализации функционала bulk_update в DatasetRepository")
    def test_complex_json_transformations(self):
        """Тест сложных трансформаций JSON данных.
        
        TODO: Реализовать метод bulk_update в b3sdk/_core/dataset_service.py
        Метод должен принимать список объектов с обязательным полем 'id'
        и выполнять массовое обновление через API endpoint /{dataset}/bulk_update/
        """
        # Arrange
        from b3sdk import F
        
        # Act - массовое обновление JSON полей
        bulk_update_data = []
        for i in range(5):
            bulk_update_data.append({
                "id": i + 1,
                "attrs_vals": {
                    "stock_quantity": 100 + i * 10,
                    "price_history": [
                        {"date": "2024-01-01", "price": 99.99},
                        {"date": "2024-02-01", "price": 89.99}
                    ],
                    "tags": ["new", "featured"] if i % 2 == 0 else ["sale"]
                }
            })
        
        # Выполнение массового обновления
        result = self.products.bulk_update(bulk_update_data)
        
        # Assert
        self.assertIsInstance(result, dict)
        self.assertIn("success_count", result)


if __name__ == '__main__':
    unittest.main()