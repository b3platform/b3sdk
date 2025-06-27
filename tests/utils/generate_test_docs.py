#!/usr/bin/env python3
"""
Test Documentation Generator for B3SDK

Generates AI-optimized documentation from test annotations.
Part of TDaC (Test Documentation as Code) implementation.

Архитектурное решение:
- Это самодостаточная утилита, не предполагающая расширения
- Все функции генерации объединены в один класс для простоты
- Разделение на компоненты НЕ требуется (KISS принцип)
- При необходимости новых форматов - добавляются методы в этот класс

Trade-offs:
- Получили: простота использования и поддержки
- Потеряли: возможность независимого расширения компонентов
- Оправдано для утилиты в проекте среднего размера
"""
import json
import yaml
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Tuple, Optional
import argparse


class TestDocumentationGenerator:
    """Generates documentation from test context annotations."""
    
    # Уровни дубликатов по умолчанию
    DEFAULT_DUPLICATION_LEVELS = {
        "strict": 0.95,    # Точные дубликаты (блокировать в CI)
        "high": 0.85,      # Высокая избыточность (warning)
        "medium": 0.75,    # Стоит проверить (info)
        "low": 0.65        # Потенциальные кандидаты (debug)
    }
    
    def __init__(self, project_root: Path = None, verbose: bool = False, 
                 duplication_levels: Dict = None):
        """Initialize generator with project root.
        
        Args:
            project_root: Корневая директория проекта
            verbose: Включить подробный вывод
            duplication_levels: Кастомные уровни дубликатов (опционально)
            
        Архитектурное решение:
        - Добавлена поддержка многоуровневого поиска дубликатов
        - Обратная совместимость через поле 'duplicates' в отчете
        - Гибкая настройка порогов для разных проектов
        """
        # Сначала настраиваем логирование, чтобы можно было использовать в _find_project_root
        self.logger = logging.getLogger(__name__)
        if verbose:
            self.logger.setLevel(logging.DEBUG)
        else:
            self.logger.setLevel(logging.INFO)
            
        # Настройка уровней дубликатов
        self.DUPLICATION_LEVELS = duplication_levels or self.DEFAULT_DUPLICATION_LEVELS.copy()
            
        # Если project_root не указан, ищем корень проекта автоматически
        if project_root is None:
            self.project_root = self._find_project_root()
            if verbose:
                print(f"🔍 Auto-detected project root: {self.project_root}")
        else:
            self.project_root = project_root
            
        self.registry_path = self.project_root / "wd" / "ai-context" / "testing" / ".generated" / "test_registry.json"
        self.output_dir = self.project_root / "wd" / "ai-context" / "testing"
        self.generated_dir = self.output_dir / ".generated"
    
    def _find_project_root(self) -> Path:
        """Находит корневую директорию проекта, ища маркеры вверх по дереву.
        
        Ищет следующие маркеры в порядке приоритета:
        1. pyproject.toml - основной файл конфигурации Python проекта
        2. .git - директория Git репозитория
        3. setup.py - альтернативный файл конфигурации
        
        Returns:
            Path: Путь к корневой директории проекта
            
        Raises:
            RuntimeError: Если корень проекта не найден
        """
        # Начинаем с текущей директории
        current_path = Path.cwd().resolve()
        
        # Маркеры проекта в порядке приоритета
        markers = ['pyproject.toml', '.git', 'setup.py']
        
        # Поднимаемся вверх по дереву директорий
        while current_path != current_path.parent:
            for marker in markers:
                marker_path = current_path / marker
                if marker_path.exists():
                    self.logger.debug(f"Found project root marker '{marker}' at {current_path}")
                    return current_path
            
            # Поднимаемся на уровень выше
            current_path = current_path.parent
        
        # Проверяем корневую директорию файловой системы
        for marker in markers:
            marker_path = current_path / marker
            if marker_path.exists():
                self.logger.debug(f"Found project root marker '{marker}' at {current_path}")
                return current_path
        
        # Если ничего не нашли, возвращаем текущую директорию с предупреждением
        self.logger.warning(
            "Could not find project root markers (pyproject.toml, .git, setup.py). "
            "Using current directory as project root."
        )
        print("⚠️  Could not auto-detect project root. Using current directory.")
        return Path.cwd().resolve()
        
    def generate_all(self, clean_registry=False):
        """Generate all documentation artifacts."""
        self.logger.info("🚀 Starting test documentation generation...")
        print("🚀 Starting test documentation generation...")
        
        # Clean registry if requested
        if clean_registry:
            print("🧹 Cleaning registry...")
            if self.registry_path.exists():
                self.registry_path.unlink()
            print("  ✓ Registry cleaned")
        
        # Load registry
        registry = self._load_registry()
        if not registry:
            self.logger.error("No test registry found. Run annotated tests first.")
            print("❌ No test registry found. Run annotated tests first.")
            return False
        
        # Validate and clean stale entries
        registry = self._validate_registry(registry)
        
        self.logger.info(f"Found {len(registry)} annotated tests")
        print(f"📊 Found {len(registry)} annotated tests")
        
        # Create output directories
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.generated_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self._handle_error("Creating output directories", e, critical=True)
            return False
        
        # Generate artifacts
        self._generate_coverage_markdown(registry)
        self._generate_ai_context(registry)
        self._generate_dependency_graph(registry)
        self._generate_coverage_report(registry)
        self._generate_duplication_report(registry)
        self._generate_dependency_analysis()
        
        self.logger.info("Documentation generation complete!")
        print("✅ Documentation generation complete!")
        return True
    
    def _load_registry(self) -> Dict:
        """Load test registry from file."""
        if not self.registry_path.exists():
            return {}
        
        try:
            with open(self.registry_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            self._handle_error(f"Loading registry (invalid JSON)", e)
            return {}
        except IOError as e:
            self._handle_error(f"Loading registry file", e)
            return {}
    
    def _validate_registry(self, registry: Dict) -> Dict:
        """Validate registry entries and remove stale ones."""
        self.logger.debug("Validating registry entries...")
        print("🔍 Validating registry entries...")
        
        valid_registry = {}
        removed_count = 0
        path_corrections = 0
        
        for test_key, context in registry.items():
            # Extract module path from test key (e.g., "tests.unit.test_client.TestClient")
            try:
                module_path = ".".join(test_key.split(".")[:-1])  # Remove class name
                
                # Skip __main__ entries (temporary test runs)
                if module_path.startswith("__main__"):
                    removed_count += 1
                    continue
                
                # Проверяем существование файла теста
                if "test_file" in context:
                    test_file_path = Path(context["test_file"])
                    # Если путь относительный, строим от корня проекта
                    if not test_file_path.is_absolute():
                        test_file_path = self.project_root / test_file_path
                    
                    # Проверяем существование файла
                    if not test_file_path.exists():
                        # Попытка исправить путь на основе module_path
                        corrected_path = self._correct_test_file_path(module_path)
                        if corrected_path and corrected_path.exists():
                            # Обновляем путь в контексте
                            context["test_file"] = str(corrected_path.relative_to(self.project_root))
                            valid_registry[test_key] = context
                            path_corrections += 1
                            self.logger.debug(f"Corrected path for {test_key}: {context['test_file']}")
                        else:
                            print(f"  ⚠️  Removing {test_key}: file {test_file_path} not found")
                            removed_count += 1
                            continue
                    else:
                        # Дополнительная проверка: файл должен быть Python модулем
                        if not test_file_path.suffix == '.py':
                            print(f"  ⚠️  Removing {test_key}: {test_file_path} is not a Python file")
                            removed_count += 1
                            continue
                        
                        valid_registry[test_key] = context
                else:
                    # Если нет информации о файле, удаляем запись
                    print(f"  ⚠️  Removing {test_key}: no test_file information")
                    removed_count += 1
                    continue
                    
            except Exception as e:
                self.logger.warning(f"Validation error for {test_key}: {e}")
                print(f"  ⚠️  Removing {test_key}: validation error {e}")
                removed_count += 1
                continue
        
        if path_corrections > 0:
            print(f"  🔧 Corrected {path_corrections} file paths")
            
        if removed_count > 0:
            print(f"  🗑️  Removed {removed_count} stale entries")
            
        if path_corrections > 0 or removed_count > 0:
            # Save cleaned/corrected registry back
            self._save_registry(valid_registry)
        else:
            print("  ✅ All entries valid")
        
        return valid_registry
    
    def _handle_error(self, operation: str, error: Exception, critical: bool = False) -> None:
        """Унифицированная обработка ошибок.
        
        Args:
            operation: Название операции где произошла ошибка
            error: Исключение
            critical: Если True, пробрасывает исключение дальше
        """
        error_msg = f"{operation}: {error}"
        
        # Всегда логируем с полным traceback
        self.logger.error(f"Error in {operation}", exc_info=True)
        
        # Всегда выводим пользователю
        print(f"❌ {error_msg}")
        
        # Если критично - пробрасываем
        if critical:
            raise
    
    def _correct_test_file_path(self, module_path: str) -> Optional[Path]:
        """Пытается исправить путь к файлу теста на основе модуля.
        
        Например:
        tests.unit.core.test_field -> tests/unit/core/test_field.py
        """
        # Преобразуем модуль в путь
        path_parts = module_path.split('.')
        file_path = self.project_root / Path(*path_parts).with_suffix('.py')
        
        if file_path.exists():
            return file_path
            
        # Пробуем альтернативные варианты
        # Может быть __init__.py?
        init_path = self.project_root / Path(*path_parts) / "__init__.py"
        if init_path.exists():
            return init_path
            
        return None
    
    def _save_registry(self, registry: Dict):
        """Save registry to file."""
        try:
            # Ensure directory exists
            self.registry_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.registry_path, 'w', encoding='utf-8') as f:
                json.dump(registry, f, indent=2, ensure_ascii=False)
        except IOError as e:
            self._handle_error("Saving registry", e)
        except Exception as e:
            self._handle_error("Creating registry directory", e)
    
    def _generate_coverage_markdown(self, registry: Dict):
        """Generate human-readable coverage documentation."""
        print("📝 Generating test_coverage.md...")
        
        lines = [
            "# 📋 Test Coverage Documentation for B3SDK",
            f"\n*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
            f"\n**Total Annotated Tests:** {len(registry)}",
            "\n## 📊 Coverage by Module\n"
        ]
        
        # Build coverage map
        coverage_map = self._build_coverage_map(registry)
        
        # Sort modules and generate documentation
        for module in sorted(coverage_map.keys()):
            tests = coverage_map[module]
            lines.append(f"### `{module}`")
            lines.append(f"**Covered by {len(tests)} test(s)**\n")
            
            for test_info in tests:
                test_key = test_info['test_key']
                context = test_info['context']
                lines.append(f"#### {test_key}")
                lines.append(f"- **Purpose:** {context['purpose']}")
                lines.append(f"- **File:** `{context['test_file']}`")
                lines.append(f"- **Patterns:** {', '.join(context['patterns']) or 'none'}")
                
                if context['ai_hints']:
                    lines.append("- **AI Hints:**")
                    for hint_key, hint_value in context['ai_hints'].items():
                        lines.append(f"  - **{hint_key}:** {hint_value}")
                
                lines.append("")  # Empty line between tests
        
        # Add pattern index
        lines.extend([
            "\n## 🎯 Tests by Pattern\n"
        ])
        
        pattern_map = self._build_pattern_map(registry)
        for pattern in sorted(pattern_map.keys()):
            tests = pattern_map[pattern]
            lines.append(f"### {pattern}")
            lines.append(f"**{len(tests)} test(s)**\n")
            for test in sorted(tests):
                lines.append(f"- {test}")
            lines.append("")
        
        # Save file
        output_path = self.generated_dir / "test_coverage.md"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            print(f"  ✓ Saved to {output_path}")
        except IOError as e:
            self._handle_error(f"Saving {output_path.name}", e)
    
    def _generate_ai_context(self, registry: Dict):
        """Generate AI-optimized context file."""
        print("🤖 Generating ai_context.yaml...")
        
        # Build AI context structure
        ai_context = {
            "version": "1.0",
            "generated": datetime.now().isoformat(),
            "total_tests": len(registry),
            "coverage_index": {},
            "module_dependencies": {},
            "quick_navigation": {
                "by_pattern": {},
                "by_module": {}
            },
            "test_lifecycle_hints": {}
        }
        
        # Build coverage index
        coverage_map = self._build_coverage_map(registry)
        for module, tests in coverage_map.items():
            ai_context["coverage_index"][module] = {
                "tests": [
                    {
                        "id": test['test_key'],
                        "purpose": test['context']['purpose'],
                        "patterns": test['context']['patterns']
                    }
                    for test in tests
                ]
            }
        
        # Build module dependencies
        for test_key, context in registry.items():
            for covered in context['covers']:
                if covered not in ai_context["module_dependencies"]:
                    ai_context["module_dependencies"][covered] = {
                        "depends_on": set(),
                        "tested_by": []
                    }
                
                ai_context["module_dependencies"][covered]["tested_by"].append(test_key)
                ai_context["module_dependencies"][covered]["depends_on"].update(context['depends_on'])
        
        # Convert sets to lists for JSON serialization
        for module in ai_context["module_dependencies"]:
            deps = ai_context["module_dependencies"][module]["depends_on"]
            ai_context["module_dependencies"][module]["depends_on"] = list(deps)
        
        # Build quick navigation
        pattern_map = self._build_pattern_map(registry)
        ai_context["quick_navigation"]["by_pattern"] = {
            pattern: list(tests) for pattern, tests in pattern_map.items()
        }
        
        ai_context["quick_navigation"]["by_module"] = {
            module: [test['test_key'] for test in tests]
            for module, tests in coverage_map.items()
        }
        
        # Extract lifecycle hints
        for test_key, context in registry.items():
            if context['ai_hints']:
                ai_context["test_lifecycle_hints"][test_key] = context['ai_hints']
        
        # Save as YAML
        output_path = self.generated_dir / "ai_context.yaml"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                yaml.dump(ai_context, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
            print(f"  ✓ Saved to {output_path}")
        except (IOError, yaml.YAMLError) as e:
            self._handle_error(f"Saving {output_path.name}", e)
    
    def _generate_dependency_graph(self, registry: Dict):
        """Generate semantic test graph."""
        print("🕸️ Generating dependency graph...")
        
        graph = {
            "nodes": {},
            "edges": [],
            "metadata": {
                "generated": datetime.now().isoformat(),
                "total_nodes": 0,
                "total_edges": 0
            }
        }
        
        # Create nodes for tests
        for test_key, context in registry.items():
            graph["nodes"][test_key] = {
                "type": "test",
                "covers": context["covers"],
                "depends_on": context["depends_on"],
                "patterns": context["patterns"],
                "purpose": context["purpose"],
                "file": context["test_file"]
            }
        
        # Create nodes for covered modules
        covered_modules = set()
        for context in registry.values():
            covered_modules.update(context["covers"])
            covered_modules.update(context["depends_on"])
        
        for module in covered_modules:
            if module not in graph["nodes"]:
                graph["nodes"][module] = {
                    "type": "module",
                    "tested_by": [],
                    "depended_by": []
                }
        
        # Create edges
        edge_id = 0
        for test_key, context in registry.items():
            # Test covers module edges
            for covered in context["covers"]:
                graph["edges"].append({
                    "id": edge_id,
                    "from": test_key,
                    "to": covered,
                    "type": "covers"
                })
                edge_id += 1
                
                if covered in graph["nodes"]:
                    graph["nodes"][covered]["tested_by"].append(test_key)
            
            # Test depends on module edges
            for dependency in context["depends_on"]:
                graph["edges"].append({
                    "id": edge_id,
                    "from": test_key,
                    "to": dependency,
                    "type": "depends_on"
                })
                edge_id += 1
                
                if dependency in graph["nodes"]:
                    if "depended_by" not in graph["nodes"][dependency]:
                        graph["nodes"][dependency]["depended_by"] = []
                    graph["nodes"][dependency]["depended_by"].append(test_key)
        
        # Update metadata
        graph["metadata"]["total_nodes"] = len(graph["nodes"])
        graph["metadata"]["total_edges"] = len(graph["edges"])
        
        # Save JSON
        output_path = self.generated_dir / "test_graph.json"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(graph, f, indent=2)
            print(f"  ✓ Saved to {output_path}")
        except IOError as e:
            self._handle_error(f"Saving {output_path.name}", e)
        
        # Generate Mermaid visualization
        self._generate_mermaid_graph(graph)
    
    def _generate_mermaid_graph(self, graph: Dict):
        """Generate Mermaid visualization of the graph."""
        print("🎨 Generating Mermaid visualization...")
        
        lines = [
            "```mermaid",
            "graph TD",
            "    %% Test nodes",
        ]
        
        # Add test nodes
        for node_id, node_data in graph["nodes"].items():
            if node_data["type"] == "test":
                # Escape special characters for Mermaid
                safe_id = node_id.replace(".", "_")
                label = f"{node_id}\\n{node_data['purpose'][:30]}..."
                lines.append(f'    {safe_id}["{label}"]')
        
        lines.append("    %% Module nodes")
        
        # Add module nodes
        for node_id, node_data in graph["nodes"].items():
            if node_data["type"] == "module":
                safe_id = node_id.replace(".", "_")
                lines.append(f'    {safe_id}{{{node_id}}}')
        
        lines.append("    %% Edges")
        
        # Add edges
        # Константы для визуализации
        MAX_MERMAID_EDGES = 50  # Ограничение для читаемости диаграммы
        
        for edge in graph["edges"][:MAX_MERMAID_EDGES]:
            from_id = edge["from"].replace(".", "_")
            to_id = edge["to"].replace(".", "_")
            
            if edge["type"] == "covers":
                lines.append(f'    {from_id} -->|covers| {to_id}')
            else:
                lines.append(f'    {from_id} -.->|depends| {to_id}')
        
        if len(graph["edges"]) > MAX_MERMAID_EDGES:
            lines.append(f"    %% ... and {len(graph['edges']) - MAX_MERMAID_EDGES} more edges")
        
        lines.append("```")
        
        # Save file
        output_path = self.generated_dir / "test_graph.mermaid"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
            print(f"  ✓ Saved to {output_path}")
        except IOError as e:
            self._handle_error(f"Saving {output_path.name}", e)
    
    def _generate_coverage_report(self, registry: Dict):
        """Generate coverage analysis report."""
        print("📈 Generating coverage report...")
        
        report = {
            "summary": {
                "total_tests": len(registry),
                "total_modules_covered": 0,
                "total_patterns": 0,
                "generated": datetime.now().isoformat()
            },
            "modules": {},
            "patterns": {},
            "uncovered_modules": []
        }
        
        # Analyze coverage
        coverage_map = self._build_coverage_map(registry)
        report["summary"]["total_modules_covered"] = len(coverage_map)
        
        for module, tests in coverage_map.items():
            report["modules"][module] = {
                "test_count": len(tests),
                "test_names": [t["test_key"] for t in tests]
            }
        
        # Analyze patterns
        pattern_map = self._build_pattern_map(registry)
        report["summary"]["total_patterns"] = len(pattern_map)
        
        for pattern, tests in pattern_map.items():
            report["patterns"][pattern] = {
                "test_count": len(tests),
                "test_names": list(tests)
            }
        
        # Save report
        output_path = self.generated_dir / "coverage_report.json"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2)
            print(f"  ✓ Saved to {output_path}")
        except IOError as e:
            self._handle_error(f"Saving {output_path.name}", e)
    
    def _generate_duplication_report(self, registry: Dict):
        """Generate test duplication analysis report.
        
        Примечание: Алгоритм проверен и работает корректно (см. DUPLICATION_ANALYSIS.md).
        0 дубликатов в B3SDK - это правильный результат, так как:
        1. Связанные тесты правильно сгруппированы в одном файле
        2. Схожесть между тестами < 0.95 (макс. 0.85)
        3. Каждый тест имеет свою четкую цель
        
        Архитектурное улучшение:
        - Добавлен многоуровневый анализ для лучшего понимания качества тестов
        - Обратная совместимость через поле 'duplicates' (содержит strict уровень)
        """
        print("🔍 Generating duplication report...")
        
        # Инициализация структур для многоуровневого анализа
        duplicates_by_level = {
            "strict": [],
            "high": [],
            "medium": [],
            "low": []
        }
        
        # Compare all test pairs
        test_keys = list(registry.keys())
        for i in range(len(test_keys)):
            for j in range(i + 1, len(test_keys)):
                test1_key = test_keys[i]
                test2_key = test_keys[j]
                
                context1 = registry[test1_key]
                context2 = registry[test2_key]
                
                # Calculate similarity
                similarity = self._calculate_similarity(context1, context2)
                
                # Пропускаем тесты из одного файла
                if test1_key.split('.')[:-1] == test2_key.split('.')[:-1]:
                    continue
                
                # Категоризируем схожесть
                level = self._categorize_similarity(similarity)
                if level is None:
                    continue
                
                # Дополнительная проверка для strict уровня
                covers1_set = set(context1["covers"])
                covers2_set = set(context2["covers"])
                
                # Для strict уровня требуем полное совпадение covers
                if level == "strict" and covers1_set != covers2_set:
                    # Понижаем уровень если covers не совпадают полностью
                    level = "high"
                
                # Создаем запись о дубликате
                duplicate_info = {
                    "test1": test1_key,
                    "test2": test2_key,
                    "similarity": round(similarity, 3),
                    "shared_covers": list(covers1_set & covers2_set),
                    "shared_patterns": list(
                        set(context1["patterns"]) & set(context2["patterns"])
                    ),
                    "file1": context1.get("test_file", "unknown"),
                    "file2": context2.get("test_file", "unknown")
                }
                
                duplicates_by_level[level].append(duplicate_info)
        
        # Подсчет статистики
        total_strict = len(duplicates_by_level["strict"])
        total_high = len(duplicates_by_level["high"])
        total_medium = len(duplicates_by_level["medium"])
        total_low = len(duplicates_by_level["low"])
        
        # Create report с многоуровневой структурой
        report = {
            "summary": {
                # Новые поля для многоуровневого анализа
                "total_strict": total_strict,
                "total_high": total_high,
                "total_medium": total_medium,
                "total_low": total_low,
                # Обратная совместимость
                "total_duplicates": total_strict,
                "generated": datetime.now().isoformat(),
                # Метаинформация об анализе
                "thresholds": self.DUPLICATION_LEVELS,
                "analyzed_pairs": len(test_keys) * (len(test_keys) - 1) // 2
            },
            # Новая структура по уровням
            "by_level": duplicates_by_level,
            # Обратная совместимость - только strict дубликаты
            "duplicates": duplicates_by_level["strict"]
        }
        
        # Save report
        output_path = self.generated_dir / "duplication_report.json"
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            
            # Информативный вывод по уровням
            print(f"  📊 Результаты многоуровневого анализа:")
            print(f"     - Strict (≥{self.DUPLICATION_LEVELS['strict']}): {total_strict} дубликатов")
            print(f"     - High   (≥{self.DUPLICATION_LEVELS['high']}): {total_high} пар")
            print(f"     - Medium (≥{self.DUPLICATION_LEVELS['medium']}): {total_medium} пар")
            print(f"     - Low    (≥{self.DUPLICATION_LEVELS['low']}): {total_low} пар")
            print(f"  ✓ Saved to {output_path}")
        except IOError as e:
            self._handle_error(f"Saving {output_path.name}", e)
    
    def _generate_dependency_analysis(self):
        """Генерирует анализ зависимостей между модулями.
        
        Опциональный компонент - выполняется только если доступен DependencyAnalyzer.
        Не влияет на основную функциональность генератора.
        """
        print("\n🔍 Generating dependency analysis...")
        
        try:
            from b3sdk.utils.analyze_dependencies import DependencyAnalyzer
            
            analyzer = DependencyAnalyzer(str(self.project_root))
            analyzer.analyze()
            
            # Сохраняем JSON отчет
            deps_json = analyzer.generate_json()
            deps_path = self.generated_dir / "dependencies.json"
            try:
                with open(deps_path, "w", encoding="utf-8") as f:
                    f.write(deps_json)
            except IOError as e:
                self._handle_error(f"Saving {deps_path.name}", e)
                return
            
            # Сохраняем DOT файл
            deps_dot = analyzer.generate_dot()
            dot_path = self.generated_dir / "dependencies.dot"
            try:
                with open(dot_path, "w", encoding="utf-8") as f:
                    f.write(deps_dot)
            except IOError as e:
                self._handle_error(f"Saving {dot_path.name}", e)
                return
            
            # Проверяем циклы
            cycles = analyzer.find_cycles()
            violations = analyzer.check_layer_violations()
            
            print(f"  ✓ Analyzed {len(analyzer.dependencies)} modules")
            if cycles:
                print(f"  ⚠️  Found {len(cycles)} circular dependencies")
                self.logger.warning(f"Found {len(cycles)} circular dependencies")
            else:
                print("  ✓ No circular dependencies found")
            
            if violations:
                print(f"  ⚠️  Found {len(violations)} layer violations")
                self.logger.warning(f"Found {len(violations)} layer violations")
            else:
                print("  ✓ No layer violations found")
                
            print(f"  ✓ Saved to {deps_path}")
            print(f"  ✓ Saved graph to {dot_path}")
            
        except ImportError:
            # Это не ошибка, а отсутствие опциональной зависимости
            print("  ℹ️  Dependency analysis skipped (DependencyAnalyzer not available)")
            self.logger.info("Dependency analysis skipped - module not available")
        except Exception as e:
            # Некритичная ошибка - не останавливаем генерацию
            self._handle_error("Analyzing dependencies", e, critical=False)
    
    def _build_coverage_map(self, registry: Dict) -> Dict[str, List]:
        """Build map of modules to tests that cover them."""
        coverage_map = {}
        
        for test_key, context in registry.items():
            for covered_module in context["covers"]:
                if covered_module not in coverage_map:
                    coverage_map[covered_module] = []
                
                coverage_map[covered_module].append({
                    "test_key": test_key,
                    "context": context
                })
        
        return coverage_map
    
    def _build_pattern_map(self, registry: Dict) -> Dict[str, Set[str]]:
        """Build map of patterns to tests that use them."""
        pattern_map = {}
        
        for test_key, context in registry.items():
            for pattern in context["patterns"]:
                if pattern not in pattern_map:
                    pattern_map[pattern] = set()
                
                pattern_map[pattern].add(test_key)
        
        return pattern_map
    
    def _calculate_similarity(self, context1: Dict, context2: Dict) -> float:
        """Calculate similarity between two test contexts.
        
        Формула схожести:
        - 70% вес - совпадение covers (что тестируется)
        - 30% вес - совпадение patterns (как тестируется)
        """
        # Compare covers
        covers1 = set(context1["covers"])
        covers2 = set(context2["covers"])
        
        if not covers1 or not covers2:
            return 0.0
        
        # Защита от деления на ноль
        covers_union = covers1 | covers2
        if not covers_union:
            covers_similarity = 0.0
        else:
            covers_similarity = len(covers1 & covers2) / len(covers_union)
        
        # Compare patterns
        patterns1 = set(context1["patterns"])
        patterns2 = set(context2["patterns"])
        
        if patterns1 and patterns2:
            patterns_union = patterns1 | patterns2
            if patterns_union:
                patterns_similarity = len(patterns1 & patterns2) / len(patterns_union)
            else:
                patterns_similarity = 0.0
        else:
            patterns_similarity = 0.0
        
        # Weighted average (covers are more important)
        return 0.7 * covers_similarity + 0.3 * patterns_similarity
    
    def _categorize_similarity(self, similarity: float) -> Optional[str]:
        """Категоризирует уровень схожести тестов.
        
        Args:
            similarity: Значение схожести от 0 до 1
            
        Returns:
            Уровень схожести ('strict', 'high', 'medium', 'low') или None
            
        Trade-off:
        - Жёсткие границы vs плавные переходы
        - Выбрали жёсткие для простоты интерпретации результатов
        """
        # Проходим по уровням от строгого к слабому
        # Важно: порядок имеет значение для корректной категоризации
        sorted_levels = sorted(
            self.DUPLICATION_LEVELS.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        
        for level_name, threshold in sorted_levels:
            if similarity >= threshold:
                return level_name
                
        # Ниже минимального порога
        return None


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate test documentation for B3SDK"
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        help="Project root directory (default: current directory)"
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Force full regeneration"
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean registry before generation (removes all cached test data)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Настройка базового логирования
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create generator
    generator = TestDocumentationGenerator(args.project_root, verbose=args.verbose)
    
    # Generate documentation
    success = generator.generate_all(clean_registry=args.clean)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())