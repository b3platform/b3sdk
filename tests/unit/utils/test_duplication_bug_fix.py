#!/usr/bin/env python3
"""
Тесты для исправления бага в многоуровневом анализе дубликатов.

Архитектурное решение:
- Тесты написаны ДО исправления кода (TDD)
- Демонстрируют текущий баг и ожидаемое поведение
- Фокус на семантике уровней дубликатов

Trade-offs:
- Strict = 1.0 это жёстче, но точнее отражает "идентичность"
- 0.95 остаётся порогом для high - баланс между строгостью и практичностью
"""
import unittest
from pathlib import Path
import json
from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestDuplicationBugFix(unittest.TestCase):
    """Тесты для исправления бага с неправильной категоризацией strict дубликатов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.test_registry = {
            "test.auth.TestTokenValidation": {
                "purpose": "Валидация токенов",
                "covers": ["b3sdk.auth.token"],
                "patterns": ["unit", "validation"],
                "depends_on": [],
                "ai_hints": {}
            },
            "test.security.TestTokenCheck": {
                "purpose": "Проверка токенов", 
                "covers": ["b3sdk.auth.token", "b3sdk.security.utils"],  # Разные covers!
                "patterns": ["unit", "validation"],
                "depends_on": [],
                "ai_hints": {}
            },
            "test.auth.TestTokenClone": {
                "purpose": "Валидация токенов",
                "covers": ["b3sdk.auth.token"],  # Те же covers
                "patterns": ["unit", "validation"],  # Те же patterns
                "depends_on": [],
                "ai_hints": {}
            }
        }
        
    def test_bug_demonstration_different_covers_not_strict(self):
        """
        Демонстрация бага: тесты с similarity >= 0.95 но разными covers 
        НЕ должны быть strict дубликатами.
        
        Текущее поведение: попадают в strict (БАГ)
        Ожидаемое: должны быть в high
        """
        generator = TestDocumentationGenerator()
        
        # Метод _generate_duplication_report принимает registry как аргумент
        report = generator._generate_duplication_report(self.test_registry)
        
        # Проверяем что есть пара TestTokenValidation-TestTokenCheck
        strict_pairs = [
            (d["test1"], d["test2"]) 
            for d in report["by_level"]["strict"]
        ]
        
        # БАГ: эта пара НЕ должна быть в strict, т.к. covers разные
        bug_pair = ("test.auth.TestTokenValidation", "test.security.TestTokenCheck")
        reverse_pair = (bug_pair[1], bug_pair[0])
        
        # Текущий код неправильно добавляет эту пару в strict
        # После исправления этот assert должен проходить:
        self.assertNotIn(
            bug_pair, 
            strict_pairs,
            "Тесты с разными covers не должны быть strict дубликатами"
        )
        self.assertNotIn(
            reverse_pair,
            strict_pairs, 
            "Тесты с разными covers не должны быть strict дубликатами (обратный порядок)"
        )
        
    def test_true_strict_duplicates_with_identical_everything(self):
        """
        Истинные strict дубликаты: similarity = 1.0 AND одинаковые covers.
        """
        generator = TestDocumentationGenerator()
        
        report = generator._generate_duplication_report(self.test_registry)
        
        # TestTokenValidation и TestTokenClone - истинные дубликаты
        strict_pairs = [
            (d["test1"], d["test2"]) 
            for d in report["by_level"]["strict"]
        ]
        
        true_duplicate = ("test.auth.TestTokenValidation", "test.auth.TestTokenClone")
        reverse = (true_duplicate[1], true_duplicate[0])
        
        # Одна из пар должна быть в strict
        self.assertTrue(
            true_duplicate in strict_pairs or reverse in strict_pairs,
            "Тесты с идентичными covers и patterns должны быть strict дубликатами"
        )
        
    def test_high_similarity_different_covers_goes_to_high(self):
        """
        Тесты с similarity >= 0.95 но разными covers должны попадать в high.
        """
        generator = TestDocumentationGenerator()
        
        report = generator._generate_duplication_report(self.test_registry)
        
        # Ищем пару в high уровне
        high_pairs = [
            (d["test1"], d["test2"]) 
            for d in report["by_level"]["high"]
        ]
        
        expected_in_high = ("test.auth.TestTokenValidation", "test.security.TestTokenCheck")
        reverse = (expected_in_high[1], expected_in_high[0])
        
        self.assertTrue(
            expected_in_high in high_pairs or reverse in high_pairs,
            f"Тесты с высокой схожестью но разными covers должны быть в high. "
            f"High pairs: {high_pairs}"
        )
        
    def test_new_strict_semantics_only_perfect_clones(self):
        """
        Новая семантика strict: только идеальные клоны (similarity = 1.0).
        """
        # Создаём данные где similarity < 1.0
        test_data = {
            "test.module1.TestA": {
                "purpose": "Тест A",
                "covers": ["module.a"],
                "patterns": ["unit", "validation"],
                "depends_on": [],
                "ai_hints": {}
            },
            "test.module2.TestB": {
                "purpose": "Тест B",
                "covers": ["module.a"],  # Те же covers
                "patterns": ["unit", "validation", "boundary"],  # Немного разные patterns
                "depends_on": [],
                "ai_hints": {}
            }
        }
        
        generator = TestDocumentationGenerator()
        
        report = generator._generate_duplication_report(test_data)
        
        # С разными patterns similarity < 1.0, не должно быть strict
        self.assertEqual(
            len(report["by_level"]["strict"]), 
            0,
            "Strict должен содержать только тесты с similarity = 1.0"
        )
        
        # Но должно быть в high (если similarity >= 0.95)
        self.assertGreater(
            len(report["by_level"]["high"]),
            0,
            "Тесты с высокой схожестью должны быть в high"
        )

    def test_similarity_calculation_unchanged(self):
        """
        Убеждаемся что расчёт similarity не изменился.
        Формула: 0.7 * covers_similarity + 0.3 * patterns_similarity
        """
        generator = TestDocumentationGenerator()
        
        # Полное совпадение
        test1_data = {
            "covers": ["a", "b"],
            "patterns": ["x", "y"]
        }
        test2_data = {
            "covers": ["a", "b"],
            "patterns": ["x", "y"]
        }
        
        similarity = generator._calculate_similarity(test1_data, test2_data)
        self.assertEqual(similarity, 1.0, "Идентичные тесты должны иметь similarity = 1.0")
        
        # Частичное совпадение
        test3_data = {
            "covers": ["a", "b", "c"],  # 2/3 общих
            "patterns": ["x", "y"]       # все общие
        }
        
        similarity2 = generator._calculate_similarity(test1_data, test3_data)
        # covers: 2/(2+3-2) = 2/3 = 0.667
        # patterns: 2/2 = 1.0
        # total: 0.7 * 0.667 + 0.3 * 1.0 = 0.467 + 0.3 = 0.767
        self.assertAlmostEqual(similarity2, 0.767, places=3)
        
    def test_backwards_compatibility_duplicates_field(self):
        """
        Поле 'duplicates' должно содержать все strict дубликаты для обратной совместимости.
        """
        generator = TestDocumentationGenerator()
        
        report = generator._generate_duplication_report(self.test_registry)
        
        # duplicates = strict дубликаты
        self.assertEqual(
            len(report["duplicates"]),
            len(report["by_level"]["strict"]),
            "Поле duplicates должно содержать все strict дубликаты"
        )
        
        # Содержимое должно совпадать
        for dup in report["duplicates"]:
            self.assertIn(
                dup,
                report["by_level"]["strict"],
                "Каждый элемент duplicates должен быть в strict"
            )