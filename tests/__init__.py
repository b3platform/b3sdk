"""
B3SDK Test Suite

Comprehensive test suite for B3SDK following TDD methodology.
Covers all user stories with unit, integration, and E2E tests.
"""

__version__ = "1.0.0"

# Export test context decorator for easy import
from .test_context import test_context, get_test_context, TestContext

__all__ = ['test_context', 'get_test_context', 'TestContext']