#!/usr/bin/env python3
"""
Тесты для многоуровневого поиска дубликатов тестов.

Архитектурное решение:
- Используем unittest вместо pytest (стандарт проекта)
- Тесты фокусируются на поведении, не на реализации
- Каждый тест проверяет один сценарий

Trade-offs:
- Больше тестов = лучше покрытие edge cases
- Простые assert'ы вместо сложных матчеров = легче отлаживать
"""
import unittest
from unittest.mock import Mock, patch, mock_open
from pathlib import Path
import json
from datetime import datetime

# Импортируем тестируемый модуль
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestMultilevelDuplication(unittest.TestCase):
    """Тесты многоуровневого поиска дубликатов."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        self.generator = TestDocumentationGenerator(
            project_root=Path("/tmp/test_project"),
            verbose=False
        )
        # Мокаем файловую систему
        self.generator.generated_dir = Path("/tmp/test_output")
        
    def test_duplication_levels_constants_exist(self):
        """Проверяем что константы уровней определены."""
        # RED: Этот тест должен упасть, так как констант ещё нет
        self.assertTrue(hasattr(self.generator, 'DUPLICATION_LEVELS'))
        
        levels = self.generator.DUPLICATION_LEVELS
        self.assertIn('strict', levels)
        self.assertIn('high', levels) 
        self.assertIn('medium', levels)
        self.assertIn('low', levels)
        
        # Проверяем пороговые значения
        self.assertEqual(levels['strict'], 0.95)
        self.assertEqual(levels['high'], 0.85)
        self.assertEqual(levels['medium'], 0.75)
        self.assertEqual(levels['low'], 0.65)
        
    def test_categorize_similarity_strict_level(self):
        """Тест категоризации для уровня strict (≥0.95)."""
        # RED: Метод ещё не существует
        similarity = 0.96
        level = self.generator._categorize_similarity(similarity)
        self.assertEqual(level, 'strict')
        
    def test_categorize_similarity_high_level(self):
        """Тест категоризации для уровня high (≥0.85, <0.95)."""
        test_cases = [
            (0.85, 'high'),  # Граница снизу
            (0.90, 'high'),  # Середина
            (0.94, 'high'),  # Почти strict
        ]
        
        for similarity, expected in test_cases:
            with self.subTest(similarity=similarity):
                level = self.generator._categorize_similarity(similarity)
                self.assertEqual(level, expected)
                
    def test_categorize_similarity_medium_level(self):
        """Тест категоризации для уровня medium (≥0.75, <0.85)."""
        test_cases = [
            (0.75, 'medium'),
            (0.80, 'medium'),
            (0.84, 'medium'),
        ]
        
        for similarity, expected in test_cases:
            with self.subTest(similarity=similarity):
                level = self.generator._categorize_similarity(similarity)
                self.assertEqual(level, expected)
                
    def test_categorize_similarity_low_level(self):
        """Тест категоризации для уровня low (≥0.65, <0.75)."""
        test_cases = [
            (0.65, 'low'),
            (0.70, 'low'),
            (0.74, 'low'),
        ]
        
        for similarity, expected in test_cases:
            with self.subTest(similarity=similarity):
                level = self.generator._categorize_similarity(similarity)
                self.assertEqual(level, expected)
                
    def test_categorize_similarity_below_threshold(self):
        """Тест для схожести ниже минимального порога."""
        test_cases = [0.64, 0.50, 0.10, 0.0]
        
        for similarity in test_cases:
            with self.subTest(similarity=similarity):
                level = self.generator._categorize_similarity(similarity)
                self.assertIsNone(level)
                
    def test_multilevel_report_structure(self):
        """Тест структуры многоуровневого отчета."""
        # Подготовка тестовых данных
        registry = {
            "test1": {
                "covers": ["module.A"],
                "patterns": ["unit"],
                "test_file": "test1.py"
            },
            "test2": {
                "covers": ["module.A"],
                "patterns": ["unit"],
                "test_file": "test2.py"
            }
        }
        
        # Мокаем calculate_similarity для разных уровней
        with patch.object(self.generator, '_calculate_similarity') as mock_calc:
            # test1 vs test2 = 0.96 (strict)
            mock_calc.return_value = 0.96
            
            # Мокаем запись файла
            m = mock_open()
            with patch('builtins.open', m):
                self.generator._generate_duplication_report(registry)
                
            # Получаем записанные данные
            written_data = ''.join(call.args[0] for call in m().write.call_args_list)
            report = json.loads(written_data)
            
            # Проверяем структуру отчета
            self.assertIn('summary', report)
            self.assertIn('by_level', report)
            self.assertIn('duplicates', report)  # Обратная совместимость
            
            # Проверяем summary
            summary = report['summary']
            self.assertIn('total_strict', summary)
            self.assertIn('total_high', summary)
            self.assertIn('total_medium', summary)
            self.assertIn('total_low', summary)
            self.assertIn('total_duplicates', summary)  # Обратная совместимость
            
            # Проверяем by_level
            by_level = report['by_level']
            self.assertIn('strict', by_level)
            self.assertIn('high', by_level)
            self.assertIn('medium', by_level)
            self.assertIn('low', by_level)
            
    def test_backward_compatibility_duplicates_field(self):
        """Тест обратной совместимости поля duplicates."""
        registry = {
            "test.file1.Test1": {
                "covers": ["module.A"],
                "patterns": ["unit"],
                "test_file": "test1.py"
            },
            "test.file2.Test2": {
                "covers": ["module.A"],  # Те же covers для strict дубликата
                "patterns": ["unit"],
                "test_file": "test2.py"
            }
        }
        
        with patch.object(self.generator, '_calculate_similarity', return_value=0.96):
            m = mock_open()
            with patch('builtins.open', m):
                self.generator._generate_duplication_report(registry)
                
            written_data = ''.join(call.args[0] for call in m().write.call_args_list)
            report = json.loads(written_data)
            
            # duplicates должен содержать только strict дубликаты
            self.assertIn('duplicates', report)
            self.assertEqual(len(report['duplicates']), 1)
            
            # total_duplicates = total_strict для обратной совместимости
            self.assertEqual(
                report['summary']['total_duplicates'],
                report['summary']['total_strict']
            )
            
    def test_multiple_similarity_levels_in_one_report(self):
        """Тест отчета с дубликатами разных уровней."""
        registry = {
            "test.A.1": {"covers": ["m1"], "patterns": ["p1"], "test_file": "a.py"},
            "test.B.1": {"covers": ["m1"], "patterns": ["p1"], "test_file": "b.py"},
            "test.C.1": {"covers": ["m2"], "patterns": ["p2"], "test_file": "c.py"},
            "test.D.1": {"covers": ["m2"], "patterns": ["p2"], "test_file": "d.py"},
            "test.E.1": {"covers": ["m3"], "patterns": ["p3"], "test_file": "e.py"},
            "test.F.1": {"covers": ["m3"], "patterns": ["p3"], "test_file": "f.py"},
        }
        
        # Настраиваем разные уровни схожести
        def similarity_side_effect(ctx1, ctx2):
            # Определяем схожесть на основе covers
            covers1 = tuple(sorted(ctx1["covers"]))
            covers2 = tuple(sorted(ctx2["covers"]))
            
            if covers1 == covers2:
                if covers1 == ("m1",):
                    return 0.96  # strict
                elif covers1 == ("m2",):
                    return 0.87  # high
                elif covers1 == ("m3",):
                    return 0.70  # low
            return 0.0
            
        with patch.object(self.generator, '_calculate_similarity', side_effect=similarity_side_effect):
            m = mock_open()
            with patch('builtins.open', m):
                self.generator._generate_duplication_report(registry)
                
            written_data = ''.join(call.args[0] for call in m().write.call_args_list)
            report = json.loads(written_data)
            
            # Проверяем количество по уровням
            self.assertEqual(report['summary']['total_strict'], 1)
            self.assertEqual(report['summary']['total_high'], 1)
            self.assertEqual(report['summary']['total_medium'], 0)
            self.assertEqual(report['summary']['total_low'], 1)
            
            # Проверяем содержимое by_level
            self.assertEqual(len(report['by_level']['strict']), 1)
            self.assertEqual(len(report['by_level']['high']), 1)
            self.assertEqual(len(report['by_level']['low']), 1)
            
    def test_configurable_thresholds(self):
        """Тест возможности настройки пороговых значений."""
        # Создаем генератор с кастомными порогами
        custom_levels = {
            "strict": 0.90,
            "high": 0.80,
            "medium": 0.70,
            "low": 0.60
        }
        
        # RED: Пока нет поддержки кастомных уровней
        generator = TestDocumentationGenerator(
            project_root=Path("/tmp"),
            duplication_levels=custom_levels
        )
        
        self.assertEqual(generator.DUPLICATION_LEVELS, custom_levels)


if __name__ == '__main__':
    unittest.main()