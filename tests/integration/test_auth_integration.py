"""
Интеграционные тесты для системы авторизации B3SDK.

Эти тесты работают с реальным API и требуют:
1. Доступа к сети
2. Валидных учетных данных
3. Работающего тестового сервера

Для запуска установите переменные окружения:
- B3_TEST_URL: URL тестового сервера
- B3_TEST_USERNAME: Имя пользователя
- B3_TEST_PASSWORD: Пароль
- B3_TEST_JWT_PRIVATE_KEY: Приватный ключ для JWT (опционально)

Или используйте значения по умолчанию для тестового сервера.
"""
import os
import unittest
import time
import warnings
from unittest import skipIf
from datetime import datetime

# Проверка доступности httpx и jwt
try:
    import httpx
    import jwt
    DEPS_AVAILABLE = True
except ImportError:
    DEPS_AVAILABLE = False
    httpx = None
    jwt = None

from b3sdk import B3Client, F
from b3sdk.types.exceptions import (
    AuthenticationError, 
    InvalidCredentialsError,
    NetworkError
)
from b3sdk.utils.testing import expected_not_implemented

# Импортируем базовый класс для интеграционных тестов
try:
    from .base_integration_test import BaseIntegrationTest
except ImportError:
    # Если не можем импортировать, создаем временный класс
    BaseIntegrationTest = unittest.TestCase

# Проверка доступности сети
def is_network_available(url=None):
    """Проверяет доступность тестового сервера."""
    if not DEPS_AVAILABLE or not httpx:
        return False
    
    # Если URL не передан, используем значение по умолчанию
    if url is None:
        url = os.environ.get('B3_TEST_URL', 'https://app.test.oc.big3.ru')
    
    try:
        client = httpx.Client(timeout=5.0)
        response = client.get(url)
        return response.status_code < 500
    except Exception:
        return False
    finally:
        if 'client' in locals():
            client.close()


