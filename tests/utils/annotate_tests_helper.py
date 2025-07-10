#!/usr/bin/env python3
"""
Helper script for mass annotation of tests with @test_context.

This script helps to quickly annotate multiple test files
by analyzing their content and suggesting appropriate annotations.
"""
import ast
import re
from pathlib import Path
from typing import List, Dict, Set, Optional


class TestAnnotationHelper:
    """Helps generate test_context annotations for test files."""
    
    def __init__(self, test_file: Path):
        """Initialize helper with test file path."""
        self.test_file = test_file
        self.content = test_file.read_text(encoding='utf-8')
        self.tree = ast.parse(self.content)
        
    def analyze_test_class(self, class_node: ast.ClassDef) -> Dict:
        """Analyze test class and suggest annotation."""
        # Extract class docstring
        docstring = ast.get_docstring(class_node) or ""
        
        # Extract test methods
        test_methods = []
        for node in class_node.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                test_methods.append({
                    'name': node.name,
                    'docstring': ast.get_docstring(node) or ""
                })
        
        # Extract imports to find what's being tested
        imports = self._extract_imports()
        
        # Analyze what the test covers
        covers = self._analyze_coverage(class_node, imports)
        
        # Determine patterns
        patterns = self._determine_patterns(class_node.name, docstring, test_methods)
        
        # Generate purpose
        purpose = self._generate_purpose(class_node.name, docstring, test_methods)
        
        # Find dependencies
        depends_on = self._find_dependencies(imports, covers)
        
        # Generate AI hints
        ai_hints = self._generate_ai_hints(class_node.name, covers, patterns)
        
        return {
            'class_name': class_node.name,
            'purpose': purpose,
            'covers': covers,
            'depends_on': depends_on,
            'patterns': patterns,
            'ai_hints': ai_hints
        }
    
    def _extract_imports(self) -> Dict[str, str]:
        """Extract all imports from the file."""
        imports = {}
        
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ''
                for alias in node.names:
                    full_name = f"{module}.{alias.name}" if module else alias.name
                    imports[alias.asname or alias.name] = full_name
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports[alias.asname or alias.name] = alias.name
        
        return imports
    
    def _analyze_coverage(self, class_node: ast.ClassDef, imports: Dict) -> List[str]:
        """Analyze what modules/functions the test covers."""
        covers = set()
        
        # Look for b3sdk imports in test methods
        for node in ast.walk(class_node):
            if isinstance(node, ast.ImportFrom) and node.module and 'b3sdk' in node.module:
                for alias in node.names:
                    covers.add(f"{node.module}.{alias.name}")
        
        # Look for function calls that might indicate coverage
        for node in ast.walk(class_node):
            if isinstance(node, ast.Name) and node.id in imports:
                if 'b3sdk' in imports[node.id]:
                    covers.add(imports[node.id])
        
        # Fallback: infer from test class name
        if not covers:
            # TestINNValidation -> b3sdk._core.validators.validate_inn
            class_name = class_node.name
            if class_name.startswith('Test'):
                # Try to infer module from file path
                relative_path = self.test_file.relative_to(Path.cwd() / 'tests')
                module_parts = list(relative_path.parts[:-1])  # Remove filename
                
                if 'unit' in module_parts:
                    module_parts.remove('unit')
                if 'integration' in module_parts:
                    module_parts.remove('integration')
                
                # Guess the b3sdk module
                if module_parts:
                    base_module = f"b3sdk.{'.'.join(module_parts)}"
                    covers.add(base_module)
        
        return sorted(list(covers))
    
    def _determine_patterns(self, class_name: str, docstring: str, test_methods: List) -> List[str]:
        """Determine test patterns based on class name and content."""
        patterns = []
        
        # Check file path for unit/integration
        if 'unit' in str(self.test_file):
            patterns.append('unit')
        elif 'integration' in str(self.test_file):
            patterns.append('integration')
        elif 'scenarios' in str(self.test_file):
            patterns.append('scenario')
        
        # Check for validation patterns
        if 'validat' in class_name.lower() or 'validat' in docstring.lower():
            patterns.append('validation')
        
        # Check for CRUD patterns
        crud_keywords = ['create', 'read', 'update', 'delete', 'crud']
        if any(keyword in class_name.lower() or keyword in docstring.lower() 
               for keyword in crud_keywords):
            patterns.append('crud')
        
        # Check for boundary testing
        if 'boundary' in docstring.lower() or 'edge' in class_name.lower():
            patterns.append('boundary-testing')
        
        # Check for error handling
        if 'error' in class_name.lower() or 'exception' in docstring.lower():
            patterns.append('error-handling')
        
        # Check for Django compatibility
        if 'django' in docstring.lower() or 'lookup' in class_name.lower():
            patterns.append('django-compatibility')
        
        # Check for parsing
        if 'pars' in class_name.lower():
            patterns.append('parsing')
        
        return patterns or ['unit']  # Default to unit if no patterns found
    
    def _generate_purpose(self, class_name: str, docstring: str, test_methods: List) -> str:
        """Generate concise purpose from class name and docstring."""
        # Try to use first line of docstring
        if docstring:
            first_line = docstring.split('\n')[0].strip()
            if len(first_line) <= 200:
                return first_line
        
        # Generate from class name
        # TestINNValidation -> "Валидация ИНН"
        words = re.findall(r'[A-Z][a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)', class_name)
        if words and words[0].lower() == 'test':
            words = words[1:]
        
        purpose = ' '.join(words)
        
        # Add context from test methods
        if test_methods:
            if 'validat' in purpose.lower():
                purpose = f"Валидация {purpose.replace('Validation', '').strip()}"
            elif 'pars' in purpose.lower():
                purpose = f"Парсинг {purpose.replace('Parsing', '').strip()}"
        
        return purpose[:200]  # Ensure max 200 chars
    
    def _find_dependencies(self, imports: Dict, covers: List[str]) -> List[str]:
        """Find test dependencies."""
        depends_on = set()
        
        # Common dependencies
        if any('validat' in cover for cover in covers):
            depends_on.add('b3sdk._types.exceptions.ValidationError')
        
        # Look for exception imports
        for name, full_name in imports.items():
            if 'exception' in full_name.lower() or 'error' in full_name.lower():
                if 'b3sdk' in full_name:
                    depends_on.add(full_name)
        
        return sorted(list(depends_on))
    
    def _generate_ai_hints(self, class_name: str, covers: List[str], patterns: List[str]) -> Dict[str, str]:
        """Generate AI hints based on test analysis."""
        hints = {}
        
        # Base hints on patterns
        if 'validation' in patterns:
            hints['when_to_modify'] = "При изменении правил валидации или добавлении новых проверок"
            hints['when_to_delete'] = f"Если функции {', '.join(covers)} удалены или заменены"
            hints['when_to_add'] = "При добавлении новых типов данных для валидации"
        elif 'parsing' in patterns:
            hints['when_to_modify'] = "При изменении формата входных данных или правил парсинга"
            hints['when_to_delete'] = "Если меняется формат данных или отказываемся от парсинга"
            hints['when_to_add'] = "При поддержке новых форматов или структур данных"
        elif 'crud' in patterns:
            hints['when_to_modify'] = "При изменении API endpoints или структуры данных"
            hints['when_to_delete'] = "Если соответствующие CRUD операции больше не поддерживаются"
            hints['when_to_add'] = "При добавлении новых полей или методов API"
        else:
            # Generic hints
            hints['when_to_modify'] = f"При изменении логики в {', '.join(covers)}"
            hints['when_to_delete'] = f"Если модули {', '.join(covers)} удалены"
            hints['when_to_add'] = "При расширении функциональности"
        
        return hints
    
    def generate_annotation(self, class_name: str) -> Optional[str]:
        """Generate @test_context annotation for a specific class."""
        # Find the class node
        class_node = None
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                class_node = node
                break
        
        if not class_node:
            return None
        
        # Analyze the class
        analysis = self.analyze_test_class(class_node)
        
        # Generate annotation code
        annotation = f'''@test_context(
    purpose="{analysis['purpose']}",
    covers={analysis['covers']},'''
        
        if analysis['depends_on']:
            annotation += f'''
    depends_on={analysis['depends_on']},'''
        
        if analysis['patterns']:
            annotation += f'''
    patterns={analysis['patterns']},'''
        
        if analysis['ai_hints']:
            annotation += f'''
    ai_hints={{'''
            for key, value in analysis['ai_hints'].items():
                annotation += f'''
        "{key}": "{value}",'''
            annotation = annotation.rstrip(',') + '''
    }}'''
        
        annotation += '''
)'''
        
        return annotation
    
    def suggest_all_annotations(self) -> List[Dict]:
        """Suggest annotations for all test classes in the file."""
        suggestions = []
        
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef) and node.name.startswith('Test'):
                analysis = self.analyze_test_class(node)
                annotation = self.generate_annotation(node.name)
                
                suggestions.append({
                    'class_name': node.name,
                    'analysis': analysis,
                    'annotation': annotation,
                    'line_number': node.lineno
                })
        
        return suggestions


