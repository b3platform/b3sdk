"""
Фабрики для создания тестовых данных используя factory-boy.
Интегрированы с реальными схемами для валидации данных.
"""

from typing import Dict, Any, List, Optional, Type
import factory
from factory import Faker, SubFactory, LazyFunction, LazyAttribute
from datetime import datetime, timedelta
import random
import uuid
import json
from pathlib import Path

from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._core.dataset_schema import DatasetSchema
from tests.constants import TestDatasets


class SchemaAwareFactory(factory.Factory):
    """Базовая фабрика с поддержкой схем."""
    
    class Meta:
        model = dict
    
    @classmethod
    def _get_schema(cls, dataset_code: str) -> Optional[DatasetSchema]:
        """Получить схему для датасета."""
        try:
            return DatasetRegistry.get_schema(dataset_code)
        except:
            return None
    
    @classmethod
    def _get_enum_values(cls, schema: DatasetSchema, field_code: str) -> Optional[List[str]]:
        """Получить допустимые значения для enum поля."""
        field = next((f for f in schema.get_fields() if f.code == field_code), None)
        if field and field.field_type == 'enum':
            return field.enum_values
        return None
    
    @classmethod
    def _get_required_fields(cls, schema: DatasetSchema) -> List[str]:
        """Получить список обязательных полей."""
        return [f.code for f in schema.get_fields() if f.required]


class WasteSiteFactory(SchemaAwareFactory):
    """Фабрика для создания МНО (мест накопления отходов)."""
    
    class Meta:
        model = dict
    
    @classmethod
    def _build(cls, model_class, **kwargs):
        """Построение с учетом схемы."""
        schema = cls._get_schema(TestDatasets.WASTE_SITE.value)
        
        # Базовые данные
        data = {
            'address': kwargs.get('address', f"г. Москва, ул. {random.choice(['Ленина', 'Мира', 'Садовая'])}, д. {random.randint(1, 100)}"),
            'category': kwargs.get('category', '2'),  # По умолчанию категория 2
        }
        
        # Если есть схема, используем валидные значения для enum
        if schema:
            category_values = cls._get_enum_values(schema, 'category')
            if category_values and 'category' not in kwargs:
                data['category'] = random.choice(category_values)
        
        # Необязательные поля
        if kwargs.get('with_coordinates', random.choice([True, False])):
            data['lat'] = kwargs.get('lat', round(55.0 + random.uniform(0, 1), 6))
            data['lon'] = kwargs.get('lon', round(37.0 + random.uniform(0, 1), 6))
        
        if kwargs.get('with_containers', True):
            data['container_quantity'] = kwargs.get('container_quantity', random.randint(1, 10))
            data['waste_volume'] = kwargs.get('waste_volume', round(data.get('container_quantity', 1) * random.uniform(2.0, 5.0), 1))
        
        # is_deleted по умолчанию False
        data['is_deleted'] = kwargs.get('is_deleted', False)
        
        # Добавляем все переданные параметры
        data.update({k: v for k, v in kwargs.items() if k not in ['with_coordinates', 'with_containers']})
        
        return data
    
    @classmethod
    def create_batch(cls, size, **kwargs):
        """Создать несколько МНО."""
        return [cls._build(dict, **kwargs) for _ in range(size)]


class ParticipantFactory(SchemaAwareFactory):
    """Фабрика для создания участников."""
    
    class Meta:
        model = dict
    
    @classmethod
    def _build(cls, model_class, **kwargs):
        """Построение с учетом схемы."""
        schema = cls._get_schema(TestDatasets.PARTICIPANTS.value)
        
        # Определяем тип организации
        ownership_mode = kwargs.get('ownership_mode', 'ООО')
        if schema:
            ownership_values = cls._get_enum_values(schema, 'ownership_mode')
            if ownership_values and 'ownership_mode' not in kwargs:
                ownership_mode = random.choice(ownership_values)
        
        # Базовые данные
        company_names = [
            'Ромашка', 'Василек', 'Незабудка', 'Подсолнух', 'Лилия',
            'Роза', 'Тюльпан', 'Гвоздика', 'Ирис', 'Орхидея'
        ]
        base_name = kwargs.get('base_name', random.choice(company_names))
        
        data = {
            'name': kwargs.get('name', f'{ownership_mode} "{base_name}"'),
            'inn': kwargs.get('inn', cls._generate_inn(ownership_mode)),
            'ownership_mode': ownership_mode,
        }
        
        # КПП для организаций (не для ИП)
        if ownership_mode != 'ИП' and kwargs.get('with_kpp', True):
            data['kpp'] = kwargs.get('kpp', cls._generate_kpp())
        
        # Необязательные поля
        if kwargs.get('with_details', random.choice([True, False])):
            data['short_name'] = kwargs.get('short_name', base_name)
            data['is_active'] = kwargs.get('is_active', True)
            data['is_resident'] = kwargs.get('is_resident', True)
        
        if kwargs.get('with_registration_date', random.choice([True, False])):
            # Дата регистрации в прошлом
            days_ago = random.randint(30, 3650)  # От месяца до 10 лет
            reg_date = datetime.now() - timedelta(days=days_ago)
            data['registration_date'] = kwargs.get('registration_date', reg_date.strftime('%Y-%m-%d'))
        
        if kwargs.get('with_email', random.choice([True, False])):
            data['email'] = kwargs.get('email', f'info@{base_name.lower()}.ru')
        
        if kwargs.get('with_comment', False):
            data['comment'] = kwargs.get('comment', f'Тестовый участник {base_name}')
        
        # Добавляем все переданные параметры
        data.update({k: v for k, v in kwargs.items() 
                    if k not in ['with_kpp', 'with_details', 'with_registration_date', 
                                'with_email', 'with_comment', 'base_name']})
        
        return data
    
    @staticmethod
    def _generate_inn(ownership_mode: str) -> str:
        """Генерация валидного ИНН."""
        if ownership_mode == 'ИП':
            # ИНН физлица - 12 цифр
            return ''.join([str(random.randint(0, 9)) for _ in range(12)])
        else:
            # ИНН юрлица - 10 цифр
            return ''.join([str(random.randint(0, 9)) for _ in range(10)])
    
    @staticmethod
    def _generate_kpp() -> str:
        """Генерация КПП."""
        return ''.join([str(random.randint(0, 9)) for _ in range(9)])
    
    @classmethod
    def create_batch(cls, size, **kwargs):
        """Создать несколько участников."""
        return [cls._build(dict, **kwargs) for _ in range(size)]


