"""
Unit тесты для контроля mock/real режимов в HttpTransport и B3Client.

Эти тесты проверяют корректность работы новой функциональности
управления режимами работы транспорта без реальных сетевых запросов.
"""
import unittest
import warnings
from unittest.mock import Mock, patch, MagicMock
from b3sdk._transport.http import HttpTransport
from b3sdk import B3Client
from b3sdk.utils.testing import expected_not_implemented
from b3sdk._types.exceptions import ResourceNotFoundError
from tests import test_context


@test_context(
    purpose="Тестирует контроль mock/real режимов в HttpTransport",
    covers=["b3sdk._transport.http.HttpTransport"],
    depends_on=[
        "b3sdk._transport.http.HttpTransport",
        "unittest.mock.Mock",
        "unittest.mock.patch"
    ],
    patterns=["unit", "_transport", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении логики auto-mock или force_real_requests в HttpTransport",
        "when_to_delete": "Если убрана поддержка mock/real режимов в транспорте",
        "when_to_add": "При добавлении новых параметров управления режимами транспорта"
    }
)
class TestHttpTransportMockControl(unittest.TestCase):
    """Unit тесты для контроля mock/real режимов в HttpTransport."""
    
    def test_force_real_requests_overrides_auto_mock(self):
        """force_real_requests=True должен отключать auto-mock для 'test' URL."""
        transport = HttpTransport(
            base_url="https://api.test.example.com",  # содержит 'test'
            token="test_token",
            force_real_requests=True
        )
        
        # Проверяем что _should_use_mock возвращает False
        self.assertFalse(transport._should_use_mock("https://api.test.example.com/api/"))
    
    def test_auto_mock_still_works_by_default(self):
        """По умолчанию auto-mock для 'test' URL должен работать."""
        transport = HttpTransport(
            base_url="https://api.test.example.com",
            token="test_token"
            # force_real_requests=False (по умолчанию)
        )
        
        # Проверяем что _should_use_mock возвращает True для 'test' URL
        with warnings.catch_warnings(record=True):  # Подавляем warning для теста
            warnings.simplefilter("always")
            result = transport._should_use_mock("https://api.test.example.com/api/")
            self.assertTrue(result)
    
    def test_deprecation_warning_shown(self):
        """Должен показывать deprecation warning при auto-mock."""
        transport = HttpTransport(
            base_url="https://api.test.example.com",
            token="test_token"
        )
        
        with self.assertWarns(DeprecationWarning) as warning_context:
            transport._should_use_mock("https://api.test.example.com/api/")
        
        warning_message = str(warning_context.warning)
        self.assertIn("устарело", warning_message)
        self.assertIn("force_real_requests=True", warning_message)
    
    def test_normal_url_not_affected(self):
        """Обычные URL не должны затрагиваться изменениями."""
        transport = HttpTransport(
            base_url="https://api.example.com",  # не содержит 'test'
            token="test_token"
        )
        
        # Не должно быть mock для обычных URL
        self.assertFalse(transport._should_use_mock("https://api.example.com/api/"))

    def test_case_insensitive_test_detection(self):
        """Детектирование 'test' должно быть case-insensitive."""
        transport = HttpTransport(
            base_url="https://api.TEST.example.com",  # TEST в верхнем регистре
            token="test_token"
        )
        
        with warnings.catch_warnings(record=True):  # Подавляем warning для теста
            warnings.simplefilter("always")
            result = transport._should_use_mock("https://api.TEST.example.com/api/")
            self.assertTrue(result)


