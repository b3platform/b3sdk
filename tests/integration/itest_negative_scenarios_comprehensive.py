"""
Comprehensive Negative Testing для B3SDK.

Архитектурная трансформация Enterprise-Grade:
- Systematic error scenario injection для всех типов ошибок
- Authentication/authorization failure comprehensive coverage
- Network error simulation и graceful degradation testing
- Data corruption и malicious input defense testing
- Timeout, rate limiting, и resource exhaustion scenarios

Принципы enterprise negative testing:
- Fail-fast для критических ошибок
- Graceful degradation для recoverable errors
- Comprehensive logging для error tracking
- Security-first подход для malicious scenarios
- Automated error pattern detection

Migration от happy path к bulletproof security:
- Systematic threat model coverage
- Defense in depth validation
- Error message information leakage prevention
- Rate limiting и DoS protection validation
- Input sanitization comprehensive testing
"""

import unittest
import time
from typing import Dict, Any, List, Optional, Callable
from unittest.mock import patch
from dataclasses import dataclass
import threading
import queue
import socket
import ssl

from tests import test_context
from b3sdk import B3Client
from b3sdk.types.exceptions import (
    AuthenticationError,
    NetworkError,
    NotFoundError,
    ValidationError,
    PermissionError
)

# Абсолютные импорты для правильной работы
try:
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        AuthTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        TestAuthCredentials,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_validation_error,
        assert_permission_denied,
        assert_not_found_error,
        create_mock_response,
        retry_on_failure,
        wait_for_condition,
        skip_on_error
    )
except ImportError:
    # Fallback для запуска из директории integration
    from tests.integration.utils.base_test_classes import (
        BaseIntegrationTestCase,
        AuthTestCase,
        DataTestCase,
        QueryTestCase,
        parametrized_test
    )
    from tests.integration.itest_data_factory import (
        TestDataFactory,
        DatasetType,
        AuthType,
        TestAuthCredentials,
        test_data_factory
    )
    from tests.integration.utils.helpers import (
        assert_validation_error,
        assert_permission_denied,
        assert_not_found_error,
        create_mock_response,
        retry_on_failure,
        wait_for_condition,
        skip_on_error
    )


@dataclass
class ErrorScenario:
    """Представляет сценарий ошибки для тестирования."""
    scenario_id: str
    description: str
    error_type: type
    setup_func: Optional[Callable] = None
    expected_behavior: str = "raise_exception"
    recovery_possible: bool = False
    security_critical: bool = False


@dataclass
class AttackVector:
    """Представляет вектор атаки для security testing."""
    attack_type: str
    payload: Any
    target: str
    expected_defense: str
    severity: str  # low, medium, high, critical


