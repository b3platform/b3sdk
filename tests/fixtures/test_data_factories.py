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
    company = Faker('company')
    status = factory.Iterator(['lead', 'customer', 'partner', 'inactive'])
    
    @factory.lazy_attribute
    def attrs_vals(self) -> Dict[str, Any]:
        """Генерация данных контакта."""
        return {
            'email': factory.Faker('company_email').generate(),
            'phone': factory.Faker('phone_number').generate(),
            'position': factory.Faker('job').generate(),
            'address': {
                'street': factory.Faker('street_address').generate(),
                'city': factory.Faker('city').generate(),
                'country': factory.Faker('country').generate(),
                'postcode': factory.Faker('postcode').generate()
            },
            'tags': random.sample(['vip', 'new', 'active', 'potential', 'partner'], 
                                 random.randint(0, 3)),
            'last_contact_date': factory.Faker('date_this_year').generate().isoformat(),
            'crm_data': {
                'source': factory.Iterator(['website', 'referral', 'cold_call', 'event']).generate(),
                'pipeline_stage': factory.Iterator(['new', 'qualified', 'proposal', 'negotiation', 'won', 'lost']).generate(),
                'deal_value': round(random.uniform(10000, 1000000), 2),
                'probability': random.randint(0, 100)
            }
        }


class EventFactory(BaseFactory):
    """Фабрика для создания событий (UC-003: Event-driven)."""
    
    class Meta:
        model = dict
    
    event_type = factory.Iterator(['created', 'updated', 'deleted', 'status_changed'])
    dataset_code = factory.Iterator(['territories', 'products', 'contacts'])
    object_id = factory.Sequence(lambda n: n + 1)
    user_id = factory.LazyFunction(lambda: random.randint(1, 100))
    
    @factory.lazy_attribute
    def timestamp(self) -> str:
        """Генерация временной метки события."""
        delta = timedelta(minutes=random.randint(0, 60*24*7))  # До недели назад
        return (datetime.now() - delta).isoformat()
    
    @factory.lazy_attribute
    def data(self) -> Dict[str, Any]:
        """Генерация данных события."""
        if self.event_type == 'created':
            if self.dataset_code == 'territories':
                return TerritoryFactory()
            elif self.dataset_code == 'products':
                return ProductFactory()
            else:
                return ContactFactory()
        
        elif self.event_type == 'updated':
            return {
                'old': {'status': 'active', 'updated_at': self.timestamp},
                'new': {'status': 'inactive', 'updated_at': datetime.now().isoformat()},
                'changed_fields': ['status', 'updated_at']
            }
        
        elif self.event_type == 'deleted':
            return {
                'deleted_id': self.object_id,
                'deleted_at': self.timestamp,
                'deleted_by': self.user_id
            }
        
        else:  # status_changed
            return {
                'old_status': 'new',
                'new_status': 'active',
                'changed_at': self.timestamp,
                'changed_by': self.user_id,
                'reason': factory.Faker('sentence').generate()
            }


# Вспомогательные функции для создания тестовых данных

def create_test_dataset_items(count: int = 10, item_type: str = 'territory') -> List[Dict[str, Any]]:
    """Создание списка тестовых элементов dataset."""
    if item_type == 'territory':
        return TerritoryFactory.create_batch(count)
    elif item_type == 'product':
        return ProductFactory.create_batch(count)
    elif item_type == 'contact':
        return ContactFactory.create_batch(count)
    else:
        return DatasetItemFactory.create_batch(count)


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


def create_test_error_response(status_code: int = 400, message: str = "Bad request") -> Dict[str, Any]:
    """Создание тестового ответа с ошибкой."""
    return {
        'status_code': status_code,
        'headers': {'Content-Type': 'application/json'},
        'json': {'error': message, 'details': {}},
        'success': False
    }


def create_test_validation_error(field_errors: Dict[str, List[str]]) -> Dict[str, Any]:
    """Создание ошибки валидации."""
    return create_test_error_response(400, 'Validation failed') | {
        'json': {
            'error': 'Validation failed',
            'validation_errors': field_errors
        }
    }