@test_context(
    purpose="Тестирует параметр use_mock в фабричных методах B3Client",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.mock.patch"
    ],
    patterns=["unit", "factory", "mock-mode"],
    ai_hints={
        "when_to_modify": "При изменении параметра use_mock или фабричных методов B3Client",
        "when_to_delete": "Если параметр use_mock удален из API",
        "when_to_add": "При добавлении новых фабричных методов с поддержкой use_mock"
    }
)
class TestB3ClientMockControl(unittest.TestCase):
    """Unit тесты для параметра use_mock в B3Client."""
    
    @patch('b3sdk.client.CredentialsAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_use_mock_false_sets_force_real_requests(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """use_mock=False должен устанавливать force_real_requests=True."""
        B3Client.from_credentials(
            "https://api.test.example.com",
            "user",
            "pass",
            use_mock=False
        )
        
        # Проверяем что HttpTransport создан с force_real_requests=True
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertTrue(call_kwargs['force_real_requests'])
    
    @patch('b3sdk.client.CredentialsAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_use_mock_none_preserves_default(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """use_mock=None должен сохранять поведение по умолчанию."""
        B3Client.from_credentials(
            "https://api.test.example.com",
            "user", 
            "pass"
            # use_mock=None (по умолчанию)
        )
        
        # Проверяем что HttpTransport создан с force_real_requests=False
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertFalse(call_kwargs['force_real_requests'])

    @patch('b3sdk.client.CredentialsAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_use_mock_true_preserves_default_behavior(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """use_mock=True должен сохранять поведение по умолчанию (не форсировать реальные запросы)."""
        B3Client.from_credentials(
            "https://api.example.com",  # без 'test'
            "user", 
            "pass",
            use_mock=True
        )
        
        # Проверяем что HttpTransport создан с force_real_requests=False
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertFalse(call_kwargs['force_real_requests'])

    @patch('b3sdk.client.TokenAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_from_token_supports_use_mock(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """from_token должен поддерживать параметр use_mock."""
        B3Client.from_token(
            "https://api.test.example.com",
            "test_token",
            use_mock=False
        )
        
        # Проверяем что HttpTransport создан с force_real_requests=True
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertTrue(call_kwargs['force_real_requests'])

    @patch('b3sdk.client.JWTAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_from_jwt_supports_use_mock(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """from_jwt должен поддерживать параметр use_mock."""
        B3Client.from_jwt(
            "https://api.test.example.com",
            {"user": {"email": "test@example.com"}},
            "private_key",
            use_mock=False
        )
        
        # Проверяем что HttpTransport создан с force_real_requests=True
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertTrue(call_kwargs['force_real_requests'])


@test_context(
    purpose="Тестирует декоратор expected_not_implemented для обработки 404 ошибок",
    covers=["b3sdk.utils.testing.expected_not_implemented"],
    depends_on=[
        "b3sdk.utils.testing.expected_not_implemented",
        "b3sdk._types.exceptions.ResourceNotFoundError",
        "unittest.mock.Mock"
    ],
    patterns=["unit", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики декоратора expected_not_implemented",
        "when_to_delete": "Если декоратор expected_not_implemented удален из utils.testing",
        "when_to_add": "При добавлении новых декораторов для обработки ошибок API"
    }
)
class TestExpectedNotImplementedDecorator(unittest.TestCase):
    """Unit тесты для декоратора expected_not_implemented."""
    
    def test_skips_test_on_matching_404(self):
        """Должен пропускать тест при 404 для ожидаемого endpoint."""
        
        @expected_not_implemented("/api/v2/search/")
        def test_method(test_instance):
            raise ResourceNotFoundError('Resource', '/api/v2/search/')
        
        # Создаем mock test instance с методом skipTest
        test_instance = Mock()
        skip_test_mock = Mock(side_effect=Exception("Test was skipped"))  # Эмулируем skipTest
        test_instance.skipTest = skip_test_mock
        
        # Вызываем decorated метод и ожидаем что он прервется через skipTest
        with self.assertRaises(Exception) as ctx:
            test_method(test_instance)
        
        # Проверяем что это было наше исключение из skipTest
        self.assertEqual(str(ctx.exception), "Test was skipped")
        
        # Проверяем что skipTest был вызван
        skip_test_mock.assert_called_once()
        call_args = skip_test_mock.call_args[0][0]
        self.assertIn("/api/v2/search/", call_args)
        self.assertIn("не реализован", call_args)
    
    def test_propagates_unexpected_404(self):
        """Должен пробрасывать 404 для неожиданных endpoints."""
        
        @expected_not_implemented("/api/v2/search/")  
        def test_method(test_instance):
            # ResourceNotFoundError для другого endpoint
            raise ResourceNotFoundError('Resource', '/api/v1/other/')
        
        test_instance = Mock()
        
        # Должен пробросить исключение
        with self.assertRaises(ResourceNotFoundError):
            test_method(test_instance)
    
    def test_propagates_non_404_errors(self):
        """Должен пробрасывать не-404 ошибки без изменений."""
        
        @expected_not_implemented("/api/v2/search/")
        def test_method(test_instance):
            raise ValueError("Some other error")
        
        test_instance = Mock()
        
        # Должен пробросить ValueError
        with self.assertRaises(ValueError):
            test_method(test_instance)

    def test_handles_multiple_endpoints(self):
        """Должен корректно обрабатывать несколько endpoints."""
        
        @expected_not_implemented("/api/v2/search/", "/api/v2/filter/")
        def test_method(test_instance):
            raise ResourceNotFoundError('Resource', '/api/v2/filter/')
        
        test_instance = Mock()
        skip_test_mock = Mock(side_effect=Exception("Test was skipped"))
        test_instance.skipTest = skip_test_mock
        
        # Вызываем decorated метод и ожидаем что он прервется
        with self.assertRaises(Exception) as ctx:
            test_method(test_instance)
        
        self.assertEqual(str(ctx.exception), "Test was skipped")
        
        # Проверяем что skipTest был вызван для второго endpoint
        skip_test_mock.assert_called_once()
        call_args = skip_test_mock.call_args[0][0]
        self.assertIn("/api/v2/filter/", call_args)

    def test_case_insensitive_endpoint_matching(self):
        """Должен выполнять case-insensitive поиск endpoints."""
        
        @expected_not_implemented("/api/v2/SEARCH/")
        def test_method(test_instance):
            # Ошибка с lowercase endpoint
            raise ResourceNotFoundError('Resource', '/api/v2/search/')
        
        test_instance = Mock()
        skip_test_mock = Mock(side_effect=Exception("Test was skipped"))
        test_instance.skipTest = skip_test_mock
        
        # Вызываем decorated метод и ожидаем что он прервется
        with self.assertRaises(Exception) as ctx:
            test_method(test_instance)
        
        self.assertEqual(str(ctx.exception), "Test was skipped")
        
        # Проверяем что skipTest был вызван несмотря на разный регистр
        skip_test_mock.assert_called_once()


@test_context(
    purpose="Тестирует обратную совместимость API B3Client",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "unittest.mock.patch"
    ],
    patterns=["unit", "factory"],
    ai_hints={
        "when_to_modify": "При изменении конструкторов или фабричных методов B3Client",
        "when_to_delete": "Если отказались от поддержки обратной совместимости",
        "when_to_add": "При добавлении deprecation warnings или новых конструкторов"
    }
)
class TestBackwardCompatibility(unittest.TestCase):
    """Тесты обратной совместимости."""
    
    @patch('b3sdk.client.TokenAuthProvider')
    @patch('b3sdk.client.HttpTransport')
    @patch('b3sdk.client.AuthenticatedTransport')
    def test_existing_code_still_works(
        self, 
        mock_auth_transport, 
        mock_http_transport, 
        mock_auth_provider
    ):
        """Существующий код без use_mock должен продолжать работать."""
        # Старый способ создания клиента
        B3Client.from_credentials(
            "https://api.example.com",
            "user",
            "pass"
            # Без параметра use_mock
        )
        
        # Проверяем что транспорт создается с default настройками
        mock_http_transport.assert_called_once()
        call_kwargs = mock_http_transport.call_args[1]
        self.assertFalse(call_kwargs['force_real_requests'])

    def test_old_constructor_style_still_works(self):
        """Старый стиль создания клиента через конструктор должен работать."""
        # Проверяем что старый способ создания не сломался
        with patch('b3sdk.client.TokenAuthProvider') as mock_auth:
            client = B3Client("https://api.example.com", token="test_token")
            self.assertIsNotNone(client)
            mock_auth.assert_called_once_with("test_token")


if __name__ == '__main__':
    unittest.main()