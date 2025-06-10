#!/usr/bin/env python3
"""
Пример 07: Dataset Discovery - автоматическое обнаружение схем

Демонстрирует:
- Автоматическое обнаружение схем датасетов
- Валидация данных перед отправкой
- Работа с информацией о полях
- Обработка ошибок валидации
- Миграция существующего кода
"""
import json
from pathlib import Path
from typing import Dict, Any

from b3sdk import B3Client
from b3sdk.types.exceptions import (
    DatasetFieldValidationError,
    SchemaNotFoundError,
    SchemaDiscoveryError
)


def create_example_schemas():
    """Создаёт примеры схем для демонстрации."""
    datasets_dir = Path("./datasets")
    datasets_dir.mkdir(exist_ok=True)
    
    # Схема территорий
    territories_schema = {
        "model": "territories",
        "datasets": [{
            "code": "territories",
            "name": "Территории",
            "attributes": [
                {"code": "id", "name": "ID", "type": "int"},
                {"code": "name", "name": "Название", "type": "text", "required": True},
                {"code": "type", "name": "Тип", "type": "enum",
                 "enum_values": ["city", "town", "village", "settlement"], "required": True},
                {"code": "population", "name": "Население", "type": "int", "required": True},
                {"code": "region", "name": "Регион", "type": "text"},
                {"code": "is_capital", "name": "Столица", "type": "bool"},
                {"code": "coordinates", "name": "Координаты", "type": "json"}
            ]
        }]
    }
    
    # Схема пользователей
    users_schema = {
        "model": "users",
        "datasets": [{
            "code": "users",
            "name": "Пользователи",
            "attributes": [
                {"code": "id", "name": "ID", "type": "int"},
                {"code": "email", "name": "Email", "type": "text", "required": True},
                {"code": "name", "name": "ФИО", "type": "text", "required": True},
                {"code": "phone", "name": "Телефон", "type": "text"},
                {"code": "is_active", "name": "Активен", "type": "bool"},
                {"code": "roles", "name": "Роли", "type": "json"},
                {"code": "created_at", "name": "Дата создания", "type": "date_time"}
            ]
        }]
    }
    
    # Сохраняем схемы
    with open(datasets_dir / "territories_dataset.json", "w", encoding="utf-8") as f:
        json.dump(territories_schema, f, ensure_ascii=False, indent=2)
    
    with open(datasets_dir / "users_dataset.json", "w", encoding="utf-8") as f:
        json.dump(users_schema, f, ensure_ascii=False, indent=2)
    
    print("✅ Созданы примеры схем в директории ./datasets/")


def example_discover_datasets(client: B3Client):
    """Пример обнаружения доступных датасетов."""
    print("\n" + "="*60)
    print("1. ОБНАРУЖЕНИЕ ДОСТУПНЫХ ДАТАСЕТОВ")
    print("="*60)
    
    try:
        # Получаем все доступные схемы
        schemas = client.discover_datasets()
        
        if not schemas:
            print("⚠️  Схемы не найдены. Создайте файлы в ./datasets/")
            return
        
        print(f"\n📋 Найдено {len(schemas)} датасетов:\n")
        
        # Выводим информацию о каждом датасете
        for code, schema in schemas.items():
            print(f"Датасет: {schema.dataset_name} (код: {code})")
            print(f"Модель: {schema.model_code}")
            
            fields = schema.get_fields()
            required_fields = [f for f in fields if f.required]
            
            print(f"Всего полей: {len(fields)}, обязательных: {len(required_fields)}")
            print("Поля:")
            
            for field in fields:
                req_mark = " *" if field.required else ""
                enum_info = ""
                if field.type_string == "enum" and "enum_values" in field.metadata:
                    enum_info = f" [{', '.join(field.metadata['enum_values'])}]"
                
                print(f"  - {field.name} ({field.code}): {field.type_string}{enum_info}{req_mark}")
            
            print()
            
    except SchemaDiscoveryError as e:
        print(f"❌ Ошибка обнаружения схем: {e}")


