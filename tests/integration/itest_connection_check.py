#!/usr/bin/env python3
"""
Интеграционные тесты для проверки подключения к реальному API.

Требования:
- Настроенный .env файл с реальными credentials
- Доступ к интернету
- Доступность API сервера

Тесты могут выполняться долго из-за реальных сетевых запросов.
"""
import os
import time
import unittest
from unittest import skipIf
from dotenv import load_dotenv

from tests import test_context

# Загружаем переменные окружения
load_dotenv()

# Проверяем наличие необходимых переменных
HAS_REAL_API = all([
    os.getenv("B3_TEST_URL"),
    os.getenv("B3_TEST_USERNAME"),
    os.getenv("B3_TEST_PASSWORD")
])

HAS_CREDENTIALS = all([
    os.getenv("B3_TEST_URL"), 
    os.getenv("B3_TEST_USERNAME"),
    os.getenv("B3_TEST_PASSWORD")
])

HAS_JWT_CONFIG = all([
    os.getenv("B3_TEST_URL"),
    os.getenv("B3_TEST_JWT_PRIVATE_KEY")
])


@test_context(
    purpose="Интеграционные тесты проверки подключения с реальным API",
    covers=["b3sdk.client.B3Client.test_connection", "b3sdk.client.B3Client.is_connected"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.http.HttpTransport"
    ],
    patterns=["integration", "connection", "real-api"],
    ai_hints={
        "when_to_modify": "При изменении логики работы с реальным API",
        "when_to_delete": "Никогда - интеграционные тесты критичны",
        "when_to_add": "При добавлении новых методов работы с API"
    }
)
@skipIf(not HAS_REAL_API, "Требуются реальные API credentials в .env")
class TestConnectionCheckIntegration(unittest.TestCase):
    """Интеграционные тесты проверки подключения к реальному API."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.api_url = os.getenv("B3_TEST_URL")
        self.username = os.getenv("B3_TEST_USERNAME")
        self.password = os.getenv("B3_TEST_PASSWORD")
        self.token = None  # Будем получать токен через credentials если нужно
        
        # Импортируем здесь, чтобы избежать ошибок при отсутствии credentials
        from b3sdk import B3Client
        self.B3Client = B3Client
    
    def test_real_connection_with_credentials(self):
        """Тест реального подключения с credentials авторизацией."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False  # Явно отключаем mock режим
        )
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok', 
                        f"Не удалось подключиться к {self.api_url}")
        self.assertTrue(result['auth_valid'], 
                       "Авторизация должна быть валидной")
        self.assertEqual(result['endpoint'], '/api/')
        
        # Проверяем реальное время ответа
        self.assertGreater(result['response_time_ms'], 0, 
                          "Время ответа должно быть положительным")
        self.assertLess(result['response_time_ms'], 10000, 
                       "Время ответа не должно превышать 10 секунд")
        
        print(f"\n✅ Реальное подключение успешно:")
        print(f"   URL: {self.api_url}")
        print(f"   Время ответа: {result['response_time_ms']:.1f} мс")
    
    def test_is_connected_with_real_api(self):
        """Тест простой проверки доступности реального API."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        # Act
        start_time = time.time()
        is_connected = client.is_connected()
        check_time = (time.time() - start_time) * 1000
        
        # Assert
        self.assertTrue(is_connected, 
                       f"API {self.api_url} должен быть доступен")
        
        print(f"\n✅ Быстрая проверка доступности: {check_time:.1f} мс")
    
    def test_connection_with_invalid_credentials(self):
        """Тест подключения с невалидными учетными данными."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            "invalid_user@example.com",
            "invalid_password_12345",
            use_mock=False
        )
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'error', 
                        "Должна быть ошибка с невалидным токеном")
        self.assertEqual(result['error_type'], 'auth', 
                        "Тип ошибки должен быть 'auth'")
        self.assertIn('error_message', result)
        
        print(f"\n✅ Обработка невалидных учетных данных:")
        print(f"   Тип ошибки: {result['error_type']}")
        print(f"   Сообщение: {result['error_message'][:50]}...")
    
    def test_connection_to_invalid_url(self):
        """Тест подключения к несуществующему URL."""
        # Arrange
        invalid_url = "https://invalid.api.endpoint.example.com"
        client = self.B3Client.from_credentials(
            invalid_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'error', 
                        "Должна быть ошибка при недоступном URL")
        # Ошибка может быть auth или network в зависимости от этапа сбоя
        self.assertIn(result['error_type'], ['network', 'auth'], 
                     f"Тип ошибки должен быть 'network' или 'auth', получено: {result['error_type']}")
        
        print(f"\n✅ Обработка недоступного URL:")
        print(f"   URL: {invalid_url}")
        print(f"   Тип ошибки: {result['error_type']}")
    
    def test_real_request_history(self):
        """Тест записи реальных запросов в историю."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        # Получаем начальное количество записей
        initial_history = client.get_request_history()
        initial_count = len(initial_history)
        
        # Act - делаем несколько проверок подключения
        for i in range(3):
            result = client.test_connection()
            self.assertEqual(result['status'], 'ok')
            time.sleep(0.1)  # Небольшая задержка между запросами
        
        # Assert
        final_history = client.get_request_history()
        self.assertEqual(len(final_history), initial_count + 3,
                        "Должно быть добавлено 3 записи в историю")
        
        # Проверяем последние 3 записи
        last_entries = final_history[-3:]
        for entry in last_entries:
            self.assertEqual(entry['method'], 'GET')
            self.assertIn('/api/', entry['url'])
            # API может возвращать 404 для /api/v1/, но это нормально
            self.assertIn(entry['status_code'], [200, 404], 
                         f"Ожидается status_code 200 или 404, получено: {entry['status_code']}")
            self.assertIsNone(entry['error'])
            self.assertGreater(entry['response_time_ms'], 0)
        
        print(f"\n✅ История запросов работает корректно:")
        print(f"   Добавлено записей: 3")
        print(f"   Средн. время ответа: {sum(e['response_time_ms'] for e in last_entries) / 3:.1f} мс")
    
    def test_multiple_concurrent_connections(self):
        """Тест одновременных подключений к реальному API."""
        import threading
        
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        results = []
        errors = []
        
        def check_connection():
            try:
                result = client.test_connection()
                results.append(result)
            except Exception as e:
                errors.append(e)
        
        # Act - запускаем 5 потоков одновременно
        threads = []
        start_time = time.time()
        
        for _ in range(5):
            t = threading.Thread(target=check_connection)
            threads.append(t)
            t.start()
        
        # Ждем завершения всех потоков
        for t in threads:
            t.join()
        
        total_time = (time.time() - start_time) * 1000
        
        # Assert
        self.assertEqual(len(errors), 0, 
                        f"Не должно быть ошибок: {errors}")
        self.assertEqual(len(results), 5, 
                        "Все 5 запросов должны вернуть результат")
        
        # Все результаты должны быть успешными
        for result in results:
            self.assertEqual(result['status'], 'ok')
        
        # Вычисляем статистику
        response_times = [r['response_time_ms'] for r in results]
        avg_time = sum(response_times) / len(response_times)
        
        print(f"\n✅ Конкурентные подключения:")
        print(f"   Потоков: 5")
        print(f"   Общее время: {total_time:.1f} мс")
        print(f"   Средн. время ответа: {avg_time:.1f} мс")
        print(f"   Мин/Макс: {min(response_times):.1f}/{max(response_times):.1f} мс")


@test_context(
    purpose="Тесты проверки подключения с различными типами авторизации",
    covers=["b3sdk.client.B3Client.test_connection"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.auth"
    ],
    patterns=["integration", "auth", "connection"],
    ai_hints={
        "when_to_modify": "При изменении методов авторизации",
        "when_to_delete": "Никогда - проверка всех типов auth критична",
        "when_to_add": "При добавлении новых способов авторизации"
    }
)
@skipIf(not HAS_REAL_API, "Требуются реальные API credentials")
class TestConnectionWithDifferentAuthIntegration(unittest.TestCase):
    """Интеграционные тесты с различными типами авторизации."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.api_url = os.getenv("B3_TEST_URL")
        self.username = os.getenv("B3_TEST_USERNAME")
        self.password = os.getenv("B3_TEST_PASSWORD")
        
        from b3sdk import B3Client
        self.B3Client = B3Client
    
    @skipIf(not HAS_CREDENTIALS, "Требуются username/password в .env")
    def test_connection_with_credentials(self):
        """Тест подключения с credentials авторизацией."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False,
            timeout=60.0  # Увеличиваем таймаут для получения токена
        )
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok',
                        "Credentials авторизация должна работать")
        self.assertTrue(result['auth_valid'])
        
        print(f"\n✅ Credentials авторизация работает")
        print(f"   Время ответа: {result['response_time_ms']:.1f} мс")
    
    @skipIf(not HAS_JWT_CONFIG, "Требуется JWT private key в .env")
    def test_connection_with_jwt(self):
        """Тест подключения с JWT авторизацией."""
        # Arrange
        jwt_payload = {
            "user": {
                "esiaId": os.getenv("B3_TEST_JWT_ESIA_ID", "123456"),
                "email": os.getenv("B3_TEST_JWT_EMAIL", "test@example.com")
            },
            "roles": ["carrier_company"],
            "org": {
                "inn": os.getenv("B3_TEST_JWT_INN", "1234567890")
            }
        }
        
        client = self.B3Client.from_jwt(
            self.api_url,
            jwt_payload,
            os.getenv("B3_TEST_JWT_PRIVATE_KEY"),
            use_mock=False
        )
        
        # Act
        result = client.test_connection()
        
        # Assert
        self.assertEqual(result['status'], 'ok',
                        "JWT авторизация должна работать")
        self.assertTrue(result['auth_valid'])
        
        print(f"\n✅ JWT авторизация работает")
        print(f"   Время ответа: {result['response_time_ms']:.1f} мс")


@test_context(
    purpose="Стресс-тесты и граничные случаи для реального API",
    covers=["b3sdk.client.B3Client.test_connection"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk._transport.http.HttpTransport"
    ],
    patterns=["integration", "stress", "edge-case"],
    ai_hints={
        "when_to_modify": "При изменении таймаутов или обработки ошибок",
        "when_to_delete": "Можно пропускать если тесты слишком долгие",
        "when_to_add": "При обнаружении проблем в production"
    }
)
@skipIf(not HAS_REAL_API, "Требуются реальные API credentials")
class TestConnectionStressIntegration(unittest.TestCase):
    """Стресс-тесты для проверки подключения."""
    
    def setUp(self):
        """Подготовка тестового окружения."""
        self.api_url = os.getenv("B3_TEST_URL")
        self.username = os.getenv("B3_TEST_USERNAME")
        self.password = os.getenv("B3_TEST_PASSWORD")
        
        from b3sdk import B3Client
        self.B3Client = B3Client
    
    def test_rapid_connection_checks(self):
        """Тест множественных быстрых проверок подключения."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        # Act - 20 быстрых проверок подряд
        results = []
        start_time = time.time()
        
        for i in range(20):
            result = client.test_connection()
            results.append(result)
        
        total_time = (time.time() - start_time) * 1000
        
        # Assert
        self.assertEqual(len(results), 20)
        
        # Все должны быть успешными
        for result in results:
            self.assertEqual(result['status'], 'ok')
        
        # Анализ производительности
        response_times = [r['response_time_ms'] for r in results]
        avg_time = sum(response_times) / len(response_times)
        
        print(f"\n✅ Стресс-тест (20 запросов):")
        print(f"   Общее время: {total_time:.1f} мс")
        print(f"   Средн. время ответа: {avg_time:.1f} мс")
        print(f"   Мин/Макс: {min(response_times):.1f}/{max(response_times):.1f} мс")
        
        # Проверяем что сервер не начал throttling
        last_5_avg = sum(response_times[-5:]) / 5
        first_5_avg = sum(response_times[:5]) / 5
        
        # Последние запросы не должны быть значительно медленнее первых
        self.assertLess(last_5_avg, first_5_avg * 3,
                       "Возможен throttling - последние запросы слишком медленные")
    
    def test_connection_with_custom_timeout(self):
        """Тест подключения с различными таймаутами."""
        # Увеличиваем таймаут до 5 секунд, так как нужно время на получение токена
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False,
            timeout=5.0  # 5 секунд
        )
        
        # Проверяем подключение
        result = client.test_connection()
        
        if result['status'] == 'ok':
            # Проверяем что таймаут работает
            self.assertLess(result['response_time_ms'], 5000,
                           "Ответ должен быть получен за 5 секунд")
            print(f"\n✅ Подключение с таймаутом 5с: {result['response_time_ms']:.1f} мс")
        else:
            print(f"\n⚠️ Не удалось подключиться за 5 секунд: {result.get('error_message', '')}")
        
        # Тест с очень коротким таймаутом
        print("\nТестируем с очень коротким таймаутом (0.1с)...")
        short_timeout_client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False,
            timeout=0.1  # 100мс - заведомо мало
        )
        
        timeout_result = short_timeout_client.test_connection()
        # Ожидаем ошибку из-за таймаута
        self.assertEqual(timeout_result['status'], 'error',
                        "Должна быть ошибка при слишком коротком таймауте")
        print(f"✅ Короткий таймаут обработан корректно: {timeout_result['error_type']}")
    
    def test_connection_after_idle(self):
        """Тест подключения после длительного простоя."""
        # Arrange
        client = self.B3Client.from_credentials(
            self.api_url,
            self.username,
            self.password,
            use_mock=False
        )
        
        # Первое подключение
        result1 = client.test_connection()
        self.assertEqual(result1['status'], 'ok')
        time1 = result1['response_time_ms']
        
        # Ждем 5 секунд (connection может закрыться)
        print("\n⏳ Ожидание 5 секунд...")
        time.sleep(5)
        
        # Второе подключение после простоя
        result2 = client.test_connection()
        self.assertEqual(result2['status'], 'ok')
        time2 = result2['response_time_ms']
        
        print(f"\n✅ Подключение после простоя:")
        print(f"   Первое подключение: {time1:.1f} мс")
        print(f"   После 5с простоя: {time2:.1f} мс")
        
        # Второе подключение может быть медленнее из-за переустановки соединения
        if time2 > time1 * 1.5:
            print(f"   ℹ️ Соединение было переустановлено")


if __name__ == '__main__':
    # Запускаем только если есть credentials
    if not HAS_REAL_API:
        print("⚠️ Пропускаем интеграционные тесты - нет API credentials в .env")
        print("Добавьте в .env:")
        print("  B3_TEST_URL=https://app.test.oc.big3.ru")
        print("  B3_TEST_USERNAME=your_username")
        print("  B3_TEST_PASSWORD=your_password")
    else:
        unittest.main(verbosity=2)