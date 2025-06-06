"""
Тесты для UC-006: Интеграция с Portal Builder.
Покрывает синхронизацию схем с Portal Builder и автоматическую генерацию UI.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List, Optional
import json
from datetime import datetime
from dataclasses import dataclass, field
import sys
import os


from test_factories import (
    PortalConfigFactory, ProductFactory, MockTransportFactory
)


@dataclass
class FormComponent:
    """Компонент формы Portal Builder."""
    type: str
    config: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def table(cls, columns: List[Dict[str, Any]]) -> 'FormComponent':
        """Создание компонента таблицы."""
        return cls(
            type="table",
            config={"columns": columns}
        )
    
    @classmethod
    def form_section(cls, title: str, fields: List[str]) -> 'FormComponent':
        """Создание секции формы."""
        return cls(
            type="form_section",
            config={"title": title, "fields": fields}
        )


@dataclass
class FormConfig:
    """Конфигурация формы для Portal Builder."""
    code: str
    name: str
    layout: str = "single-column"
    components: List[FormComponent] = field(default_factory=list)
    sections: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_component(self, component: FormComponent) -> None:
        """Добавление компонента к форме."""
        self.components.append(component)
    
    def to_json(self) -> Dict[str, Any]:
        """Преобразование в JSON для API."""
        return {
            'code': self.code,
            'name': self.name,
            'layout': self.layout,
            'components': [
                {'type': comp.type, **comp.config}
                for comp in self.components
            ],
            'sections': self.sections
        }


@dataclass
class NavigationConfig:
    """Конфигурация навигации для Portal Builder."""
    code: str
    name: str
    icon: str = "folder"
    items: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_item(self, name: str, dataset: str, view: str) -> None:
        """Добавление пункта навигации."""
        self.items.append({
            'name': name,
            'dataset': dataset,
            'view': view
        })
    
    def to_json(self) -> Dict[str, Any]:
        """Преобразование в JSON для API."""
        return {
            'code': self.code,
            'name': self.name,
            'icon': self.icon,
            'items': self.items
        }


@dataclass
class PortalConfig:
    """Конфигурация портала для dataset'ов."""
    datasets: List[Dict[str, Any]] = field(default_factory=list)
    navigation: List[NavigationConfig] = field(default_factory=list)
    personal_offices: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_dataset(
        self,
        code: str,
        name: str,
        portal_settings: Dict[str, Any],
        forms: Dict[str, FormConfig]
    ) -> None:
        """Добавление dataset к конфигурации портала."""
        self.datasets.append({
            'code': code,
            'name': name,
            'portal_settings': portal_settings,
            'forms': {k: v.to_json() for k, v in forms.items()}
        })
    
    def add_navigation(self, nav_config: NavigationConfig) -> None:
        """Добавление навигации."""
        self.navigation.append(nav_config)
    
    def to_json(self) -> Dict[str, Any]:
        """Преобразование в JSON для API."""
        return {
            'datasets': self.datasets,
            'navigation': [nav.to_json() for nav in self.navigation],
            'personal_offices': self.personal_offices
        }