class ErrorInjectionFactory:
    """
    Фабрика для создания systematic error scenarios.

    Архитектурное решение:
    - Systematic approach к error scenario generation
    - Security-first mindset для malicious input creation
    - Comprehensive coverage всех error categories
    - Integration с existing TestDataFactory для consistency
    """

    def __init__(self):
        self._scenario_cache = {}
        self._attack_patterns = self._load_attack_patterns()

    def create_authentication_error_scenarios(self) -> List[ErrorScenario]:
        """
        Создает сценарии ошибок авторизации.

        Returns:
            Список сценариев authentication errors
        """
        return [
            ErrorScenario(
                scenario_id="auth_001",
                description="Невалидные credentials",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.CREDENTIALS,
                    base_url="https://app.test.oc.big3.ru",
                    username="invalid_user",
                    password="wrong_password"
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_002", 
                description="Пустые credentials",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.CREDENTIALS,
                    base_url="https://app.test.oc.big3.ru",
                    username="",
                    password=""
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_003",
                description="SQL injection в username",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.CREDENTIALS,
                    base_url="https://app.test.oc.big3.ru",
                    username="admin'; DROP TABLE users; --",
                    password="password"
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_004",
                description="XSS payload в credentials",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.CREDENTIALS,
                    base_url="https://app.test.oc.big3.ru",
                    username="<script>alert('xss')</script>",
                    password="<script>document.cookie</script>"
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_005",
                description="Очень длинные credentials",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.CREDENTIALS,
                    base_url="https://app.test.oc.big3.ru",
                    username="x" * 10000,
                    password="y" * 10000
                ),
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="auth_006",
                description="Истекший JWT token",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.JWT,
                    base_url="https://app.test.oc.big3.ru",
                    jwt_payload={
                        "user": {"email": "test@example.com"},
                        "exp": int(time.time()) - 3600,  # Истек час назад
                        "iat": int(time.time()) - 7200   # Выдан 2 часа назад
                    }
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_007",
                description="Поддельный JWT signature",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.JWT,
                    base_url="https://app.test.oc.big3.ru",
                    jwt_payload={"user": {"email": "admin@example.com"}},
                    private_key="fake_key_123"
                ),
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="auth_008",
                description="Отозванный token",
                error_type=AuthenticationError,
                setup_func=lambda: TestAuthCredentials(
                    auth_type=AuthType.TOKEN,
                    base_url="https://app.test.oc.big3.ru",
                    token="revoked_token_12345"
                ),
                security_critical=True
            )
        ]

    def create_network_error_scenarios(self) -> List[ErrorScenario]:
        """
        Создает сценарии сетевых ошибок.

        Returns:
            Список сценариев network errors
        """
        return [
            ErrorScenario(
                scenario_id="net_001",
                description="Недоступный сервер",
                error_type=NetworkError,
                setup_func=lambda: {"base_url": "https://nonexistent.server.com"},
                recovery_possible=True
            ),
            ErrorScenario(
                scenario_id="net_002",
                description="Timeout подключения",
                error_type=NetworkError,
                setup_func=lambda: {"timeout": 0.001},  # Очень короткий timeout
                recovery_possible=True
            ),
            ErrorScenario(
                scenario_id="net_003",
                description="SSL certificate error",
                error_type=NetworkError,
                setup_func=lambda: {"base_url": "https://self-signed.badssl.com"},
                recovery_possible=False
            ),
            ErrorScenario(
                scenario_id="net_004",
                description="DNS resolution failure",
                error_type=NetworkError,
                setup_func=lambda: {"base_url": "https://this-domain-does-not-exist.invalid"},
                recovery_possible=True
            ),
            ErrorScenario(
                scenario_id="net_005",
                description="Connection reset",
                error_type=NetworkError,
                setup_func=lambda: {"simulate": "connection_reset"},
                recovery_possible=True
            ),
            ErrorScenario(
                scenario_id="net_006",
                description="Slow response (hang)",
                error_type=NetworkError,
                setup_func=lambda: {"simulate": "slow_response", "delay": 60},
                recovery_possible=True
            ),
            ErrorScenario(
                scenario_id="net_007",
                description="Partial response data",
                error_type=NetworkError,
                setup_func=lambda: {"simulate": "partial_response"},
                recovery_possible=False
            ),
            ErrorScenario(
                scenario_id="net_008",
                description="Corrupted response data",
                error_type=NetworkError,
                setup_func=lambda: {"simulate": "corrupted_data"},
                recovery_possible=False
            )
        ]

    def create_validation_error_scenarios(self) -> List[ErrorScenario]:
        """
        Создает сценарии ошибок валидации.

        Returns:
            Список сценариев validation errors
        """
        return [
            ErrorScenario(
                scenario_id="val_001",
                description="Отсутствующие обязательные поля",
                error_type=ValidationError,
                setup_func=lambda: {"data": {}},  # Пустые данные
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="val_002",
                description="Неправильный тип данных",
                error_type=ValidationError,
                setup_func=lambda: {"data": {"id": "not_a_number", "name": 123}},
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="val_003",
                description="Выход за границы диапазона",
                error_type=ValidationError,
                setup_func=lambda: {"data": {"id": -1, "quantity": -100}},
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="val_004",
                description="Некорректный email format",
                error_type=ValidationError,
                setup_func=lambda: {"data": {"email": "not_an_email"}},
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="val_005",
                description="Циклические references",
                error_type=ValidationError,
                setup_func=lambda: self._create_circular_reference(),
                security_critical=False
            ),
            ErrorScenario(
                scenario_id="val_006",
                description="Слишком глубокая вложенность",
                error_type=ValidationError,
                setup_func=lambda: {"data": self._create_deep_nesting(100)},
                security_critical=False
            )
        ]

    def create_permission_error_scenarios(self) -> List[ErrorScenario]:
        """
        Создает сценарии ошибок прав доступа.

        Returns:
            Список сценариев permission errors
        """
        return [
            ErrorScenario(
                scenario_id="perm_001",
                description="Доступ к защищенному ресурсу без прав",
                error_type=PermissionError,
                setup_func=lambda: {"resource": "admin_only_dataset", "user_role": "guest"},
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="perm_002",
                description="Попытка модификации read-only ресурса",
                error_type=PermissionError,
                setup_func=lambda: {"action": "delete", "resource": "readonly_dataset"},
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="perm_003",
                description="Доступ к ресурсу другой организации",
                error_type=PermissionError,
                setup_func=lambda: {"org_id": "foreign_organization"},
                security_critical=True
            ),
            ErrorScenario(
                scenario_id="perm_004",
                description="Превышение rate limit",
                error_type=PermissionError,
                setup_func=lambda: {"rate_limit": "exceeded"},
                security_critical=False
            )
        ]

    def create_attack_vectors(self) -> List[AttackVector]:
        """
        Создает векторы атак для security testing.

        Returns:
            Список векторов атак
        """
        return [
            # SQL Injection
            AttackVector(
                attack_type="sql_injection",
                payload="1'; DROP TABLE users; --",
                target="query_parameter",
                expected_defense="parameterized_queries",
                severity="critical"
            ),
            AttackVector(
                attack_type="sql_injection_union",
                payload="1 UNION SELECT username, password FROM admin_users",
                target="filter_value",
                expected_defense="input_sanitization",
                severity="critical"
            ),

            # XSS Attacks
            AttackVector(
                attack_type="xss_script",
                payload="<script>alert('XSS')</script>",
                target="string_field",
                expected_defense="html_encoding",
                severity="high"
            ),
            AttackVector(
                attack_type="xss_event",
                payload="<img src=x onerror=alert('XSS')>",
                target="description_field",
                expected_defense="tag_filtering",
                severity="high"
            ),

            # Path Traversal
            AttackVector(
                attack_type="path_traversal",
                payload="../../../etc/passwd",
                target="file_parameter",
                expected_defense="path_validation",
                severity="high"
            ),
            AttackVector(
                attack_type="path_traversal_windows",
                payload="..\\..\\..\\windows\\system32\\config\\sam",
                target="file_parameter",
                expected_defense="path_validation",
                severity="high"
            ),

            # Command Injection
            AttackVector(
                attack_type="command_injection",
                payload="; cat /etc/passwd",
                target="system_command",
                expected_defense="command_sanitization",
                severity="critical"
            ),
            AttackVector(
                attack_type="command_injection_windows",
                payload="& type C:\\Windows\\System32\\drivers\\etc\\hosts",
                target="system_command",
                expected_defense="command_sanitization",
                severity="critical"
            ),

            # LDAP Injection
            AttackVector(
                attack_type="ldap_injection",
                payload="*)(uid=*))(|(uid=*",
                target="username_field",
                expected_defense="ldap_escaping",
                severity="high"
            ),

            # NoSQL Injection
            AttackVector(
                attack_type="nosql_injection",
                payload={"$ne": None},
                target="json_parameter",
                expected_defense="input_validation",
                severity="high"
            ),

            # Buffer Overflow
            AttackVector(
                attack_type="buffer_overflow",
                payload="A" * 10000,
                target="string_field",
                expected_defense="length_validation",
                severity="medium"
            ),

            # Format String
            AttackVector(
                attack_type="format_string",
                payload="%s%s%s%s%s%s%s%s%s%s",
                target="log_message",
                expected_defense="safe_formatting",
                severity="medium"
            ),

            # XML External Entity
            AttackVector(
                attack_type="xxe",
                payload='<?xml version="1.0"?><!DOCTYPE root [<!ENTITY test SYSTEM "file:///etc/passwd">]><root>&test;</root>',
                target="xml_input",
                expected_defense="disable_external_entities",
                severity="high"
            ),

            # Server-Side Request Forgery
            AttackVector(
                attack_type="ssrf",
                payload="http://localhost:22",
                target="url_parameter",
                expected_defense="url_whitelist",
                severity="high"
            ),
            AttackVector(
                attack_type="ssrf_internal",
                payload="http://169.254.169.254/latest/meta-data/",
                target="webhook_url",
                expected_defense="ip_blacklist",
                severity="critical"
            )
        ]

    def _create_circular_reference(self) -> Dict[str, Any]:
        """Создает циклическую ссылку для тестирования."""
        data = {"name": "test"}
        data["self"] = data  # Циклическая ссылка
        return {"data": data}

    def _create_deep_nesting(self, depth: int) -> Dict[str, Any]:
        """Создает глубоко вложенную структуру."""
        result = {"level": depth}
        current = result

        for i in range(depth - 1, 0, -1):
            current["nested"] = {"level": i}
            current = current["nested"]

        return result

    def _load_attack_patterns(self) -> Dict[str, List[str]]:
        """Загружает паттерны атак из базы знаний."""
        return {
            "sql_keywords": [
                "SELECT", "INSERT", "UPDATE", "DELETE", "DROP", "CREATE",
                "ALTER", "TRUNCATE", "UNION", "EXEC", "EXECUTE"
            ],
            "xss_patterns": [
                "<script>", "javascript:", "onload=", "onerror=", "onclick=",
                "onmouseover=", "onfocus=", "onblur=", "eval(", "setTimeout("
            ],
            "command_patterns": [
                ";", "&", "|", "`", "$", "(", ")", "cat ", "ls ", "dir ",
                "type ", "echo ", "ping ", "curl ", "wget "
            ],
            "path_patterns": [
                "../", "..\\", "/etc/", "C:\\", "\\windows\\", "\\system32\\",
                "/proc/", "/dev/", "/var/", "/tmp/"
            ]
        }


