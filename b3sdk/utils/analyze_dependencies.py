#!/usr/bin/env python3
"""
Анализатор зависимостей для B3SDK.

Обнаруживает циклические зависимости между модулями и слоями архитектуры.
Генерирует граф зависимостей в формате JSON и Graphviz DOT.

Архитектурное решение:
- Использует AST для анализа импортов
- Поддерживает правила Pragmatic Layered Architecture
- Интегрируется с pre-commit hooks
- Генерирует визуализацию зависимостей

Использование:
    # Анализ всего проекта
    python -m b3sdk.utils.analyze_dependencies
    
    # Анализ конкретного модуля
    python -m b3sdk.utils.analyze_dependencies --module b3sdk._core
    
    # Генерация графа в DOT формате
    python -m b3sdk.utils.analyze_dependencies --format dot
    
    # Проверка циклических зависимостей (для pre-commit)
    python -m b3sdk.utils.analyze_dependencies --check-cycles
"""
import ast
import json
import os
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional
import argparse


class DependencyAnalyzer:
    """Анализатор зависимостей между модулями."""
    
    # Архитектурные слои в порядке зависимости (верхний зависит от нижнего)
    LAYERS = ["api", "_core", "_transport", "_types", "utils"]
    
    # Разрешенные зависимости между слоями
    ALLOWED_DEPENDENCIES = {
        "api": ["_core", "_types", "utils"],
        "_core": ["_transport", "_types", "utils"],
        "_transport": ["_types", "utils"],
        "_types": ["utils"],  # _types может использовать utils для валидации
        "utils": []  # utils не должен зависеть от других слоев
    }
    
    def __init__(self, root_path: str = "."):
        """
        Инициализация анализатора.
        
        Args:
            root_path: Корневая директория проекта
        """
        self.root_path = Path(root_path).resolve()
        self.b3sdk_path = self.root_path / "b3sdk"
        self.dependencies: Dict[str, Set[str]] = defaultdict(set)
        self.module_to_layer: Dict[str, str] = {}
        
    def analyze(self, module_name: Optional[str] = None) -> Dict[str, Set[str]]:
        """
        Анализирует зависимости в проекте.
        
        Args:
            module_name: Имя конкретного модуля для анализа (опционально)
            
        Returns:
            Словарь зависимостей {модуль: множество_зависимостей}
        """
        if module_name:
            # Анализ конкретного модуля
            module_path = self._get_module_path(module_name)
            if module_path:
                self._analyze_file(module_path)
        else:
            # Анализ всего проекта
            for py_file in self.b3sdk_path.rglob("*.py"):
                if not self._should_skip_file(py_file):
                    self._analyze_file(py_file)
                    
        return dict(self.dependencies)
    
    def _get_module_path(self, module_name: str) -> Optional[Path]:
        """Получает путь к файлу модуля."""
        # Преобразуем точечную нотацию в путь
        parts = module_name.split(".")
        if parts[0] != "b3sdk":
            parts = ["b3sdk"] + parts
            
        # Пробуем как файл и как пакет
        file_path = self.root_path / Path(*parts[:-1]) / f"{parts[-1]}.py"
        if file_path.exists():
            return file_path
            
        package_path = self.root_path / Path(*parts) / "__init__.py"
        if package_path.exists():
            return package_path
            
        return None
    
    def _should_skip_file(self, file_path: Path) -> bool:
        """Проверяет, нужно ли пропустить файл."""
        skip_patterns = [
            "__pycache__",
            ".pyc",
            "test_",
            "tests/",
            "demo/",
            ".git/",
            "venv/",
            "env/",
            "wd/"
        ]
        
        path_str = str(file_path)
        return any(pattern in path_str for pattern in skip_patterns)
    
    def _analyze_file(self, file_path: Path) -> None:
        """Анализирует импорты в файле."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                
            tree = ast.parse(content, filename=str(file_path))
            
            # Определяем модуль и его слой
            module_name = self._path_to_module(file_path)
            layer = self._get_layer(module_name)
            if layer:
                self.module_to_layer[module_name] = layer
                
            # Анализируем импорты
            imports = self._extract_imports(tree)
            for imp in imports:
                if imp.startswith("b3sdk."):
                    self.dependencies[module_name].add(imp)
                    
        except Exception as e:
            print(f"Ошибка при анализе {file_path}: {e}", file=sys.stderr)
    
    def _path_to_module(self, file_path: Path) -> str:
        """Преобразует путь файла в имя модуля."""
        relative_path = file_path.relative_to(self.root_path)
        
        # Убираем .py и заменяем / на .
        module_parts = relative_path.parts[:-1] + (relative_path.stem,)
        if module_parts[-1] == "__init__":
            module_parts = module_parts[:-1]
            
        return ".".join(module_parts)
    
    def _get_layer(self, module_name: str) -> Optional[str]:
        """Определяет архитектурный слой модуля."""
        parts = module_name.split(".")
        if len(parts) >= 2 and parts[0] == "b3sdk":
            layer = parts[1]
            if layer in self.LAYERS:
                return layer
        return None
    
    def _extract_imports(self, tree: ast.AST) -> Set[str]:
        """Извлекает все импорты из AST дерева."""
        imports = set()
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
                    
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    # Обработка относительных импортов
                    if node.level > 0:
                        # Пока пропускаем относительные импорты
                        continue
                    imports.add(node.module)
                    
        return imports
    
    def find_cycles(self) -> List[List[str]]:
        """
        Находит все циклические зависимости.
        
        Returns:
            Список циклов, каждый цикл - список модулей
        """
        cycles = []
        visited = set()
        rec_stack = set()
        path = []
        
        def dfs(module: str) -> None:
            visited.add(module)
            rec_stack.add(module)
            path.append(module)
            
            for dep in self.dependencies.get(module, []):
                if dep not in visited:
                    dfs(dep)
                elif dep in rec_stack:
                    # Нашли цикл
                    cycle_start = path.index(dep)
                    cycle = path[cycle_start:] + [dep]
                    cycles.append(cycle)
                    
            path.pop()
            rec_stack.remove(module)
        
        for module in self.dependencies:
            if module not in visited:
                dfs(module)
                
        return cycles
    
    def check_layer_violations(self) -> List[Tuple[str, str, str, str]]:
        """
        Проверяет нарушения архитектурных правил между слоями.
        
        Returns:
            Список нарушений (модуль, зависимость, слой_модуля, слой_зависимости)
        """
        violations = []
        
        for module, deps in self.dependencies.items():
            module_layer = self.module_to_layer.get(module)
            if not module_layer:
                continue
                
            allowed_layers = self.ALLOWED_DEPENDENCIES.get(module_layer, [])
            
            for dep in deps:
                dep_layer = self._get_layer(dep)
                if dep_layer and dep_layer not in allowed_layers:
                    if dep_layer != module_layer:  # Зависимости внутри слоя разрешены
                        violations.append((module, dep, module_layer, dep_layer))
                        
        return violations
    
    def generate_dot(self) -> str:
        """
        Генерирует граф в формате Graphviz DOT.
        
        Returns:
            Строка в формате DOT
        """
        lines = ["digraph dependencies {"]
        lines.append('  rankdir=TB;')
        lines.append('  node [shape=box];')
        
        # Группируем модули по слоям
        layer_modules = defaultdict(list)
        for module in self.dependencies:
            layer = self._get_layer(module)
            if layer:
                layer_modules[layer].append(module)
        
        # Создаем subgraph для каждого слоя
        for i, layer in enumerate(self.LAYERS):
            if layer in layer_modules:
                lines.append(f'  subgraph cluster_{i} {{')
                lines.append(f'    label="{layer}";')
                lines.append(f'    color=blue;')
                
                for module in layer_modules[layer]:
                    short_name = module.split(".")[-1]
                    lines.append(f'    "{module}" [label="{short_name}"];')
                    
                lines.append('  }')
        
        # Добавляем зависимости
        for module, deps in self.dependencies.items():
            for dep in deps:
                # Помечаем циклические зависимости красным
                cycles = self.find_cycles()
                is_cyclic = any(
                    module in cycle and dep in cycle 
                    for cycle in cycles
                )
                
                color = "red" if is_cyclic else "black"
                lines.append(f'  "{module}" -> "{dep}" [color={color}];')
        
        lines.append("}")
        return "\n".join(lines)
    
    def generate_json(self) -> str:
        """
        Генерирует отчет в формате JSON.
        
        Returns:
            JSON строка с результатами анализа
        """
        cycles = self.find_cycles()
        violations = self.check_layer_violations()
        
        report = {
            "dependencies": {
                module: list(deps) 
                for module, deps in self.dependencies.items()
            },
            "cycles": cycles,
            "layer_violations": [
                {
                    "module": v[0],
                    "dependency": v[1],
                    "module_layer": v[2],
                    "dependency_layer": v[3]
                }
                for v in violations
            ],
            "summary": {
                "total_modules": len(self.dependencies),
                "total_dependencies": sum(len(deps) for deps in self.dependencies.values()),
                "cycles_found": len(cycles),
                "violations_found": len(violations)
            }
        }
        
        return json.dumps(report, indent=2, ensure_ascii=False)


def main():
    """Главная функция для CLI."""
    parser = argparse.ArgumentParser(
        description="Анализатор зависимостей B3SDK"
    )
    parser.add_argument(
        "--module",
        help="Анализировать конкретный модуль"
    )
    parser.add_argument(
        "--format",
        choices=["json", "dot"],
        default="json",
        help="Формат вывода (по умолчанию: json)"
    )
    parser.add_argument(
        "--check-cycles",
        action="store_true",
        help="Проверить наличие циклических зависимостей"
    )
    parser.add_argument(
        "--output",
        help="Файл для сохранения результатов"
    )
    
    args = parser.parse_args()
    
    # Создаем анализатор
    analyzer = DependencyAnalyzer()
    
    # Анализируем зависимости
    analyzer.analyze(args.module)
    
    # Проверка циклов для pre-commit
    if args.check_cycles:
        cycles = analyzer.find_cycles()
        if cycles:
            print("ОШИБКА: Обнаружены циклические зависимости:", file=sys.stderr)
            for cycle in cycles:
                print(f"  {' -> '.join(cycle)}", file=sys.stderr)
            sys.exit(1)
        else:
            print("OK: Циклических зависимостей не обнаружено")
            sys.exit(0)
    
    # Генерируем отчет
    if args.format == "json":
        output = analyzer.generate_json()
    else:
        output = analyzer.generate_dot()
    
    # Выводим результат
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
        print(f"Результаты сохранены в {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()