def example_validation(client: B3Client):
    """Пример автоматической валидации данных."""
    print("\n" + "="*60)
    print("2. АВТОМАТИЧЕСКАЯ ВАЛИДАЦИЯ ДАННЫХ")
    print("="*60)
    
    try:
        territories = client.dataset("territories")
        
        # Пример 1: Попытка создать без обязательного поля
        print("\n📝 Попытка создать территорию без обязательного поля 'name':")
        try:
            territories.create({
                "type": "city",
                "population": 100000
            })
        except DatasetFieldValidationError as e:
            print(f"❌ Ошибка: {e.message}")
            print(f"   Поле: {e.field_name}")
        
        # Пример 2: Неверный тип данных
        print("\n📝 Попытка создать с неверным типом population:")
        try:
            territories.create({
                "name": "Тестовый город",
                "type": "city",
                "population": "сто тысяч"  # Должно быть число
            })
        except DatasetFieldValidationError as e:
            print(f"❌ Ошибка: {e.message}")
            print(f"   Поле: {e.field_name}")
            print(f"   Значение: {e.value}")
        
        # Пример 3: Неверное значение enum
        print("\n📝 Попытка создать с недопустимым типом территории:")
        try:
            territories.create({
                "name": "Мегаполис",
                "type": "megapolis",  # Не в списке допустимых
                "population": 10000000
            })
        except DatasetFieldValidationError as e:
            print(f"❌ Ошибка: {e.message}")
            
        # Пример 4: Успешное создание
        print("\n📝 Создание с валидными данными:")
        territory = territories.create({
            "name": "Новосибирск",
            "type": "city",
            "population": 1620000,
            "region": "Новосибирская область",
            "is_capital": False,
            "coordinates": {"lat": 55.0084, "lon": 82.9357}
        })
        print(f"✅ Успешно создана территория: {territory}")
        
    except SchemaNotFoundError as e:
        print(f"❌ Схема не найдена для датасета: {e.dataset_code}")


def example_work_with_schema(client: B3Client):
    """Пример работы со схемой датасета."""
    print("\n" + "="*60)
    print("3. РАБОТА СО СХЕМОЙ ДАТАСЕТА")
    print("="*60)
    
    try:
        users = client.dataset("users")
        schema = users.get_schema()
        
        print(f"\n📋 Схема датасета '{schema.dataset_name}':")
        print(f"Код: {schema.dataset_code}")
        print(f"Модель: {schema.model_code}")
        
        # Анализ полей
        fields = schema.get_fields()
        
        # Группировка по типам
        fields_by_type = {}
        for field in fields:
            if field.type_string not in fields_by_type:
                fields_by_type[field.type_string] = []
            fields_by_type[field.type_string].append(field)
        
        print("\n📊 Статистика по типам полей:")
        for type_name, type_fields in fields_by_type.items():
            print(f"  {type_name}: {len(type_fields)} полей")
        
        # Обязательные поля
        required_fields = [f for f in fields if f.required]
        print(f"\n⚠️  Обязательные поля ({len(required_fields)}):")
        for field in required_fields:
            print(f"  - {field.name} ({field.code})")
        
        # Enum поля
        enum_fields = [f for f in fields if f.type_string == "enum"]
        if enum_fields:
            print(f"\n📌 Поля с фиксированными значениями:")
            for field in enum_fields:
                values = field.metadata.get("enum_values", [])
                print(f"  - {field.name}: {values}")
                
    except SchemaNotFoundError:
        print("❌ Схема не найдена")


