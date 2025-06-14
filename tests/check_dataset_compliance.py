#!/usr/bin/env python3
"""
Скрипт проверки соответствия кода требованиям работы с датасетами.

Проверяет:
1. Отсутствие использования model_name
2. Использование констант вместо захардкоженных строк
3. Обязательность схем
4. Отсутствие deprecation warnings
"""

import os
import sys
import re
from pathlib import Path
from typing import List, Tuple, Dict


class ComplianceChecker:
    """Проверка соответствия требованиям."""
    
    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.tests_dir = project_root / "tests"
        self.errors: List[Tuple[str, int, str]] = []
        self.warnings: List[Tuple[str, int, str]] = []
        self.stats: Dict[str, int] = {
            'files_checked': 0,
            'model_name_found': 0,
            'hardcoded_datasets': 0,
            'missing_dataset_code': 0,
            'deprecated_api': 0
        }
    
    def check_all(self) -> bool:
        """Выполнить все проверки."""
        print("🔍 Проверка соответствия требованиям работы с датасетами...\n")
        
        # Проверки
        self._check_no_model_name()
        self._check_no_hardcoded_datasets()
        self._check_dataset_code_usage()
        self._check_no_deprecated_api()
        
        # Результаты
        self._print_results()
        
        return len(self.errors) == 0
    
    def _check_no_model_name(self):
        """Проверка отсутствия model_name."""
        print("1️⃣  Проверка на использование model_name...")
        
        pattern = re.compile(r'model_name\s*=\s*["\']?\w+["\']?')
        
        for py_file in self._get_python_files():
            # Пропускаем файлы с тестами миграции и deprecated функциональности
            if any(skip in str(py_file) for skip in ['test_migration', 'test_deprecated']):
                continue
                
            with open(py_file, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.splitlines()
                
                for line_num, line in enumerate(lines, 1):
                    if 'model_name' in line and not line.strip().startswith('#'):
                        # Проверяем контекст - если это тест deprecated behavior, пропускаем
                        if line_num > 0:
                            # Смотрим на предыдущие строки для контекста
                            context_start = max(0, line_num - 5)
                            context_lines = lines[context_start:line_num]
                            context = '\n'.join(context_lines)
                            
                            # Если это тест ошибки/исключения, пропускаем
                            if any(marker in context.lower() for marker in 
                                   ['assertraises', 'with self.assertraises', 'valueerror', 
                                    'deprecated', 'test_old', 'test_legacy']):
                                continue
                        
                        # Исключаем комментарии и документацию
                        if pattern.search(line):
                            self.errors.append((
                                str(py_file),
                                line_num,
                                f"Использование model_name: {line.strip()}"
                            ))
                            self.stats['model_name_found'] += 1
    
    def _check_no_hardcoded_datasets(self):
        """Проверка на захардкоженные названия датасетов."""
        print("2️⃣  Проверка на захардкоженные датасеты...")
        
        # Известные датасеты
        known_datasets = [
            'waste_site', 'participant', 'territories', 'products', 
            'employees', 'regions', 'contacts', 'orders'
        ]
        
        # Паттерны для поиска
        patterns = [
            # client.dataset("waste_site")
            re.compile(r'\.dataset\s*\(\s*["\'](' + '|'.join(known_datasets) + r')["\']'),
            # dataset_code="waste_site"
            re.compile(r'dataset_code\s*=\s*["\'](' + '|'.join(known_datasets) + r')["\']'),
        ]
        
        for py_file in self._get_python_files():
            # Пропускаем файлы где это допустимо
            if any(skip in str(py_file) for skip in ['constants.py', 'test_data_factories.py', 'base.py']):
                continue
                
            with open(py_file, 'r', encoding='utf-8') as f:
                content = f.read()
                for line_num, line in enumerate(content.splitlines(), 1):
                    # Пропускаем комментарии и импорты
                    if line.strip().startswith('#') or line.strip().startswith('from') or line.strip().startswith('import'):
                        continue
                    
                    for pattern in patterns:
                        match = pattern.search(line)
                        if match:
                            # Проверяем что это не использование констант
                            if 'TestDatasets.' not in line:
                                self.warnings.append((
                                    str(py_file),
                                    line_num,
                                    f"Захардкоженный датасет '{match.group(1)}': {line.strip()}"
                                ))
                                self.stats['hardcoded_datasets'] += 1
    
    def _check_dataset_code_usage(self):
        """Проверка использования dataset_code параметра."""
        print("3️⃣  Проверка использования dataset_code...")
        
        # Паттерн для старого API
        old_api_pattern = re.compile(r'\.dataset\s*\(\s*["\']?\w+["\']?\s*\)')
        
        for py_file in self._get_python_files():
            with open(py_file, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    if '.dataset(' in line and 'dataset_code' not in line:
                        # Исключаем определения методов
                        if 'def dataset' not in line:
                            match = old_api_pattern.search(line)
                            if match:
                                self.warnings.append((
                                    str(py_file),
                                    line_num,
                                    f"Использование старого API без dataset_code: {line.strip()}"
                                ))
                                self.stats['missing_dataset_code'] += 1
    
    def _check_no_deprecated_api(self):
        """Проверка на использование deprecated API."""
        print("4️⃣  Проверка на deprecated API...")
        
        deprecated_patterns = [
            (re.compile(r'DatasetRepository\s*\([^)]*\)'), 'без схемы'),
            (re.compile(r'model_name\s*='), 'model_name параметр'),
        ]
        
        for py_file in self._get_python_files():
            with open(py_file, 'r', encoding='utf-8') as f:
                content = f.read()
                for line_num, line in enumerate(content.splitlines(), 1):
                    for pattern, desc in deprecated_patterns:
                        if pattern.search(line):
                            # Проверяем что в DatasetRepository есть schema
                            if 'DatasetRepository' in line and 'schema=' in line:
                                continue
                            
                            self.warnings.append((
                                str(py_file),
                                line_num,
                                f"Deprecated API ({desc}): {line.strip()}"
                            ))
                            self.stats['deprecated_api'] += 1
    
    def _get_python_files(self) -> List[Path]:
        """Получить все Python файлы в директории tests."""
        py_files = []
        for file_path in self.tests_dir.rglob("*.py"):
            # Пропускаем __pycache__
            if '__pycache__' not in str(file_path):
                py_files.append(file_path)
                self.stats['files_checked'] += 1
        return py_files
    
    def _print_results(self):
        """Вывести результаты проверки."""
        print("\n" + "="*60)
        print("📊 РЕЗУЛЬТАТЫ ПРОВЕРКИ")
        print("="*60)
        
        print(f"\n✅ Проверено файлов: {self.stats['files_checked']}")
        
        # Статистика
        print("\n📈 Статистика:")
        print(f"  - Использований model_name: {self.stats['model_name_found']}")
        print(f"  - Захардкоженных датасетов: {self.stats['hardcoded_datasets']}")
        print(f"  - Вызовов без dataset_code: {self.stats['missing_dataset_code']}")
        print(f"  - Deprecated API: {self.stats['deprecated_api']}")
        
        # Ошибки
        if self.errors:
            print(f"\n❌ НАЙДЕНО ОШИБОК: {len(self.errors)}")
            for file_path, line_num, message in self.errors[:10]:  # Первые 10
                print(f"  {file_path}:{line_num} - {message}")
            if len(self.errors) > 10:
                print(f"  ... и еще {len(self.errors) - 10} ошибок")
        
        # Предупреждения
        if self.warnings:
            print(f"\n⚠️  ПРЕДУПРЕЖДЕНИЙ: {len(self.warnings)}")
            for file_path, line_num, message in self.warnings[:10]:  # Первые 10
                rel_path = Path(file_path).relative_to(self.project_root)
                print(f"  {rel_path}:{line_num} - {message}")
            if len(self.warnings) > 10:
                print(f"  ... и еще {len(self.warnings) - 10} предупреждений")
        
        # Итог
        print("\n" + "="*60)
        if not self.errors and not self.warnings:
            print("✅ ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ УСПЕШНО!")
            print("Код полностью соответствует требованиям работы с датасетами.")
        elif not self.errors:
            print("✅ Критических ошибок не найдено.")
            print(f"⚠️  Есть {len(self.warnings)} предупреждений для review.")
        else:
            print("❌ НАЙДЕНЫ КРИТИЧЕСКИЕ ОШИБКИ!")
            print("Необходимо исправить все ошибки перед merge.")
        print("="*60)


def main():
    """Основная функция."""
    # Определяем корень проекта
    script_path = Path(__file__).resolve()
    project_root = script_path.parent.parent  # b3sdk/
    
    # Проверяем что мы в правильной директории
    if not (project_root / "tests").exists():
        print("❌ Ошибка: не найдена директория tests/")
        print(f"Текущая директория: {project_root}")
        sys.exit(1)
    
    # Запускаем проверку
    checker = ComplianceChecker(project_root)
    success = checker.check_all()
    
    # Возвращаем код выхода
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()