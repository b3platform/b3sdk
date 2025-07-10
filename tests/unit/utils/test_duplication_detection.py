"""
Тесты для алгоритма обнаружения дубликатов в generate_test_docs.py

Контекст: Статистика показывает 0 дубликатов, но это может быть ошибкой алгоритма.
Цель: Проверить корректность работы алгоритма обнаружения дубликатов.
"""

import unittest
from pathlib import Path
import sys
import json
from unittest.mock import patch, MagicMock

# Добавляем путь к модулю
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestDuplicationDetection(unittest.TestCase):
    """Тесты алгоритма обнаружения дубликатов тестов."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.generator = TestDocumentationGenerator(project_root=Path("/fake/project"))
        
        # Тестовый реестр с потенциальными дубликатами
        self.test_registry = {
            # Два теста из ОДНОГО файла с одинаковыми covers
            "tests.unit.test_client.TestA": {
                "covers": ["module.A"],
                "patterns": ["unit", "basic"],
                "test_file": "tests/unit/test_client.py"
            },
            "tests.unit.test_client.TestB": {
                "covers": ["module.A"],
                "patterns": ["unit", "basic"],
                "test_file": "tests/unit/test_client.py"
            },
            
            # Два теста из РАЗНЫХ файлов с одинаковыми covers
            "tests.unit.test_foo.TestC": {
                "covers": ["module.B"],
                "patterns": ["unit", "advanced"],
                "test_file": "tests/unit/test_foo.py"
            },
            "tests.unit.test_bar.TestD": {
                "covers": ["module.B"],
                "patterns": ["unit", "advanced"],
                "test_file": "tests/unit/test_bar.py"
            },
            
            # Тесты с частичным пересечением covers
            "tests.unit.test_service.TestE": {
                "covers": ["module.C", "module.D"],
                "patterns": ["unit", "integration"],
                "test_file": "tests/unit/test_service.py"
            },
            "tests.unit.test_service.TestF": {
                "covers": ["module.C", "module.E"],
                "patterns": ["unit", "integration"],
                "test_file": "tests/unit/test_service.py"
            },
        }
    
    def test_calculate_similarity_identical_contexts(self):
        """Тест расчета схожести для идентичных контекстов."""
        context1 = {
            "covers": ["module.A", "module.B"],
            "patterns": ["unit", "mock"]
        }
        context2 = {
            "covers": ["module.A", "module.B"],
            "patterns": ["unit", "mock"]
        }
        
        similarity = self.generator._calculate_similarity(context1, context2)
        self.assertEqual(similarity, 1.0, "Идентичные контексты должны иметь схожесть 1.0")
    
    def test_calculate_similarity_different_contexts(self):
        """Тест расчета схожести для разных контекстов."""
        context1 = {
            "covers": ["module.A"],
            "patterns": ["unit"]
        }
        context2 = {
            "covers": ["module.B"],
            "patterns": ["integration"]
        }
        
        similarity = self.generator._calculate_similarity(context1, context2)
        self.assertEqual(similarity, 0.0, "Полностью разные контексты должны иметь схожесть 0.0")
    
    def test_calculate_similarity_partial_overlap(self):
        """Тест расчета схожести для частично пересекающихся контекстов."""
        context1 = {
            "covers": ["module.A", "module.B"],
            "patterns": ["unit", "mock"]
        }
        context2 = {
            "covers": ["module.B", "module.C"],
            "patterns": ["unit", "integration"]
        }
        
        similarity = self.generator._calculate_similarity(context1, context2)
        # covers: 1 общий из 3 уникальных = 1/3 = 0.333
        # patterns: 1 общий из 3 уникальных = 1/3 = 0.333
        # weighted: 0.7 * 0.333 + 0.3 * 0.333 ≈ 0.333
        self.assertAlmostEqual(similarity, 0.333, places=2)
    
    def test_different_file_check_bug(self):
        """Тест демонстрирующий баг в проверке 'разных файлов'."""
        # Два теста из одного файла test_client.py
        test1_key = "tests.unit.test_client.TestA"
        test2_key = "tests.unit.test_client.TestB"
        
        # Текущая логика проверки
        different_files = test1_key.split('.')[:-1] != test2_key.split('.')[:-1]
        
        self.assertFalse(different_files, 
            "Тесты из одного файла НЕ должны считаться из разных файлов")
        
        # Правильная логика должна сравнивать файлы, а не модули
        # Например, через test_file из контекста
    
    def test_duplication_detection_same_file(self):
        """Тест: дубликаты в одном файле НЕ должны обнаруживаться."""
        with patch.object(self.generator, 'generated_dir', Path("/tmp/test")):
            with patch('builtins.open', unittest.mock.mock_open()) as mock_file:
                with patch.object(Path, 'mkdir'):
                    # Вызываем метод с тестовым реестром
                    self.generator._generate_duplication_report({
                        "tests.unit.test_client.TestA": self.test_registry["tests.unit.test_client.TestA"],
                        "tests.unit.test_client.TestB": self.test_registry["tests.unit.test_client.TestB"]
                    })
                    
                    # Получаем записанные данные
                    handle = mock_file()
                    written_data = ''.join(call.args[0] for call in handle.write.call_args_list)
                    report = json.loads(written_data)
                    
                    self.assertEqual(report["summary"]["total_duplicates"], 0,
                        "Дубликаты в одном файле НЕ должны обнаруживаться")
    
    def test_duplication_detection_different_files_broken(self):
        """Тест демонстрирующий, что текущий алгоритм НЕ находит дубликаты из разных файлов."""
        with patch.object(self.generator, 'generated_dir', Path("/tmp/test")):
            with patch('builtins.open', unittest.mock.mock_open()) as mock_file:
                with patch.object(Path, 'mkdir'):
                    # Тесты из разных файлов с идентичными covers и patterns
                    self.generator._generate_duplication_report({
                        "tests.unit.test_foo.TestC": self.test_registry["tests.unit.test_foo.TestC"],
                        "tests.unit.test_bar.TestD": self.test_registry["tests.unit.test_bar.TestD"]
                    })
                    
                    handle = mock_file()
                    written_data = ''.join(call.args[0] for call in handle.write.call_args_list)
                    report = json.loads(written_data)
                    
                    # БАГ: Алгоритм должен найти эти дубликаты, но не находит!
                    # Потому что проверка "разных файлов" работает некорректно
                    self.assertEqual(report["summary"]["total_duplicates"], 0,
                        "ТЕКУЩИЙ БАГ: Алгоритм НЕ находит дубликаты из разных файлов!")
    
    def test_real_b3sdk_tests_analysis(self):
        """Анализ реальных тестов B3SDK на дубликаты."""
        # 6 тестов покрывают b3sdk.client.B3Client
        b3_client_tests = [
            ("tests.unit.test_client.TestB3ClientInitialization", ["unit", "configuration", "factory"]),
            ("tests.unit.test_client.TestB3ClientDatasets", ["unit", "dataset-discovery", "caching"]),
            ("tests.unit.test_client.TestB3ClientFactoryMethods", ["unit", "factory", "auth"]),
            ("tests.unit.test_client.TestB3ClientBulkOperations", ["unit", "bulk-operations", "crud"]),
            ("tests.unit.test_client.TestB3ClientResourceManagement", ["unit", "configuration"]),
            ("tests.unit.test_client.TestB3ClientTransportIntegration", ["unit", "_transport"]),
        ]
        
        # Все тесты из одного файла test_client.py
        for i, (test1_key, patterns1) in enumerate(b3_client_tests):
            for j, (test2_key, patterns2) in enumerate(b3_client_tests):
                if i < j:
                    # Проверка "разных файлов" по текущему алгоритму
                    different_files = test1_key.split('.')[:-1] != test2_key.split('.')[:-1]
                    
                    self.assertFalse(different_files,
                        f"{test1_key} и {test2_key} из одного файла, но алгоритм думает иначе")
        
        # Вывод: все 6 тестов НЕ будут считаться дубликатами из-за бага


class TestDuplicationDetectionFixed(unittest.TestCase):
    """Тесты для исправленного алгоритма обнаружения дубликатов."""
    
    def test_fixed_different_files_check(self):
        """Предложение исправления: использовать test_file из контекста."""
        context1 = {"test_file": "tests/unit/test_client.py"}
        context2 = {"test_file": "tests/unit/test_client.py"}
        context3 = {"test_file": "tests/unit/test_foo.py"}
        
        # Правильная проверка
        same_file = context1["test_file"] == context2["test_file"]
        different_files = context1["test_file"] != context3["test_file"]
        
        self.assertTrue(same_file, "Тесты из одного файла")
        self.assertTrue(different_files, "Тесты из разных файлов")
    
    def test_improved_duplication_criteria(self):
        """Предложение: более гибкие критерии дубликатов."""
        # Вместо строгого covers1_set == covers2_set
        # можно использовать пороговое пересечение
        
        covers1 = {"module.A", "module.B", "module.C"}
        covers2 = {"module.A", "module.B", "module.D"}
        
        # Jaccard similarity для covers
        intersection = len(covers1 & covers2)
        union = len(covers1 | covers2)
        jaccard = intersection / union if union > 0 else 0.0
        
        self.assertEqual(jaccard, 0.5, "50% пересечение модулей")
        
        # Можно считать дубликатами при jaccard > 0.8
        # Это позволит найти тесты с высоким пересечением


if __name__ == "__main__":
    unittest.main()