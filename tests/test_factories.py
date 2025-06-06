"""
Фабрики для создания тестовых данных используя factory-boy.
Поддерживает генерацию данных для всех пользовательских историй B3Client.
"""

from typing import Dict, Any, List, Optional
import factory
from factory import Faker, SubFactory, LazyFunction
from datetime import datetime, timedelta
import random
import uuid


class BaseFactory(factory.Factory):
    """Базовая фабрика с общими полями для всех сущностей."""
    
    id = factory.Sequence(lambda n: n + 1)
    created_at = LazyFunction(lambda: datetime.now().isoformat())
    updated_at = LazyFunction(lambda: datetime.now().isoformat())


class DatasetItemFactory(BaseFactory):
    """Фабрика для создания базовых элементов dataset."""
    
    class Meta:
        model = dict
    
    name = Faker('company')
    type = factory.Iterator(['city', 'region', 'country'])
    status = factory.Iterator(['new', 'active', 'inactive'])
    attrs_vals = factory.LazyFunction(lambda: {})


class TerritoryFactory(DatasetItemFactory):
    """Фабрика для создания территорий (UC-001: CRUD операции)."""
    
    name = Faker('city')
    type = 'city'
    population = factory.LazyFunction(lambda: random.randint(50000, 15000000))
    
    @factory.lazy_attribute
    def attrs_vals(self) -> Dict[str, Any]:
        """Генерация дополнительных атрибутов для территории."""
        return {
            'region_code': str(random.randint(1, 99)).zfill(2),
            'timezone': factory.Faker('timezone').generate(),
            'coordinates': {
                'lat': float(factory.Faker('latitude').generate()),
                'lon': float(factory.Faker('longitude').generate())
            },
            'federal_district': factory.Iterator([
                'ЦФО', 'СЗФО', 'ЮФО', 'СКФО', 'ПФО', 'УФО', 'СФО', 'ДВФО'
            ]).generate()
        }


class ProductFactory(DatasetItemFactory):
    """Фабрика для товаров (UC-006: Portal Builder, UC-007: EAV)."""
    
    name = Faker('catch_phrase')
    type = 'product'
    sku = factory.LazyFunction(lambda: f"SKU-{uuid.uuid4().hex[:8].upper()}")
    category = factory.Iterator(['electronics', 'clothing', 'books', 'home'])
    price = factory.LazyFunction(lambda: round(random.uniform(100, 100000), 2))
    
    @factory.lazy_attribute
    def attrs_vals(self) -> Dict[str, Any]:
        """Генерация расширенных атрибутов товара."""
        return {
            'brand': factory.Faker('company').generate(),
            'description': factory.Faker('text', max_nb_chars=500).generate(),
            'features': factory.LazyFunction(lambda: random.sample([
                'waterproof', 'wireless', 'bluetooth', 'eco-friendly', 
                'premium', 'limited_edition', '5G', 'premium_quality'
            ], random.randint(1, 4))),
            'specifications': {
                'weight_g': random.randint(50, 5000),
                'dimensions': {
                    'width': random.randint(10, 500),
                    'height': random.randint(10, 500),
                    'depth': random.randint(10, 200)
                },
                'material': factory.Iterator([
                    'plastic', 'metal', 'glass', 'ceramic', 'fabric'
                ]).generate()
            },
            'ratings': {
                'average': round(random.uniform(1.0, 5.0), 1),
                'count': random.randint(0, 10000)
            }
        }


class ContactFactory(DatasetItemFactory):
    """Фабрика для контактов CRM (UC-005: Конфигурация интеграции)."""
    
    name = Faker('name')
    type = 'contact'
    external_id = factory.LazyFunction(lambda: f"EXT-{uuid.uuid4().hex[:12].upper()}")
    full_name = Faker('name')
    email = Faker('email')
    phone = Faker('phone_number')
    
    @factory.lazy_attribute
    def attrs_vals(self) -> Dict[str, Any]:
        """Дополнительные атрибуты контакта."""
        return {
            'company': factory.Faker('company').generate(),
            'position': factory.Faker('job').generate(),
            'tags': factory.LazyFunction(lambda: random.sample([
                'lead', 'client', 'prospect', 'partner', 'vip'
            ], random.randint(1, 3))),
            'source': factory.Iterator([
                'website', 'phone', 'email', 'referral', 'social'
            ]).generate(),
            'notes': factory.Faker('text', max_nb_chars=200).generate()
        }


