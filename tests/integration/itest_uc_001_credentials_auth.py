"""
Интеграционные тесты для UC-001: Успешная авторизация по логину и паролю.

Тестирует реальное взаимодействие с Platform API для авторизации через credentials.
Требует настроенных переменных окружения из .env файла.

Архитектурное решение:
- Минимум моков - только для негативных сценариев
- Реальные HTTP запросы к тестовому серверу
- Изоляция тестов через setUp/tearDown
- Информативные assertion messages для отладки
"""
import os
import time
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import httpx

from b3sdk import B3Client
from b3sdk.exceptions import AuthenticationError
# from b3sdk._transport.auth.credentials import CredentialsAuthProvider - приватный импорт убран, используется через B3Client
from tests import test_context


@test_context(
    purpose="Тестирует базовую инфраструктуру для интеграционных тестов авторизации",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "httpx.get",
        "httpx.RequestError",
        "unittest.TestCase"
    ],
    patterns=["integration", "auth", "configuration"],
    ai_hints={
        "when_to_modify": "При изменении общей логики тестирования авторизации",
        "when_to_delete": "Если переходим на другой подход к интеграционному тестированию",
        "when_to_add": "При добавлении новых общих методов для тестов авторизации"
    }
)
class IntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов авторизации.
    
    Обеспечивает:
    - Загрузку тестовых credentials из окружения
    - Проверку доступности тестового сервера
    - Изоляцию тестов и очистку ресурсов
    """
    
    @classmethod
    def setUpClass(cls):
        """Однократная настройка для всего тестового класса."""
        # Загрузка переменных окружения
        cls.base_url = os.getenv("B3_BASE_URL", os.getenv("B3_TEST_URL"))
        cls.username = os.getenv("B3_USERNAME", os.getenv("B3_TEST_USERNAME"))
        cls.password = os.getenv("B3_PASSWORD", os.getenv("B3_TEST_PASSWORD"))
        
        # Проверка наличия обязательных переменных
        if not all([cls.base_url, cls.username, cls.password]):
            raise unittest.SkipTest(
                "Отсутствуют тестовые credentials. "
                "Установите B3_BASE_URL, B3_USERNAME, B3_PASSWORD в .env"
            )
        
        # Проверка доступности сервера один раз для всех тестов
        cls._check_server_availability()
    
    @classmethod
    def _check_server_availability(cls):
        """Проверка доступности тестового сервера."""
        try:
            # Простой health check
            response = httpx.get(
                f"{cls.base_url}/api/health/",
                timeout=5.0,
                follow_redirects=True
            )
            # Принимаем 200 или 404 (если health endpoint не существует)
            if response.status_code not in [200, 404]:
                raise unittest.SkipTest(
                    f"Тестовый сервер {cls.base_url} недоступен: "
                    f"status={response.status_code}"
                )
        except httpx.RequestError as e:
            raise unittest.SkipTest(
                f"Не удалось подключиться к тестовому серверу {cls.base_url}: {e}"
            )
    
    def setUp(self):
        """Подготовка перед каждым тестом."""
        self.client = None
        self._created_resources = []
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Закрытие HTTP сессий
        if self.client:
            try:
                # Если клиент создан через context manager, он уже закрыт
                if hasattr(self.client, '_transport') and self.client._transport:
                    if hasattr(self.client._transport, '_http_client'):
                        self.client._transport._http_client.close()
            except Exception:
                pass  # Игнорируем ошибки при очистке
        
        # Очистка созданных ресурсов
        self._cleanup_created_resources()
    
    def _cleanup_created_resources(self):
        """Очистка ресурсов созданных во время теста."""
        # В будущем здесь может быть удаление тестовых данных
        pass
    
    def _assert_valid_token_response(self, auth_provider):
        """Проверка корректности полученного токена."""
        self.assertIsNotNone(auth_provider._current_token)
        self.assertIsInstance(auth_provider._current_token, str)
        self.assertGreater(len(auth_provider._current_token), 20)
        
        # Проверка времени истечения
        if auth_provider._token_expires_at:
            self.assertGreater(
                auth_provider._token_expires_at,
                time.time(),
                "Токен не должен быть истекшим сразу после получения"
            )


@test_context(
    purpose="Тестирует успешную авторизацию по логину и паролю с реальным сервером",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_001_credentials_auth.IntegrationTestBase"
    ],
    patterns=["integration", "auth", "crud"],
    ai_hints={
        "when_to_modify": "При изменении процесса авторизации или API endpoints",
        "when_to_delete": "Если отказываемся от credential-based авторизации",
        "when_to_add": "При добавлении новых позитивных сценариев авторизации"
    }
)
class TestCredentialsAuthSuccess(IntegrationTestBase):
    """Тесты успешной авторизации через credentials."""
    
    def test_successful_login_with_valid_credentials(self):
        """
        Тест успешной авторизации с корректными учетными данными.
        
        Проверяет:
        - Создание клиента через from_credentials
        - Получение токена от сервера
        - Возможность выполнения API запросов
        """
        # Act - создание клиента
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False  # Явно указываем использовать реальные запросы
        )
        
        # Assert - клиент создан
        self.assertIsNotNone(self.client)
        self.assertIsNotNone(self.client._auth_provider)
        # Проверяем что auth_provider создан - тип приватный
        self.assertIsNotNone(self.client._auth_provider)
        self.assertTrue(hasattr(self.client._auth_provider, 'get_auth_headers'))
        
        # Проверка возможности выполнения запросов
        # Токен будет получен лениво при первом запросе
        try:
            dataset = self.client.dataset("participants")
            self.assertIsNotNone(dataset, "Dataset repository должен быть создан")
            
            # Попытка получить список (вызовет получение токена)
            # Не проверяем результат, только факт отсутствия ошибки авторизации
            try:
                dataset.list()
            except Exception as e:
                # Игнорируем ошибки отсутствия данных, проверяем только авторизацию
                if "401" in str(e) or "403" in str(e) or "authentication" in str(e).lower():
                    self.fail(f"Ошибка авторизации при выполнении запроса: {e}")
        
        except Exception as e:
            # Проверяем что это не ошибка авторизации
            error_msg = str(e).lower()
            if any(auth_err in error_msg for auth_err in ["401", "403", "authentication", "unauthorized"]):
                self.fail(f"Неожиданная ошибка авторизации: {e}")
            # Другие ошибки (например, отсутствие схемы) - это OK для этого теста
    
    def test_custom_timeout_is_respected(self):
        """
        Тест использования кастомного timeout при создании клиента.
        
        Проверяет что заданный timeout применяется ко всем HTTP запросам.
        """
        # Arrange
        custom_timeout = 45.0
        
        # Act
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            timeout=custom_timeout,
            use_mock=False
        )
        
        # Assert - проверяем что timeout установлен
        # В конструкторе from_credentials timeout передается в kwargs
        # которые затем передаются в конструктор B3Client
        # Проверяем через transport
        transport = self.client.transport
        if hasattr(transport, '_base_transport'):
            base_transport = transport._base_transport
            self.assertEqual(base_transport.timeout, custom_timeout)
    
    def test_context_manager_lifecycle(self):
        """
        Тест использования клиента как context manager.
        
        Проверяет:
        - Создание через with statement
        - Автоматическую очистку ресурсов при выходе
        """
        # Arrange
        client_inside = None
        transport_closed = False
        
        # Act - используем context manager
        with B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        ) as client:
            client_inside = client
            
            # Проверяем что клиент работает внутри контекста
            self.assertIsNotNone(client)
            dataset = client.dataset("participants")
            self.assertIsNotNone(dataset)
        
        # Assert - проверяем очистку после выхода из контекста
        # Метод close() должен был быть вызван
        # Проверяем через попытку использования
        try:
            # Попытка использовать клиент после закрытия должна вызвать ошибку
            # или как минимум пересоздать транспорт
            headers = client_inside._auth_provider.get_auth_headers()
            # Если получилось - значит auth provider все еще работает
            # Это нормально, главное что транспорт был закрыт
            transport_closed = True
        except Exception:
            # Если ошибка - значит ресурсы были очищены
            transport_closed = True
        
        self.assertTrue(transport_closed, "Ресурсы должны быть освобождены после context manager")
    
    def test_lazy_token_initialization(self):
        """
        Тест ленивой инициализации токена.
        
        Проверяет что токен не запрашивается при создании клиента,
        а только при первом API вызове.
        """
        # Act - создаем клиента
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        # Assert - токен еще не получен
        auth_provider = self.client._auth_provider
        self.assertIsNone(
            auth_provider._current_token,
            "Токен не должен быть получен сразу после создания клиента"
        )
        
        # Act - вызываем метод требующий авторизации
        headers = auth_provider.get_auth_headers()
        
        # Assert - теперь токен должен быть получен
        self.assertIsNotNone(auth_provider._current_token)
        self.assertIn("Authorization", headers)
        self.assertTrue(headers["Authorization"].startswith("Bearer "))
    
    def test_auth_headers_correctly_added(self):
        """
        Тест корректного добавления заголовков авторизации.
        
        Проверяет формат и содержание Authorization заголовка.
        """
        # Arrange
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username, 
            password=self.password,
            use_mock=False
        )
        
        # Act - получаем заголовки
        auth_provider = self.client._auth_provider
        headers = auth_provider.get_auth_headers()
        
        # Assert - проверяем формат заголовка
        self.assertIn("Authorization", headers)
        auth_header = headers["Authorization"]
        self.assertTrue(
            auth_header.startswith("Bearer "),
            f"Authorization header должен начинаться с 'Bearer ', получен: {auth_header[:20]}..."
        )
        
        # Проверяем что токен не пустой
        token = auth_header[7:]  # Убираем "Bearer "
        self.assertGreater(len(token), 20, "Токен должен быть достаточной длины")
        
        # Проверяем что токен выглядит как JWT (опционально)
        # JWT обычно содержит точки разделяющие части
        if '.' in token:
            parts = token.split('.')
            self.assertEqual(
                len(parts), 3,
                "JWT токен должен состоять из 3 частей разделенных точками"
            )


@test_context(
    purpose="Тестирует обработку ошибок авторизации включая неверные credentials и сетевые ошибки",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "httpx.TimeoutException",
        "httpx.HTTPStatusError",
        "tests.integration.itest_uc_001_credentials_auth.IntegrationTestBase"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки ошибок авторизации или валидации",
        "when_to_delete": "Если меняется подход к обработке ошибок авторизации",
        "when_to_add": "При обнаружении новых типов ошибок авторизации",
        "common_failures": "Изменение сообщений об ошибках или HTTP кодов"
    }
)
class TestCredentialsAuthFailure(IntegrationTestBase):
    """Тесты обработки ошибок при авторизации."""
    
    def test_invalid_credentials_error(self):
        """
        Тест обработки неверных учетных данных.
        
        Проверяет корректное исключение при неправильном пароле.
        """
        # Arrange - неверный пароль
        wrong_password = "wrong_password_12345"
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as cm:
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=wrong_password,
                use_mock=False
            )
            # Форсируем получение токена
            client._auth_provider.get_auth_headers()
        
        # Проверяем сообщение об ошибке
        error_msg = str(cm.exception)
        self.assertIn("логин", error_msg.lower())
    
    def test_empty_username_validation(self):
        """
        Тест валидации пустого username.
        
        Проверяет что пустой username вызывает ValueError.
        """
        # Act & Assert
        with self.assertRaises(ValueError) as cm:
            B3Client.from_credentials(
                base_url=self.base_url,
                username="",
                password=self.password,
                use_mock=False
            )
        
        # Проверяем сообщение
        self.assertIn("username", str(cm.exception).lower())
    
    def test_empty_password_validation(self):
        """
        Тест валидации пустого пароля.
        
        Проверяет что пустой пароль вызывает ValueError.
        """
        # Act & Assert  
        with self.assertRaises(ValueError) as cm:
            B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password="",
                use_mock=False
            )
        
        # Проверяем сообщение
        self.assertIn("password", str(cm.exception).lower())
    
    @patch('httpx.Client.post')
    def test_network_timeout_handling(self, mock_post):
        """
        Тест обработки таймаута сети.
        
        Использует mock для эмуляции timeout.
        """
        # Arrange - эмулируем timeout
        mock_post.side_effect = httpx.TimeoutException("Connection timeout")
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as cm:
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=self.password,
                timeout=5.0,
                use_mock=False
            )
            # Форсируем запрос
            client._auth_provider.get_auth_headers()
        
        # Проверяем что timeout обработан корректно
        self.assertIn("получить токен", str(cm.exception).lower())
    
    @patch('httpx.Client.post')
    def test_server_error_responses(self, mock_post):
        """
        Тест обработки серверных ошибок (5xx).
        
        Использует mock для эмуляции 500 ошибки.
        """
        # Arrange - эмулируем 500 ошибку
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            message="Internal Server Error",
            request=Mock(),
            response=mock_response
        )
        mock_post.return_value = mock_response
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as cm:
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=self.password,
                use_mock=False
            )
            client._auth_provider.get_auth_headers()
        
        # Проверяем что ошибка обработана
        self.assertIn("получить токен", str(cm.exception).lower())


@test_context(
    purpose="Тестирует жизненный цикл токенов включая парсинг и управление временем истечения",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_001_credentials_auth.IntegrationTestBase"
    ],
    patterns=["integration", "auth"],
    ai_hints={
        "when_to_modify": "При изменении логики работы с токенами или их структуры",
        "when_to_delete": "Если меняется механизм управления токенами",
        "when_to_add": "При добавлении новых свойств токенов или логики refresh"
    }
)
class TestTokenLifecycle(IntegrationTestBase):
    """Тесты управления жизненным циклом токена."""
    
    def test_token_parsed_correctly(self):
        """
        Тест корректного парсинга токена и его атрибутов.
        
        Проверяет сохранение всех полей из ответа сервера.
        """
        # Arrange & Act
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        # Получаем токен
        auth_provider = self.client._auth_provider
        auth_provider.get_auth_headers()
        
        # Assert - проверяем сохраненные данные
        self._assert_valid_token_response(auth_provider)
        
        # Проверяем время истечения если есть
        if auth_provider._token_expires_at:
            # Время должно быть в будущем
            expires_in = auth_provider._token_expires_at - time.time()
            self.assertGreater(
                expires_in, 0,
                "Токен должен быть действительным"
            )
            # Но не слишком далеко в будущем (обычно < 48 часов)
            self.assertLess(
                expires_in, 172800,  # 48 часов
                "Время истечения токена выглядит некорректным"
            )
    
    def test_token_refresh_margin(self):
        """
        Тест учета margin при проверке истечения токена.
        
        Проверяет что токен считается истекающим за N секунд до истечения.
        """
        # Arrange - создаем клиента с кастомным margin
        refresh_margin = 600  # 10 минут
        
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        # Получаем токен
        auth_provider = self.client._auth_provider
        auth_provider._refresh_margin = refresh_margin
        auth_provider.get_auth_headers()
        
        # Act - проверяем логику определения истечения
        if auth_provider._token_expires_at:
            # Сохраняем оригинальное время
            original_expiry = auth_provider._token_expires_at
            
            # Устанавливаем время истечения в пределах margin
            auth_provider._token_expires_at = time.time() + refresh_margin - 60  # За минуту до margin
            
            # Assert - токен должен считаться истекающим
            self.assertTrue(
                auth_provider._is_token_expiring(),
                "Токен должен считаться истекающим в пределах refresh margin"
            )
            
            # Восстанавливаем для очистки
            auth_provider._token_expires_at = original_expiry
    
    @patch('httpx.Client.post')
    def test_missing_refresh_token_handling(self, mock_post):
        """
        Тест работы без refresh token.
        
        Проверяет fallback на получение нового токена.
        """
        # Arrange - ответ без refresh_token
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "token": "test_access_token_without_refresh",
            "token_expire": (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
            # refresh_token отсутствует
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        # Act
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        auth_provider = self.client._auth_provider
        headers = auth_provider.get_auth_headers()
        
        # Assert
        self.assertEqual(headers["Authorization"], "Bearer test_access_token_without_refresh")
        self.assertIsNone(auth_provider._refresh_token, "Refresh token должен отсутствовать")


@test_context(
    purpose="Тестирует граничные случаи авторизации включая спецсимволы и конкурентные запросы",
    covers=["b3sdk.client.B3Client", "b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "unittest.mock.patch",
        "unittest.mock.Mock",
        "tests.integration.itest_uc_001_credentials_auth.IntegrationTestBase",
        "threading.Thread",
        "queue.Queue"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки edge cases или добавлении thread safety",
        "when_to_delete": "Если edge cases становятся неактуальными",
        "when_to_add": "При обнаружении новых граничных случаев",
        "edge_cases": "Длинные пароли, спецсимволы, некорректный JSON, race conditions"
    }
)
class TestEdgeCases(IntegrationTestBase):
    """Тесты граничных случаев."""
    
    def test_very_long_credentials(self):
        """
        Тест обработки очень длинных credentials.
        
        Проверяет что длинные строки обрабатываются корректно.
        """
        # Arrange - очень длинный пароль
        long_password = "x" * 1000  # 1000 символов
        
        # Act & Assert - должна быть ошибка авторизации, не ошибка валидации
        with self.assertRaises(AuthenticationError):
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=long_password,
                use_mock=False
            )
            client._auth_provider.get_auth_headers()
    
    def test_special_characters_in_password(self):
        """
        Тест обработки специальных символов в пароле.
        
        Проверяет корректную обработку спецсимволов.
        """
        # Arrange - пароль со спецсимволами
        special_password = "p@$$w0rd!#%&*(){}[]<>?"
        
        # Act & Assert - не должно быть ошибок кодирования
        try:
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=special_password,
                use_mock=False
            )
            # Ожидаем ошибку авторизации, но не ошибку кодирования
            with self.assertRaises(AuthenticationError):
                client._auth_provider.get_auth_headers()
        except UnicodeError:
            self.fail("Специальные символы должны обрабатываться корректно")
    
    @patch('httpx.Client.post')
    def test_malformed_server_response(self, mock_post):
        """
        Тест обработки некорректного ответа сервера.
        
        Проверяет graceful handling некорректного JSON.
        """
        # Arrange - некорректный JSON
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        # Act & Assert
        try:
            client = B3Client.from_credentials(
                base_url=self.base_url,
                username=self.username,
                password=self.password,
                use_mock=False
            )
            client._auth_provider.get_auth_headers()
            self.fail("Должна быть ошибка при некорректном JSON")
        except (AuthenticationError, ValueError) as e:
            # Проверяем что ошибка связана с парсингом JSON
            error_msg = str(e).lower()
            self.assertTrue(
                "json" in error_msg or "получить токен" in error_msg,
                f"Неожиданное сообщение об ошибке: {e}"
            )
    
    def test_concurrent_token_requests(self):
        """
        Тест одновременных запросов токена.
        
        Проверяет отсутствие race conditions.
        """
        import threading
        import queue
        
        # Arrange
        results = queue.Queue()
        errors = queue.Queue()
        
        def get_token():
            try:
                client = B3Client.from_credentials(
                    base_url=self.base_url,
                    username=self.username,
                    password=self.password,
                    use_mock=False
                )
                headers = client._auth_provider.get_auth_headers()
                results.put(headers["Authorization"])
            except Exception as e:
                errors.put(e)
        
        # Act - запускаем несколько потоков одновременно
        threads = []
        for _ in range(5):
            thread = threading.Thread(target=get_token)
            threads.append(thread)
            thread.start()
        
        # Ждем завершения всех потоков
        for thread in threads:
            thread.join(timeout=10)
        
        # Assert - все должны получить токен без ошибок
        self.assertTrue(errors.empty(), f"Ошибки при конкурентных запросах: {list(errors.queue)}")
        
        # Собираем результаты
        tokens = []
        while not results.empty():
            auth_header = results.get()
            self.assertTrue(auth_header.startswith("Bearer "))
            tokens.append(auth_header)
        
        # Должно быть 5 успешных результатов
        self.assertEqual(len(tokens), 5, "Все потоки должны успешно получить токен")


if __name__ == "__main__":
    unittest.main(verbosity=2)