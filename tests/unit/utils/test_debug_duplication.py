"""
Отладочный скрипт для понимания работы алгоритма дубликатов.
"""

from tests.utils.generate_test_docs import TestDocumentationGenerator
from pathlib import Path
import json


def debug_duplication_logic():
    """Отладка логики определения дубликатов."""
    
    # Проверим логику определения "разных файлов"
    test_cases = [
        ("tests.unit.test_client.TestA", "tests.unit.test_client.TestB"),
        ("tests.unit.test_foo.TestA", "tests.unit.test_bar.TestB"),
        ("tests.unit.test_client.TestHttpTransport", "tests.unit.test_client.TestB3SDKExceptions"),
    ]
    
    print("=== Проверка логики 'разных файлов' ===")
    for test1, test2 in test_cases:
        prefix1 = test1.split('.')[:-1]
        prefix2 = test2.split('.')[:-1]
        different = prefix1 != prefix2
        print(f"\nТест 1: {test1}")
        print(f"Префикс 1: {prefix1}")
        print(f"Тест 2: {test2}")
        print(f"Префикс 2: {prefix2}")
        print(f"Разные файлы? {different}")
    
    # Проверим схожесть для реальных тестов B3SDK
    print("\n\n=== Анализ схожести реальных тестов ===")
    
    generator = TestDocumentationGenerator(Path("/fake"))
    
    # Симулируем контексты реальных тестов
    contexts = {
        "TestB3ClientInitialization": {
            "covers": ["b3sdk.client.B3Client"],
            "patterns": ["unit", "configuration", "factory"]
        },
        "TestB3ClientDatasets": {
            "covers": ["b3sdk.client.B3Client"],
            "patterns": ["unit", "dataset-discovery", "caching"]
        },
        "TestB3ClientFactoryMethods": {
            "covers": ["b3sdk.client.B3Client"],
            "patterns": ["unit", "factory", "auth"]
        },
    }
    
    # Рассчитаем схожесть между всеми парами
    for name1, ctx1 in contexts.items():
        for name2, ctx2 in contexts.items():
            if name1 < name2:
                similarity = generator._calculate_similarity(ctx1, ctx2)
                
                # Детальный расчет
                covers1 = set(ctx1["covers"])
                covers2 = set(ctx2["covers"])
                covers_intersection = covers1 & covers2
                covers_union = covers1 | covers2
                covers_sim = len(covers_intersection) / len(covers_union) if covers_union else 0
                
                patterns1 = set(ctx1["patterns"])
                patterns2 = set(ctx2["patterns"])
                patterns_intersection = patterns1 & patterns2
                patterns_union = patterns1 | patterns2
                patterns_sim = len(patterns_intersection) / len(patterns_union) if patterns_union else 0
                
                print(f"\n{name1} vs {name2}:")
                print(f"  Covers: {covers1} vs {covers2}")
                print(f"  Covers similarity: {covers_sim:.2f} (intersection: {covers_intersection}, union: {covers_union})")
                print(f"  Patterns: {patterns1} vs {patterns2}")
                print(f"  Patterns similarity: {patterns_sim:.2f} (intersection: {patterns_intersection}, union: {patterns_union})")
                print(f"  Total similarity: {similarity:.2f} (0.7 * {covers_sim:.2f} + 0.3 * {patterns_sim:.2f})")
                print(f"  Является дубликатом (>0.95)? {similarity >= 0.95}")


def analyze_real_registry():
    """Анализ реального реестра тестов."""
    registry_path = Path("/mnt/d/big3/b3sdk/wd/ai-context/testing/.generated/test_registry.json")
    
    if not registry_path.exists():
        print("Реестр не найден!")
        return
    
    with open(registry_path) as f:
        registry = json.load(f)
    
    print("\n\n=== Анализ реального реестра ===")
    print(f"Всего тестов: {len(registry)}")
    
    # Группируем тесты по покрываемым модулям
    coverage_groups = {}
    for test_key, context in registry.items():
        covers_key = tuple(sorted(context["covers"]))
        if covers_key not in coverage_groups:
            coverage_groups[covers_key] = []
        coverage_groups[covers_key].append((test_key, context))
    
    print(f"\nГруппы по покрытию:")
    for covers, tests in coverage_groups.items():
        if len(tests) > 1:
            print(f"\nМодули {covers} покрывают {len(tests)} тестов:")
            for test_key, context in tests:
                print(f"  - {test_key}: patterns={context['patterns']}")
    
    # Проверим потенциальные дубликаты вручную
    generator = TestDocumentationGenerator(Path("/fake"))
    duplicates_found = 0
    
    test_keys = list(registry.keys())
    for i in range(len(test_keys)):
        for j in range(i + 1, len(test_keys)):
            test1_key = test_keys[i]
            test2_key = test_keys[j]
            context1 = registry[test1_key]
            context2 = registry[test2_key]
            
            similarity = generator._calculate_similarity(context1, context2)
            
            # Проверка условий дубликата по текущему алгоритму
            different_files = test1_key.split('.')[:-1] != test2_key.split('.')[:-1]
            same_covers = set(context1["covers"]) == set(context2["covers"])
            
            if similarity >= 0.95 and different_files and same_covers:
                duplicates_found += 1
                print(f"\nПОТЕНЦИАЛЬНЫЙ ДУБЛИКАТ:")
                print(f"  {test1_key}")
                print(f"  {test2_key}")
                print(f"  Similarity: {similarity}")
    
    print(f"\n\nВсего найдено дубликатов: {duplicates_found}")


if __name__ == "__main__":
    debug_duplication_logic()
    analyze_real_registry()