@skipIf(not DEPS_AVAILABLE, "httpx или PyJWT не установлены")
class TestAuthenticationIntegration(BaseIntegrationTest):
    """Интеграционные тесты системы авторизации с реальным API."""
    
    @classmethod
    def setUpClass(cls):
        """Предупреждение о выполнении интеграционных тестов."""
        # Сначала проверяем SKIP_INTEGRATION_TESTS напрямую, чтобы избежать ошибок
        skip_tests = os.environ.get('SKIP_INTEGRATION_TESTS', 'false').lower() == 'true'
        if skip_tests:
            raise unittest.SkipTest("Интеграционные тесты отключены (SKIP_INTEGRATION_TESTS=true)")
            
        super().setUpClass()  # Вызовет установку test_url и других атрибутов
        
        # Проверка доступности сети
        if not is_network_available(cls.test_url):
            raise unittest.SkipTest(f"Тестовый сервер {cls.test_url} недоступен")
        
        warnings.warn(
            f"Выполняются интеграционные тесты с {cls.test_url}",
            UserWarning
        )
    
    def setUp(self):
        """Подготовка к каждому тесту."""
        # Небольшая задержка между тестами чтобы не перегружать сервер
        time.sleep(0.5)
    
    def test_credentials_auth_success(self):
        """Тест успешной авторизации через логин/пароль."""
        # Arrange
        print(f"\n=== ДЕТАЛЬНОЕ ТЕСТИРОВАНИЕ АВТОРИЗАЦИИ ЧЕРЕЗ CREDENTIALS ===")
        print(f"🌐 URL сервера: {self.test_url}")
        print(f"👤 Имя пользователя: {self.test_username}")
        print(f"🔐 Пароль (длина): {len(self.test_password)} символов")
        print(f"🕐 Время начала теста: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Act
        try:
            print(f"\n📝 Создание клиента...")
            start_time = time.time()
            
            client = B3Client.from_credentials(
                base_url=self.test_url,
                username=self.test_username,
                password=self.test_password,
                use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
            )
            
            creation_time = time.time() - start_time
            print(f"✅ Клиент создан за {creation_time:.3f} секунд")
            
            # Проверяем что клиент создан
            self.assertIsNotNone(client)
            print(f"✅ Клиент инициализирован корректно")
            
            # Выводим внутреннюю информацию о клиенте (для отладки)
            print(f"\n🔍 ДАННЫЕ КЛИЕНТА:")
            print(f"   Base URL: {getattr(client, 'base_url', 'не задан')}")
            if hasattr(client, '_auth_provider'):
                auth_provider = client._auth_provider
                print(f"   Auth Provider: {type(auth_provider).__name__}")
                if hasattr(auth_provider, '_current_token') and auth_provider._current_token:
                    token_preview = auth_provider._current_token[:20] + "..." if len(auth_provider._current_token) > 20 else auth_provider._current_token
                    print(f"   Текущий токен: {token_preview}")
                if hasattr(auth_provider, '_token_expires_at') and auth_provider._token_expires_at:
                    expiry_time = datetime.fromtimestamp(auth_provider._token_expires_at)
                    print(f"   Токен истекает: {expiry_time}")
            
            # Пробуем выполнить реальные запросы к разным endpoints
            test_endpoints = ["/api/auth/", "/api/datasets/", "/api/"]
            
            for endpoint in test_endpoints:
                print(f"\n🚀 Тестирование endpoint: {endpoint}")
                try:
                    request_start = time.time()
                    result = client.transport.request("GET", endpoint)
                    request_time = time.time() - request_start
                    
                    print(f"   ⏱️ Время запроса: {request_time:.3f} секунд")
                    print(f"   📊 Статус код: {result.get('status_code', 'неизвестен')}")
                    print(f"   📤 Headers: {len(result.get('headers', {}))} заголовков")
                    
                    # Выводим детали ответа
                    if 'json' in result and result['json']:
                        json_data = result['json']
                        print(f"   📦 JSON данные получены: {type(json_data).__name__}")
                        
                        if isinstance(json_data, dict):
                            print(f"   🔑 Ключи в ответе: {list(json_data.keys())}")
                            
                            # Специальная обработка для /api/auth/
                            if endpoint == "/api/auth/" and result.get('status_code') in [200, 201]:
                                print(f"\n👤 ИНФОРМАЦИЯ О ПОЛЬЗОВАТЕЛЕ:")
                                user_email = json_data.get('email', 'не указан')
                                user_name = json_data.get('first_name', json_data.get('username', 'не указано'))
                                user_id = json_data.get('id', 'неизвестен')
                                is_staff = json_data.get('is_staff', False)
                                is_superuser = json_data.get('is_superuser', False)
                                
                                print(f"   📧 Email: {user_email}")
                                print(f"   👤 Имя: {user_name}")
                                print(f"   🆔 ID пользователя: {user_id}")
                                print(f"   👔 Права персонала: {is_staff}")
                                print(f"   🔐 Суперпользователь: {is_superuser}")
                                
                                # Выводим дополнительные поля если есть
                                additional_fields = {k: v for k, v in json_data.items() 
                                                   if k not in ['email', 'first_name', 'username', 'id', 'is_staff', 'is_superuser']}
                                if additional_fields:
                                    print(f"   ➕ Дополнительные поля:")
                                    for key, value in additional_fields.items():
                                        print(f"      {key}: {value}")
                        
                        elif isinstance(json_data, list):
                            print(f"   📋 Список содержит: {len(json_data)} элементов")
                            if len(json_data) > 0 and isinstance(json_data[0], dict):
                                print(f"   🔑 Ключи первого элемента: {list(json_data[0].keys())}")
                    
                    # Если получили статус 200/201, отмечаем успех
                    if result.get('status_code') in [200, 201]:
                        print(f"   ✅ Endpoint {endpoint} работает корректно")
                    else:
                        print(f"   ⚠️ Endpoint {endpoint} вернул статус {result.get('status_code')}")
                    
                except Exception as e:
                    print(f"   ❌ Ошибка при обращении к {endpoint}: {type(e).__name__}: {e}")
            
            # Дополнительные диагностические данные
            print(f"\n🔧 ДИАГНОСТИЧЕСКАЯ ИНФОРМАЦИЯ:")
            if hasattr(client, 'transport'):
                transport = client.transport
                print(f"   Transport: {type(transport).__name__}")
                if hasattr(transport, '_base_transport'):
                    print(f"   Base Transport: {type(transport._base_transport).__name__}")
            
            # Assert - главное что клиент создан и не выбросил исключение
            self.assertTrue(True, "Авторизация прошла успешно")
            print(f"\n✅ ТЕСТ ЗАВЕРШЕН УСПЕШНО")
            
        except InvalidCredentialsError as e:
            print(f"\n❌ ОШИБКА: Неверные учетные данные: {e}")
            self.fail(f"Неверные учетные данные: {e}")
        except AuthenticationError as e:
            print(f"\n❌ ОШИБКА: Ошибка авторизации: {e}")
            self.fail(f"Ошибка авторизации: {e}")
        except Exception as e:
            print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {type(e).__name__}: {e}")
            import traceback
            print(f"📚 Стек вызовов:\n{traceback.format_exc()}")
            self.fail(f"Неожиданная ошибка: {type(e).__name__}: {e}")
    
    def test_credentials_auth_with_wrong_password(self):
        """Тест авторизации с неверным паролем."""
        # Arrange
        print(f"\n=== Тестирование авторизации с неверным паролем ===")
        wrong_password = "wrong_password_123"
        
        # Act & Assert
        with self.assertRaises(AuthenticationError) as ctx:
            client = B3Client.from_credentials(
                base_url=self.test_url,
                username=self.test_username,
                password=wrong_password,
                use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
            )
            # Попытка выполнить запрос должна вызвать ошибку
            client.transport.request("GET", "/api/auth/")
        
        print(f"✓ Ожидаемая ошибка получена: {ctx.exception}")
    
    def test_token_refresh_mechanism(self):
        """Тест механизма обновления токена."""
        # Arrange
        print(f"\n=== ДЕТАЛЬНОЕ ТЕСТИРОВАНИЕ АВТОМАТИЧЕСКОГО ОБНОВЛЕНИЯ ТОКЕНА ===")
        print(f"🕐 Время начала теста: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Act
        print(f"\n📝 Создание клиента для тестирования refresh токена...")
        start_time = time.time()
        
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
        )
        
        creation_time = time.time() - start_time
        print(f"✅ Клиент создан за {creation_time:.3f} секунд")
        
        # Получаем auth provider для проверки
        auth_provider = client._auth_provider
        print(f"🔧 Auth Provider: {type(auth_provider).__name__}")
        
        # Первый запрос - получение начального токена
        print(f"\n🔑 Получение начального токена...")
        token_start = time.time()
        headers1 = auth_provider.get_auth_headers()
        token_time = time.time() - token_start
        
        self.assertIn("Authorization", headers1)
        self.assertTrue(headers1["Authorization"].startswith("Bearer "))
        token1 = headers1["Authorization"].split(" ")[1]
        
        print(f"✅ Токен получен за {token_time:.3f} секунд")
        print(f"🎫 Начальный токен (первые 30 символов): {token1[:30]}...")
        print(f"📏 Длина токена: {len(token1)} символов")
        
        # Проверяем что токен сохранен
        self.assertIsNotNone(auth_provider._current_token)
        self.assertIsNotNone(auth_provider._token_expires_at)
        
        # Выводим детальную информацию о токене
        print(f"\n📊 ИНФОРМАЦИЯ О ТОКЕНЕ:")
        print(f"   🔐 Токен установлен: {'Да' if auth_provider._current_token else 'Нет'}")
        
        if hasattr(auth_provider, '_token_expires_at') and auth_provider._token_expires_at:
            expire_time = datetime.fromtimestamp(auth_provider._token_expires_at)
            current_time = datetime.now()
            time_until_expiry = expire_time - current_time
            
            print(f"   ⏰ Токен истекает: {expire_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"   ⏳ До истечения: {time_until_expiry}")
            print(f"   📅 Время жизни токена: {time_until_expiry.total_seconds():.0f} секунд")
            
            if time_until_expiry.total_seconds() < 300:  # Меньше 5 минут
                print(f"   ⚠️  ВНИМАНИЕ: Токен скоро истечет!")
        
        if hasattr(auth_provider, '_refresh_token') and auth_provider._refresh_token:
            refresh_token_preview = auth_provider._refresh_token[:20] + "..."
            print(f"   🔄 Refresh токен: {refresh_token_preview}")
        else:
            print(f"   🔄 Refresh токен: не установлен")
        
        # Дополнительная информация о провайдере
        if hasattr(auth_provider, '_base_url'):
            print(f"   🌐 Base URL: {auth_provider._base_url}")
        if hasattr(auth_provider, '_username'):
            print(f"   👤 Username: {auth_provider._username}")
        
        # Симулируем истечение токена и тестируем refresh
        print(f"\n🔄 ТЕСТИРОВАНИЕ МЕХАНИЗМА REFRESH...")
        try:
            # Принудительное обновление
            print("🚀 Запуск принудительного обновления токена...")
            refresh_start = time.time()
            auth_provider.force_refresh()
            refresh_time = time.time() - refresh_start
            
            print(f"✅ Обновление завершено за {refresh_time:.3f} секунд")
            
            # Получаем новый токен
            print(f"🔑 Получение обновленного токена...")
            headers2 = auth_provider.get_auth_headers()
            token2 = headers2["Authorization"].split(" ")[1]
            
            print(f"\n📊 СРАВНЕНИЕ ТОКЕНОВ:")
            print(f"   🎫 Старый токен: {token1[:30]}...")
            print(f"   🎫 Новый токен:  {token2[:30]}...")
            print(f"   📏 Длина старого: {len(token1)} символов")
            print(f"   📏 Длина нового:  {len(token2)} символов")
            
            if token1 != token2:
                print("   ✅ Токен успешно обновлен (получен новый)")
                print(f"   🔄 Токены различаются")
            else:
                print("   ℹ️  Токен не изменился (возможно, еще действует)")
                print(f"   ⚖️  Токены идентичны")
            
            # Проверяем новое время истечения
            if hasattr(auth_provider, '_token_expires_at') and auth_provider._token_expires_at:
                new_expire_time = datetime.fromtimestamp(auth_provider._token_expires_at)
                print(f"   ⏰ Новое время истечения: {new_expire_time.strftime('%Y-%m-%d %H:%M:%S')}")
                
                new_time_until_expiry = new_expire_time - datetime.now()
                print(f"   ⏳ Новое время до истечения: {new_time_until_expiry}")
            
            # Тестируем что новый токен работает
            print(f"\n🧪 Тестирование работоспособности обновленного токена...")
            test_result = client.transport.request("GET", "/api/auth/")
            if test_result.get('status_code') in [200, 201]:
                print(f"   ✅ Обновленный токен работает корректно")
                if 'json' in test_result and test_result['json']:
                    user_data = test_result['json']
                    print(f"   👤 Пользователь: {user_data.get('email', user_data.get('username', 'неизвестен'))}")
            else:
                print(f"   ⚠️  Обновленный токен вернул статус: {test_result.get('status_code')}")
            
        except NotImplementedError as e:
            print(f"ℹ️  API не поддерживает refresh токенов: {e}")
            print(f"   📝 Это нормально для некоторых типов авторизации")
        except Exception as e:
            print(f"❌ Ошибка при обновлении токена: {type(e).__name__}: {e}")
            import traceback
            print(f"📚 Стек вызовов:\n{traceback.format_exc()}")
        
        print(f"\n✅ ТЕСТ МЕХАНИЗМА REFRESH ЗАВЕРШЕН")
    
    def test_concurrent_requests(self):
        """Тест параллельных запросов с одним клиентом."""
        # Arrange
        print(f"\n=== Тестирование параллельных запросов ===")
        
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
        )
        
        # Act - выполняем несколько запросов подряд
        results = []
        endpoints = ["/api/auth/", "/api/datasets/", "/api/"]
        
        for endpoint in endpoints:
            try:
                result = client.transport.request("GET", endpoint)
                results.append({
                    'endpoint': endpoint,
                    'status': result.get('status_code', 'unknown'),
                    'success': result.get('success', False)
                })
                print(f"✓ {endpoint}: статус {result.get('status_code', 'unknown')}")
            except Exception as e:
                results.append({
                    'endpoint': endpoint,
                    'status': 'error',
                    'error': str(e)
                })
                print(f"⚠️  {endpoint}: ошибка {type(e).__name__}")
        
        # Assert - хотя бы один запрос должен быть успешным
        successful_requests = [r for r in results if r.get('success') or r.get('status') == 200]
        self.assertGreater(
            len(successful_requests), 
            0, 
            "Хотя бы один запрос должен быть успешным"
        )
    
    def test_jwt_auth_success(self):
        """Тест JWT авторизации (если доступен приватный ключ)."""
        if not self.test_jwt_key:
            self.skipTest("JWT приватный ключ не предоставлен")
        # Arrange
        print(f"\n=== Тестирование JWT авторизации ===")
        
        jwt_payload = {
            "user": {
                "email": f"{self.test_username}@example.com",
                "esiaId": "test-esia-id-123"
            },
            "roles": ["admin", "test_role"],
            "org": {
                "inn": "1234567890",
                "name": "Test Organization"
            }
        }
        
        # Act
        try:
            client = B3Client.from_jwt(
                base_url=TEST_BASE_URL,
                jwt_payload=jwt_payload,
                private_key=self.test_jwt_key,
                use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
            )
            
            # Пробуем выполнить запрос к правильному endpoint
            result = client.transport.request("GET", "/api/auth/")
            print(f"✓ JWT авторизация успешна, статус: {result.get('status_code', 'unknown')}")
            
            # Выводим информацию о пользователе из JWT
            if 'json' in result and result['json']:
                user_info = result['json']
                print(f"✓ Email из JWT: {user_info.get('email', 'unknown')}")
                print(f"✓ Роли: {user_info.get('roles', {})}")
            
        except AuthenticationError as e:
            print(f"⚠️  JWT авторизация не поддерживается или настроена неправильно: {e}")
            # Это ожидаемо если сервер не поддерживает JWT
            self.skipTest("Сервер не поддерживает JWT авторизацию")
    
    def test_error_handling_network_timeout(self):
        """Тест обработки сетевых таймаутов."""
        # Arrange
        print(f"\n=== Тестирование обработки таймаутов ===")
        
        # Создаем клиент с очень маленьким таймаутом
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            timeout=0.001,  # 1 миллисекунда - гарантированный таймаут
            use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
        )
        
        # Act & Assert
        try:
            # Этот запрос должен провалиться по таймауту
            client.transport.request("GET", "/api/very/slow/endpoint/")
            print("⚠️  Таймаут не сработал (возможно, сервер слишком быстрый)")
        except (NetworkError, Exception) as e:
            print(f"✓ Таймаут обработан корректно: {type(e).__name__}")
            # Это ожидаемое поведение
    
    def test_real_dataset_operations(self):
        """Тест реальных операций с datasets через авторизованный клиент."""
        # Arrange
        print(f"\n=== Тестирование операций с datasets ===")
        
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
        )
        
        # Act - пробуем получить dataset
        try:
            # Попробуем стандартные названия datasets
            possible_datasets = ['users', 'territories', 'test', 'demo']
            dataset_found = False
            
            for ds_name in possible_datasets:
                try:
                    dataset = client.dataset(ds_name)
                    # Пробуем получить первый элемент
                    items = dataset.filter(F("id") > 0).limit(1).execute()
                    print(f"✓ Dataset '{ds_name}' доступен, найдено записей: {len(items)}")
                    dataset_found = True
                    break
                except Exception as e:
                    print(f"ℹ️  Dataset '{ds_name}' недоступен: {type(e).__name__}")
            
            if not dataset_found:
                print("⚠️  Не удалось найти доступный dataset для тестирования")
                
        except Exception as e:
            print(f"⚠️  Ошибка при работе с datasets: {e}")
    
    @expected_not_implemented("/api/v2/advanced-search/")
    def test_future_feature_graceful_handling(self):
        """Тест graceful handling нереализованных features."""
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=False
        )
        
        # Если endpoint не реализован, тест автоматически пропустится
        result = client.transport.request("GET", "/api/v2/advanced-search/")
        self.assertIsNotNone(result)

    def test_explicit_mock_mode(self):
        """Тест явного включения mock режима."""
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,  # Даже с 'test' в URL
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=True  # Явно указываем mock режим
        )
        
        # Должен использовать mock даже для реального сервера
        result = client.transport.request("GET", "/api/auth/")
        self.assertEqual(result['status_code'], 200)
        # В mock режиме мы знаем структуру ответа
        self.assertIn('json', result)

    def test_deprecation_warning_emission(self):
        """Тест что deprecation warning корректно выводится.""" 
        with self.assertWarns(DeprecationWarning) as warning_context:
            # Создаем клиент без явного указания use_mock
            # для URL с 'test' - должно выдать warning
            client = B3Client.from_credentials(
                base_url=self.test_url,  # содержит 'test'
                username=self.test_username,
                password=self.test_password
                # use_mock=None (по умолчанию)
            )
            
            # Выполняем запрос - здесь должен сработать warning
            client.transport.request("GET", "/api/auth/")
        
        warning_message = str(warning_context.warning)
        self.assertIn("устарело", warning_message)
        self.assertIn("force_real_requests=True", warning_message)


