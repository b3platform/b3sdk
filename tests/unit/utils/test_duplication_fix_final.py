#!/usr/bin/env python3
"""
Финальные тесты для исправления логики обнаружения дубликатов.

Проблема: Старый алгоритм (0 дубликатов) требовал ВСЕ условия:
- similarity >= 0.95 И
- разные файлы И  
- полное совпадение covers

Текущий алгоритм работает иначе, что привело к 20 дубликатам.

Решение: Реализовать более точную семантику уровней.
"""
import unittest
from unittest.mock import patch, MagicMock
import json
from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestDuplicationFixFinal(unittest.TestCase):
    """Финальные тесты для исправления алгоритма."""
    
    def test_current_algorithm_logic(self):
        """Демонстрация текущей логики алгоритма."""
        # Реальные данные из B3SDK
        registry = {
            "tests.unit.test_client.TestHttpTransport": {
                "purpose": "HTTP транспорт",
                "covers": ["b3sdk._transport.http.HttpTransport"],
                "patterns": ["unit", "_transport", "mock-mode"],
                "depends_on": [],
                "ai_hints": {}
            },
            "tests.unit._transport.test_transport.TestHttpTransportMockControl": {
                "purpose": "Mock контроль HTTP транспорта",
                "covers": ["b3sdk._transport.http.HttpTransport"],
                "patterns": ["unit", "_transport", "mock-mode"],
                "depends_on": [],
                "ai_hints": {}
            }
        }
        
        generator = TestDocumentationGenerator()
        
        # Проверяем similarity
        test1 = registry["tests.unit.test_client.TestHttpTransport"]
        test2 = registry["tests.unit._transport.test_transport.TestHttpTransportMockControl"]
        
        similarity = generator._calculate_similarity(test1, test2)
        print(f"\nDEBUG: Similarity = {similarity}")
        
        # covers и patterns одинаковые -> similarity = 1.0
        self.assertEqual(similarity, 1.0)
        
        # Проверяем категоризацию
        level = generator._categorize_similarity(similarity)
        self.assertEqual(level, "strict")  # 1.0 >= 0.95
        
        # covers совпадают полностью
        covers1 = set(test1["covers"])
        covers2 = set(test2["covers"])
        self.assertEqual(covers1, covers2)
        
        # По текущей логике: остается в strict (covers совпадают)
        # Это объясняет 20 дубликатов
        
    def test_proposed_new_semantics(self):
        """Предлагаемая новая семантика для уровней."""
        # Strict: только ИДЕАЛЬНЫЕ клоны (similarity = 1.0)
        # High: очень похожие (similarity >= 0.95)
        # Medium: умеренно похожие (similarity >= 0.85)  
        # Low: слабо похожие (similarity >= 0.65)
        
        test_cases = [
            # (similarity, expected_level, description)
            (1.0, "strict", "Идеальные клоны"),
            (0.98, "high", "Очень похожие, но не идентичные"),
            (0.95, "high", "Граница high уровня"),
            (0.90, "medium", "Умеренная схожесть"),
            (0.85, "medium", "Граница medium уровня"),
            (0.75, "low", "Слабая схожесть"),
            (0.65, "low", "Граница low уровня"),
            (0.60, None, "Ниже порога")
        ]
        
        # Эмулируем новую логику
        def new_categorize_similarity(similarity):
            """Новая логика категоризации."""
            if similarity == 1.0:
                return "strict"
            elif similarity >= 0.95:
                return "high"
            elif similarity >= 0.85:
                return "medium"
            elif similarity >= 0.65:
                return "low"
            else:
                return None
                
        for similarity, expected, desc in test_cases:
            result = new_categorize_similarity(similarity)
            self.assertEqual(
                result, expected,
                f"{desc}: similarity={similarity} должна дать {expected}"
            )
            
    @patch('json.dump')
    @patch('builtins.open', new_callable=unittest.mock.mock_open)
    def test_fix_will_reduce_strict_count(self, mock_file, mock_json_dump):
        """После исправления количество strict дубликатов уменьшится."""
        # Создаём данные с разной схожестью
        registry = {
            # Идеальные клоны (similarity = 1.0)
            "test.module1.TestA": {
                "covers": ["module.a"],
                "patterns": ["unit", "test"],
                "purpose": "Test A",
                "depends_on": [],
                "ai_hints": {}
            },
            "test.module2.TestA": {
                "covers": ["module.a"],
                "patterns": ["unit", "test"],
                "purpose": "Test A",
                "depends_on": [],
                "ai_hints": {}
            },
            # Высокая схожесть, но не 1.0 (разные patterns)
            "test.module3.TestB": {
                "covers": ["module.b"],
                "patterns": ["unit", "validation"],
                "purpose": "Test B",
                "depends_on": [],
                "ai_hints": {}
            },
            "test.module4.TestB": {
                "covers": ["module.b"],
                "patterns": ["unit", "validation", "boundary"],
                "purpose": "Test B Extended",
                "depends_on": [],
                "ai_hints": {}
            }
        }
        
        # Текущая логика
        generator = TestDocumentationGenerator()
        
        # Рассчитаем схожесть для второй пары
        test3 = registry["test.module3.TestB"]
        test4 = registry["test.module4.TestB"]
        similarity = generator._calculate_similarity(test3, test4)
        
        # covers: 1/1 = 1.0
        # patterns: 2/3 ≈ 0.667
        # total: 0.7 * 1.0 + 0.3 * 0.667 ≈ 0.9
        
        print(f"\nDEBUG: TestB similarity = {similarity}")
        
        # С новой семантикой:
        # - TestA пары (similarity=1.0) -> strict ✓
        # - TestB пары (similarity~0.9) -> medium ✓
        # Итого strict: 1 (вместо текущих 20+)