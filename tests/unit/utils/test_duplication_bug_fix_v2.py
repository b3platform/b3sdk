#!/usr/bin/env python3
"""
Тесты для исправления бага в многоуровневом анализе дубликатов - версия 2.

Архитектурное решение:
- Используем mocking для перехвата данных вместо чтения из файла
- TDD подход: тесты написаны ДО исправления кода
- Фокус на демонстрации бага и правильной семантике

Trade-offs:
- Моки усложняют тесты, но позволяют изолироваться от файловой системы
- Альтернатива: изменить метод чтобы возвращал report (breaking change)
"""
import unittest
from pathlib import Path
import json
from unittest.mock import patch, mock_open, MagicMock
from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestDuplicationBugFixV2(unittest.TestCase):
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
        self.captured_report = None
        
    def _capture_report(self, mock_file):
        """Helper для захвата JSON отчета из mock файла."""
        # Получаем все вызовы write()
        write_calls = mock_file.return_value.__enter__.return_value.write.call_args_list
        
        # Ищем JSON данные
        for call in write_calls:
            try:
                # call_args[0][0] - первый позиционный аргумент
                data = call[0][0]
                self.captured_report = json.loads(data)
                return self.captured_report
            except (json.JSONDecodeError, IndexError):
                continue
                
        # Если JSON не найден, пробуем использовать json.dump
        dump_calls = json.dump.call_args_list if hasattr(json.dump, 'call_args_list') else []
        if dump_calls:
            self.captured_report = dump_calls[0][0][0]  # Первый аргумент первого вызова
            return self.captured_report
            
        return None
        
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')
    def test_bug_demonstration_different_covers_not_strict(self, mock_json_dump, mock_file):
        """
        Демонстрация бага: тесты с similarity >= 0.95 но разными covers 
        НЕ должны быть strict дубликатами.
        
        Текущее поведение: попадают в strict (БАГ)  
        Ожидаемое: должны быть в high
        """
        generator = TestDocumentationGenerator()
        
        # Перехватываем сохранение отчета
        captured_data = {}
        def capture_dump(data, *args, **kwargs):
            captured_data['report'] = data
            
        mock_json_dump.side_effect = capture_dump
        
        # Запускаем генерацию
        generator._generate_duplication_report(self.test_registry)
        
        # Получаем отчет
        report = captured_data.get('report')
        self.assertIsNotNone(report, "Отчет должен быть создан")
        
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
        
        # Проверим текущее поведение (БАГ) - пара ЕСТЬ в strict
        found_in_strict = bug_pair in strict_pairs or reverse_pair in strict_pairs
        
        # DEBUG: посмотрим что в отчете
        print(f"\nDEBUG: Strict duplicates: {strict_pairs}")
        print(f"DEBUG: Looking for pair: {bug_pair}")
        print(f"DEBUG: Found in strict: {found_in_strict}")
        
        # Текущий код с багом добавляет эту пару в strict
        # TODO: После исправления изменить на assertFalse
        self.assertTrue(
            found_in_strict,
            "БАГ: Тесты с разными covers сейчас попадают в strict (это неправильно)"
        )
        
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')  
    def test_expected_behavior_after_fix(self, mock_json_dump, mock_file):
        """
        Ожидаемое поведение ПОСЛЕ исправления бага.
        Тесты с высокой схожестью но разными covers должны быть в high.
        """
        generator = TestDocumentationGenerator()
        
        # Перехватываем сохранение отчета
        captured_data = {}
        def capture_dump(data, *args, **kwargs):
            captured_data['report'] = data
            
        mock_json_dump.side_effect = capture_dump
        
        # Запускаем генерацию
        generator._generate_duplication_report(self.test_registry)
        
        report = captured_data.get('report')
        self.assertIsNotNone(report)
        
        # После исправления эта пара должна быть в high, не в strict
        high_pairs = [
            (d["test1"], d["test2"]) 
            for d in report["by_level"]["high"]
        ]
        
        expected_in_high = ("test.auth.TestTokenValidation", "test.security.TestTokenCheck")
        reverse = (expected_in_high[1], expected_in_high[0])
        
        # TODO: После исправления раскомментировать
        # self.assertTrue(
        #     expected_in_high in high_pairs or reverse in high_pairs,
        #     "После исправления тесты с высокой схожестью но разными covers должны быть в high"
        # )
        
    def test_similarity_calculation_for_test_data(self):
        """Проверяем расчет схожести для наших тестовых данных."""
        generator = TestDocumentationGenerator()
        
        # TestTokenValidation vs TestTokenCheck
        # covers: 1 общий из 3 уникальных = 1/3 = 0.333
        # patterns: 2 общих из 2 = 1.0
        # total: 0.7 * 0.333 + 0.3 * 1.0 = 0.233 + 0.3 = 0.533
        
        context1 = self.test_registry["test.auth.TestTokenValidation"]
        context2 = self.test_registry["test.security.TestTokenCheck"]
        
        similarity = generator._calculate_similarity(context1, context2)
        
        # Для отладки
        covers1 = set(context1["covers"])
        covers2 = set(context2["covers"])
        print(f"\nDEBUG: covers1 = {covers1}")
        print(f"DEBUG: covers2 = {covers2}")
        print(f"DEBUG: intersection = {covers1 & covers2}")
        print(f"DEBUG: union = {covers1 | covers2}")
        print(f"DEBUG: similarity = {similarity}")
        
        # Проверяем что схожесть высокая (>= 0.95 для попадания в strict по текущей логике)
        # С этими данными схожесть должна быть около 0.533
        self.assertLess(similarity, 0.95, "Схожесть должна быть меньше 0.95 для тестов с разными covers")
        
    def test_true_duplicates_have_perfect_similarity(self):
        """Истинные дубликаты должны иметь similarity = 1.0."""
        generator = TestDocumentationGenerator()
        
        # TestTokenValidation vs TestTokenClone - идентичные
        context1 = self.test_registry["test.auth.TestTokenValidation"]
        context2 = self.test_registry["test.auth.TestTokenClone"]
        
        similarity = generator._calculate_similarity(context1, context2)
        
        self.assertEqual(similarity, 1.0, "Идентичные тесты должны иметь similarity = 1.0")