class EventDataFactory(BaseFactory):
    """Фабрика для данных событий (UC-003: Event-driven интеграция)."""
    
    class Meta:
        model = dict
    
    event_type = factory.Iterator(['create', 'update', 'delete'])
    dataset_code = factory.Iterator(['territories', 'products', 'contacts'])
    object_id = factory.Sequence(lambda n: n + 1)
    
    @factory.lazy_attribute
    def event_data(self) -> Dict[str, Any]:
        """Данные события в зависимости от типа."""
        if self.dataset_code == 'territories':
            return TerritoryFactory.build()
        elif self.dataset_code == 'products':
            return ProductFactory.build()
        else:
            return ContactFactory.build()
    
    timestamp = LazyFunction(lambda: datetime.now().isoformat())
    user_id = factory.LazyFunction(lambda: random.randint(1, 1000))


class BulkOperationDataFactory(factory.Factory):
    """Фабрика для данных массовых операций (UC-004)."""
    
    class Meta:
        model = dict
    
    @classmethod
    def create_bulk_items(cls, count: int = 100, item_type: str = 'territory') -> List[Dict[str, Any]]:
        """Создание списка элементов для массовых операций."""
        if item_type == 'territory':
            return [TerritoryFactory.build() for _ in range(count)]
        elif item_type == 'product':
            return [ProductFactory.build() for _ in range(count)]
        else:
            return [ContactFactory.build() for _ in range(count)]
    
    @classmethod
    def create_bulk_updates(cls, ids: List[int], updates: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Создание данных для массового обновления."""
        return [
            {
                'id': obj_id,
                'fields': {**updates, 'updated_at': datetime.now().isoformat()}
            }
            for obj_id in ids
        ]


class QueryFilterFactory(factory.Factory):
    """Фабрика для создания тестовых фильтров (UC-002: Query Builder)."""
    
    class Meta:
        model = dict
    
    @classmethod 
    def create_simple_filter(cls) -> Dict[str, Any]:
        """Создание простого фильтра."""
        return {
            'field': factory.Iterator(['name', 'type', 'status']).generate(),
            'operator': factory.Iterator(['==', '!=', '>', '<', 'contains']).generate(),
            'value': factory.Iterator(['test', 'active', 100]).generate()
        }
    
    @classmethod
    def create_complex_filter(cls) -> Dict[str, Any]:
        """Создание сложного фильтра с вложенными условиями."""
        return {
            'and': [
                {'field': 'type', 'operator': '==', 'value': 'city'},
                {'field': 'population', 'operator': '>', 'value': 1000000},
                {
                    'or': [
                        {'field': 'attrs_vals.federal_district', 'operator': '==', 'value': 'ЦФО'},
                        {'field': 'attrs_vals.federal_district', 'operator': '==', 'value': 'СЗФО'}
                    ]
                }
            ]
        }


class IntegrationConfigFactory(factory.Factory):
    """Фабрика для конфигурации интеграции (UC-005)."""
    
    class Meta:
        model = dict
    
    code = factory.LazyFunction(lambda: f"integration_{uuid.uuid4().hex[:8]}")
    name = Faker('catch_phrase')
    description = Faker('text', max_nb_chars=200)
    
    @factory.lazy_attribute
    def settings(self) -> Dict[str, Any]:
        """Настройки интеграции."""
        return {
            'ACCESS_TOKEN': f"token_{uuid.uuid4().hex}",
            'HOST': 'api.big3.ru',
            'RABBITMQ_URL': 'amqp://localhost:5672',
            'LOG_LEVEL': 'INFO',
            'RETRY_POLICY': {
                'max_retries': 3,
                'backoff_factor': 2
            }
        }
    
    @factory.lazy_attribute
    def schemas(self) -> List[Dict[str, Any]]:
        """Схемы datasets для интеграции."""
        return [
            {
                'code': f"{self.code}_items",
                'name': f"{self.name} Items",
                'attributes': [
                    {
                        'code': 'external_id',
                        'name': 'External ID',
                        'type': 'text',
                        'required': True,
                        'unique': True
                    },
                    {
                        'code': 'name',
                        'name': 'Name',
                        'type': 'text',
                        'required': True
                    },
                    {
                        'code': 'status',
                        'name': 'Status',
                        'type': 'enum',
                        'values': ['new', 'synced', 'error']
                    }
                ],
                'statuses': [
                    {'code': 'new', 'name': 'Новый'},
                    {'code': 'synced', 'name': 'Синхронизирован'},
                    {'code': 'error', 'name': 'Ошибка'}
                ]
            }
        ]
    
    @factory.lazy_attribute
    def permissions(self) -> List[str]:
        """Права доступа для интеграции."""
        dataset_code = f"{self.code}_items"
        return [
            f"datasets.{dataset_code}.create",
            f"datasets.{dataset_code}.read", 
            f"datasets.{dataset_code}.update",
            f"datasets.{dataset_code}.delete"
        ]


class PortalConfigFactory(factory.Factory):
    """Фабрика для конфигурации Portal Builder (UC-006)."""
    
    class Meta:
        model = dict
    
    @factory.lazy_attribute
    def portal_settings(self) -> Dict[str, Any]:
        """Настройки портала для dataset."""
        return {
            'icon': factory.Iterator(['shopping-cart', 'users', 'map', 'file']).generate(),
            'color': factory.Iterator(['#4CAF50', '#2196F3', '#FF9800', '#9C27B0']).generate(),
            'list_columns': ['name', 'type', 'status', 'created_at'],
            'search_fields': ['name', 'description'],
            'default_sort': '-created_at'
        }
    
    @factory.lazy_attribute
    def forms_config(self) -> Dict[str, Any]:
        """Конфигурация форм для портала."""
        return {
            'list': {
                'code': f"list_{uuid.uuid4().hex[:8]}",
                'name': 'Список элементов',
                'components': [
                    {
                        'type': 'table',
                        'columns': [
                            {'field': 'name', 'label': 'Название', 'sortable': True},
                            {'field': 'type', 'label': 'Тип', 'filterable': True},
                            {'field': 'status', 'label': 'Статус', 'badge': True}
                        ]
                    }
                ]
            },
            'detail': {
                'code': f"detail_{uuid.uuid4().hex[:8]}",
                'name': 'Детальная форма',
                'layout': 'two-column',
                'sections': [
                    {
                        'title': 'Основная информация',
                        'fields': ['name', 'type', 'status']
                    },
                    {
                        'title': 'Дополнительно',
                        'fields': ['attrs_vals', 'created_at']
                    }
                ]
            }
        }


class MockTransportFactory(factory.Factory):
    """Фабрика для создания mock объектов транспорта."""
    
    class Meta:
        model = dict
    
    @classmethod
    def create_success_response(cls, data: Any) -> Dict[str, Any]:
        """Создание успешного ответа API."""
        return {
            'status_code': 200,
            'headers': {'Content-Type': 'application/json'},
            'json': data,
            'success': True
        }
    
    @classmethod  
    def create_error_response(cls, status_code: int, message: str) -> Dict[str, Any]:
        """Создание ответа с ошибкой."""
        return {
            'status_code': status_code,
            'headers': {'Content-Type': 'application/json'},
            'json': {'error': message, 'details': {}},
            'success': False
        }
    
    @classmethod
    def create_validation_error(cls, field_errors: Dict[str, List[str]]) -> Dict[str, Any]:
        """Создание ошибки валидации."""
        return cls.create_error_response(400, 'Validation failed') | {
            'json': {
                'error': 'Validation failed',
                'validation_errors': field_errors
            }
        }


# Вспомогательные функции для создания тестовых данных

def create_test_dataset_items(count: int = 10, item_type: str = 'territory') -> List[Dict[str, Any]]:
    """Создание списка тестовых элементов dataset."""
    return BulkOperationDataFactory.create_bulk_items(count, item_type)


def create_test_pagination_data(total: int = 100, page_size: int = 20) -> Dict[str, Any]:
    """Создание данных для тестирования пагинации."""
    return {
        'total': total,
        'page_size': page_size,
        'pages_count': (total + page_size - 1) // page_size,
        'current_page': 1,
        'has_next': total > page_size,
        'has_prev': False
    }


def create_test_bulk_result(success_count: int, error_count: int = 0) -> Dict[str, Any]:
    """Создание результата массовой операции."""
    total = success_count + error_count
    return {
        'total': total,
        'success_count': success_count,
        'error_count': error_count,
        'duration_seconds': round(random.uniform(1.0, 10.0), 2),
        'items_per_second': round(total / random.uniform(1.0, 10.0), 1) if total > 0 else 0,
        'created_ids': list(range(1, success_count + 1)),
        'errors': [
            {
                'index': success_count + i,
                'message': f'Validation error {i}',
                'error_type': 'validation',
                'item': {'name': f'invalid_item_{i}'}
            }
            for i in range(error_count)
        ]
    }