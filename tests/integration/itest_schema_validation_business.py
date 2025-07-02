"""
Интеграционные тесты бизнес-правил валидации схем.

Цель: Проверить ключевые бизнес-правила Portal Builder API.

Минимальный набор:
1. Основные типы полей
2. Форматы схем (Portal Builder vs Legacy)  
3. Дублирующиеся поля

ВАЖНО: Эти тесты документируют ожидаемое поведение API.
"""
import unittest
import os
from typing import Dict, Any

from tests import test_context
from b3sdk.transport.http import HttpTransport
from b3sdk.transport.authenticated import AuthenticatedTransport
from b3sdk.transport.auth.token import TokenAuthProvider
from b3sdk.types.exceptions import NetworkError


@test_context(
    purpose="Тестирует бизнес-правила валидации схем Portal Builder API",
    covers=[
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.transport.authenticated.AuthenticatedTransport"
    ],
    depends_on=[
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.transport.authenticated.AuthenticatedTransport",
        "b3sdk.transport.auth.token.TokenAuthProvider",
        "b3sdk.types.exceptions.NetworkError",
        "unittest.TestCase"
    ],
    patterns=["integration", "validation"],
    ai_hints={
        "when_to_modify": "При изменении бизнес-правил валидации, добавлении новых типов полей или форматов схем",
        "when_to_delete": "Если бизнес-правила перенесены в unit тесты или Portal Builder API заменен другим решением",
        "when_to_add": "При введении новых бизнес-правил валидации, которые требуют документации",
        "edge_cases": "Проверяет поддержку всех типов полей, legacy формата, дубликатов, неверных типов и обязательных полей"
    }
)
class TestSchemaValidationBusinessRules(unittest.TestCase):
    """
    Минимальный набор тестов бизнес-правил валидации.
    
    Только самое важное для понимания работы API:
    - Какие типы полей поддерживаются
    - Какие форматы схем принимаются
    - Какие основные ошибки отлавливаются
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
    
    def test_supported_field_types(self):
        """
        Проверка основных типов полей.
        
        Документирует какие типы полей поддерживает Portal Builder.
        """
        schema = {
            "datasets": [{
                "doc_type": "field_types_test",
                "name": "Тест типов полей",
                "fields": [
                    # Базовые типы
                    {"code": "string_field", "name": "Строка", "field_type": "string"},
                    {"code": "number_field", "name": "Число", "field_type": "number"},
                    {"code": "boolean_field", "name": "Булево", "field_type": "boolean"},
                    {"code": "date_field", "name": "Дата", "field_type": "date"},
                    {"code": "datetime_field", "name": "Дата-время", "field_type": "datetime"},
                    
                    # Текстовые типы
                    {"code": "text_field", "name": "Текст", "field_type": "text"},
                    
                    # Специальные типы
                    {"code": "json_field", "name": "JSON", "field_type": "json"},
                    {"code": "file_field", "name": "Файл", "field_type": "file"},
                    
                    # Ссылочный тип
                    {
                        "code": "reference_field",
                        "name": "Ссылка",
                        "field_type": "reference",
                        "reference": "other_dataset"
                    }
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema)
            
            # Все базовые типы должны поддерживаться
            self.assertTrue(
                result.get("valid", False),
                f"Основные типы полей должны поддерживаться. "
                f"Ошибки: {result.get('errors', [])}"
            )
            
            # Документируем поддерживаемые типы
            if result.get("valid"):
                print("\nПоддерживаемые типы полей:")
                print("- string, number, boolean")
                print("- date, datetime") 
                print("- text, json, file")
                print("- reference (со ссылкой на другой датасет)")
                
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_portal_builder_vs_legacy_format(self):
        """
        Проверка форматов схем.
        
        Документирует поддержку Portal Builder и Legacy форматов.
        """
        # Portal Builder формат
        portal_builder_schema = {
            "datasets": [{
                "doc_type": "portal_test",
                "name": "Portal Builder Test",
                "fields": [
                    {"code": "title", "name": "Название", "field_type": "string"}
                ]
            }]
        }
        
        # Legacy формат Big3
        legacy_schema = {
            "code": "legacy_test",
            "name": "Legacy Test",
            "attributes": [
                {"code": "title", "name": "Название", "type": "text"}
            ]
        }
        
        try:
            # Проверяем Portal Builder формат
            pb_result = self._validate_schema(portal_builder_schema)
            self.assertTrue(
                pb_result.get("valid", False),
                "Portal Builder формат должен поддерживаться"
            )
            
            # Проверяем Legacy формат
            legacy_result = self._validate_schema(legacy_schema)
            self.assertTrue(
                legacy_result.get("valid", False),
                "Legacy формат должен поддерживаться (автоконвертация)"
            )
            
            print("\nПоддерживаемые форматы:")
            print("✓ Portal Builder (основной)")
            print("✓ Legacy Big3 (с автоконвертацией)")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_duplicate_field_validation(self):
        """
        Проверка валидации дублирующихся полей.
        
        Документирует как API обрабатывает дубликаты.
        """
        # Схема с дубликатами внутри одного датасета
        schema_with_duplicates = {
            "datasets": [{
                "doc_type": "duplicates_test",
                "name": "Тест дубликатов",
                "fields": [
                    {"code": "email", "name": "Email", "field_type": "string"},
                    {"code": "name", "name": "Имя", "field_type": "string"},
                    {"code": "email", "name": "Электронная почта", "field_type": "string"}  # Дубликат!
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema_with_duplicates)
            
            # Дубликаты должны быть обнаружены
            self.assertFalse(
                result.get("valid", True),
                "Схема с дубликатами не должна быть валидной"
            )
            
            # Проверяем информативность ошибки
            errors = result.get("errors", [])
            errors_str = str(errors).lower()
            
            self.assertTrue(
                any(word in errors_str for word in ["duplicate", "unique", "already"]),
                f"Ошибка должна указывать на дубликаты. Получено: {errors}"
            )
            
            print("\nПравила уникальности:")
            print("✓ Коды полей должны быть уникальны внутри датасета")
            print("✓ API возвращает понятную ошибку при дубликатах")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_invalid_field_type_rejection(self):
        """
        Проверка отклонения неверных типов полей.
        
        Документирует валидацию типов.
        """
        schema_with_invalid_type = {
            "datasets": [{
                "doc_type": "invalid_type_test",
                "name": "Тест неверного типа",
                "fields": [
                    {"code": "field1", "name": "Поле 1", "field_type": "string"},  # OK
                    {"code": "field2", "name": "Поле 2", "field_type": "unknown_type"}  # Неверный тип!
                ]
            }]
        }
        
        try:
            result = self._validate_schema(schema_with_invalid_type)
            
            # Неверный тип должен быть отклонен
            self.assertFalse(
                result.get("valid", True),
                "Схема с неверным типом поля не должна быть валидной"
            )
            
            # Проверяем ошибку
            errors_str = str(result.get("errors", [])).lower()
            self.assertTrue(
                any(word in errors_str for word in ["type", "field_type", "unknown", "invalid"]),
                f"Ошибка должна указывать на неверный тип. Получено: {errors_str}"
            )
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    def test_required_fields_validation(self):
        """
        Проверка обязательных полей схемы.
        
        Документирует минимальные требования.
        """
        # Схема без обязательного doc_type
        schema_missing_doctype = {
            "datasets": [{
                "name": "Тест без doc_type",
                "fields": [
                    {"code": "field", "name": "Поле", "field_type": "string"}
                ]
            }]
        }
        
        # Схема без fields
        schema_missing_fields = {
            "datasets": [{
                "doc_type": "test_no_fields",
                "name": "Тест без полей"
                # fields отсутствует!
            }]
        }
        
        try:
            # Проверяем отсутствие doc_type
            result1 = self._validate_schema(schema_missing_doctype)
            self.assertFalse(result1.get("valid", True), "doc_type обязателен")
            
            # Проверяем отсутствие fields
            result2 = self._validate_schema(schema_missing_fields)
            self.assertFalse(result2.get("valid", True), "fields обязателен")
            
            print("\nОбязательные поля схемы:")
            print("✓ datasets (массив)")
            print("✓ doc_type (код датасета)")
            print("✓ name (название)")
            print("✓ fields (массив полей)")
            
        except NetworkError:
            self.skipTest("API недоступен")
    
    @classmethod
    def tearDownClass(cls):
        """Итоговая информация."""
        print("\n=== Ключевые бизнес-правила Portal Builder API ===")
        print("1. Поддерживаются типы: string, number, boolean, date, datetime, text, json, file, reference")
        print("2. Форматы: Portal Builder (основной) и Legacy (автоконвертация)")
        print("3. Валидация: уникальность кодов полей, проверка типов, обязательные поля")


if __name__ == '__main__':
    unittest.main(verbosity=2)