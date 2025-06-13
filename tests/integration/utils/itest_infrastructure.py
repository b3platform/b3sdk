"""
Test Infrastructure для интеграционных тестов B3SDK.

Этот модуль предоставляет базовую инфраструктуру для проведения 
интеграционных тестов с применением принципа черного ящика.
"""
import os
import time
import logging
import warnings
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional, List, Callable, Union
from contextlib import contextmanager
from datetime import datetime, timedelta
import json

from b3sdk import B3Client
from b3sdk.types.exceptions import (
    AuthenticationError, 
    NetworkError, 
    InvalidCredentialsError
)


class AuthStrategy(Enum):
    """Стратегии авторизации для тестов."""
    CREDENTIALS = "credentials"
    JWT = "jwt"
    TOKEN = "token"


class NetworkCondition(Enum):
    """Условия сети для тестирования."""
    NORMAL = "normal"
    SLOW = "slow"
    UNSTABLE = "unstable"
    OFFLINE = "offline"


@dataclass(frozen=True)
class TestCredentials:
    """Immutable контейнер для тестовых учетных данных."""
    username: str
    password: str
    jwt_private_key: Optional[str] = None
    bearer_token: Optional[str] = None
    
    def mask_sensitive_data(self) -> Dict[str, str]:
        """Возвращает замаскированную версию для логгирования."""
        return {
            'username': self.username,
            'password': '*' * len(self.password) if self.password else None,
            'has_jwt_key': bool(self.jwt_private_key),
            'has_token': bool(self.bearer_token)
        }


@dataclass
class TestEnvironmentConfig:
    """Конфигурация тестового окружения."""
    base_url: str
    credentials: TestCredentials
    network_condition: NetworkCondition = NetworkCondition.NORMAL
    timeout: float = 30.0
    retry_attempts: int = 3
    retry_delay: float = 1.0
    enable_logging: bool = True
    log_level: str = "INFO"
    
    @classmethod
    def from_environment(cls) -> 'TestEnvironmentConfig':
        """Создание конфигурации из переменных окружения."""
        return cls(
            base_url=os.environ.get('B3_TEST_URL', 'https://app.test.oc.big3.ru'),
            credentials=TestCredentials(
                username=os.environ.get('B3_TEST_USERNAME', 'admin'),
                password=os.environ.get('B3_TEST_PASSWORD', 'yt45dEkQ'),
                jwt_private_key=os.environ.get('B3_TEST_JWT_PRIVATE_KEY'),
                bearer_token=os.environ.get('B3_TEST_BEARER_TOKEN')
            ),
            timeout=float(os.environ.get('B3_TEST_TIMEOUT', '30.0')),
            retry_attempts=int(os.environ.get('B3_TEST_RETRY_ATTEMPTS', '3')),
            enable_logging=os.environ.get('B3_TEST_ENABLE_LOGGING', 'true').lower() == 'true'
        )
    
    def apply_network_condition(self) -> float:
        """Применяет условия сети и возвращает соответствующий timeout."""
        condition_timeouts = {
            NetworkCondition.NORMAL: self.timeout,
            NetworkCondition.SLOW: self.timeout * 2,
            NetworkCondition.UNSTABLE: self.timeout * 1.5,
            NetworkCondition.OFFLINE: 0.1  # Быстрый fail для offline тестов
        }
        return condition_timeouts[self.network_condition]