class MockFormBuilder:
    """Mock объект для построения форм."""
    
    def __init__(self):
        self.created_forms: List[Dict[str, Any]] = []
        self.created_columns: List[Dict[str, Any]] = []
        self.created_filters: List[Dict[str, Any]] = []
    
    @staticmethod
    def column(
        field: str,
        label: str = None,
        sortable: bool = False,
        filterable: bool = False,
        link_to_detail: bool = False,
        format: str = None,
        align: str = "left",
        color_rules: Dict[str, Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Создание конфигурации колонки."""
        return {
            'field': field,
            'label': label or field.title(),
            'sortable': sortable,
            'filterable': filterable,
            'link_to_detail': link_to_detail,
            'format': format,
            'align': align,
            'color_rules': color_rules or {}
        }
    
    @staticmethod
    def action_column(actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Создание колонки действий."""
        return {
            'field': '_actions',
            'label': 'Actions',
            'type': 'actions',
            'actions': actions
        }
    
    @staticmethod
    def select_filter(field: str, options_from: str = None, options: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Создание фильтра выбора."""
        return {
            'type': 'select',
            'field': field,
            'options_from': options_from,
            'options': options or []
        }
    
    @staticmethod
    def range_filter(field: str, min_val: float = None, max_val: float = None) -> Dict[str, Any]:
        """Создание фильтра диапазона."""
        return {
            'type': 'range',
            'field': field,
            'min': min_val,
            'max': max_val
        }
    
    @staticmethod
    def boolean_filter(field: str) -> Dict[str, Any]:
        """Создание boolean фильтра."""
        return {
            'type': 'boolean',
            'field': field
        }
    
    def create_list_form(
        self,
        dataset: str,
        columns: List[Dict[str, Any]],
        filters: List[Dict[str, Any]] = None
    ) -> FormConfig:
        """Создание формы списка."""
        form = FormConfig(
            code=f"{dataset}_list",
            name=f"{dataset.title()} List",
            layout="table"
        )
        
        # Добавление компонента таблицы
        table_component = FormComponent.table(columns)
        form.add_component(table_component)
        
        # Сохранение для отслеживания
        form_data = {
            'dataset': dataset,
            'type': 'list',
            'columns': columns,
            'filters': filters or []
        }
        self.created_forms.append(form_data)
        self.created_columns.extend(columns)
        if filters:
            self.created_filters.extend(filters)
        
        return form
    
    def create_detail_form(
        self,
        dataset: str,
        sections: List[Dict[str, Any]]
    ) -> FormConfig:
        """Создание детальной формы."""
        form = FormConfig(
            code=f"{dataset}_detail",
            name=f"{dataset.title()} Detail",
            layout="two-column",
            sections=sections
        )
        
        # Сохранение для отслеживания
        form_data = {
            'dataset': dataset,
            'type': 'detail',
            'sections': sections
        }
        self.created_forms.append(form_data)
        
        return form


class MockPortalBuilderAdapter:
    """Mock объект для интеграции с Portal Builder."""
    
    def __init__(self):
        self.form_builder = MockFormBuilder()
        self.synced_datasets: List[str] = []
        self.created_forms: List[Dict[str, Any]] = []
        self.created_navigation: List[Dict[str, Any]] = []
        self.configured_offices: List[Dict[str, Any]] = []
        self.import_called = False
        self.imported_datasets: List[str] = []
        self.rollback_calls: List[str] = []
    
    def sync_schemas(self, portal_config: PortalConfig) -> Dict[str, Any]:
        """Синхронизация схем с Portal Builder."""
        self.import_called = True
        datasets_created = []
        forms_created = []
        navigation_created = []
        
        # Обработка datasets
        for dataset_config in portal_config.datasets:
            dataset_code = dataset_config['code']
            self.synced_datasets.append(dataset_code)
            self.imported_datasets.append(dataset_code)
            datasets_created.append(dataset_code)
            
            # Создание форм для dataset
            forms_config = dataset_config.get('forms', {})
            for form_type, form_data in forms_config.items():
                form_info = {
                    'dataset': dataset_code,
                    'type': form_type,
                    'code': form_data['code'],
                    'name': form_data['name']
                }
                self.created_forms.append(form_info)
                forms_created.append(form_info)
        
        # Обработка навигации
        for nav_config in portal_config.navigation:
            nav_info = {
                'code': nav_config.code,
                'name': nav_config.name,
                'items_count': len(nav_config.items)
            }
            self.created_navigation.append(nav_info)
            navigation_created.append(nav_info)
        
        # Обработка личных кабинетов
        for office_config in portal_config.personal_offices:
            office_info = {
                'code': office_config['code'],
                'name': office_config['name'],
                'roles': office_config.get('roles', [])
            }
            self.configured_offices.append(office_info)
        
        return {
            'datasets_created': datasets_created,
            'forms_created': forms_created,
            'navigation_created': navigation_created,
            'offices_configured': self.configured_offices
        }
    
    def create_forms(self, dataset_code: str, form_configs: Dict[str, FormConfig]) -> List[str]:
        """Создание форм для dataset."""
        created_form_codes = []
        
        for form_type, form_config in form_configs.items():
            form_info = {
                'dataset': dataset_code,
                'type': form_type,
                'code': form_config.code,
                'components_count': len(form_config.components)
            }
            self.created_forms.append(form_info)
            created_form_codes.append(form_config.code)
        
        return created_form_codes
    
    def setup_navigation(self, nav_configs: List[NavigationConfig]) -> List[str]:
        """Настройка навигации портала."""
        created_nav_codes = []
        
        for nav_config in nav_configs:
            nav_info = {
                'code': nav_config.code,
                'name': nav_config.name,
                'icon': nav_config.icon,
                'items_count': len(nav_config.items)
            }
            self.created_navigation.append(nav_info)
            created_nav_codes.append(nav_config.code)
        
        return created_nav_codes
    
    def rollback_failed_components(self) -> None:
        """Откат неудачных компонентов."""
        self.rollback_calls.append("rollback_components")
        # Очистка созданных компонентов
        self.created_forms = []
        self.created_navigation = []
        self.synced_datasets = []


class MockPortalBuilder:
    """Mock объект Portal Builder системы."""
    
    @staticmethod
    def generate_default_config(schema: 'DatasetSchema') -> Dict[str, Any]:
        """Генерация дефолтной конфигурации портала для схемы."""
        # Определение колонок для списка на основе атрибутов
        list_columns = []
        for attr in schema.attributes:
            if attr.type in ['text', 'email', 'phone']:
                list_columns.append(attr.code)
        
        # Добавление стандартных полей
        if 'created_at' not in list_columns:
            list_columns.append('created_at')
        if 'status' not in list_columns and any(attr.code == 'status' for attr in schema.attributes):
            list_columns.append('status')
        
        return {
            'list_columns': list_columns,
            'search_fields': [attr.code for attr in schema.attributes if attr.type == 'text' and attr.code == 'name'][:1],
            'forms': {
                'list': {
                    'code': f"{schema.code}_list",
                    'name': f"{schema.name} List",
                    'type': 'table'
                },
                'detail': {
                    'code': f"{schema.code}_detail", 
                    'name': f"{schema.name} Detail",
                    'type': 'form'
                }
            }
        }
    
    def import_json_schema(self, schema_data: Dict[str, Any]) -> Dict[str, Any]:
        """Импорт JSON схемы в Portal Builder."""
        return {
            'imported': True,
            'dataset_code': schema_data.get('code'),
            'forms_created': 2,  # list и detail
            'navigation_created': 1
        }


class MockB3ClientForPortal:
    """Mock клиента B3SDK для Portal Builder."""
    
    def __init__(self):
        self.portal_adapter = MockPortalBuilderAdapter()
        self.transport = MockTransportFactory()
    
    def sync_portal_structure(self, portal_config: PortalConfig = None) -> Dict[str, Any]:
        """Синхронизация структуры портала."""
        if portal_config:
            return self.portal_adapter.sync_schemas(portal_config)
        else:
            # Автоматическая синхронизация на основе конфигурации клиента
            default_config = PortalConfig()
            return self.portal_adapter.sync_schemas(default_config)
    
    @property
    def portal(self) -> 'MockPortalManager':
        """Доступ к менеджеру портала."""
        return MockPortalManager(self.portal_adapter)


class MockPortalManager:
    """Mock менеджер портала для операций с формами и компонентами."""
    
    def __init__(self, adapter: MockPortalBuilderAdapter):
        self.adapter = adapter
        self.applied_forms: List[Dict[str, Any]] = []
        self.added_fields: List[Dict[str, Any]] = []
        self.updated_forms: List[Dict[str, Any]] = []
        self.registered_widgets: List[Dict[str, Any]] = []
    
    def apply_form(self, form_config: FormConfig) -> Dict[str, Any]:
        """Применение конфигурации формы."""
        form_info = {
            'code': form_config.code,
            'name': form_config.name,
            'layout': form_config.layout,
            'components_count': len(form_config.components),
            'applied_at': datetime.now().isoformat()
        }
        self.applied_forms.append(form_info)
        
        return {
            'success': True,
            'form_code': form_config.code,
            'message': f'Form {form_config.code} applied successfully'
        }
    
    def add_field_to_dataset(
        self,
        dataset: str,
        field: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Добавление поля к dataset."""
        field_info = {
            'dataset': dataset,
            'field_code': field['code'],
            'field_name': field['name'],
            'field_type': field['type'],
            'added_at': datetime.now().isoformat()
        }
        self.added_fields.append(field_info)
        
        return {
            'success': True,
            'field_added': field['code'],
            'dataset': dataset
        }
    
    def update_form(
        self,
        form_code: str,
        add_fields: List[str] = None,
        section: str = None
    ) -> Dict[str, Any]:
        """Обновление формы."""
        update_info = {
            'form_code': form_code,
            'add_fields': add_fields or [],
            'section': section,
            'updated_at': datetime.now().isoformat()
        }
        self.updated_forms.append(update_info)
        
        return {
            'success': True,
            'form_updated': form_code,
            'fields_added': len(add_fields or [])
        }
    
    def register_custom_widget(
        self,
        dataset: str,
        form: str,
        widget: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Регистрация кастомного виджета."""
        widget_info = {
            'dataset': dataset,
            'form': form,
            'widget_type': widget['type'],
            'component': widget.get('component'),
            'registered_at': datetime.now().isoformat()
        }
        self.registered_widgets.append(widget_info)
        
        return {
            'success': True,
            'widget_registered': widget['type'],
            'dataset': dataset,
            'form': form
        }
    
    def rollback_failed_components(self) -> Dict[str, Any]:
        """Откат неудачных компонентов."""
        self.adapter.rollback_failed_components()
        return {
            'success': True,
            'components_rolled_back': True
        }


# Исключения для Portal Builder
class PortalSyncError(Exception):
    """Ошибка синхронизации портала."""
    
    def __init__(self, component: str, failed_forms: List[str] = None):
        super().__init__(f"Portal sync failed for component: {component}")
        self.component = component
        self.failed_forms = failed_forms or []


class FormValidationError(Exception):
    """Ошибка валидации формы."""
    
    def __init__(self, form_code: str, validation_errors: List[str]):
        super().__init__(f"Form validation failed: {form_code}")
        self.form_code = form_code
        self.validation_errors = validation_errors


class TestPortalBuilderIntegration(unittest.TestCase):
    """Тесты интеграции с Portal Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForPortal()
        
        # Создание тестовой конфигурации портала
        self.portal_config = PortalConfig()
        
        # Настройки для products dataset
        portal_settings = {
            'icon': 'shopping-cart',
            'color': '#4CAF50',
            'list_columns': ['name', 'price', 'category', 'status'],
            'search_fields': ['name', 'description', 'sku'],
            'default_sort': '-created_at'
        }
        
        # Формы для products
        list_form = FormConfig(
            code="product_list",
            name="Product List",
            layout="table"
        )
        list_form.add_component(FormComponent.table([
            {'field': 'name', 'label': 'Name', 'sortable': True},
            {'field': 'price', 'label': 'Price', 'format': 'currency'},
            {'field': 'status', 'label': 'Status', 'badge': True}
        ]))
        
        detail_form = FormConfig(
            code="product_detail",
            name="Product Detail",
            layout="two-column",
            sections=[
                {
                    'title': 'Basic Information',
                    'fields': ['name', 'sku', 'category', 'price']
                },
                {
                    'title': 'Description',
                    'fields': ['description', 'specifications']
                }
            ]
        )
        
        self.portal_config.add_dataset(
            code="portal_products",
            name="Products",
            portal_settings=portal_settings,
            forms={'list': list_form, 'detail': detail_form}
        )
        
        # Навигация
        nav_config = NavigationConfig(
            code="products_menu",
            name="Product Management",
            icon="box"
        )
        nav_config.add_item("All Products", "portal_products", "list")
        nav_config.add_item("Add Product", "portal_products", "create")
        
        self.portal_config.add_navigation(nav_config)
        
        # Личные кабинеты
        self.portal_config.personal_offices = [
            {
                'code': 'manager_office',
                'name': 'Manager Office',
                'roles': ['product_manager'],
                'navigation': ['products_menu']
            }
        ]
    
    def test_portal_structure_sync(self):
        """Тест синхронизации структуры портала."""
        # Выполнение синхронизации
        result = self.client.sync_portal_structure(self.portal_config)
        
        # Проверки
        self.assertEqual(len(result['datasets_created']), 1)
        self.assertEqual(result['datasets_created'][0], 'portal_products')
        
        self.assertEqual(len(result['forms_created']), 2)
        form_types = [form['type'] for form in result['forms_created']]
        self.assertIn('list', form_types)
        self.assertIn('detail', form_types)
        
        self.assertEqual(len(result['navigation_created']), 1)
        self.assertEqual(result['navigation_created'][0]['code'], 'products_menu')
        
        self.assertEqual(len(result['offices_configured']), 1)
        self.assertEqual(result['offices_configured'][0]['code'], 'manager_office')
        
        # Проверка состояния адаптера
        self.assertTrue(self.client.portal_adapter.import_called)
        self.assertIn('portal_products', self.client.portal_adapter.imported_datasets)
    
    def test_automatic_portal_config_generation(self):
        """Тест автоматической генерации конфигурации портала."""
        # Создание mock схемы
        from test_uc005_integration_config import DatasetSchema, AttributeSchema
        
        schema = DatasetSchema(
            code="auto_dataset",
            name="Auto Dataset",
            attributes=[
                AttributeSchema(code="name", name="Name", type="text"),
                AttributeSchema(code="email", name="Email", type="email"),
                AttributeSchema(code="status", name="Status", type="text")
            ]
        )
        
        # Генерация конфигурации
        portal_config = MockPortalBuilder.generate_default_config(schema)
        
        # Проверки
        self.assertIn('name', portal_config['list_columns'])
        self.assertIn('email', portal_config['list_columns'])
        self.assertIn('status', portal_config['list_columns'])
        self.assertIn('created_at', portal_config['list_columns'])
        
        self.assertEqual(portal_config['search_fields'], ['name'])
        
        self.assertIn('list', portal_config['forms'])
        self.assertIn('detail', portal_config['forms'])
        
        self.assertEqual(portal_config['forms']['list']['code'], 'auto_dataset_list')
        self.assertEqual(portal_config['forms']['detail']['code'], 'auto_dataset_detail')


class TestFormBuilderFunctionality(unittest.TestCase):
    """Тесты функциональности Form Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.form_builder = MockFormBuilder()
        self.client = MockB3ClientForPortal()
    
    def test_create_list_form_with_columns(self):
        """Тест создания формы списка с колонками."""
        columns = [
            self.form_builder.column("name", sortable=True, link_to_detail=True),
            self.form_builder.column("category", filterable=True),
            self.form_builder.column("price", format="currency", align="right"),
            self.form_builder.column("stock", format="number", color_rules={
                "low": {"condition": "<10", "color": "red"},
                "normal": {"condition": ">=10", "color": "green"}
            }),
            self.form_builder.action_column([
                {"action": "edit", "icon": "edit"},
                {"action": "delete", "icon": "trash", "confirm": True}
            ])
        ]
        
        filters = [
            self.form_builder.select_filter("category", options_from="categories"),
            self.form_builder.range_filter("price", min_val=0, max_val=1000000),
            self.form_builder.boolean_filter("in_stock")
        ]
        
        # Создание формы
        form = self.form_builder.create_list_form(
            dataset="products",
            columns=columns,
            filters=filters
        )
        
        # Проверки
        self.assertEqual(form.code, "products_list")
        self.assertEqual(form.name, "Products List")
        self.assertEqual(form.layout, "table")
        self.assertEqual(len(form.components), 1)
        self.assertEqual(form.components[0].type, "table")
        
        # Проверка отслеживания создания
        self.assertEqual(len(self.form_builder.created_forms), 1)
        created_form = self.form_builder.created_forms[0]
        self.assertEqual(created_form['dataset'], 'products')
        self.assertEqual(created_form['type'], 'list')
        self.assertEqual(len(created_form['columns']), 5)
        self.assertEqual(len(created_form['filters']), 3)
        
        # Проверка колонок
        self.assertEqual(len(self.form_builder.created_columns), 5)
        name_column = next(col for col in self.form_builder.created_columns if col['field'] == 'name')
        self.assertTrue(name_column['sortable'])
        self.assertTrue(name_column['link_to_detail'])
        
        # Проверка фильтров
        self.assertEqual(len(self.form_builder.created_filters), 3)
        range_filter = next(f for f in self.form_builder.created_filters if f['type'] == 'range')
        self.assertEqual(range_filter['field'], 'price')
        self.assertEqual(range_filter['min'], 0)
        self.assertEqual(range_filter['max'], 1000000)
    
    def test_create_detail_form_with_sections(self):
        """Тест создания детальной формы с секциями."""
        sections = [
            {
                'title': 'Basic Information',
                'fields': ['name', 'sku', 'category']
            },
            {
                'title': 'Pricing',
                'fields': ['price', 'discount', 'tax_rate']
            },
            {
                'title': 'Inventory',
                'fields': ['stock', 'warehouse', 'reorder_level']
            }
        ]
        
        # Создание формы
        form = self.form_builder.create_detail_form(
            dataset="products",
            sections=sections
        )
        
        # Проверки
        self.assertEqual(form.code, "products_detail")
        self.assertEqual(form.name, "Products Detail")
        self.assertEqual(form.layout, "two-column")
        self.assertEqual(len(form.sections), 3)
        
        # Проверка секций
        basic_section = form.sections[0]
        self.assertEqual(basic_section['title'], 'Basic Information')
        self.assertEqual(len(basic_section['fields']), 3)
        self.assertIn('name', basic_section['fields'])
        
        # Проверка отслеживания
        self.assertEqual(len(self.form_builder.created_forms), 1)
        created_form = self.form_builder.created_forms[0]
        self.assertEqual(created_form['type'], 'detail')
        self.assertEqual(len(created_form['sections']), 3)
    
    def test_form_builder_column_configuration(self):
        """Тест конфигурации колонок Form Builder."""
        # Тест различных типов колонок
        text_column = self.form_builder.column("name", "Product Name", sortable=True)
        self.assertEqual(text_column['field'], 'name')
        self.assertEqual(text_column['label'], 'Product Name')
        self.assertTrue(text_column['sortable'])
        self.assertEqual(text_column['align'], 'left')
        
        # Колонка с форматированием
        currency_column = self.form_builder.column(
            "price", 
            "Price", 
            format="currency", 
            align="right",
            sortable=True
        )
        self.assertEqual(currency_column['format'], 'currency')
        self.assertEqual(currency_column['align'], 'right')
        
        # Колонка с цветовыми правилами
        status_column = self.form_builder.column(
            "status",
            color_rules={
                "active": {"condition": "== 'active'", "color": "green"},
                "inactive": {"condition": "== 'inactive'", "color": "red"}
            }
        )
        self.assertEqual(len(status_column['color_rules']), 2)
        self.assertEqual(status_column['color_rules']['active']['color'], 'green')
        
        # Колонка действий
        action_column = self.form_builder.action_column([
            {"action": "view", "icon": "eye"},
            {"action": "edit", "icon": "edit", "condition": "editable"},
            {"action": "delete", "icon": "trash", "confirm": True}
        ])
        self.assertEqual(action_column['field'], '_actions')
        self.assertEqual(action_column['type'], 'actions')
        self.assertEqual(len(action_column['actions']), 3)


class TestPortalManagerOperations(unittest.TestCase):
    """Тесты операций менеджера портала."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForPortal()
        self.portal_manager = self.client.portal
    
    def test_apply_form_configuration(self):
        """Тест применения конфигурации формы."""
        # Создание формы
        form_config = FormConfig(
            code="test_form",
            name="Test Form",
            layout="single-column"
        )
        
        form_config.add_component(FormComponent.table([
            {'field': 'name', 'label': 'Name'},
            {'field': 'email', 'label': 'Email'}
        ]))
        
        # Применение формы
        result = self.portal_manager.apply_form(form_config)
        
        # Проверки
        self.assertTrue(result['success'])
        self.assertEqual(result['form_code'], 'test_form')
        
        # Проверка отслеживания
        self.assertEqual(len(self.portal_manager.applied_forms), 1)
        applied_form = self.portal_manager.applied_forms[0]
        self.assertEqual(applied_form['code'], 'test_form')
        self.assertEqual(applied_form['layout'], 'single-column')
        self.assertEqual(applied_form['components_count'], 1)
    
    def test_add_field_to_dataset(self):
        """Тест добавления поля к dataset."""
        new_field = {
            'code': 'discount_percentage',
            'name': 'Discount %',
            'type': 'number',
            'min': 0,
            'max': 100
        }
        
        # Добавление поля
        result = self.portal_manager.add_field_to_dataset(
            dataset="products",
            field=new_field
        )
        
        # Проверки
        self.assertTrue(result['success'])
        self.assertEqual(result['field_added'], 'discount_percentage')
        self.assertEqual(result['dataset'], 'products')
        
        # Проверка отслеживания
        self.assertEqual(len(self.portal_manager.added_fields), 1)
        added_field = self.portal_manager.added_fields[0]
        self.assertEqual(added_field['dataset'], 'products')
        self.assertEqual(added_field['field_code'], 'discount_percentage')
        self.assertEqual(added_field['field_type'], 'number')
    
    def test_update_form_with_new_fields(self):
        """Тест обновления формы с новыми полями."""
        # Обновление формы
        result = self.portal_manager.update_form(
            form_code="product_detail",
            add_fields=["discount_percentage", "warranty_period"],
            section="Pricing and Terms"
        )
        
        # Проверки
        self.assertTrue(result['success'])
        self.assertEqual(result['form_updated'], 'product_detail')
        self.assertEqual(result['fields_added'], 2)
        
        # Проверка отслеживания
        self.assertEqual(len(self.portal_manager.updated_forms), 1)
        updated_form = self.portal_manager.updated_forms[0]
        self.assertEqual(updated_form['form_code'], 'product_detail')
        self.assertEqual(len(updated_form['add_fields']), 2)
        self.assertIn('discount_percentage', updated_form['add_fields'])
        self.assertEqual(updated_form['section'], 'Pricing and Terms')
    
    def test_register_custom_widget(self):
        """Тест регистрации кастомного виджета."""
        custom_widget = {
            'type': 'custom',
            'component': 'ProductImageGallery',
            'props': {
                'field': 'images',
                'thumbnailSize': 150,
                'enableZoom': True
            }
        }
        
        # Регистрация виджета
        result = self.portal_manager.register_custom_widget(
            dataset="products",
            form="detail",
            widget=custom_widget
        )
        
        # Проверки
        self.assertTrue(result['success'])
        self.assertEqual(result['widget_registered'], 'custom')
        self.assertEqual(result['dataset'], 'products')
        self.assertEqual(result['form'], 'detail')
        
        # Проверка отслеживания
        self.assertEqual(len(self.portal_manager.registered_widgets), 1)
        registered_widget = self.portal_manager.registered_widgets[0]
        self.assertEqual(registered_widget['dataset'], 'products')
        self.assertEqual(registered_widget['widget_type'], 'custom')
        self.assertEqual(registered_widget['component'], 'ProductImageGallery')


class TestPortalErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок Portal Builder."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForPortal()
    
    def test_portal_sync_error_handling(self):
        """Тест обработки ошибки синхронизации портала."""
        # Имитация ошибки синхронизации
        try:
            # В реальной системе здесь была бы ошибка
            raise PortalSyncError("forms", ["product_list", "product_detail"])
        except PortalSyncError as e:
            # Проверка обработки ошибки
            self.assertEqual(e.component, "forms")
            self.assertEqual(len(e.failed_forms), 2)
            self.assertIn("product_list", e.failed_forms)
            
            # Частичный rollback
            rollback_result = self.client.portal.rollback_failed_components()
            self.assertTrue(rollback_result['success'])
            self.assertTrue(rollback_result['components_rolled_back'])
    
    def test_form_validation_error_handling(self):
        """Тест обработки ошибки валидации формы."""
        validation_errors = [
            "Field 'name' is required",
            "Invalid column configuration",
            "Unknown field type: 'custom_type'"
        ]
        
        try:
            # В реальной системе здесь была бы ошибка валидации
            raise FormValidationError("invalid_form", validation_errors)
        except FormValidationError as e:
            # Проверка обработки ошибки
            self.assertEqual(e.form_code, "invalid_form")
            self.assertEqual(len(e.validation_errors), 3)
            self.assertIn("Field 'name' is required", e.validation_errors)
    
    def test_rollback_after_partial_failure(self):
        """Тест отката после частичного сбоя."""
        # Имитация частичного сбоя при синхронизации
        portal_config = PortalConfig()
        portal_config.add_dataset(
            code="failed_dataset",
            name="Failed Dataset",
            portal_settings={'icon': 'error'},
            forms={'list': FormConfig("failed_list", "Failed List")}
        )
        
        # Попытка синхронизации (в реальности могла бы завершиться ошибкой)
        try:
            result = self.client.sync_portal_structure(portal_config)
            
            # Если что-то пошло не так, выполняем rollback
            if any('error' in str(item) for item in result.get('datasets_created', [])):
                rollback_result = self.client.portal.rollback_failed_components()
                self.assertTrue(rollback_result['success'])
                
        except Exception:
            # Rollback при исключении
            rollback_result = self.client.portal.rollback_failed_components()
            self.assertTrue(rollback_result['success'])


class TestPortalUIGeneration(unittest.TestCase):
    """Тесты генерации UI компонентов портала."""
    
    def setUp(self):
        """Настройка тестового окружения."""
        self.client = MockB3ClientForPortal()
        self.form_builder = MockFormBuilder()
    
    def test_complex_table_generation(self):
        """Тест генерации сложной таблицы."""
        # Создание сложной конфигурации таблицы
        columns = [
            self.form_builder.column("name", "Product Name", sortable=True, link_to_detail=True),
            self.form_builder.column("sku", "SKU", sortable=True),
            self.form_builder.column("category", "Category", filterable=True),
            self.form_builder.column("price", "Price", format="currency", align="right", sortable=True),
            self.form_builder.column("stock", "Stock", format="number", color_rules={
                "out_of_stock": {"condition": "== 0", "color": "red"},
                "low_stock": {"condition": "< 10", "color": "orange"},
                "in_stock": {"condition": ">= 10", "color": "green"}
            }),
            self.form_builder.column("status", "Status", color_rules={
                "active": {"condition": "== 'active'", "color": "green"},
                "inactive": {"condition": "== 'inactive'", "color": "gray"},
                "discontinued": {"condition": "== 'discontinued'", "color": "red"}
            }),
            self.form_builder.action_column([
                {"action": "view", "icon": "eye", "tooltip": "View details"},
                {"action": "edit", "icon": "edit", "condition": "user.can_edit", "tooltip": "Edit product"},
                {"action": "duplicate", "icon": "copy", "tooltip": "Duplicate product"},
                {"action": "delete", "icon": "trash", "confirm": True, "condition": "user.can_delete"}
            ])
        ]
        
        filters = [
            self.form_builder.select_filter("category", options_from="product_categories"),
            self.form_builder.select_filter("status", options=[
                {"value": "active", "label": "Active"},
                {"value": "inactive", "label": "Inactive"},
                {"value": "discontinued", "label": "Discontinued"}
            ]),
            self.form_builder.range_filter("price", min_val=0, max_val=10000),
            self.form_builder.range_filter("stock", min_val=0, max_val=1000),
            self.form_builder.boolean_filter("on_sale")
        ]
        
        # Создание формы
        list_form = self.form_builder.create_list_form(
            dataset="complex_products",
            columns=columns,
            filters=filters
        )
        
        # Проверки
        self.assertEqual(len(list_form.components), 1)
        table_component = list_form.components[0]
        self.assertEqual(table_component.type, "table")
        self.assertEqual(len(table_component.config["columns"]), 7)
        
        # Проверка сложных колонок
        stock_column = next(col for col in columns if col['field'] == 'stock')
        self.assertEqual(len(stock_column['color_rules']), 3)
        self.assertEqual(stock_column['color_rules']['out_of_stock']['condition'], '== 0')
        
        action_column = next(col for col in columns if col['field'] == '_actions')
        self.assertEqual(len(action_column['actions']), 4)
        delete_action = next(action for action in action_column['actions'] if action['action'] == 'delete')
        self.assertTrue(delete_action['confirm'])
        self.assertEqual(delete_action['condition'], 'user.can_delete')
        
        # Проверка фильтров
        self.assertEqual(len(filters), 5)
        range_filters = [f for f in filters if f['type'] == 'range']
        self.assertEqual(len(range_filters), 2)
    
    def test_multi_section_detail_form(self):
        """Тест генерации детальной формы с множественными секциями."""
        sections = [
            {
                'title': 'Basic Information',
                'icon': 'info',
                'fields': ['name', 'sku', 'barcode', 'category', 'brand'],
                'layout': 'two-column'
            },
            {
                'title': 'Pricing',
                'icon': 'dollar-sign',
                'fields': ['cost_price', 'selling_price', 'discount', 'tax_rate'],
                'layout': 'two-column'
            },
            {
                'title': 'Inventory',
                'icon': 'package',
                'fields': ['current_stock', 'reserved_stock', 'reorder_level', 'max_stock'],
                'layout': 'two-column'
            },
            {
                'title': 'Description and Specifications',
                'icon': 'file-text',
                'fields': ['short_description', 'full_description', 'specifications', 'features'],
                'layout': 'single-column'
            },
            {
                'title': 'Media',
                'icon': 'image',
                'fields': ['main_image', 'gallery_images', 'product_video'],
                'layout': 'single-column'
            },
            {
                'title': 'SEO and Marketing',
                'icon': 'trending-up',
                'fields': ['meta_title', 'meta_description', 'keywords', 'promotional_text'],
                'layout': 'single-column'
            }
        ]
        
        # Создание детальной формы
        detail_form = self.form_builder.create_detail_form(
            dataset="detailed_products",
            sections=sections
        )
        
        # Проверки
        self.assertEqual(detail_form.code, "detailed_products_detail")
        self.assertEqual(detail_form.layout, "two-column")
        self.assertEqual(len(detail_form.sections), 6)
        
        # Проверка секций
        basic_section = detail_form.sections[0]
        self.assertEqual(basic_section['title'], 'Basic Information')
        self.assertEqual(basic_section['icon'], 'info')
        self.assertEqual(len(basic_section['fields']), 5)
        self.assertEqual(basic_section['layout'], 'two-column')
        
        media_section = next(s for s in detail_form.sections if s['title'] == 'Media')
        self.assertEqual(media_section['layout'], 'single-column')
        self.assertIn('gallery_images', media_section['fields'])
        
        # Проверка отслеживания
        self.assertEqual(len(self.form_builder.created_forms), 1)
        created_form = self.form_builder.created_forms[0]
        self.assertEqual(created_form['type'], 'detail')
        self.assertEqual(len(created_form['sections']), 6)


if __name__ == '__main__':
    unittest.main()