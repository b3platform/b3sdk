"""
Фабрика тестовых данных для интеграционных тестов B3SDK.

Архитектурное решение:
- Централизованное создание всех типов тестовых объектов
- Устраняет дублирование между тестовыми файлами  
- Поддерживает параметризацию для различных сценариев
- Следует принципу DRY и обеспечивает консистентность данных

Паттерны:
- Factory Method для создания специфических типов объектов
- Builder для сложных объектов с множественными конфигурациями
- Strategy для различных типов авторизации

Migration path: При росте можно разделить на специализированные фабрики
"""

import unittest
from typing import Dict, Any, List, Optional, Tuple
from decimal import Decimal
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import uuid


class DatasetType(Enum):
    """Типы datasets для тестирования."""
    USERS = "users"
    TERRITORIES = "territories"
    WASTE_SITES = "waste_sites"
    PARTICIPANTS = "participants"
    TEST = "test"
    DEMO = "demo"


class AuthType(Enum):
    """Типы авторизации для тестирования."""
    CREDENTIALS = "credentials"
    JWT = "jwt"
    TOKEN = "token"


@dataclass
class TestUser:
    """Тестовый пользователь."""
    username: str
    password: str
    email: str
    roles: List[str]
    is_active: bool = True
    created_at: Optional[datetime] = None
    
    def mask_sensitive_data(self) -> Dict[str, Any]:
        """Возвращает данные пользователя без чувствительной информации."""
        return {
            'username': self.username,
            'email': self.email,
            'roles': self.roles,
            'is_active': self.is_active
        }


@dataclass
class TestDataset:
    """Информация о тестовом dataset."""
    name: str
    model_name: Optional[str] = None
    has_data: bool = True
    expected_fields: List[str] = None
    sample_data: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.expected_fields is None:
            self.expected_fields = ['id']
        if self.sample_data is None:
            self.sample_data = {}


@dataclass
class TestAuthCredentials:
    """Учетные данные для тестирования."""
    auth_type: AuthType
    base_url: str
    username: Optional[str] = None
    password: Optional[str] = None
    jwt_payload: Optional[Dict[str, Any]] = None
    private_key: Optional[str] = None
    token: Optional[str] = None
    timeout: float = 30.0


