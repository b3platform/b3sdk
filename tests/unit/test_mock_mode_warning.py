"""
Unit тест для проверки warning при использовании мок-режима.

TDD: RED phase - пишем тест который должен упасть.
"""
import unittest
import warnings
from unittest.mock import patch
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from b3sdk import B3Client
from b3sdk._transport.http import HttpTransport


class TestMockModeWarning(unittest.TestCase):
    """Тесты для проверки warning'ов в мок-режиме."""
    
    def test_warning_appears_on_each_mock_request(self):
        """
        FAILING TEST: При каждом mock-запросе должен появляться warning.
        
        Требования:
        - Warning при КАЖДОМ запросе (не только первом)
        - Warning содержит информацию о URL
        - Warning объясняет что используется mock режим
        """
        # Arrange
        client = B3Client.from_token(
            base_url="https://api.big3.ru",
            token="test_token",
            use_mock=True
        )
        
        # Act & Assert - проверяем первый запрос
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")  # Ловим все warnings
            
            result1 = client.test_connection()
            
            # Проверяем что был warning
            self.assertEqual(len(w), 1, "Должен быть ровно один warning при первом запросе")
            
            warning_msg = str(w[0].message)
            
            # Проверяем содержимое warning
            self.assertIn("mock", warning_msg.lower(), 
                         "Warning должен упоминать mock режим")
            self.assertIn("/api/", warning_msg,
                         "Warning должен содержать информацию о URL")
            self.assertIn("не выполняется", warning_msg.lower(),
                         "Warning должен объяснять что запрос не уходит на сервер")
        
        # Act & Assert - проверяем второй запрос
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Делаем другой запрос к серверу
            result2 = client.test_connection()
            
            # Warning должен появиться снова
            self.assertEqual(len(w), 1, "Должен быть warning при втором запросе")
            
            warning_msg = str(w[0].message)
            self.assertIn("mock", warning_msg.lower())
    
    def test_warning_shows_specific_url_info(self):
        """
        TEST: Warning должен показывать конкретный URL запроса.
        """
        # Arrange
        client = B3Client.from_token(
            base_url="https://api.production.com",
            token="test_token", 
            use_mock=True
        )
        
        # Act & Assert
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Запрос к конкретному dataset
            dataset = client.dataset('participants')
            participants = dataset.get(123)
            
            # Должен быть warning
            self.assertGreater(len(w), 0, "Должен быть хотя бы один warning")
            
            # Ищем warning с информацией о URL
            found_url_warning = False
            for warning in w:
                msg = str(warning.message)
                if "/participants/123" in msg or "participants" in msg:
                    found_url_warning = True
                    # Проверяем что показан базовый URL
                    self.assertTrue(
                        "api.production.com" in msg or "mock" in msg.lower(),
                        f"Warning должен содержать информацию о сервере или mock режиме: {msg}"
                    )
                    break
            
            self.assertTrue(found_url_warning, 
                           "Должен быть warning с информацией о запрашиваемом URL")
    
    def test_no_warning_in_real_mode(self):
        """
        TEST: В режиме реальных запросов warning НЕ должен появляться.
        """
        # Arrange
        with patch('requests.Session'):  # Патчим чтобы не делать реальный запрос
            client = B3Client.from_token(
                base_url="https://api.big3.ru",
                token="test_token",
                use_mock=False  # Явно отключаем mock
            )
            
            # Act
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                
                try:
                    client.test_connection()
                except:
                    pass  # Ошибка ожидаема, нас интересуют только warnings
                
                # Assert
                mock_warnings = [warn for warn in w 
                               if "mock" in str(warn.message).lower() 
                               and "не выполняется" in str(warn.message).lower()]
                
                self.assertEqual(len(mock_warnings), 0,
                               "В режиме реальных запросов не должно быть mock warnings")


if __name__ == '__main__':
    unittest.main(verbosity=2)