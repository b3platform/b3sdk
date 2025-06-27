#!/usr/bin/env python3
"""
Интеграционный тест многоуровневого поиска дубликатов.

Проверяет работу на реальном реестре тестов B3SDK.
"""
import unittest
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
from tests.utils.generate_test_docs import TestDocumentationGenerator


class TestMultilevelDuplicationIntegration(unittest.TestCase):
    """Интеграционные тесты многоуровневого анализа."""
    
    def setUp(self):
        """Подготовка для каждого теста."""
        # Используем реальный путь к проекту
        self.project_root = Path(__file__).parent.parent.parent.parent
        self.generator = TestDocumentationGenerator(
            project_root=self.project_root,
            verbose=False
        )
        
    def test_real_registry_analysis(self):
        """Тест анализа реального реестра тестов."""
        # Загружаем реальный реестр
        registry_path = self.project_root / "wd" / "ai-context" / "testing" / ".generated" / "test_registry.json"
        
        if not registry_path.exists():
            self.skipTest("Test registry not found. Run annotated tests first.")
            
        with open(registry_path, 'r', encoding='utf-8') as f:
            registry = json.load(f)
            
        # Проверяем что есть данные для анализа
        self.assertGreater(len(registry), 0, "Registry should not be empty")
        
        # Генерируем отчет
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            self.generator.generated_dir = Path(tmpdir)
            self.generator._generate_duplication_report(registry)
            
            # Читаем сгенерированный отчет
            report_path = Path(tmpdir) / "duplication_report.json"
            self.assertTrue(report_path.exists())
            
            with open(report_path, 'r', encoding='utf-8') as f:
                report = json.load(f)
                
        # Анализируем результаты
        print("\n📊 Анализ реального реестра тестов:")
        print(f"   Проанализировано пар: {report['summary']['analyzed_pairs']}")
        print(f"   Strict дубликаты (≥0.95): {report['summary']['total_strict']}")
        print(f"   High схожесть (≥0.85): {report['summary']['total_high']}")
        print(f"   Medium схожесть (≥0.75): {report['summary']['total_medium']}")
        print(f"   Low схожесть (≥0.65): {report['summary']['total_low']}")
        
        # Проверяем структуру отчета
        self.assertIn('summary', report)
        self.assertIn('by_level', report)
        self.assertIn('duplicates', report)  # Обратная совместимость
        
        # Если есть strict дубликаты, выводим их
        if report['summary']['total_strict'] > 0:
            print("\n🔴 Найдены STRICT дубликаты (≥0.95):")
            for dup in report['by_level']['strict'][:5]:  # Первые 5
                print(f"   - {dup['test1']}")
                print(f"     {dup['test2']}")
                print(f"     Схожесть: {dup['similarity']}")
                print(f"     Файлы: {dup['file1']} vs {dup['file2']}")
                print(f"     Covers: {dup['shared_covers']}")
                print()
        
        # Если есть пары с высокой схожестью, выводим их
        if report['summary']['total_high'] > 0:
            print("\n⚠️  Найдены тесты с высокой схожестью (≥0.85):")
            for dup in report['by_level']['high'][:3]:  # Первые 3
                print(f"   - {dup['test1']}")
                print(f"     {dup['test2']}")
                print(f"     Схожесть: {dup['similarity']}")
                
    def test_custom_thresholds_on_real_data(self):
        """Тест кастомных порогов на реальных данных."""
        # Более агрессивные пороги для поиска
        custom_levels = {
            "strict": 0.90,
            "high": 0.80,
            "medium": 0.70,
            "low": 0.60
        }
        
        generator = TestDocumentationGenerator(
            project_root=self.project_root,
            duplication_levels=custom_levels
        )
        
        # Загружаем реестр
        registry_path = self.project_root / "wd" / "ai-context" / "testing" / ".generated" / "test_registry.json"
        
        if not registry_path.exists():
            self.skipTest("Test registry not found")
            
        with open(registry_path, 'r', encoding='utf-8') as f:
            registry = json.load(f)
            
        # Генерируем отчет с кастомными порогами
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            generator.generated_dir = Path(tmpdir)
            generator._generate_duplication_report(registry)
            
            report_path = Path(tmpdir) / "duplication_report.json"
            with open(report_path, 'r', encoding='utf-8') as f:
                report = json.load(f)
                
        # С более низкими порогами должно быть больше находок
        print(f"\n📊 Анализ с кастомными порогами:")
        print(f"   Strict (≥0.90): {report['summary']['total_strict']}")
        print(f"   High (≥0.80): {report['summary']['total_high']}")
        print(f"   Medium (≥0.70): {report['summary']['total_medium']}")
        print(f"   Low (≥0.60): {report['summary']['total_low']}")
        
        # Проверяем что пороги сохранены в отчете
        self.assertEqual(report['summary']['thresholds'], custom_levels)


if __name__ == '__main__':
    unittest.main(verbose=2)