class EmployeeFactory(SchemaAwareFactory):
    """Фабрика для создания сотрудников."""
    
    class Meta:
        model = dict
    
    @classmethod
    def _build(cls, model_class, **kwargs):
        """Построение данных сотрудника."""
        first_names = ['Иван', 'Петр', 'Мария', 'Анна', 'Сергей', 'Елена', 'Александр', 'Ольга']
        last_names = ['Иванов', 'Петров', 'Сидоров', 'Смирнова', 'Козлов', 'Попова', 'Новиков']
        patronymics = ['Иванович', 'Петрович', 'Сергеевич', 'Александровна', 'Владимировна']
        
        first_name = kwargs.get('first_name', random.choice(first_names))
        last_name = kwargs.get('last_name', random.choice(last_names))
        patronymic = kwargs.get('patronymic', random.choice(patronymics))
        
        full_name = f'{last_name} {first_name} {patronymic}'
        
        data = {
            'name': kwargs.get('name', full_name),
            'email': kwargs.get('email', f'{last_name.lower()}.{first_name.lower()}@company.ru'),
        }
        
        # Необязательные поля
        if kwargs.get('with_department', True):
            departments = ['IT', 'Бухгалтерия', 'Продажи', 'HR', 'Производство', 'Логистика']
            data['department'] = kwargs.get('department', random.choice(departments))
        
        data['is_active'] = kwargs.get('is_active', True)
        
        # Добавляем все переданные параметры
        data.update({k: v for k, v in kwargs.items() 
                    if k not in ['first_name', 'last_name', 'patronymic', 'with_department']})
        
        return data
    
    @classmethod
    def create_batch(cls, size, **kwargs):
        """Создать несколько сотрудников."""
        return [cls._build(dict, **kwargs) for _ in range(size)]


class ValidatedDataFactory:
    """Фабрика для создания данных с гарантированной валидацией по схеме."""
    
    @staticmethod
    def create_valid_waste_site(**overrides) -> Dict[str, Any]:
        """Создать валидные данные МНО."""
        return WasteSiteFactory._build(dict, **overrides)
    
    @staticmethod
    def create_valid_participant(**overrides) -> Dict[str, Any]:
        """Создать валидные данные участника."""
        return ParticipantFactory._build(dict, **overrides)
    
    @staticmethod
    def create_valid_employee(**overrides) -> Dict[str, Any]:
        """Создать валидные данные сотрудника."""
        return EmployeeFactory._build(dict, **overrides)
    
    @staticmethod
    def create_invalid_data(dataset_code: str, error_type: str = 'missing_required') -> Dict[str, Any]:
        """Создать невалидные данные для тестирования валидации."""
        if dataset_code == TestDatasets.WASTE_SITE.value:
            if error_type == 'missing_required':
                return {'category': '1'}  # Нет обязательного address
            elif error_type == 'invalid_enum':
                return {'address': 'Адрес', 'category': '99'}  # Невалидная категория
            elif error_type == 'wrong_type':
                return {'address': 'Адрес', 'category': '1', 'container_quantity': 'много'}
        
        elif dataset_code == TestDatasets.PARTICIPANTS.value:
            if error_type == 'missing_required':
                return {'name': 'ООО Тест'}  # Нет inn и ownership_mode
            elif error_type == 'invalid_enum':
                return {'name': 'Тест', 'inn': '1234567890', 'ownership_mode': 'ЗАО'}
            elif error_type == 'wrong_type':
                return {'name': 'Тест', 'inn': '1234567890', 'ownership_mode': 'ООО', 'is_active': 'да'}
        
        return {}


# Утилиты для массовых операций

