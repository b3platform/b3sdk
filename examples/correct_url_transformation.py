"""
Корректные примеры преобразования фильтров в URL параметры.

Универсальный эндпоинт Big3 НЕ поддерживает filter_expression с AND/OR/NOT.
Вместо этого используются отдельные URL параметры.
"""
from b3sdk import B3Client, F


def show_url_params(dataset_name, filters):
    """Показывает как фильтры преобразуются в URL."""
    base_url = f"/api/wf__{dataset_name}__{dataset_name}/?"
    
    # Формируем параметры
    params = []
    for key, value in filters.items():
        # Экранирование для URL
        if isinstance(value, str) and ' ' in value:
            value = value.replace(' ', '%20')
        params.append(f"{key}={value}")
    
    url = base_url + "&".join(params)
    print(f"URL: {url}")
    return url


def main():
    print("=== Корректное преобразование фильтров в URL ===\n")
    
    # 1. Простые фильтры
    print("1. Простые фильтры (все условия объединяются через AND):")
    filters = {
        "status": "active",
        "type": "city"
    }
    show_url_params("territories", filters)
    
    # 2. Фильтры с lookups
    print("\n2. Django lookups:")
    filters = {
        "name__icontains": "москв",
        "population__gte": "100000",
        "created__date": "2024-01-15"
    }
    show_url_params("territories", filters)
    
    # 3. Фильтры по связанным полям
    print("\n3. Связанные поля:")
    filters = {
        "participant__name__icontains": "ООО",
        "participant__inn__startswith": "77",
        "borough__name": "Центральный"
    }
    show_url_params("waste_site", filters)
    
    # 4. Lookup in со списком
    print("\n4. Списки значений:")
    filters = {
        "status__in": "active,pending,draft",
        "category__in": "1,2,3",
        "id__not_in": "100,200,300"
    }
    show_url_params("territories", filters)
    
    # 5. Range
    print("\n5. Диапазоны:")
    filters = {
        "population__range": "100000,1000000",
        "created__range": "2023-01-01,2023-12-31"
    }
    show_url_params("territories", filters)
    
    # 6. Специальные lookups
    print("\n6. Специальные lookups:")
    filters = {
        "description__isnull": "true",
        "status__not": "deleted",
        "is_active": "true"
    }
    show_url_params("territories", filters)
    
    # 7. Комбинация с другими параметрами
    print("\n7. С пагинацией и сортировкой:")
    filters = {
        "status": "active",
        "type__in": "city,town",
        "ordering": "-population,name",
        "limit": "20",
        "offset": "0"
    }
    show_url_params("territories", filters)
    
    # 8. С поиском
    print("\n8. С текстовым поиском:")
    filters = {
        "search": "москва",
        "status": "active",
        "type": "city"
    }
    show_url_params("territories", filters)
    
    print("\n=== Ограничения ===")
    print("1. НЕТ поддержки OR на уровне URL - все условия объединяются через AND")
    print("2. НЕТ поддержки сложных выражений типа (A OR B) AND C")
    print("3. НЕТ поддержки вложенных NOT")
    print("4. Для OR логики используйте lookup __in с перечислением значений")
    print("5. Для исключений используйте lookup __not или __not_in")
    
    print("\n=== Как обойти ограничения ===")
    print("1. Вместо: type='city' OR type='town'")
    print("   Используйте: type__in=city,town")
    print("\n2. Вместо: NOT (status='deleted' OR status='archived')")
    print("   Используйте: status__not_in=deleted,archived")
    print("\n3. Для сложной логики делайте несколько запросов и объединяйте результаты на клиенте")


if __name__ == "__main__":
    main()