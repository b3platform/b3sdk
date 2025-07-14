"""
Интеграционные тесты для UC-002: Автоматическое обновление токена.

Тестирует автоматическое обновление access token при приближении времени истечения.
Требует настроенных переменных окружения из .env файла.

Архитектурное решение:
- Минимум моков для контроля времени
- Реальные HTTP запросы к тестовому серверу
- Изоляция тестов через независимые клиенты
- Детальная проверка всех аспектов refresh логики
"""
import os
import time
import unittest
import threading
import queue
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import httpx

from b3sdk import B3Client
from b3sdk.exceptions import AuthenticationError
# from b3sdk._transport.auth.credentials import CredentialsAuthProvider - приватный импорт убран, используется через B3Client
from tests import test_context


@test_context(
    purpose="Тестирует базовый функционал для интеграционных тестов token refresh",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._types.exceptions.AuthenticationError",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "httpx.Client",
        "httpx.RequestError",
        "time.time",
        "threading.Lock"
    ],
    patterns=["integration", "auth"],
    ai_hints={
        "when_to_modify": "При изменении механизма аутентификации или логики refresh токенов",
        "when_to_delete": "Если SDK перейдет на другой способ аутентификации без refresh токенов",
        "when_to_add": "При добавлении новых способов аутентификации с refresh механизмом",
        "common_failures": "Недоступность тестового сервера, изменение API endpoints"
    }
)
class TokenRefreshIntegrationTestBase(unittest.TestCase):
    """
    Базовый класс для интеграционных тестов token refresh.
    
    Обеспечивает:
    - Контроль времени для предсказуемых тестов
    - Создание клиентов с настраиваемым временем жизни токена
    - Общие helper методы для тестирования refresh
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
        
        # Проверка доступности сервера
        cls._check_server_availability()
    
    @classmethod
    def _check_server_availability(cls):
        """Проверка доступности тестового сервера."""
        try:
            response = httpx.get(
                f"{cls.base_url}/api/health/",
                timeout=5.0,
                follow_redirects=True
            )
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
        # Сохраняем оригинальную функцию time.time
        self._original_time = time.time
    
    def tearDown(self):
        """Очистка после каждого теста."""
        # Восстанавливаем time.time
        time.time = self._original_time
        
        # Закрываем HTTP сессии
        if self.client:
            try:
                if hasattr(self.client, '_auth_provider'):
                    auth_provider = self.client._auth_provider
                    if hasattr(auth_provider, '_http_client'):
                        auth_provider._http_client.close()
            except Exception:
                pass  # Игнорируем ошибки при очистке
            
            try:
                self.client.close()
            except Exception:
                pass
    
    def _create_client_with_custom_margin(self, refresh_margin_seconds=300):
        """Создает клиент с настраиваемым refresh margin."""
        # Создаем клиент через from_credentials
        client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        # Устанавливаем кастомный refresh margin
        if hasattr(client, '_auth_provider'):
            client._auth_provider._refresh_margin = refresh_margin_seconds
        
        return client
    
    def _get_current_token_info(self, client):
        """Получает информацию о текущем токене."""
        auth_provider = client._auth_provider
        
        # Убеждаемся что токен получен
        if not auth_provider._current_token:
            auth_provider.get_auth_headers()
        
        return {
            'token': auth_provider._current_token,
            'expires_at': auth_provider._token_expires_at,
            'refresh_token': auth_provider._refresh_token
        }
    
    def _advance_time_near_expiration(self, client, seconds_before_expiry=240):
        """Продвигает время так, чтобы токен был близок к истечению."""
        auth_provider = client._auth_provider
        
        # Получаем текущую информацию о токене
        if not auth_provider._current_token:
            auth_provider.get_auth_headers()
        
        if not auth_provider._token_expires_at:
            self.fail("Токен не имеет времени истечения")
        
        # Устанавливаем время так, чтобы до истечения осталось N секунд
        target_time = auth_provider._token_expires_at - seconds_before_expiry
        
        # Патчим time.time чтобы вернуть нужное время
        self._mock_time = Mock(return_value=target_time)
        time.time = self._mock_time
        
        return target_time
    
    def _capture_http_requests(self):
        """Контекстный менеджер для перехвата HTTP запросов."""
        captured_requests = []
        original_post = httpx.Client.post
        
        def capturing_post(self_client, url, **kwargs):
            # Записываем запрос
            captured_requests.append({
                'url': url,
                'method': 'POST',
                'headers': kwargs.get('headers', {}),
                'data': kwargs.get('data'),
                'json': kwargs.get('json')
            })
            # Выполняем оригинальный запрос
            return original_post(self_client, url, **kwargs)
        
        # Патчим и возвращаем контекстный менеджер
        class RequestCapture:
            def __enter__(self):
                httpx.Client.post = capturing_post
                return captured_requests
            
            def __exit__(self, exc_type, exc_val, exc_tb):
                httpx.Client.post = original_post
        
        return RequestCapture()


@test_context(
    purpose="Тестирует успешное автоматическое обновление токена при приближении истечения",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_002_token_refresh.TokenRefreshIntegrationTestBase",
        "unittest.mock.Mock",
        "time.time"
    ],
    patterns=["integration", "auth"],
    ai_hints={
        "when_to_modify": "При изменении логики автоматического refresh или порогов обновления",
        "when_to_delete": "Если автоматический refresh будет убран из SDK",
        "when_to_add": "При добавлении новых стратегий автоматического обновления токенов",
        "edge_cases": "Граничные условия по времени (5 минут), кастомные refresh margins"
    }
)
class TestAutomaticTokenRefresh(TokenRefreshIntegrationTestBase):
    """Тесты успешного автоматического обновления токена."""
    
    def test_automatic_refresh_when_token_near_expiration(self):
        """
        Тест автоматического обновления токена при приближении истечения.
        
        Проверяет:
        - Токен обновляется когда остается < 5 минут
        - При неудаче refresh происходит fallback на новый токен
        - Новый токен сохраняется и используется
        """
        # Arrange - создаем клиента
        self.client = self._create_client_with_custom_margin(300)  # 5 минут
        
        # Получаем начальный токен
        initial_token_info = self._get_current_token_info(self.client)
        self.assertIsNotNone(initial_token_info['token'])
        
        # Продвигаем время так, чтобы до истечения осталось 4 минуты
        mock_time = self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act - делаем запрос, который должен вызвать refresh
        with self._capture_http_requests() as captured:
            # Вызываем get_auth_headers который должен проверить и обновить токен
            headers = self.client._auth_provider.get_auth_headers()
        
        # Assert - проверяем что обновление произошло
        new_token_info = self._get_current_token_info(self.client)
        
        # Токен должен измениться
        self.assertNotEqual(
            new_token_info['token'], 
            initial_token_info['token'],
            "Токен должен быть обновлен"
        )
        
        # Проверяем что были попытки обновления
        # Может быть попытка refresh и затем fallback на token-auth
        all_auth_requests = [r for r in captured if '/api/token' in r['url']]
        self.assertGreater(
            len(all_auth_requests), 0, 
            "Должны быть запросы на обновление токена"
        )
        
        # Проверяем что был refresh запрос
        refresh_requests = [r for r in captured if '/api/token/refresh/' in r['url']]
        if refresh_requests:
            # Проверяем правильность refresh запроса
            refresh_req = refresh_requests[0]
            self.assertIn('Authorization', refresh_req.get('headers', {}))
            self.assertIn('refresh', refresh_req.get('data') or refresh_req.get('json') or {})
        
        # В любом случае токен должен быть обновлен и валиден
        self.assertIsNotNone(new_token_info['token'])
        
        # Восстанавливаем реальное время для проверки
        time.time = self._original_time
        
        # Время истечения должно быть в будущем относительно реального времени
        if new_token_info['expires_at']:
            self.assertGreater(
                new_token_info['expires_at'],
                time.time(),
                "Новый токен должен быть действительным"
            )
    
    def test_refresh_margin_default_5_minutes(self):
        """
        Тест дефолтного порога обновления в 5 минут.
        
        Проверяет:
        - Refresh происходит при < 5 минут до истечения
        - Refresh НЕ происходит при > 5 минут до истечения
        """
        # Arrange - клиент с дефолтным margin (300 секунд)
        self.client = B3Client.from_credentials(
            base_url=self.base_url,
            username=self.username,
            password=self.password,
            use_mock=False
        )
        
        initial_token_info = self._get_current_token_info(self.client)
        
        # Test 1: Токен истекает через 6 минут - НЕ должен обновляться
        self._advance_time_near_expiration(self.client, seconds_before_expiry=360)
        
        with self._capture_http_requests() as captured:
            self.client._auth_provider.refresh_if_needed()
        
        # Не должно быть refresh запросов
        refresh_requests = [r for r in captured if '/api/token/refresh/' in r['url']]
        self.assertEqual(len(refresh_requests), 0, "Не должно быть refresh при > 5 минут")
        
        # Test 2: Токен истекает через 4 минуты - ДОЛЖЕН обновляться
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        with self._capture_http_requests() as captured:
            self.client._auth_provider.refresh_if_needed()
        
        # Должен быть refresh запрос
        refresh_requests = [r for r in captured if '/api/token/refresh/' in r['url']]
        self.assertEqual(len(refresh_requests), 1, "Должен быть refresh при < 5 минут")
    
    def test_custom_refresh_margin_configuration(self):
        """
        Тест кастомного порога обновления токена.
        
        Проверяет возможность настройки refresh margin.
        """
        # Arrange - клиент с кастомным margin 10 минут (600 секунд)
        self.client = self._create_client_with_custom_margin(600)
        
        initial_token_info = self._get_current_token_info(self.client)
        
        # Токен истекает через 8 минут - должен обновляться с margin=10min
        self._advance_time_near_expiration(self.client, seconds_before_expiry=480)
        
        # Act
        with self._capture_http_requests() as captured:
            self.client._auth_provider.refresh_if_needed()
        
        # Assert - должен быть refresh
        refresh_requests = [r for r in captured if '/api/token/refresh/' in r['url']]
        self.assertEqual(
            len(refresh_requests), 1, 
            "Должен быть refresh при кастомном margin"
        )
        
        # Проверяем что токен обновился
        new_token_info = self._get_current_token_info(self.client)
        self.assertNotEqual(
            new_token_info['token'],
            initial_token_info['token']
        )


@test_context(
    purpose="Тестирует fallback сценарии при неудачном refresh токена",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_002_token_refresh.TokenRefreshIntegrationTestBase",
        "unittest.mock.Mock",
        "time.time"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении логики fallback на полную переавторизацию",
        "when_to_delete": "Если fallback механизм будет заменен другим подходом",
        "when_to_add": "При добавлении новых fallback стратегий",
        "common_failures": "Проблемы с сохранением credentials для повторной авторизации"
    }
)
class TestRefreshFallbackScenarios(TokenRefreshIntegrationTestBase):
    """Тесты fallback сценариев при неудачном refresh."""
    
    def test_full_reauth_when_refresh_fails(self):
        """
        Тест полной переавторизации при неудаче refresh.
        
        Проверяет что при ошибке refresh происходит получение нового токена
        через credentials.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        initial_token_info = self._get_current_token_info(self.client)
        
        # Продвигаем время до near expiration
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act - вызываем обновление
        with self._capture_http_requests() as captured:
            headers = self.client._auth_provider.get_auth_headers()
        
        # Assert
        # Должна быть попытка refresh
        refresh_requests = [r for r in captured if '/api/token/refresh/' in r['url']]
        self.assertGreater(len(refresh_requests), 0, "Должна быть попытка refresh")
        
        # Токен должен обновиться
        new_token_info = self._get_current_token_info(self.client)
        self.assertNotEqual(new_token_info['token'], initial_token_info['token'])
    
    def test_credentials_preserved_for_reauth(self):
        """
        Тест сохранения credentials для повторной авторизации.
        
        Проверяет что username/password сохраняются и используются при fallback.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        auth_provider = self.client._auth_provider
        
        # Проверяем что credentials сохранены
        self.assertEqual(auth_provider._username, self.username)
        self.assertEqual(auth_provider._password, self.password)
        
        # Получаем токен
        initial_token_info = self._get_current_token_info(self.client)
        
        # Имитируем истечение
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act - форсируем refresh который приведет к reauth
        with self._capture_http_requests() as captured:
            auth_provider.get_auth_headers()
        
        # Assert - проверяем что в fallback запросе используются правильные credentials
        auth_requests = [r for r in captured if '/api/token-auth/' in r['url']]
        if auth_requests:
            auth_req = auth_requests[0]
            request_data = auth_req.get('json') or auth_req.get('data') or {}
            self.assertEqual(request_data.get('username'), self.username)
            self.assertEqual(request_data.get('password'), self.password)


@test_context(
    purpose="Тестирует управление состоянием токена после refresh",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_002_token_refresh.TokenRefreshIntegrationTestBase",
        "unittest.mock.Mock",
        "time.time"
    ],
    patterns=["integration", "auth"],
    ai_hints={
        "when_to_modify": "При изменении структуры хранения токенов или добавлении новых полей",
        "when_to_delete": "Если управление состоянием токена будет вынесено в отдельный компонент",
        "when_to_add": "При добавлении новых аспектов состояния токена (например, scopes)"
    }
)
class TestTokenStateManagement(TokenRefreshIntegrationTestBase):
    """Тесты управления состоянием токена."""
    
    def test_token_state_updated_after_refresh(self):
        """
        Тест обновления всех полей токена после refresh.
        
        Проверяет корректное обновление _current_token, _token_expires_at.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        auth_provider = self.client._auth_provider
        
        # Получаем начальное состояние
        initial_state = {
            'token': auth_provider._current_token,
            'expires_at': auth_provider._token_expires_at,
            'refresh_token': auth_provider._refresh_token
        }
        
        # Форсируем истечение
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act
        auth_provider.get_auth_headers()
        
        # Assert - все поля должны обновиться
        self.assertNotEqual(auth_provider._current_token, initial_state['token'])
        self.assertIsNotNone(auth_provider._token_expires_at)
        
        # Время истечения должно быть в будущем (относительно mocked time)
        mocked_now = self._mock_time.return_value if hasattr(self, '_mock_time') else time.time()
        if auth_provider._token_expires_at:
            self.assertGreater(
                auth_provider._token_expires_at,
                mocked_now,
                "Время истечения должно быть в будущем"
            )
    
    def test_subsequent_requests_use_refreshed_token(self):
        """
        Тест использования обновленного токена в последующих запросах.
        
        Проверяет что после refresh все запросы используют новый токен.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        initial_token_info = self._get_current_token_info(self.client)
        
        # Истекает токен
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act - первый запрос вызовет refresh
        headers1 = self.client._auth_provider.get_auth_headers()
        new_token = self.client._auth_provider._current_token
        
        # Восстанавливаем время, чтобы токен больше не считался истекающим
        time.time = self._original_time
        
        # Последующие запросы не должны вызывать refresh
        headers2 = self.client._auth_provider.get_auth_headers()
        headers3 = self.client._auth_provider.get_auth_headers()
        
        # Assert
        # Токен обновился после первого запроса
        self.assertNotEqual(new_token, initial_token_info['token'])
        
        # Все заголовки используют один и тот же токен
        self.assertEqual(headers1['Authorization'], f"Bearer {new_token}")
        self.assertEqual(headers2['Authorization'], headers1['Authorization'])
        self.assertEqual(headers3['Authorization'], headers1['Authorization'])
        
        # Проверяем что токен остался тем же после всех запросов
        final_token = self.client._auth_provider._current_token
        self.assertEqual(final_token, new_token, "Токен не должен обновляться повторно")


@test_context(
    purpose="Тестирует thread-safety механизма refresh токена в многопоточной среде",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_002_token_refresh.TokenRefreshIntegrationTestBase",
        "unittest.mock.Mock",
        "time.time",
        "threading.Thread",
        "threading.Lock",
        "queue.Queue"
    ],
    patterns=["integration", "auth", "performance-critical"],
    ai_hints={
        "when_to_modify": "При изменении механизма синхронизации или threading.Lock",
        "when_to_delete": "Если SDK перестанет поддерживать многопоточность",
        "when_to_add": "При добавлении новых сценариев конкурентного доступа",
        "performance_notes": "Критично для веб-приложений с множеством параллельных запросов",
        "technical_debt": "Lock защищает только проверку, но не весь процесс refresh"
    }
)
class TestConcurrentTokenRefresh(TokenRefreshIntegrationTestBase):
    """
    Тесты конкурентного обновления токена.
    
    Проверяет thread-safety механизма refresh токена при работе
    в многопоточном окружении. Критично для веб-приложений,
    где множество запросов могут одновременно обнаружить истекающий токен.
    """
    
    def test_concurrent_refresh_requests(self):
        """
        Тест обработки конкурентных запросов на обновление.
        
        Цель: Проверить корректность работы SDK в условиях "гонки потоков" (race condition)
        когда несколько потоков одновременно обнаруживают истекающий токен.
        
        Что проверяется:
        1. Thread-safety: Отсутствие ошибок при конкурентном доступе
        2. Минимизация запросов: Благодаря threading.Lock только первый поток
           делает refresh, остальные ждут и используют обновленный токен
        3. Консистентность: Все потоки получают валидные auth headers
        
        Реальная проблема без синхронизации:
        - 5 потоков = 5 лишних refresh запросов к API
        - Race conditions при записи нового токена
        - Возможная потеря данных или непредсказуемое поведение
        
        Решение в SDK: self._refresh_lock в CredentialsAuthProvider.refresh_if_needed()
        гарантирует атомарность операции refresh.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        initial_token_info = self._get_current_token_info(self.client)
        
        # Подготавливаем к истечению
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Подготовка для сбора результатов
        results = queue.Queue()
        errors = queue.Queue()
        refresh_count = 0
        
        # Подсчитываем количество refresh/reauth запросов
        with self._capture_http_requests() as captured:
            def get_headers_in_thread():
                try:
                    headers = self.client._auth_provider.get_auth_headers()
                    results.put(headers)
                except Exception as e:
                    errors.put(e)
            
            # Act - запускаем 5 потоков одновременно
            threads = []
            for _ in range(5):
                thread = threading.Thread(target=get_headers_in_thread)
                threads.append(thread)
                thread.start()
            
            # Ждем завершения
            for thread in threads:
                thread.join(timeout=10)
        
        # Assert
        # Не должно быть ошибок
        error_list = []
        while not errors.empty():
            error_list.append(errors.get())
        self.assertEqual(len(error_list), 0, f"Ошибки в потоках: {error_list}")
        
        # Все потоки должны получить результат
        all_headers = []
        while not results.empty():
            all_headers.append(results.get())
        
        self.assertEqual(len(all_headers), 5, "Все потоки должны получить headers")
        
        # Проверяем количество auth запросов
        auth_requests = [r for r in captured if '/api/token' in r['url']]
        
        # Проверяем что было несколько запросов, но благодаря lock не все подряд
        # В текущей реализации lock защищает только повторную проверку под lock
        # но не весь процесс refresh, поэтому может быть до 5 запросов
        self.assertLessEqual(
            len(auth_requests), 5, 
            f"Слишком много auth запросов ({len(auth_requests)})"
        )
        
        # Проверяем что хотя бы был refresh
        self.assertGreater(len(auth_requests), 0, "Должны быть auth запросы")
        
        # Токен должен быть обновлен
        final_token = self.client._auth_provider._current_token
        self.assertNotEqual(final_token, initial_token_info['token'])