def create_bulk_test_data(dataset_code: str, count: int, 
                         valid_percentage: float = 0.8) -> List[Dict[str, Any]]:
    """
    Создать данные для тестирования массовых операций.
    
    Args:
        dataset_code: Код датасета
        count: Количество записей
        valid_percentage: Процент валидных записей (0.0 - 1.0)
    
    Returns:
        Список с валидными и невалидными данными
    """
    valid_count = int(count * valid_percentage)
    invalid_count = count - valid_count
    
    data = []
    
    # Валидные данные
    if dataset_code == TestDatasets.WASTE_SITE.value:
        data.extend(WasteSiteFactory.create_batch(valid_count))
    elif dataset_code == TestDatasets.PARTICIPANTS.value:
        data.extend(ParticipantFactory.create_batch(valid_count))
    elif dataset_code == TestDatasets.EMPLOYEES.value:
        data.extend(EmployeeFactory.create_batch(valid_count))
    
    # Невалидные данные разных типов
    error_types = ['missing_required', 'invalid_enum', 'wrong_type']
    for i in range(invalid_count):
        error_type = error_types[i % len(error_types)]
        data.append(ValidatedDataFactory.create_invalid_data(dataset_code, error_type))
    
    # Перемешиваем
    random.shuffle(data)
    return data


# Legacy совместимость

def create_test_dataset_items(count: int = 10, item_type: str = 'waste_site') -> List[Dict[str, Any]]:
    """Создание списка тестовых элементов dataset (legacy)."""
    if item_type == 'waste_site':
        return WasteSiteFactory.create_batch(count)
    elif item_type == 'participant':
        return ParticipantFactory.create_batch(count)
    elif item_type == 'employee':
        return EmployeeFactory.create_batch(count)
    else:
        # Fallback на простые данные
        return [{'id': i, 'name': f'Item {i}'} for i in range(1, count + 1)]


# Специализированные фабрики для сценариев

class ImportDataFactory:
    """Фабрика для создания данных импорта из внешних источников."""
    
    @staticmethod
    def create_csv_row(dataset_code: str) -> Dict[str, str]:
        """Создать строку CSV для импорта."""
        if dataset_code == TestDatasets.WASTE_SITE.value:
            return {
                'location': f'г. Москва, ул. {random.choice(["Ленина", "Мира", "Победы"])}, д. {random.randint(1, 100)}',
                'type': random.choice(['Жилая зона', 'Промзона', 'Торговая зона']),
                'containers': str(random.randint(1, 10)),
                'volume_m3': str(round(random.uniform(5.0, 50.0), 1)),
                'latitude': str(round(55.0 + random.uniform(0, 1), 6)),
                'longitude': str(round(37.0 + random.uniform(0, 1), 6))
            }
        elif dataset_code == TestDatasets.PARTICIPANTS.value:
            org_types = ['LLC', 'JSC', 'PJSC', 'IE']
            org_type = random.choice(org_types)
            return {
                'company_name': f'{random.choice(["Alpha", "Beta", "Gamma", "Delta"])} {random.choice(["Corp", "Group", "Company"])}',
                'tax_id': ''.join([str(random.randint(0, 9)) for _ in range(10 if org_type != 'IE' else 12)]),
                'tax_code': ''.join([str(random.randint(0, 9)) for _ in range(9)]) if org_type != 'IE' else '',
                'org_type': org_type,
                'status': random.choice(['active', 'inactive'])
            }
        return {}
    
    @staticmethod
    def create_external_api_data(dataset_code: str) -> Dict[str, Any]:
        """Создать данные как из внешнего API."""
        if dataset_code == TestDatasets.WASTE_SITE.value:
            return {
                'site_address': f'Москва, ул. {random.choice(["Садовая", "Лесная", "Парковая"])}, {random.randint(1, 50)}',
                'waste_type_category': random.choice(['household', 'commercial', 'industrial']),
                'container_count': random.randint(1, 8),
                'total_volume_cubic_meters': round(random.uniform(10.0, 40.0), 2),
                'gps_coordinates': {
                    'latitude': round(55.7 + random.uniform(-0.2, 0.2), 4),
                    'longitude': round(37.6 + random.uniform(-0.2, 0.2), 4)
                },
                'active_status': random.choice(['active', 'inactive', 'maintenance'])
            }
        return {}


class TestResultFactory:
    """Фабрика для создания результатов тестов."""
    
    @staticmethod
    def create_bulk_result(total: int, success_percentage: float = 0.9) -> Dict[str, Any]:
        """Создать результат массовой операции."""
        success_count = int(total * success_percentage)
        error_count = total - success_count
        
        return {
            'total': total,
            'success_count': success_count,
            'error_count': error_count,
            'duration_seconds': round(random.uniform(0.5, 5.0), 2),
            'created_ids': list(range(1, success_count + 1)),
            'errors': [
                {
                    'index': success_count + i,
                    'field': random.choice(['address', 'category', 'inn', 'ownership_mode']),
                    'message': random.choice(['Required field missing', 'Invalid enum value', 'Wrong field type']),
                    'value': None
                }
                for i in range(error_count)
            ]
        }