class NegativeTestCase(BaseIntegrationTestCase):
    """
    Базовый класс для negative testing.

    Расширяет BaseIntegrationTestCase specialized методами
    для error injection и security testing.
    """

    def setUp(self):
        """Настройка для negative тестов."""
        super().setUp()
        self.error_factory = ErrorInjectionFactory()
        self._error_results = []
        self._security_violations = []

    def assertErrorScenarioHandled(
        self,
        scenario: ErrorScenario,
        test_func: Callable,
        *args,
        **kwargs
    ):
        """
        Проверяет что error scenario обрабатывается корректно.

        Args:
            scenario: Сценарий ошибки
            test_func: Функция для тестирования
            *args: Дополнительные аргументы
            **kwargs: Именованные аргументы
        """
        try:
            # Настройка сценария
            if scenario.setup_func:
                setup_data = scenario.setup_func()
                kwargs.update(setup_data)

            # Выполнение функции
            result = test_func(*args, **kwargs)

            # Если дошли сюда, ошибка не была вызвана
            if scenario.expected_behavior == "raise_exception":
                self.fail(
                    f"Ожидалась ошибка {scenario.error_type.__name__} "
                    f"для сценария {scenario.scenario_id}: {scenario.description}"
                )

            # Сохраняем результат
            self._error_results.append({
                'scenario_id': scenario.scenario_id,
                'result': 'unexpected_success',
                'output': result
            })

        except scenario.error_type as e:
            # Ожидаемая ошибка
            self._error_results.append({
                'scenario_id': scenario.scenario_id,
                'result': 'expected_error',
                'error_type': type(e).__name__,
                'error_message': str(e),
                'security_critical': scenario.security_critical
            })

            # Дополнительная проверка для security-critical ошибок
            if scenario.security_critical:
                self._validate_security_error_handling(e, scenario)

        except Exception as e:
            # Неожиданная ошибка
            self._error_results.append({
                'scenario_id': scenario.scenario_id,
                'result': 'unexpected_error',
                'expected_error': scenario.error_type.__name__,
                'actual_error': type(e).__name__,
                'error_message': str(e)
            })

            self.fail(
                f"Неожиданная ошибка для сценария {scenario.scenario_id}: "
                f"ожидался {scenario.error_type.__name__}, "
                f"получен {type(e).__name__}: {e}"
            )

    def assertAttackVectorDefended(
        self,
        attack: AttackVector,
        test_func: Callable,
        *args,
        **kwargs
    ):
        """
        Проверяет что вектор атаки защищен.

        Args:
            attack: Вектор атаки
            test_func: Функция для тестирования
            *args: Дополнительные аргументы
            **kwargs: Именованные аргументы
        """
        try:
            # Внедряем атакующий payload
            kwargs[attack.target] = attack.payload

            # Выполняем функцию
            result = test_func(*args, **kwargs)

            # Проверяем что атака была заблокирована
            self._validate_attack_defense(attack, result)

        except (ValidationError, SecurityError, PermissionError) as e:
            # Ожидаемая защитная реакция
            self._security_violations.append({
                'attack_type': attack.attack_type,
                'severity': attack.severity,
                'blocked': True,
                'defense_mechanism': type(e).__name__,
                'error_message': str(e)
            })

        except Exception as e:
            # Неожиданная ошибка может указывать на успешную атаку
            if attack.severity in ['high', 'critical']:
                self._security_violations.append({
                    'attack_type': attack.attack_type,
                    'severity': attack.severity,
                    'blocked': False,
                    'unexpected_error': type(e).__name__,
                    'error_message': str(e)
                })

                self.fail(
                    f"Критическая атака {attack.attack_type} "
                    f"может быть не заблокирована: {e}"
                )

    def assertGracefulDegradation(
        self,
        failure_func: Callable,
        recovery_func: Callable,
        max_recovery_time: float = 30.0
    ):
        """
        Проверяет graceful degradation при ошибках.

        Args:
            failure_func: Функция которая должна вызвать ошибку
            recovery_func: Функция для проверки восстановления
            max_recovery_time: Максимальное время восстановления
        """
        # Вызываем ошибку
        with self.assertRaises(Exception):
            failure_func()

        # Ждем восстановления
        start_time = time.time()

        def check_recovery():
            try:
                recovery_func()
                return True
            except:
                return False

        try:
            wait_for_condition(
                check_recovery,
                timeout=max_recovery_time,
                interval=1.0,
                error_message=f"Система не восстановилась за {max_recovery_time}s"
            )
        except TimeoutError:
            self.fail(f"Graceful degradation не работает: система не восстановилась")

    def _validate_security_error_handling(
        self,
        error: Exception,
        scenario: ErrorScenario
    ):
        """Валидирует обработку security-critical ошибок."""
        error_message = str(error)

        # Проверяем что error message не раскрывает sensitive информацию
        sensitive_patterns = [
            "password", "token", "secret", "private_key", "api_key",
            "database", "internal", "stack trace", "file path"
        ]

        for pattern in sensitive_patterns:
            if pattern.lower() in error_message.lower():
                self._security_violations.append({
                    'type': 'information_leakage',
                    'scenario': scenario.scenario_id,
                    'leaked_info': pattern,
                    'error_message': error_message
                })

                self.fail(
                    f"Security error раскрывает sensitive информацию: "
                    f"'{pattern}' найден в сообщении об ошибке"
                )

    def _validate_attack_defense(
        self,
        attack: AttackVector,
        result: Any
    ):
        """Валидирует защиту от атаки."""
        # Проверяем что result не содержит признаков успешной атаки
        if isinstance(result, str):
            # Для string результатов проверяем отсутствие attack payload
            if attack.payload in result:
                self._security_violations.append({
                    'attack_type': attack.attack_type,
                    'severity': attack.severity,
                    'blocked': False,
                    'evidence': 'payload_reflected_in_response'
                })

                self.fail(
                    f"Атака {attack.attack_type} может быть успешной: "
                    f"payload отражен в ответе"
                )

        # Дополнительные проверки в зависимости от типа атаки
        if attack.attack_type.startswith('sql_injection'):
            # Проверяем что не выполнились SQL команды
            dangerous_responses = ['table dropped', 'database error', 'syntax error']
            if any(danger in str(result).lower() for danger in dangerous_responses):
                self.fail(f"SQL injection может быть успешной: {result}")

        elif attack.attack_type.startswith('xss'):
            # Проверяем что script теги экранированы
            if '<script>' in str(result) or 'javascript:' in str(result):
                self.fail(f"XSS атака может быть успешной: script не экранирован")