def main():
    """Example usage of the annotation helper."""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python annotate_tests_helper.py <test_file.py>")
        print("\nThis will analyze the test file and suggest @test_context annotations.")
        sys.exit(1)
    
    test_file = Path(sys.argv[1])
    if not test_file.exists():
        print(f"Error: File {test_file} not found")
        sys.exit(1)
    
    helper = TestAnnotationHelper(test_file)
    suggestions = helper.suggest_all_annotations()
    
    print(f"\n📋 Analysis of {test_file}")
    print("=" * 80)
    
    for suggestion in suggestions:
        print(f"\n### Class: {suggestion['class_name']} (line {suggestion['line_number']})")
        print("\n**Suggested annotation:**")
        print("```python")
        print("from tests import test_context\n")
        print(suggestion['annotation'])
        print("```")
        
        print("\n**Analysis:**")
        analysis = suggestion['analysis']
        print(f"- Purpose: {analysis['purpose']}")
        print(f"- Covers: {', '.join(analysis['covers'])}")
        print(f"- Patterns: {', '.join(analysis['patterns'])}")
        if analysis['depends_on']:
            print(f"- Dependencies: {', '.join(analysis['depends_on'])}")
        
        print("\n" + "-" * 40)
    
    print(f"\n✅ Found {len(suggestions)} test classes to annotate")


if __name__ == "__main__":
    main()