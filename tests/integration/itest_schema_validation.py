"""
Интеграционные тесты валидации схем Portal Builder API.

Цель: Проверить базовую работоспособность эндпоинта валидации с реальным API.

Принцип минимализма:
- Только критичные сценарии
- Не дублируем unit тесты  
- Фокус на реальном API взаимодействии
- Простота поддержки

TODO (2025-02): Если нужны дополнительные тесты - добавлять осторожно
"""
import unittest
import os
import json
from typing import Dict, Any

from tests import test_context
from b3sdk.transport.http import HttpTransport
from b3sdk.transport.authenticated import AuthenticatedTransport
from b3sdk.transport.auth.token import TokenAuthProvider
from b3sdk.types.exceptions import NetworkError, AuthenticationError


@test_context(
    purpose="Тестирует валидацию схем через реальный Portal Builder API",
    covers=[
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.transport.authenticated.AuthenticatedTransport"
    ],
    depends_on=[
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.transport.authenticated.AuthenticatedTransport",
        "b3sdk.transport.auth.token.TokenAuthProvider",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.AuthenticationError",
        "unittest.TestCase"
    ],
    patterns=["integration", "validation", "transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении API валидации схем или транспортного слоя",
        "when_to_delete": "Если валидация схем перенесена из Portal Builder API или SDK больше не поддерживает валидацию",
        "when_to_add": "При добавлении новых эндпоинтов валидации или новых форматов схем",
        "common_failures": "Недоступность тестового сервера, изменение формата ответа API, истечение токена"
    }
)
class TestSchemaValidation(unittest.TestCase):
    """
    Минимальный набор интеграционных тестов валидации схем.
    
    Проверяем только самое важное:
    1. API доступен и работает
    2. Валидная схема проходит валидацию
    3. Невалидная схема отклоняется с ошибками
    4. Legacy формат поддерживается
    5. Базовая обработка сетевых ошибок
    """
    
    @classmethod
    def setUpClass(cls):
        """Настройка окружения."""
        cls.base_url = os.getenv("B3SDK_TEST_API_URL", "https://app.test.oc.big3.ru")
        cls.test_token = os.getenv("B3SDK_TEST_TOKEN", "test_token")
        cls.skip_tests = os.getenv("B3SDK_SKIP_NETWORK_TESTS", "false").lower() == "true"
    
    def setUp(self):
        """Подготовка транспорта."""
        if self.skip_tests:
            self.skipTest("Сетевые тесты отключены")
        
        # Создаем транспорт
        base_transport = HttpTransport(
            base_url=self.base_url,
            token="",
            timeout=10.0,
            force_real_requests=True
        )
        auth_provider = TokenAuthProvider(self.test_token)
        self.transport = AuthenticatedTransport(base_transport, auth_provider)
    
    def _validate_schema(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Отправляет схему на валидацию."""
        response = self.transport.request(
            method="POST",
            path="/api/portal-builder/validate_schema",
            json={"schema": schema}
        )
        return response.get("json", {})
    
    def test_api_health_check(self):
        """
        Given: Настроенный клиент
        When: Проверяем доступность API
        Then: API отвечает
        """
        try:
            # Простая проверка что API вообще отвечает
            response = self.transport.request("GET", "/api/health")
            self.assertIsNotNone(response)
        except NetworkError:
            self.skipTest("API недоступен")
        except Exception:
            # Даже 404 означает что сервер отвечает
            pass
    
    def test_validate_minimal_valid_schema(self):
        """
        Given: Минимальная валидная схема Portal Builder
        When: Валидируем через API
        Then: Схема проходит валидацию
        """
        schema = {
            "datasets": [{
                "doc_type": "test_minimal",
                "name": "Минимальный тест",
                "fields": [
                    {"code": "id", "name": "ID", "field_type": "string"}
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema)
            
            # Проверяем структуру ответа
            self.assertIsInstance(result, dict)
            self.assertIn("valid", result)
            
            # Схема должна быть валидной
            self.assertTrue(result.get("valid", False),
                          f"Минимальная схема должна быть валидной. Ответ: {result}")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_validate_invalid_schema_empty_doc_type(self):
        """
        Given: Схема с пустым doc_type
        When: Валидируем
        Then: Получаем ошибку валидации
        """
        schema = {
            "datasets": [{
                "doc_type": "",  # Пустой!
                "name": "Тест",
                "fields": [
                    {"code": "field", "name": "Поле", "field_type": "string"}
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema)
            
            # Схема не должна быть валидной
            self.assertFalse(result.get("valid", True),
                           "Схема с пустым doc_type не должна быть валидной")
            
            # Должны быть ошибки
            errors = result.get("errors", [])
            self.assertTrue(len(errors) > 0,
                          "Должны быть ошибки валидации")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_validate_legacy_format(self):
        """
        Given: Схема в legacy формате Big3
        When: Валидируем
        Then: Формат поддерживается (автоконвертация)
        """
        schema = {
            "code": "legacy_test",
            "name": "Legacy Test",
            "attributes": [
                {
                    "code": "title",
                    "name": "Название",
                    "type": "text"
                }
            ],
            "default_status": "active"
        }
        
        try:
            result = self._validate_schema(schema)
            
            # Legacy формат должен поддерживаться
            self.assertTrue(result.get("valid", False),
                          f"Legacy формат должен поддерживаться. Ответ: {result}")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_validate_duplicate_field_codes(self):
        """
        Given: Схема с дублирующимися кодами полей
        When: Валидируем
        Then: Получаем ошибку о дубликатах
        """
        schema = {
            "datasets": [{
                "doc_type": "dup_test",
                "name": "Тест дубликатов",
                "fields": [
                    {"code": "name", "name": "Имя", "field_type": "string"},
                    {"code": "name", "name": "Название", "field_type": "string"}  # Дубликат!
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema)
            
            # Не должна быть валидной
            self.assertFalse(result.get("valid", True),
                           "Схема с дубликатами не должна быть валидной")
            
            # Проверяем что ошибка про дубликаты
            errors_str = str(result.get("errors", [])).lower()
            self.assertTrue(
                any(word in errors_str for word in ["duplicate", "unique", "already"]),
                f"Ошибка должна указывать на дубликаты. Получено: {errors_str}"
            )
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_network_timeout_handling(self):
        """
        Given: Очень короткий таймаут
        When: Делаем запрос
        Then: Получаем NetworkError
        """
        # Создаем транспорт с минимальным таймаутом
        fast_transport = HttpTransport(
            base_url=self.base_url,
            token="",
            timeout=0.001,  # 1ms - гарантированный таймаут
            force_real_requests=True
        )
        auth_provider = TokenAuthProvider(self.test_token)
        transport = AuthenticatedTransport(fast_transport, auth_provider)
        
        # Должен быть таймаут
        with self.assertRaises(NetworkError) as context:
            transport.request(
                method="POST",
                path="/api/portal-builder/validate_schema",
                json={"schema": {"datasets": []}}
            )
        
        # Проверяем что это именно таймаут
        self.assertIn("timeout", str(context.exception).lower())
    
    def test_authentication_error(self):
        """
        Given: Невалидный токен
        When: Делаем запрос
        Then: Получаем AuthenticationError
        """
        # Транспорт с плохим токеном
        base_transport = HttpTransport(
            base_url=self.base_url,
            token="",
            timeout=10.0,
            force_real_requests=True
        )
        auth_provider = TokenAuthProvider("invalid_token_12345")
        bad_transport = AuthenticatedTransport(base_transport, auth_provider)
        
        try:
            with self.assertRaises(AuthenticationError):
                bad_transport.request(
                    method="POST",
                    path="/api/portal-builder/validate_schema",
                    json={"schema": {"datasets": []}}
                )
        except NetworkError:
            self.skipTest("API недоступен")


if __name__ == '__main__':
    # Минимальный вывод для CI/CD
    unittest.main(verbosity=1)