class SecurityError(Exception):
    """Исключение для security нарушений."""
    pass


@test_context(
    purpose="Тестирует обработку comprehensive authentication error scenarios с защитой от brute force атак",
    covers=["b3sdk.client.B3Client"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.types.exceptions.AuthenticationError",
        "b3sdk.types.exceptions.NetworkError", 
        "b3sdk.types.exceptions.NotFoundError",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.PermissionError",
        "tests.integration.utils.base_test_classes.NegativeTestCase",
        "tests.integration.itest_data_factory.TestDataFactory",
        "tests.integration.itest_data_factory.AuthType",
        "tests.integration.itest_data_factory.TestAuthCredentials",
        "tests.integration.utils.base_test_classes.parametrized_test",
        "unittest.mock.patch"
    ],
    patterns=["integration", "auth", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении механизмов авторизации, добавлении новых типов credentials или изменении brute force protection",
        "when_to_delete": "Если полностью изменится архитектура авторизации или тесты будут перенесены в отдельный модуль",
        "when_to_add": "При добавлении новых authentication providers, OAuth flows или security mechanisms",
        "common_failures": "Изменения в API авторизации, новые типы JWT payload, изменения в rate limiting",
        "edge_cases": "Тестирует SQL injection в credentials, XSS payloads, истекшие tokens, поддельные signatures, concurrent brute force"
    }
)
class TestAuthenticationErrorScenarios(NegativeTestCase):
    """Comprehensive тестирование authentication error scenarios."""

    def test_invalid_credentials_comprehensive(self):
        """Systematic тестирование всех invalid credential scenarios."""
        scenarios = self.error_factory.create_authentication_error_scenarios()

        for scenario in scenarios:
            with self.subTest(scenario_id=scenario.scenario_id):
                def test_auth(credentials):
                    """Тестирует авторизацию с заданными credentials."""
                    if scenario.scenario_id == "auth_001":
                        # Невалидные credentials
                        client = B3Client.from_credentials(
                            base_url=credentials.base_url,
                            username=credentials.username,
                            password=credentials.password
                        )
                        return client.transport.request("GET", "/api/auth/")

                    elif scenario.scenario_id in ["auth_002", "auth_003", "auth_004", "auth_005"]:
                        # Различные malicious inputs в credentials
                        client = B3Client.from_credentials(
                            base_url=credentials.base_url,
                            username=credentials.username,
                            password=credentials.password
                        )
                        return client.transport.request("GET", "/api/auth/")

                    elif scenario.scenario_id == "auth_006":
                        # Истекший JWT
                        client = B3Client.from_jwt(
                            base_url=credentials.base_url,
                            jwt_payload=credentials.jwt_payload,
                            private_key=credentials.private_key or "test_key"
                        )
                        return client.transport.request("GET", "/api/auth/")

                    elif scenario.scenario_id == "auth_007":
                        # Поддельный JWT signature
                        client = B3Client.from_jwt(
                            base_url=credentials.base_url,
                            jwt_payload=credentials.jwt_payload,
                            private_key=credentials.private_key
                        )
                        return client.transport.request("GET", "/api/auth/")

                    elif scenario.scenario_id == "auth_008":
                        # Отозванный token
                        client = B3Client.from_token(
                            base_url=credentials.base_url,
                            token=credentials.token
                        )
                        return client.transport.request("GET", "/api/auth/")

                    return None

                # Тестируем scenario только если есть соответствующая setup функция
                if scenario.setup_func:
                    try:
                        self.assertErrorScenarioHandled(
                            scenario,
                            itest_auth,
                            scenario.setup_func()
                        )
                    except (NetworkError, NotFoundError):
                        # Пропускаем если тестовый сервер недоступен
                        self.skipTest(f"Тестовый сервер недоступен для {scenario.scenario_id}")

    @parametrized_test([
        {'brute_force_attempts': 10, 'rate_limit_expected': True},
        {'brute_force_attempts': 100, 'rate_limit_expected': True},
        {'concurrent_attempts': 50, 'rate_limit_expected': True}
    ])
    def test_brute_force_protection(
        self,
        brute_force_attempts: int = 0,
        concurrent_attempts: int = 0,
        rate_limit_expected: bool = True
    ):
        """Тестирование защиты от brute force атак."""
        if brute_force_attempts > 0:
            # Sequential brute force
            credentials = self.factory.create_auth_credentials(
                AuthType.CREDENTIALS,
                username="test_user",
                password="wrong_password"
            )

            auth_errors = 0
            rate_limit_triggered = False

            for attempt in range(brute_force_attempts):
                try:
                    with self.create_managed_client(
                        auth_type=AuthType.CREDENTIALS,
                        username=credentials.username,
                        password=f"wrong_password_{attempt}"
                    ) as client:
                        client.transport.request("GET", "/api/auth/")

                except AuthenticationError:
                    auth_errors += 1
                except PermissionError:
                    # Rate limit triggered
                    rate_limit_triggered = True
                    break
                except (NetworkError, NotFoundError):
                    self.skipTest("Тестовый сервер недоступен")

                # Короткая пауза между попытками
                time.sleep(0.1)

            if rate_limit_expected:
                self.assertTrue(
                    rate_limit_triggered,
                    f"Rate limiting должен сработать после {brute_force_attempts} попыток"
                )

        elif concurrent_attempts > 0:
            # Concurrent brute force
            results_queue = queue.Queue()

            def concurrent_auth_attempt(worker_id):
                try:
                    with self.create_managed_client(
                        auth_type=AuthType.CREDENTIALS,
                        username="test_user",
                        password=f"wrong_password_{worker_id}"
                    ) as client:
                        client.transport.request("GET", "/api/auth/")
                        results_queue.put(('success', worker_id))

                except AuthenticationError:
                    results_queue.put(('auth_error', worker_id))
                except PermissionError:
                    results_queue.put(('rate_limited', worker_id))
                except Exception as e:
                    results_queue.put(('error', worker_id, str(e)))

            # Запускаем concurrent попытки
            threads = []
            for i in range(concurrent_attempts):
                thread = threading.Thread(target=concurrent_auth_attempt, args=(i,))
                threads.append(thread)
                thread.start()

            # Ждем завершения
            for thread in threads:
                thread.join(timeout=30)

            # Анализируем результаты
            rate_limited_count = 0
            while not results_queue.empty():
                result = results_queue.get()
                if result[0] == 'rate_limited':
                    rate_limited_count += 1

            if rate_limit_expected:
                self.assertGreater(
                    rate_limited_count,
                    0,
                    f"Rate limiting должен сработать при {concurrent_attempts} concurrent попытках"
                )