@dataclass
class AuthenticationResult:
    """Результат попытки авторизации."""
    success: bool
    strategy: AuthStrategy
    duration: float
    error_message: Optional[str] = None
    retry_count: int = 0
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Конвертация в словарь для логгирования."""
        return {
            'success': self.success,
            'strategy': self.strategy.value,
            'duration_ms': round(self.duration * 1000, 2),
            'error_message': self.error_message,
            'retry_count': self.retry_count,
            'timestamp': self.timestamp.isoformat()
        }


class AuthenticationTestHarness:
    """
    Test harness для тестирования авторизации с применением принципа черного ящика.
    
    Инкапсулирует всю сложность создания клиентов, retry логику,
    логгирование и диагностику, предоставляя простой интерфейс для тестов.
    """
    
    def __init__(self, config: TestEnvironmentConfig):
        self._config = config
        self._logger = self._setup_logger()
        self._auth_history: List[AuthenticationResult] = []
    
    def _setup_logger(self) -> logging.Logger:
        """Настройка логгера с маскированием чувствительных данных."""
        logger = logging.getLogger(f"b3sdk.test.auth.{id(self)}")
        
        if not logger.handlers and self._config.enable_logging:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(getattr(logging, self._config.log_level))
        
        return logger
    
    @contextmanager
    def create_authenticated_client(
        self, 
        strategy: AuthStrategy = AuthStrategy.CREDENTIALS,
        use_mock: bool = False,
        **overrides
    ):
        """
        Context manager для создания авторизованного клиента.
        
        Применяет retry логику, логгирует результаты, обеспечивает cleanup.
        """
        client = None
        auth_result = None
        
        try:
            auth_result = self._attempt_authentication(strategy, use_mock, **overrides)
            
            if not auth_result.success:
                raise AuthenticationError(
                    f"Authentication failed: {auth_result.error_message}"
                )
            
            # Получаем клиент из результата авторизации
            client = auth_result._client  # Временно храним client в результате
            
            self._logger.info(f"Authentication successful: {auth_result.to_dict()}")
            yield client
            
        except Exception as e:
            if auth_result:
                auth_result.success = False
                auth_result.error_message = str(e)
            
            self._logger.error(f"Authentication failed: {e}")
            raise
        
        finally:
            if auth_result:
                self._auth_history.append(auth_result)
            
            # Cleanup - закрываем соединения если необходимо
            if client and hasattr(client, 'close'):
                try:
                    client.close()
                except:
                    pass
    
    def _attempt_authentication(
        self, 
        strategy: AuthStrategy, 
        use_mock: bool = False,
        **overrides
    ) -> AuthenticationResult:
        """Попытка авторизации с retry логикой."""
        start_time = time.time()
        last_exception = None
        
        for attempt in range(self._config.retry_attempts):
            try:
                self._logger.debug(f"Authentication attempt {attempt + 1}/{self._config.retry_attempts}")
                
                client = self._create_client_by_strategy(strategy, use_mock, **overrides)
                
                # Проверяем авторизацию через публичный интерфейс
                self._validate_authentication(client)
                
                duration = time.time() - start_time
                result = AuthenticationResult(
                    success=True,
                    strategy=strategy,
                    duration=duration,
                    retry_count=attempt
                )
                result._client = client  # Временно сохраняем для передачи в context manager
                return result
                
            except Exception as e:
                last_exception = e
                self._logger.warning(f"Authentication attempt {attempt + 1} failed: {e}")
                
                if attempt < self._config.retry_attempts - 1:
                    # time.sleep(self._config.retry_delay * (attempt + 1))  # Exponential backoff
                    pass
        
        # Все попытки исчерпаны
        duration = time.time() - start_time
        return AuthenticationResult(
            success=False,
            strategy=strategy,
            duration=duration,
            error_message=str(last_exception),
            retry_count=self._config.retry_attempts
        )
    
    def _create_client_by_strategy(
        self, 
        strategy: AuthStrategy, 
        use_mock: bool = False,
        **overrides
    ) -> B3Client:
        """Factory method для создания клиента по стратегии."""
        timeout = self._config.apply_network_condition()
        base_config = {
            'use_mock': use_mock,
            'timeout': timeout,
            **overrides
        }
        
        if strategy == AuthStrategy.CREDENTIALS:
            return B3Client.from_credentials(
                base_url=self._config.base_url,
                username=self._config.credentials.username,
                password=self._config.credentials.password,
                **base_config
            )
        
        elif strategy == AuthStrategy.JWT:
            if not self._config.credentials.jwt_private_key:
                raise ValueError("JWT private key not provided for JWT strategy")
            
            jwt_payload = {
                "user": {
                    "email": f"{self._config.credentials.username}@example.com",
                    "esiaId": "test-esia-id-123"
                },
                "roles": ["admin", "test_role"],
                "org": {
                    "inn": "1234567890",
                    "name": "Test Organization"
                }
            }
            
            return B3Client.from_jwt(
                base_url=self._config.base_url,
                jwt_payload=jwt_payload,
                private_key=self._config.credentials.jwt_private_key,
                **base_config
            )
        
        elif strategy == AuthStrategy.TOKEN:
            if not self._config.credentials.bearer_token:
                raise ValueError("Bearer token not provided for TOKEN strategy")
            
            return B3Client.from_token(
                base_url=self._config.base_url,
                token=self._config.credentials.bearer_token,
                **base_config
            )
        
        else:
            raise ValueError(f"Unknown authentication strategy: {strategy}")
    
    def _validate_authentication(self, client: B3Client) -> None:
        """
        Валидация авторизации через публичный интерфейс.
        
        Применяем принцип черного ящика - проверяем поведение, а не состояние.
        """
        # Проверяем что можем выполнить простой запрос
        try:
            result = client.transport.request("GET", "/api/auth/")
            if result.get('status_code') not in [200, 201]:
                raise AuthenticationError(f"Auth validation failed: {result.get('status_code')}")
        except Exception as e:
            raise AuthenticationError(f"Auth validation failed: {e}")
    
    def get_authentication_statistics(self) -> Dict[str, Any]:
        """Получение статистики авторизации для диагностики."""
        if not self._auth_history:
            return {"message": "No authentication attempts recorded"}
        
        successful = [r for r in self._auth_history if r.success]
        failed = [r for r in self._auth_history if not r.success]
        
        return {
            "total_attempts": len(self._auth_history),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": len(successful) / len(self._auth_history) * 100,
            "average_duration": sum(r.duration for r in successful) / len(successful) if successful else 0,
            "strategies_used": list(set(r.strategy.value for r in self._auth_history)),
            "last_errors": [r.error_message for r in failed[-5:]]  # Последние 5 ошибок
        }
    
    def reset_statistics(self) -> None:
        """Сброс статистики для нового набора тестов."""
        self._auth_history.clear()


class DataValidationHelper:
    """
    Helper для валидации данных, полученных от реального API.
    
    Инкапсулирует логику проверки структуры и содержимого данных.
    """
    
    @staticmethod
    def validate_user_info(user_data: Dict[str, Any]) -> bool:
        """Валидация структуры информации о пользователе."""
        required_fields = ['email', 'first_name']
        return all(field in user_data for field in required_fields)
    
    @staticmethod
    def validate_dataset_list(datasets: List[Dict[str, Any]]) -> bool:
        """Валидация списка datasets."""
        if not isinstance(datasets, list):
            return False
        
        for dataset in datasets:
            if not isinstance(dataset, dict) or 'id' not in dataset:
                return False
        
        return True
    
    @staticmethod
    def validate_api_response_structure(response: Dict[str, Any]) -> bool:
        """Валидация базовой структуры API ответа."""
        required_fields = ['status_code', 'json', 'headers']
        return all(field in response for field in required_fields)
    
    @staticmethod
    def extract_error_details(response: Dict[str, Any]) -> Optional[str]:
        """Извлечение деталей ошибки из ответа API."""
        if response.get('status_code', 200) >= 400:
            json_data = response.get('json', {})
            return json_data.get('error', f"HTTP {response.get('status_code')} error")
        return None


class NetworkResiliencePatterns:
    """
    Паттерны устойчивости к сетевым проблемам.
    
    Реализует Circuit Breaker, Retry, Timeout patterns для интеграционных тестов.
    """
    
    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.is_open = False
    
    @contextmanager
    def circuit_breaker(self):
        """Circuit Breaker pattern для предотвращения cascade failures."""
        if self._should_attempt_request():
            try:
                yield
                self._on_success()
            except Exception as e:
                self._on_failure()
                raise
        else:
            raise NetworkError(503, "Circuit breaker is open")
    
    def _should_attempt_request(self) -> bool:
        """Определяет, следует ли выполнять запрос."""
        if not self.is_open:
            return True
        
        # Проверяем, не пора ли попробовать снова
        if (self.last_failure_time and 
            datetime.now() - self.last_failure_time > timedelta(seconds=self.recovery_timeout)):
            self.is_open = False
            self.failure_count = 0
            return True
        
        return False
    
    def _on_success(self):
        """Обработка успешного запроса."""
        self.failure_count = 0
        self.is_open = False
        self.last_failure_time = None
    
    def _on_failure(self):
        """Обработка неудачного запроса."""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.failure_count >= self.failure_threshold:
            self.is_open = True