def example_migration(client: B3Client):
    """Пример миграции существующего кода."""
    print("\n" + "="*60)
    print("4. МИГРАЦИЯ СУЩЕСТВУЮЩЕГО КОДА")
    print("="*60)
    
    print("\n📝 Старый код без валидации:")
    print("""
    # Раньше ошибки обнаруживались только на сервере
    territories.create({
        "name": "Город",
        "type": "metropolis",  # Сервер вернёт 400
        "population": "много"   # Сервер вернёт 400
    })
    """)
    
    print("\n✅ Новый код с автоматической валидацией:")
    print("""
    # Теперь ошибки ловятся сразу
    try:
        territories.create({
            "name": "Город",
            "type": "metropolis",  # DatasetFieldValidationError
            "population": "много"   # DatasetFieldValidationError
        })
    except DatasetFieldValidationError as e:
        print(f"Ошибка в поле {e.field_name}: {e.message}")
    """)
    
    print("\n💡 Преимущества:")
    print("  - Ошибки обнаруживаются до отправки на сервер")
    print("  - Понятные сообщения об ошибках на русском языке")
    print("  - Экономия времени на отладке")
    print("  - Снижение нагрузки на сервер")


def example_etl_with_validation(client: B3Client):
    """Пример ETL процесса с валидацией."""
    print("\n" + "="*60)
    print("5. ETL ПРОЦЕСС С ВАЛИДАЦИЕЙ")
    print("="*60)
    
    # Внешние данные для импорта
    external_data = [
        {"name": "Москва", "type": "city", "population": 12500000, "is_capital": True},
        {"name": "Санкт-Петербург", "type": "city", "population": 5400000},
        {"name": "Новосибирск", "type": "city", "population": "1.6 млн"},  # Ошибка типа
        {"name": "Екатеринбург", "type": "град", "population": 1500000},  # Ошибка enum
        {"name": "Нижний Новгород", "population": 1250000},  # Нет обязательного поля
        {"name": "Челябинск", "type": "city", "population": 1200000},
    ]
    
    print(f"\n📥 Импорт {len(external_data)} записей из внешнего источника...")
    
    territories = client.dataset("territories")
    
    successful = []
    failed = []
    
    for i, record in enumerate(external_data, 1):
        try:
            # Пытаемся создать запись
            result = territories.create(record)
            successful.append(record["name"])
            print(f"  ✅ {i}. {record['name']} - успешно")
            
        except DatasetFieldValidationError as e:
            failed.append({
                "record": record,
                "field": e.field_name,
                "error": e.message
            })
            print(f"  ❌ {i}. {record.get('name', 'Без имени')} - ошибка в поле '{e.field_name}'")
    
    # Итоги
    print(f"\n📊 Результаты импорта:")
    print(f"  Успешно: {len(successful)} записей")
    print(f"  Ошибки: {len(failed)} записей")
    
    if failed:
        print("\n❌ Детали ошибок:")
        for error_info in failed:
            record = error_info["record"]
            print(f"\n  Запись: {record.get('name', 'Без имени')}")
            print(f"  Поле: {error_info['field']}")
            print(f"  Ошибка: {error_info['error']}")


def main():
    """Основная функция примера."""
    print("🚀 ДЕМОНСТРАЦИЯ DATASET DISCOVERY")
    print("="*60)
    
    # Создаём примеры схем
    create_example_schemas()
    
    # Инициализация клиента
    # В реальном коде используйте настоящий URL и токен
    client = B3Client.from_token("https://api.test.big3.ru", "demo-token")
    
    # Примеры использования
    example_discover_datasets(client)
    example_validation(client)
    example_work_with_schema(client)
    example_migration(client)
    example_etl_with_validation(client)
    
    print("\n" + "="*60)
    print("✅ Демонстрация завершена!")
    print("\n💡 Подсказки:")
    print("  - Создавайте схемы в директории ./datasets/")
    print("  - Файлы должны заканчиваться на _dataset.json")
    print("  - Схема описывает структуру и правила валидации")
    print("  - Валидация происходит автоматически при create/update")


if __name__ == "__main__":
    main()