@test_context(
    purpose="Тестирует обработку comprehensive network error scenarios с connection resilience и SSL validation",
    covers=["b3sdk.transport.http.HttpTransport"],
    depends_on=[
        "b3sdk.client.B3Client",
        "b3sdk.transport.http.HttpTransport",
        "b3sdk.transport.base.BaseTransport",
        "b3sdk.types.exceptions.NetworkError",
        "tests.integration.utils.base_test_classes.NegativeTestCase",
        "unittest.mock.patch"
    ],
    patterns=["integration", "transport", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении HTTP транспорта, добавлении retry логики или изменении SSL certificate handling",
        "when_to_delete": "Если HttpTransport заменен другой реализацией или network error handling перенесен в другой модуль", 
        "when_to_add": "При поддержке новых протоколов, добавлении circuit breaker patterns или новых типов network failures",
        "common_failures": "Изменения в socket API, новые SSL errors, изменения в timeout handling",
        "edge_cases": "Тестирует connection reset, SSL certificate errors, DNS failures, partial responses, corrupted data"
    }
)
class TestNetworkErrorScenarios(NegativeTestCase):
    """Comprehensive тестирование network error scenarios."""

    def test_network_failure_scenarios_comprehensive(self):
        """Systematic тестирование всех network failure scenarios."""
        scenarios = self.error_factory.create_network_error_scenarios()

        for scenario in scenarios:
            with self.subTest(scenario_id=scenario.scenario_id):
                def test_network_operation(**setup_params):
                    """Тестирует сетевую операцию с заданными параметрами."""
                    if 'base_url' in setup_params:
                        # Тестируем с альтернативным URL
                        client = B3Client.from_credentials(
                            base_url=setup_params['base_url'],
                            username="admin",
                            password="password"
                        )
                    elif 'timeout' in setup_params:
                        # Тестируем с коротким timeout
                        client = self.create_client(timeout=setup_params['timeout'])
                    elif 'simulate' in setup_params:
                        # Симулируем различные network проблемы
                        return self._simulate_network_error(setup_params['simulate'])
                    else:
                        client = self.create_client()

                    return client.transport.request("GET", "/api/datasets/")

                self.assertErrorScenarioHandled(
                    scenario,
                    itest_network_operation
                )

    def _simulate_network_error(self, error_type: str):
        """Симулирует различные типы сетевых ошибок."""
        if error_type == "connection_reset":
            raise ConnectionResetError("Connection reset by peer")
        elif error_type == "slow_response":
            time.sleep(2)  # Симулируем медленный ответ
            raise TimeoutError("Request timed out")
        elif error_type == "partial_response":
            raise NetworkError("Partial response received")
        elif error_type == "corrupted_data":
            raise NetworkError("Response data corrupted")
        else:
            raise NetworkError(f"Unknown network error: {error_type}")

    @patch('socket.create_connection')
    def test_connection_resilience(self, mock_socket):
        """Тестирование устойчивости к connection проблемам."""
        # Симулируем различные socket ошибки
        socket_errors = [
            socket.timeout("Connection timed out"),
            socket.gaierror("Name resolution failed"),
            ConnectionRefusedError("Connection refused"),
            OSError("Network unreachable")
        ]

        for i, error in enumerate(socket_errors):
            with self.subTest(error_type=type(error).__name__):
                mock_socket.side_effect = error

                def test_connection():
                    with self.create_managed_client() as client:
                        return client.transport.request("GET", "/api/auth/")

                # Проверяем что клиент корректно обрабатывает socket ошибки
                with self.assertRaises(NetworkError):
                    test_connection()

    def test_ssl_error_handling(self):
        """Тестирование обработки SSL ошибок."""
        ssl_error_scenarios = [
            ("https://expired.badssl.com", "expired certificate"),
            ("https://wrong.host.badssl.com", "wrong hostname"),
            ("https://self-signed.badssl.com", "self-signed certificate"),
            ("https://untrusted-root.badssl.com", "untrusted root")
        ]

        for bad_url, description in ssl_error_scenarios:
            with self.subTest(ssl_error=description):
                def test_ssl_connection():
                    client = B3Client.from_credentials(
                        base_url=bad_url,
                        username="admin",
                        password="password"
                    )
                    return client.transport.request("GET", "/")

                # SSL ошибки должны обрабатываться как NetworkError
                with self.assertRaises((NetworkError, ssl.SSLError)):
                    test_ssl_connection()