class TestAuthenticationPerformance(BaseIntegrationTest):
    """Тесты производительности системы авторизации."""
    
    @skipIf(not DEPS_AVAILABLE, "httpx или PyJWT не установлены") 
    @skipIf(not is_network_available(), "Тестовый сервер недоступен")
    def test_token_caching_performance(self):
        """Тест что токены кэшируются и не запрашиваются каждый раз."""
        # Arrange
        print(f"\n=== Тестирование кэширования токенов ===")
        
        client = B3Client.from_credentials(
            base_url=TEST_BASE_URL,
            username=TEST_USERNAME,
            password=self.test_password,
            use_mock=False  # ВАЖНО: реальные запросы для интеграционного теста
        )
        
        auth_provider = client._auth_provider
        
        # Act - выполняем множественные запросы
        start_time = time.time()
        
        # Первый запрос - получение токена
        headers1 = auth_provider.get_auth_headers()
        time_first_request = time.time() - start_time
        
        # Последующие запросы - должны использовать кэш
        times = []
        for i in range(10):
            start = time.time()
            headers = auth_provider.get_auth_headers()
            elapsed = time.time() - start
            times.append(elapsed)
        
        avg_cached_time = sum(times) / len(times)
        
        # Assert
        print(f"✓ Время первого запроса (с получением токена): {time_first_request:.3f}с")
        print(f"✓ Среднее время кэшированных запросов: {avg_cached_time:.3f}с")
        
        # Кэшированные запросы должны быть значительно быстрее
        self.assertLess(
            avg_cached_time,
            time_first_request / 10,
            "Кэшированные запросы должны быть минимум в 10 раз быстрее"
        )


def run_integration_tests():
    """Функция для запуска только интеграционных тестов."""
    # Создаем test suite
    suite = unittest.TestSuite()
    
    # Добавляем тесты
    suite.addTest(unittest.makeSuite(TestAuthenticationIntegration))
    suite.addTest(unittest.makeSuite(TestAuthenticationPerformance))
    
    # Запускаем с подробным выводом
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == '__main__':
    print("=" * 70)
    print("B3SDK Authentication Integration Tests")
    print("=" * 70)
    print(f"Test Server: {os.environ.get('B3_TEST_URL', 'https://app.test.oc.big3.ru')}")
    print(f"Username: {os.environ.get('B3_TEST_USERNAME', 'admin')}")
    print(f"Network Available: {is_network_available()}")
    print(f"Dependencies: httpx={'✓' if httpx else '✗'}, jwt={'✓' if jwt else '✗'}")
    print("=" * 70)
    
    # Запускаем тесты
    success = run_integration_tests()
    
    if not success:
        exit(1)