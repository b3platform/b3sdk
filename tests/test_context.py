"""
Test Context Decorator for B3SDK

Provides @test_context decorator for annotating tests with contextual information
optimized for AI agents understanding and navigation.
"""
from functools import wraps
from typing import List, Dict, Any, Optional
import json
from pathlib import Path
from datetime import datetime
import inspect


class test_context:
    """
    Decorator for annotating tests with contextual information.
    
    Usage:
        @test_context(
            purpose="Validate INN format and checksum",
            covers=["b3sdk._core.validators.validate_inn"],
            depends_on=["b3sdk._types.exceptions.ValidationError"],
            patterns=["validation", "boundary-testing"],
            ai_hints={
                "when_to_modify": "When INN validation rules change",
                "when_to_delete": "If validate_inn is removed",
                "when_to_add": "For new INN format requirements"
            }
        )
        class TestINNValidation(BaseTestCase):
            ...
    """
    
    # Class-level registry to collect all contexts
    _registry = {}
    
    def __init__(
        self,
        purpose: str,
        covers: List[str],
        depends_on: Optional[List[str]] = None,
        patterns: Optional[List[str]] = None,
        ai_hints: Optional[Dict[str, str]] = None
    ):
        """
        Initialize test context decorator.
        
        Args:
            purpose: Brief description of test purpose (max 200 chars)
            covers: List of modules/functions this test covers
            depends_on: List of dependencies this test relies on
            patterns: Testing patterns used (e.g., "validation", "integration")
            ai_hints: Hints for AI agents about test lifecycle
        """
        if len(purpose) > 200:
            raise ValueError(f"Purpose too long ({len(purpose)} chars), max 200 chars allowed")
        
        if not covers:
            raise ValueError("At least one covered module/function must be specified")
        
        self.purpose = purpose
        self.covers = covers
        self.depends_on = depends_on or []
        self.patterns = patterns or []
        self.ai_hints = ai_hints or {}
        
    def __call__(self, test_class):
        """Apply decorator to test class."""
        # Extract metadata
        module_path = test_class.__module__
        
        # Получаем реальный путь к файлу через inspect
        try:
            source_file = inspect.getsourcefile(test_class)
            if source_file:
                # Преобразуем в относительный путь от корня проекта
                file_path = Path(source_file)
                project_root = Path(__file__).resolve().parent.parent  # tests/../
                if file_path.is_absolute():
                    try:
                        file_path = file_path.relative_to(project_root)
                    except ValueError:
                        # Если файл не внутри проекта, используем абсолютный путь
                        pass
                file_path = str(file_path)
            else:
                # Fallback: строим путь из имени модуля
                file_path = module_path.replace('.', '/') + '.py'
        except Exception:
            # Fallback: строим путь из имени модуля
            file_path = module_path.replace('.', '/') + '.py'
        
        # Store context in class
        test_class._test_context = {
            "purpose": self.purpose,
            "covers": self.covers,
            "depends_on": self.depends_on,
            "patterns": self.patterns,
            "ai_hints": self.ai_hints,
            "test_file": file_path,
            "test_class": test_class.__name__,
            "module": module_path,
            "docstring": inspect.getdoc(test_class) or "",
            "methods": self._extract_test_methods(test_class),
            "last_updated": datetime.now().isoformat()
        }
        
        # Register in global registry
        self._register_test_context(test_class)
        
        return test_class
    
    def _extract_test_methods(self, test_class) -> List[Dict[str, str]]:
        """Extract test methods with their docstrings."""
        methods = []
        for name, method in inspect.getmembers(test_class, inspect.isfunction):
            if name.startswith('test_'):
                methods.append({
                    "name": name,
                    "docstring": inspect.getdoc(method) or ""
                })
        return methods
    
    def _register_test_context(self, test_class):
        """Register test context in global registry."""
        key = f"{test_class.__module__}.{test_class.__name__}"
        
        # Add to in-memory registry
        test_context._registry[key] = test_class._test_context
        
        # Persist to file
        self._save_to_registry(key, test_class._test_context)
    
    def _save_to_registry(self, key: str, context: dict):
        """Save context to persistent registry file."""
        # Найти корень проекта (где находится pyproject.toml или setup.py)
        current_path = Path(__file__).resolve()
        project_root = current_path.parent.parent  # tests/../
        
        # Построить путь относительно корня проекта
        registry_path = project_root / "wd" / "ai-context" / "testing" / ".generated" / "test_registry.json"
        
        # Ensure directory exists
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Load existing registry
        registry = {}
        if registry_path.exists():
            try:
                with open(registry_path, 'r', encoding='utf-8') as f:
                    registry = json.load(f)
            except (json.JSONDecodeError, IOError):
                # If file is corrupted, start fresh
                registry = {}
        
        # Update registry
        registry[key] = context
        
        # Save back
        try:
            with open(registry_path, 'w', encoding='utf-8') as f:
                json.dump(registry, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"Warning: Could not save test registry: {e}")
    
    @classmethod
    def get_registry(cls) -> Dict[str, dict]:
        """Get the complete test registry."""
        return cls._registry.copy()
    
    @classmethod
    def find_tests_by_module(cls, module_name: str) -> List[str]:
        """Find all tests that cover a specific module."""
        results = []
        for test_key, context in cls._registry.items():
            if any(module_name in covered for covered in context['covers']):
                results.append(test_key)
        return results
    
    @classmethod
    def find_tests_by_pattern(cls, pattern: str) -> List[str]:
        """Find all tests that use a specific pattern."""
        results = []
        for test_key, context in cls._registry.items():
            if pattern in context['patterns']:
                results.append(test_key)
        return results


def get_test_context(test_class_or_name):
    """
    Get test context for a test class or by name.
    
    Args:
        test_class_or_name: Test class or fully qualified test name
        
    Returns:
        Test context dict or None if not found
    """
    if isinstance(test_class_or_name, str):
        key = test_class_or_name
    else:
        key = f"{test_class_or_name.__module__}.{test_class_or_name.__name__}"
    
    return test_context._registry.get(key)


# AI-friendly aliases
TestContext = test_context  # PascalCase alias
testcontext = test_context  # lowercase alias