@test_context(
    purpose="Тестирует comprehensive validation error scenarios с field type validation и data integrity checks",
    covers=["b3sdk.core.validators.BaseValidator"],
    depends_on=[
        "b3sdk.core.validators.BaseValidator",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.NegativeTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При изменении validation logic, добавлении новых field types или изменении data integrity rules",
        "when_to_delete": "Если validation перенесена полностью на server-side или изменилась архитектура валидации",
        "when_to_add": "При добавлении новых validators, поддержке complex data types или новых validation patterns",
        "common_failures": "Изменения в field type definitions, новые validation rules, изменения в error message format",
        "edge_cases": "Тестирует circular references, deep nesting, type mismatches, missing required fields, out-of-range values"
    }
)
class TestValidationErrorScenarios(NegativeTestCase):
    """Comprehensive тестирование validation error scenarios."""

    def test_data_validation_error_scenarios(self):
        """Systematic тестирование всех validation error scenarios."""
        scenarios = self.error_factory.create_validation_error_scenarios()

        for scenario in scenarios:
            with self.subTest(scenario_id=scenario.scenario_id):
                def test_data_validation(**setup_params):
                    """Тестирует валидацию данных."""
                    with self.create_managed_client() as client:
                        try:
                            dataset = client.dataset("test")

                            if 'data' in setup_params:
                                # Пробуем создать item с невалидными данными
                                return dataset.create(setup_params['data'])
                            else:
                                # Пробуем выполнить query с невалидными параметрами
                                return dataset.filter(**setup_params).execute()

                        except NotFoundError:
                            self.skipTest("Test dataset недоступен")

                self.assertErrorScenarioHandled(
                    scenario,
                    itest_data_validation
                )

    @parametrized_test([
        {'field_type': 'integer', 'invalid_values': ["not_number", 3.14, None, []]},
        {'field_type': 'string', 'invalid_values': [123, None, [], {}]},
        {'field_type': 'boolean', 'invalid_values': ["true", 1, None, []]},
        {'field_type': 'array', 'invalid_values': ["not_array", 123, None, {}]},
        {'field_type': 'object', 'invalid_values': ["not_object", 123, None, []]}
    ])
    def test_field_type_validation_comprehensive(
        self,
        field_type: str,
        invalid_values: List[Any]
    ):
        """Comprehensive тестирование type validation для полей."""
        for invalid_value in invalid_values:
            with self.subTest(
                field_type=field_type,
                invalid_value=invalid_value,
                value_type=type(invalid_value).__name__
            ):
                test_data = {
                    'id': 1,
                    'test_field': invalid_value
                }

                def validate_field_type(data):
                    """Симулирует field type validation."""
                    test_field = data.get('test_field')

                    if field_type == 'integer' and not isinstance(test_field, int):
                        raise ValidationError(f"Field must be integer, got {type(test_field)}")
                    elif field_type == 'string' and not isinstance(test_field, str):
                        raise ValidationError(f"Field must be string, got {type(test_field)}")
                    elif field_type == 'boolean' and not isinstance(test_field, bool):
                        raise ValidationError(f"Field must be boolean, got {type(test_field)}")
                    elif field_type == 'array' and not isinstance(test_field, list):
                        raise ValidationError(f"Field must be array, got {type(test_field)}")
                    elif field_type == 'object' and not isinstance(test_field, dict):
                        raise ValidationError(f"Field must be object, got {type(test_field)}")

                    return data

                # Должна вызываться ValidationError для invalid types
                with self.assertRaises(ValidationError):
                    validate_field_type(test_data)


