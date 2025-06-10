"""
Примеры использования Django-совместимого Query API в B3SDK.

Демонстрирует все 18 поддерживаемых Django lookups
и kwargs-стилем фильтрации.

ВАЖНО: Q объекты были удалены из-за ограничений API.
Используйте __in lookups для OR логики.
"""
from b3sdk import B3Client, F


def main():
    # Инициализация клиента
    client = B3Client("https://api.test.com", "test_token")
    dataset = client.dataset("territories")
    
    print("=== Django-Compatible Query API Examples ===\n")
    
    # 1. Простая фильтрация в kwargs стиле
    print("1. Простая фильтрация (kwargs стиль):")
    print("dataset.filter(type='city', status='active')")
    qs = dataset.filter(type="city", status="active")
    print(f"Фильтры: {len(qs._filters)}\n")
    
    # 2. Django lookups через kwargs
    print("2. Django lookups через kwargs:")
    print("dataset.filter(name__icontains='москв', population__gte=100000)")
    qs = dataset.filter(
        name__icontains="москв",
        population__gte=100000,
        tags__in=["capital", "megapolis"],
        created__date="2024-01-15"
    )
    print(f"Фильтры: {len(qs._filters)}\n")
    
    # 3. F выражения с lookups
    print("3. F выражения с Django lookups:")
    print("dataset.filter(F('name__istartswith') == 'new')")
    qs = dataset.filter(
        F("name__istartswith") == "new",
        F("description__icontains") == "город"
    )
    print(f"Фильтры: {len(qs._filters)}\n")
    
    # 4. Использование __in для OR логики
    print("4. Использование __in вместо Q объектов для OR логики:")
    print("dataset.filter(type__in=['city', 'town'])")
    qs = dataset.filter(
        type__in=["city", "town"],  # Вместо Q(type="city") | Q(type="town")
        population__gt=50000
    )
    print(f"Фильтры: {len(qs._filters)}\n")
    
    # 5. Комбинирование разных стилей
    print("5. Смешанный стиль (F и kwargs):")
    print("dataset.filter(F(...) > 100, status='active', type__in=[...])")
    qs = dataset.filter(
        type__in=["city", "town"],           # __in для OR логики
        F("population") > 100000,            # F выражение
        status="active",                     # Простой kwargs
        name__icontains="град"              # Django lookup
    )
    print(f"Фильтры: {len(qs._filters)}\n")
    
    # 6. Все 18 Django lookups
    print("6. Примеры всех 18 Django lookups:")
    lookups_examples = {
        # Точное совпадение
        "exact": "field='value' или field__exact='value'",
        "iexact": "field__iexact='VaLuE' (case-insensitive)",
        
        # Поиск подстрок
        "contains": "field__contains='substr'",
        "icontains": "field__icontains='SuBsTr'",
        "startswith": "field__startswith='prefix'",
        "istartswith": "field__istartswith='PrEfIx'",
        "endswith": "field__endswith='suffix'",
        "iendswith": "field__iendswith='SuFfIx'",
        
        # Сравнения
        "gt": "field__gt=100",
        "gte": "field__gte=100",
        "lt": "field__lt=200",
        "lte": "field__lte=200",
        
        # Множества
        "in": "field__in=['a', 'b', 'c']",
        "not_in": "field__not_in=['x', 'y', 'z']",
        "range": "field__range=[10, 20]",
        
        # Специальные
        "isnull": "field__isnull=True",
        "not": "field__not='excluded'",
        "date": "field__date='2024-01-15'"
    }
    
    for lookup, example in lookups_examples.items():
        print(f"  - {lookup}: {example}")
    
    print("\n7. Цепочка методов (fluent API):")
    print("dataset.filter(...).exclude(...).order_by(...).limit(10)")
    qs = dataset.filter(
        type="city",
        population__gte=100000
    ).exclude(
        status__in=["deleted", "archived"]
    ).order_by(
        "-population", "name"
    ).limit(10)
    
    print(f"Фильтры: {len(qs._filters)}")
    print(f"Исключения: {len(qs._excludes)}")
    print(f"Сортировка: {qs._order_by_fields}")
    print(f"Лимит: {qs._limit_value}")
    
    print("\n8. Вложенные поля с lookups:")
    print("dataset.filter(participant__organization__name__icontains='corp')")
    qs = dataset.filter(
        participant__organization__name__icontains="corp",
        attrs_vals__city="Moscow",
        metadata__tags__contains=["important"]
    )
    print(f"Фильтры: {len(qs._filters)}\n")
    
    print("=== Готово! ===")
    print("\nИспользуйте .execute() для выполнения запроса:")
    print("results = qs.execute()")
    print("\nИли проверьте существование записей:")
    print("if qs.exists():")
    print("    print(f'Найдено {qs.count()} записей')")


if __name__ == "__main__":
    main()