class TestDataFactory:
    """
    Фабрика для создания всех типов тестовых данных.
    
    Централизует создание:
    - Пользователей и учетных данных
    - Данных datasets  
    - Схем и координат
    - Параметров для API запросов
    - Мок объектов для тестирования
    
    Принципы:
    - Один источник истины для тестовых данных
    - Параметризация для различных сценариев
    - Встроенная валидация создаваемых объектов
    - Поддержка как простых, так и сложных конфигураций
    """
    
    def __init__(self):
        """Инициализация фабрики с дефолтными настройками."""
        self._sequence_counters = {}
        self._created_objects = []
    
    # === Пользователи и авторизация ===
    
    def create_test_user(
        self, 
        username: Optional[str] = None,
        password: Optional[str] = None,
        email: Optional[str] = None,
        roles: Optional[List[str]] = None,
        **kwargs
    ) -> TestUser:
        """
        Создает тестового пользователя.
        
        Args:
            username: Имя пользователя (автогенерация если None)
            password: Пароль (дефолтный если None) 
            email: Email (автогенерация если None)
            roles: Роли пользователя
            **kwargs: Дополнительные параметры
            
        Returns:
            TestUser объект
        """
        if username is None:
            seq = self._get_sequence('user')
            username = f"test_user_{seq}"
        
        if password is None:
            password = "test_password_123"
            
        if email is None:
            seq = self._get_sequence('email')
            email = f"test{seq}@example.com"
            
        if roles is None:
            roles = ["user", "test_role"]
        
        user = TestUser(
            username=username,
            password=password,
            email=email,
            roles=roles,
            created_at=datetime.now(),
            **kwargs
        )
        
        self._created_objects.append(user)
        return user
    
    def create_admin_user(self) -> TestUser:
        """Создает пользователя с админскими правами."""
        return self.create_test_user(
            username="test_admin",
            roles=["admin", "superuser", "test_role"]
        )
    
    def create_auth_credentials(
        self,
        auth_type: AuthType,
        base_url: str = "https://app.test.oc.big3.ru",
        **kwargs
    ) -> TestAuthCredentials:
        """
        Создает учетные данные для авторизации.
        
        Args:
            auth_type: Тип авторизации
            base_url: Базовый URL API
            **kwargs: Дополнительные параметры в зависимости от типа
            
        Returns:
            TestAuthCredentials объект
        """
        defaults = {
            'base_url': base_url,
            'auth_type': auth_type,
            'timeout': 30.0
        }
        defaults.update(kwargs)
        
        if auth_type == AuthType.CREDENTIALS:
            defaults.setdefault('username', 'admin')
            defaults.setdefault('password', 'yt45dEkQ')
            
        elif auth_type == AuthType.JWT:
            defaults.setdefault('jwt_payload', self._create_default_jwt_payload())
            defaults.setdefault('private_key', self._create_test_jwt_key())
            
        elif auth_type == AuthType.TOKEN:
            defaults.setdefault('token', self._create_test_token())
        
        return TestAuthCredentials(**defaults)
    
    # === Datasets и схемы ===
    
    def create_test_dataset(
        self,
        dataset_type: DatasetType,
        **kwargs
    ) -> TestDataset:
        """
        Создает информацию о тестовом dataset.
        
        Args:
            dataset_type: Тип dataset
            **kwargs: Дополнительные параметры
            
        Returns:
            TestDataset объект
        """
        defaults = self._get_dataset_defaults(dataset_type)
        defaults.update(kwargs)
        
        return TestDataset(**defaults)
    
    def create_dataset_schema(
        self,
        dataset_name: str,
        fields: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Создает схему для dataset.
        
        Args:
            dataset_name: Название dataset
            fields: Список полей (автогенерация если None)
            
        Returns:
            Словарь со схемой dataset
        """
        if fields is None:
            fields = self._get_default_fields_for_dataset(dataset_name)
        
        schema = {
            'name': dataset_name,
            'fields': [],
            'created_at': datetime.now().isoformat(),
            'version': '1.0'
        }
        
        for field_name in fields:
            field_def = self._create_field_definition(field_name)
            schema['fields'].append(field_def)
        
        return schema
    
    def create_sample_data(
        self,
        dataset_type: DatasetType,
        count: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Создает образцы данных для dataset.
        
        Args:
            dataset_type: Тип dataset
            count: Количество образцов
            
        Returns:
            Список словарей с тестовыми данными
        """
        generator = self._get_data_generator(dataset_type)
        return [generator() for _ in range(count)]
    
    # === Координаты и геоданные ===
    
    def create_coordinates(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Создает тестовые координаты.
        
        Args:
            lat: Широта (автогенерация если None)
            lon: Долгота (автогенерация если None)
            **kwargs: Дополнительные параметры
            
        Returns:
            Словарь с координатами
        """
        if lat is None:
            lat = 55.7558 + (self._get_sequence('lat') * 0.001)  # Moscow area
        if lon is None:
            lon = 37.6176 + (self._get_sequence('lon') * 0.001)
        
        coords = {
            'lat': lat,
            'lon': lon,
            'accuracy': kwargs.get('accuracy', 10.0),
            'altitude': kwargs.get('altitude', None)
        }
        
        return coords
    
    def create_geometry(
        self,
        geometry_type: str = "Point",
        coordinates: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        Создает GeoJSON геометрию.
        
        Args:
            geometry_type: Тип геометрии (Point, LineString, Polygon)
            coordinates: Координаты (автогенерация если None)
            
        Returns:
            GeoJSON объект
        """
        if coordinates is None:
            if geometry_type == "Point":
                coords_dict = self.create_coordinates()
                coordinates = [coords_dict['lon'], coords_dict['lat']]
            else:
                # Для других типов создаем простую геометрию
                base_coords = self.create_coordinates()
                if geometry_type == "LineString":
                    coordinates = [
                        [base_coords['lon'], base_coords['lat']],
                        [base_coords['lon'] + 0.001, base_coords['lat'] + 0.001]
                    ]
                elif geometry_type == "Polygon":
                    coordinates = [[
                        [base_coords['lon'], base_coords['lat']],
                        [base_coords['lon'] + 0.001, base_coords['lat']],
                        [base_coords['lon'] + 0.001, base_coords['lat'] + 0.001],
                        [base_coords['lon'], base_coords['lat'] + 0.001],
                        [base_coords['lon'], base_coords['lat']]  # Замыкаем полигон
                    ]]
        
        return {
            'type': geometry_type,
            'coordinates': coordinates
        }
    
    # === Параметры запросов ===
    
    def create_query_params(
        self,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        ordering: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Создает параметры для API запросов.
        
        Args:
            limit: Ограничение количества результатов
            offset: Смещение для пагинации
            ordering: Поле для сортировки
            filters: Фильтры для применения
            
        Returns:
            Словарь с параметрами запроса
        """
        params = {}
        
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        if ordering is not None:
            params['ordering'] = ordering
        if filters is not None:
            params.update(filters)
        
        return params
    
    def create_pagination_params(
        self,
        page_size: int = 10,
        page_number: int = 1
    ) -> Dict[str, Any]:
        """
        Создает параметры пагинации.
        
        Args:
            page_size: Размер страницы
            page_number: Номер страницы
            
        Returns:
            Словарь с параметрами пагинации
        """
        return {
            'limit': page_size,
            'offset': (page_number - 1) * page_size
        }
    
    # === Приватные методы ===
    
    def _get_sequence(self, name: str) -> int:
        """Получает следующий номер в последовательности."""
        if name not in self._sequence_counters:
            self._sequence_counters[name] = 0
        self._sequence_counters[name] += 1
        return self._sequence_counters[name]
    
    def _get_dataset_defaults(self, dataset_type: DatasetType) -> Dict[str, Any]:
        """Получает дефолтные параметры для типа dataset."""
        defaults_map = {
            DatasetType.USERS: {
                'name': 'users',
                'model_name': 'user',
                'expected_fields': ['id', 'username', 'email', 'is_active'],
                'has_data': True
            },
            DatasetType.TERRITORIES: {
                'name': 'territories',
                'model_name': 'territory',
                'expected_fields': ['id', 'name', 'geometry', 'area'],
                'has_data': True
            },
            DatasetType.WASTE_SITES: {
                'name': 'waste_sites',
                'model_name': 'waste_site',
                'expected_fields': ['id', 'lat', 'lon', 'category', 'container_quantity'],
                'has_data': True
            },
            DatasetType.PARTICIPANTS: {
                'name': 'participants',
                'model_name': 'participant',
                'expected_fields': ['id', 'name', 'organization', 'role'],
                'has_data': True
            },
            DatasetType.TEST: {
                'name': 'test',
                'model_name': 'test',
                'expected_fields': ['id', 'name', 'value'],
                'has_data': False
            },
            DatasetType.DEMO: {
                'name': 'demo',
                'model_name': 'demo',
                'expected_fields': ['id', 'title', 'description'],
                'has_data': False
            }
        }
        
        return defaults_map.get(dataset_type, {
            'name': dataset_type.value,
            'expected_fields': ['id'],
            'has_data': False
        })
    
    def _get_default_fields_for_dataset(self, dataset_name: str) -> List[str]:
        """Получает дефолтные поля для dataset по имени."""
        field_map = {
            'users': ['id', 'username', 'email', 'first_name', 'last_name', 'is_active'],
            'territories': ['id', 'name', 'geometry', 'area', 'population'],
            'waste_sites': ['id', 'lat', 'lon', 'category', 'container_quantity', 'ag_exists'],
            'participants': ['id', 'name', 'organization', 'role', 'contact_info']
        }
        
        return field_map.get(dataset_name, ['id', 'name'])
    
    def _create_field_definition(self, field_name: str) -> Dict[str, Any]:
        """Создает определение поля для схемы."""
        type_map = {
            'id': 'integer',
            'name': 'string',
            'username': 'string',
            'email': 'string',
            'lat': 'float',
            'lon': 'float',
            'category': 'integer',
            'is_active': 'boolean',
            'container_quantity': 'integer',
            'ag_exists': 'boolean',
            'geometry': 'geometry',
            'area': 'float',
            'population': 'integer'
        }
        
        field_type = type_map.get(field_name, 'string')
        
        definition = {
            'name': field_name,
            'type': field_type,
            'required': field_name == 'id',
            'nullable': field_name != 'id'
        }
        
        # Добавляем специфичные для типа параметры
        if field_type == 'string':
            definition['max_length'] = 255
        elif field_type == 'float':
            definition['precision'] = 6
            definition['scale'] = 2
        
        return definition
    
    def _get_data_generator(self, dataset_type: DatasetType):
        """Получает функцию-генератор данных для типа dataset."""
        generators = {
            DatasetType.USERS: self._generate_user_data,
            DatasetType.TERRITORIES: self._generate_territory_data,
            DatasetType.WASTE_SITES: self._generate_waste_site_data,
            DatasetType.PARTICIPANTS: self._generate_participant_data,
            DatasetType.TEST: self._generate_test_data,
            DatasetType.DEMO: self._generate_demo_data
        }
        
        return generators.get(dataset_type, self._generate_generic_data)
    
    def _generate_user_data(self) -> Dict[str, Any]:
        """Генерирует данные пользователя."""
        seq = self._get_sequence('user_data')
        return {
            'id': seq,
            'username': f'user_{seq}',
            'email': f'user{seq}@example.com',
            'first_name': f'User{seq}',
            'last_name': f'LastName{seq}',
            'is_active': True
        }
    
    def _generate_territory_data(self) -> Dict[str, Any]:
        """Генерирует данные территории."""
        seq = self._get_sequence('territory_data')
        geometry = self.create_geometry("Polygon")
        return {
            'id': seq,
            'name': f'Territory {seq}',
            'geometry': geometry,
            'area': 1000.0 + seq * 100,
            'population': 5000 + seq * 500
        }
    
    def _generate_waste_site_data(self) -> Dict[str, Any]:
        """Генерирует данные площадки отходов."""
        seq = self._get_sequence('waste_site_data')
        coords = self.create_coordinates()
        return {
            'id': seq,
            'lat': coords['lat'],
            'lon': coords['lon'],
            'category': seq % 5 + 1,  # Категории 1-5
            'container_quantity': seq % 10 + 1,
            'ag_exists': seq % 2 == 0
        }
    
    def _generate_participant_data(self) -> Dict[str, Any]:
        """Генерирует данные участника."""
        seq = self._get_sequence('participant_data')
        return {
            'id': seq,
            'name': f'Participant {seq}',
            'organization': f'Organization {seq}',
            'role': ['admin', 'user', 'manager'][seq % 3],
            'contact_info': f'contact{seq}@org.com'
        }
    
    def _generate_test_data(self) -> Dict[str, Any]:
        """Генерирует тестовые данные."""
        seq = self._get_sequence('test_data')
        return {
            'id': seq,
            'name': f'Test {seq}',
            'value': f'test_value_{seq}'
        }
    
    def _generate_demo_data(self) -> Dict[str, Any]:
        """Генерирует демо данные."""
        seq = self._get_sequence('demo_data')
        return {
            'id': seq,
            'title': f'Demo Item {seq}',
            'description': f'This is demo item number {seq}'
        }
    
    def _generate_generic_data(self) -> Dict[str, Any]:
        """Генерирует общие данные."""
        seq = self._get_sequence('generic_data')
        return {
            'id': seq,
            'name': f'Item {seq}'
        }
    
    def _create_default_jwt_payload(self) -> Dict[str, Any]:
        """Создает дефолтный payload для JWT."""
        return {
            "user": {
                "email": "test@example.com",
                "esiaId": "test-esia-id-123"
            },
            "roles": ["admin", "test_role"],
            "org": {
                "inn": "1234567890",
                "name": "Test Organization"
            }
        }
    
    def _create_test_jwt_key(self) -> str:
        """Создает тестовый JWT ключ."""
        # В реальной ситуации это был бы настоящий приватный ключ
        return "test_jwt_private_key_placeholder"
    
    def _create_test_token(self) -> str:
        """Создает тестовый токен."""
        return f"test_token_{uuid.uuid4().hex[:16]}"
    
    # === Методы управления ===
    
    def reset_sequences(self):
        """Сбрасывает все счетчики последовательностей."""
        self._sequence_counters.clear()
    
    def get_created_objects(self) -> List[Any]:
        """Возвращает список всех созданных объектов."""
        return self._created_objects.copy()
    
    def clear_created_objects(self):
        """Очищает список созданных объектов."""
        self._created_objects.clear()


# Глобальный экземпляр фабрики для переиспользования
test_data_factory = TestDataFactory()


# Convenience функции для быстрого создания объектов
def create_test_user(**kwargs) -> TestUser:
    """Convenience функция для создания тестового пользователя."""
    return test_data_factory.create_test_user(**kwargs)


def create_test_dataset(dataset_type: DatasetType, **kwargs) -> TestDataset:
    """Convenience функция для создания тестового dataset."""
    return test_data_factory.create_test_dataset(dataset_type, **kwargs)


def create_auth_credentials(auth_type: AuthType, **kwargs) -> TestAuthCredentials:
    """Convenience функция для создания учетных данных."""
    return test_data_factory.create_auth_credentials(auth_type, **kwargs)


def create_coordinates(**kwargs) -> Dict[str, Any]:
    """Convenience функция для создания координат."""
    return test_data_factory.create_coordinates(**kwargs)