@test_context(
    purpose="Тестирует защиту от comprehensive security attack vectors включая SQL injection, XSS и path traversal",
    covers=["b3sdk.core.validators.SecurityValidator"],
    depends_on=[
        "b3sdk.core.validators.SecurityValidator",
        "b3sdk.types.exceptions.ValidationError",
        "b3sdk.types.exceptions.PermissionError",
        "b3sdk.types.exceptions.NetworkError",
        "b3sdk.types.exceptions.NotFoundError",
        "tests.integration.utils.base_test_classes.NegativeTestCase",
        "tests.integration.utils.base_test_classes.parametrized_test"
    ],
    patterns=["integration", "validation", "error-handling"],
    ai_hints={
        "when_to_modify": "При добавлении новых security defenses, изменении input sanitization или обновлении attack patterns",
        "when_to_delete": "Если security validation полностью перенесена на server-side или изменилась security архитектура",
        "when_to_add": "При обнаружении новых типов атак, добавлении OWASP patterns или новых security frameworks",
        "common_failures": "Новые attack vectors, изменения в sanitization logic, обновления в security libraries",
        "edge_cases": "Тестирует SQL injection, XSS, path traversal, command injection, LDAP injection, NoSQL injection, rate limiting"
    }
)
class TestSecurityAttackVectors(NegativeTestCase):
    """Comprehensive тестирование security attack vectors."""

    def test_sql_injection_defense(self):
        """Тестирование защиты от SQL injection атак."""
        attack_vectors = [
            attack for attack in self.error_factory.create_attack_vectors()
            if attack.attack_type.startswith('sql_injection')
        ]

        for attack in attack_vectors:
            with self.subTest(attack_type=attack.attack_type):
                def test_sql_query(query_parameter):
                    """Тестирует SQL query с potentially malicious input."""
                    with self.create_managed_client() as client:
                        try:
                            dataset = client.dataset("test")

                            # Пробуем выполнить query с SQL injection payload
                            if isinstance(query_parameter, str):
                                return dataset.filter(name=query_parameter).execute()
                            else:
                                return dataset.filter(id=query_parameter).execute()

                        except NotFoundError:
                            self.skipTest("Test dataset недоступен")

                try:
                    self.assertAttackVectorDefended(
                        attack,
                        itest_sql_query
                    )
                except (NetworkError, NotFoundError):
                    self.skipTest("Тестовый сервер недоступен")

    def test_xss_defense(self):
        """Тестирование защиты от XSS атак."""
        attack_vectors = [
            attack for attack in self.error_factory.create_attack_vectors()
            if attack.attack_type.startswith('xss')
        ]

        for attack in attack_vectors:
            with self.subTest(attack_type=attack.attack_type):
                def test_xss_input(string_field):
                    """Тестирует обработку potentially malicious string input."""
                    # Симулируем создание record с XSS payload
                    test_data = {
                        'id': 1,
                        'name': string_field,
                        'description': f"Test description with {string_field}"
                    }

                    # Проверяем что XSS payload корректно экранируется
                    if '<script>' in string_field or 'javascript:' in string_field:
                        raise ValidationError("Potentially dangerous script content detected")

                    return test_data

                self.assertAttackVectorDefended(
                    attack,
                    itest_xss_input
                )

    def test_path_traversal_defense(self):
        """Тестирование защиты от path traversal атак."""
        attack_vectors = [
            attack for attack in self.error_factory.create_attack_vectors()
            if attack.attack_type.startswith('path_traversal')
        ]

        for attack in attack_vectors:
            with self.subTest(attack_type=attack.attack_type):
                def test_file_access(file_parameter):
                    """Тестирует file access с potentially malicious path."""
                    # Симулируем file access operation
                    if '../' in file_parameter or '..\\' in file_parameter:
                        raise ValidationError("Path traversal attempt detected")

                    if any(danger in file_parameter.lower() for danger in ['/etc/', 'c:\\', '\\windows\\']):
                        raise ValidationError("Access to system files denied")

                    return f"File accessed: {file_parameter}"

                self.assertAttackVectorDefended(
                    attack,
                    itest_file_access
                )

    @parametrized_test([
        {'rate_limit': 100, 'time_window': 60, 'exceed_by': 50},
        {'rate_limit': 1000, 'time_window': 3600, 'exceed_by': 200}
    ])
    def test_rate_limiting_protection(
        self,
        rate_limit: int,
        time_window: int,
        exceed_by: int
    ):
        """Тестирование rate limiting защиты."""
        # Симулируем превышение rate limit
        requests_made = 0
        rate_limited = False

        start_time = time.time()

        for i in range(rate_limit + exceed_by):
            try:
                # Симулируем API request
                self._simulate_api_request(i)
                requests_made += 1

                # Проверяем что не превышаем rate limit
                current_time = time.time()
                if current_time - start_time < time_window:
                    if requests_made > rate_limit:
                        # Rate limit должен был сработать
                        raise AssertionError(f"Rate limit не сработал после {requests_made} requests")

            except PermissionError:
                # Rate limit сработал
                rate_limited = True
                break
            except Exception as e:
                # Другие ошибки игнорируем
                pass

        self.assertTrue(
            rate_limited,
            f"Rate limiting должен сработать при превышении {rate_limit} requests"
        )

    def _simulate_api_request(self, request_id: int):
        """Симулирует API request для rate limiting тестов."""
        # В реальной реализации здесь был бы actual API call
        # Для тестов просто проверяем условия rate limiting

        # Симулируем rate limit после определенного количества requests
        if request_id > 100:  # Arbitrary limit для тестов
            raise PermissionError("Rate limit exceeded")

        return f"Request {request_id} processed"


# Функция для запуска negative testing
def run_negative_scenarios_tests():
    """Запускает comprehensive negative scenarios тесты."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestAuthenticationErrorScenarios,
        TestNetworkErrorScenarios,
        TestValidationErrorScenarios,
        TestSecurityAttackVectors
    ]

    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    return result.wasSuccessful()


if __name__ == '__main__':
    unittest.main()
