"""
Примеры использования Q объектов и их преобразование в URL параметры.

Демонстрирует как Q объекты преобразуются в filter_expression
для универсального эндпоинта платформы Big3.
"""
from b3sdk import B3Client, F
from b3sdk.api.query import Q


def show_transformation(qs, description):
    """Показывает как QuerySet преобразуется в параметры URL."""
    params = qs._build_params()
    print(f"\n{description}")
    print("=" * len(description))
    print(f"Параметры URL:")
    for key, value in params.items():
        print(f"  {key}: {value}")
    
    # Формируем примерный URL
    base_url = "/api/wf__territories__territories/?"
    url_params = "&".join(f"{k}={v}" for k, v in params.items())
    print(f"\nПолный URL:")
    print(f"  {base_url}{url_params}")


def main():
    # Инициализация клиента
    client = B3Client("https://api.test.com", "test_token")
    dataset = client.dataset("territories")
    
    print("=== Q объекты: примеры преобразования в URL ===")
    
    # 1. Простой Q с одним условием
    qs = dataset.filter(Q(status="active"))
    show_transformation(qs, "1. Простой Q объект")
    
    # 2. Q с несколькими условиями (AND по умолчанию)
    qs = dataset.filter(Q(status="active", type="city"))
    show_transformation(qs, "2. Q с несколькими условиями (AND)")
    
    # 3. Q с Django lookups
    qs = dataset.filter(
        Q(name__icontains="москв", population__gte=100000)
    )
    show_transformation(qs, "3. Q с Django lookups")
    
    # 4. OR операция между Q объектами
    qs = dataset.filter(
        Q(type="city") | Q(type="town")
    )
    show_transformation(qs, "4. OR операция (простая)")
    
    # 5. Сложная OR операция
    qs = dataset.filter(
        Q(status="active") | Q(status="pending") | Q(status="draft")
    )
    show_transformation(qs, "5. OR с несколькими вариантами")
    
    # 6. Комбинация OR и обычных фильтров
    qs = dataset.filter(
        Q(type="city") | Q(type="town"),
        population__gt=50000,
        status="active"
    )
    show_transformation(qs, "6. Смешанный запрос: Q(OR) + обычные фильтры")
    
    # 7. Вложенные Q с AND и OR
    qs = dataset.filter(
        Q(
            Q(type="city") & Q(population__gt=1000000)
        ) | Q(
            Q(type="town") & Q(population__gt=50000)
        )
    )
    show_transformation(qs, "7. Вложенные Q с AND и OR")
    
    # 8. Отрицание Q объекта
    qs = dataset.filter(
        ~Q(status="deleted")
    )
    show_transformation(qs, "8. Отрицание Q объекта (~Q)")
    
    # 9. Сложное отрицание
    qs = dataset.filter(
        ~Q(status="deleted", archived=True)
    )
    show_transformation(qs, "9. Отрицание Q с несколькими условиями")
    
    # 10. Q с exclude
    qs = dataset.filter(
        Q(type="city") | Q(type="town")
    ).exclude(
        status="deleted"
    )
    show_transformation(qs, "10. Q в filter + exclude")
    
    # 11. Реальный пример: города-миллионники или областные центры
    qs = dataset.filter(
        Q(population__gte=1000000) | Q(is_capital=True),
        status="active"
    ).exclude(
        Q(name__icontains="закрыт") | Q(name__icontains="удален")
    ).order_by("-population")
    show_transformation(qs, "11. Реальный пример: поиск крупных городов")
    
    # 12. Q с вложенными полями
    qs = dataset.filter(
        Q(participant__organization__type="ООО") | 
        Q(participant__organization__type="ЗАО"),
        participant__organization__inn__startswith="77"
    )
    show_transformation(qs, "12. Q с вложенными полями")
    
    print("\n\n=== Важные моменты ===")
    print("1. OR операции в Q объектах объединяются в одно выражение")
    print("2. Все условия на верхнем уровне объединяются через AND")
    print("3. Платформа Big3 поддерживает только AND на верхнем уровне filter_expression")
    print("4. Для сложной логики используйте вложенные Q объекты")
    print("5. exclude() генерирует отдельные NOT выражения")


if __name__ == "__main__":
    main()