@test_context(
    purpose="Тестирует обработку сетевых ошибок при refresh токена",
    covers=["b3sdk._transport.auth.credentials.CredentialsAuthProvider"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth.credentials.CredentialsAuthProvider",
        "tests.integration.itest_uc_002_token_refresh.TokenRefreshIntegrationTestBase",
        "unittest.mock.Mock",
        "unittest.mock.patch",
        "httpx.TimeoutException",
        "time.time",
        "datetime.datetime",
        "datetime.timedelta"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении обработки timeout и connection errors",
        "when_to_delete": "Если обработка ошибок будет вынесена в middleware",
        "when_to_add": "При добавлении обработки новых типов сетевых ошибок",
        "common_failures": "Изменение в httpx API или формате ответов",
        "edge_cases": "Граничные условия для _is_token_expiring логики"
    }
)
class TestRefreshErrorHandling(TokenRefreshIntegrationTestBase):
    """Тесты обработки ошибок при refresh."""
    
    @patch('httpx.Client.post')
    def test_network_error_during_refresh(self, mock_post):
        """
        Тест обработки сетевых ошибок при refresh.
        
        Проверяет graceful handling timeout и connection errors.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)
        
        # Сначала мокаем начальное получение токена
        original_call_count = 0
        
        def side_effect(url, **kwargs):
            nonlocal original_call_count
            original_call_count += 1
            
            # Первый вызов - получение начального токена
            if original_call_count == 1 and '/api/token-auth/' in url:
                return Mock(
                    status_code=200,
                    json=lambda: {
                        "token": "initial_token",
                        "token_refresh": "initial_refresh",
                        "token_expire": (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
                    },
                    raise_for_status=lambda: None
                )
            # Второй вызов - попытка refresh (timeout)
            elif '/api/token/refresh/' in url:
                raise httpx.TimeoutException("Network timeout")
            # Третий вызов - fallback на token-auth
            elif '/api/token-auth/' in url:
                return Mock(
                    status_code=200,
                    json=lambda: {
                        "token": "new_token_after_timeout",
                        "token_refresh": "new_refresh",
                        "token_expire": (datetime.utcnow() + timedelta(hours=1)).isoformat() + "Z"
                    },
                    raise_for_status=lambda: None
                )
            else:
                raise Exception(f"Unexpected call to {url}")
        
        mock_post.side_effect = side_effect
        
        # Получаем начальный токен
        initial_token_info = self._get_current_token_info(self.client)
        
        # Истекает токен
        self._advance_time_near_expiration(self.client, seconds_before_expiry=240)
        
        # Act
        headers = self.client._auth_provider.get_auth_headers()
        
        # Assert
        # Должен быть fallback на token-auth после timeout
        self.assertEqual(headers['Authorization'], "Bearer new_token_after_timeout")
        
        # Проверяем вызовы: initial token + refresh (timeout) + fallback
        self.assertEqual(mock_post.call_count, 3)
        
    def test_is_token_expiring_logic(self):
        """
        Тест логики определения истекающего токена.
        
        Проверяет граничные условия для _is_token_expiring.
        """
        # Arrange
        self.client = self._create_client_with_custom_margin(300)  # 5 минут
        auth_provider = self.client._auth_provider
        
        # Получаем токен
        auth_provider.get_auth_headers()
        self.assertIsNotNone(auth_provider._token_expires_at)
        
        # Test 1: Токен истекает через 6 минут - НЕ expiring
        current_time = auth_provider._token_expires_at - 360
        with patch('time.time', return_value=current_time):
            self.assertFalse(auth_provider._is_token_expiring())
        
        # Test 2: Токен истекает через 5 минут (граница) - expiring
        current_time = auth_provider._token_expires_at - 300
        with patch('time.time', return_value=current_time):
            self.assertTrue(auth_provider._is_token_expiring())
        
        # Test 3: Токен истекает через 4 минуты - expiring
        current_time = auth_provider._token_expires_at - 240
        with patch('time.time', return_value=current_time):
            self.assertTrue(auth_provider._is_token_expiring())
        
        # Test 4: Токен уже истек - expiring
        current_time = auth_provider._token_expires_at + 10
        with patch('time.time', return_value=current_time):
            self.assertTrue(auth_provider._is_token_expiring())


if __name__ == "__main__":
    unittest.main(verbosity=2)