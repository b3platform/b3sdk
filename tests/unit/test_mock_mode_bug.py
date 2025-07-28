"""
Unit тест для демонстрации бага с мок-режимом.

Согласно TDD: сначала пишем failing test, потом исправляем код.
"""
import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Добавляем путь к b3sdk
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client
from b3sdk._transport.http import HttpTransport


class TestMockModeBug(unittest.TestCase):
    """RED Phase: Демонстрация бага с use_mock=True."""
    
    def test_use_mock_true_should_activate_mock_mode_for_any_url(self):
        """
        FAILING TEST: use_mock=True должен включать мок-режим для ЛЮБОГО URL.
        
        Текущее поведение (БАГ):
        - Если URL не содержит 'test', мок-режим НЕ активируется
        
        Ожидаемое поведение:
        - use_mock=True должен включать мок-режим независимо от URL
        """
        # Arrange
        prod_url = "https://api.big3.ru"  # НЕТ слова 'test' в URL
        token = "real_token"
        
        # Act - создаем транспорт напрямую для unit теста
        transport = HttpTransport(
            base_url=prod_url,
            token=token,
            force_real_requests=False  # Это эквивалентно use_mock=True
        )
        
        # Debug output для понимания проблемы
        print(f"\nDEBUG: Testing URL: {prod_url}")
        print(f"DEBUG: force_real_requests = {transport._force_real_requests}")
        print(f"DEBUG: _should_use_mock result = {transport._should_use_mock(prod_url + '/api/test-connection/')}")
        
        # Assert - проверяем что мок режим активен
        test_url = prod_url + "/api/test-connection/"
        should_use_mock = transport._should_use_mock(test_url)
        
        self.assertTrue(
            should_use_mock, 
            f"Mock mode should be active for URL '{test_url}' when force_real_requests=False, "
            f"but _should_use_mock returned {should_use_mock}"
        )
    
    def test_client_use_mock_true_should_not_create_real_session(self):
        """
        FAILING TEST: B3Client с use_mock=True не должен создавать реальный HTTP session.
        
        Этот тест проверяет полный flow от B3Client до HttpTransport.
        """
        # Arrange
        prod_url = "https://api.big3.ru"
        
        # Патчим requests.Session чтобы отследить его создание
        with patch('requests.Session') as mock_session_class:
            # Act - создаем клиент с use_mock=True
            client = B3Client.from_token(
                base_url=prod_url,
                token="test_token",
                use_mock=True  # Явно требуем мок-режим!
            )
            
            # Пытаемся сделать запрос
            try:
                result = client.test_connection()
                print(f"\nDEBUG: test_connection result = {result}")
            except Exception as e:
                print(f"\nDEBUG: Exception during test_connection: {type(e).__name__}: {e}")
            
            # Assert - Session НЕ должен создаваться в мок-режиме
            if mock_session_class.called:
                print(f"\nDEBUG: Session was created {mock_session_class.call_count} times")
                print(f"DEBUG: This is a BUG - mock mode should not create real sessions!")
            
            self.assertFalse(
                mock_session_class.called,
                "BUG: requests.Session should NOT be created when use_mock=True, "
                "but it was created, meaning real HTTP requests would be made!"
            )


if __name__ == '__main__':
    unittest.main(verbosity=2)