"""
B3Client - единая точка входа для работы с Big3 Platform API.

Архитектурное решение:
- Простая инициализация с минимумом параметров
- Ленивое создание DatasetRepository для каждого dataset
- Автоматическое создание HttpTransport если не передан
- Следование принципу черного ящика
- Поддержка различных методов авторизации через фабричные методы

Example:
    # Способ 1: Готовый токен (обратная совместимость)
    client = B3Client("https://api.big3.ru", token="your_token")
    
    # Способ 2: Через фабричные методы
    client = B3Client.from_token("https://api.big3.ru", "your_token")
    client = B3Client.from_credentials("https://api.big3.ru", "user@email.com", "password")
    client = B3Client.from_jwt("https://api.big3.ru", jwt_payload, private_key)
    
    # Использование одинаково для всех способов
    territories = client.dataset("territories")
    territory = territories.get(123)
"""
from __future__ import annotations

import time
from typing import Optional, Dict, Any, Union, List, TYPE_CHECKING
from b3sdk._transport.base import Transport
from b3sdk._transport.http import HttpTransport
from b3sdk._transport.authenticated import AuthenticatedTransport
from b3sdk._transport.auth.base import AuthProvider
from b3sdk._transport.auth.token import TokenAuthProvider
from b3sdk._transport.auth.credentials import CredentialsAuthProvider
from b3sdk._transport.auth.jwt import JWTAuthProvider
from b3sdk._core.dataset_service import DatasetRepository
from b3sdk._core.dataset_registry import DatasetRegistry
from b3sdk._types.exceptions import SchemaNotFoundError
from b3sdk._types.history import HistoryEntry

# Импорты только для type checking чтобы избежать циклических зависимостей
if TYPE_CHECKING:
    from b3sdk._core.platform.client import B3PlatformClient


class B3Client:
    """
    Клиент для работы с Big3 Platform API.
    
    Основной интерфейс для выполнения операций с datasets,
    управления интеграциями и обработки событий.
    
    Examples:
        # Platform operations
        client = B3Client.from_token("https://api.big3.ru", "your_token")
        
        # Проверка существования всех датасетов
        for code in ['USERS', 'ORDERS', 'PRODUCTS']:
            dataset = client.dataset(code)
            exists = dataset.b3platform.exists()
            print(f"{code}: {'существует' if exists else 'не найден'}")
        
        # Создание недостающих датасетов
        dataset = client.dataset('USERS')
        result = dataset.b3platform.push()
        if result.success:
            print(result.message)
        
        # Валидация схемы датасета
        validation = dataset.b3platform.validate()
        if not validation.is_valid:
            print(validation.get_error_summary())
    """
    
    def __init__(
        self,
        base_url: str,
        token: Optional[str] = None,
        *,
        auth_provider: Optional[AuthProvider] = None,
        api_version: str = "v1",
        timeout: float = 30.0,
        transport: Optional[Transport] = None
    ):
        """
        Инициализация клиента B3SDK.
        
        Args:
            base_url: Базовый URL API (например: https://api.big3.ru)
            token: Bearer токен для авторизации (обратная совместимость)
            auth_provider: Провайдер авторизации (новый способ)
            api_version: Версия API (по умолчанию "v1")
            timeout: Таймаут запросов в секундах
            transport: Кастомный транспорт (опционально)
            
        Example:
            >>> # Старый способ (обратная совместимость)
            >>> client = B3Client("https://api.big3.ru", token="your_token")
            >>> 
            >>> # Новый способ через auth_provider
            >>> auth = TokenAuthProvider("your_token")
            >>> client = B3Client("https://api.big3.ru", auth_provider=auth)
        """
        if token and auth_provider:
            raise ValueError("Нельзя использовать одновременно token и auth_provider")
        
        if not token and not auth_provider:
            raise ValueError("Необходимо указать token или auth_provider")
            
        self.base_url = base_url
        self.token = token  # Сохраняем для обратной совместимости
        self.api_version = api_version
        self.timeout = timeout
        
        # Если передан token, создаем TokenAuthProvider
        if token:
            auth_provider = TokenAuthProvider(token)
        
        # Сохраняем auth_provider
        self._auth_provider = auth_provider
        
        # Ленивая инициализация транспорта
        self._transport = transport
        self._dataset_repositories: Dict[str, DatasetRepository] = {}
        self._b3platform_client = None  # ДОБАВИТЬ ЭТУ СТРОКУ
    
    @property
    def transport(self) -> Transport:
        """Получение транспорта с ленивой инициализацией."""
        if self._transport is None:
            # Создаем базовый HttpTransport
            base_transport = HttpTransport(
                base_url=self.base_url,
                token="",  # Токен теперь управляется через AuthProvider
                timeout=self.timeout,
                api_version=self.api_version
            )
            
            # Оборачиваем в AuthenticatedTransport
            self._transport = AuthenticatedTransport(base_transport, self._auth_provider)
            
        return self._transport
    
    @property
    def b3platform(self) -> B3PlatformClient:
        """
        Клиент для операций с удалённым проектом на Платформе Б3.
        
        Lazy initialization - создается при первом обращении.
        
        Returns:
            B3PlatformClient: Клиент для platform operations
            
        Example:
            >>> client = B3Client(token="...")
            >>> result = client.b3platform.get_dataset("orders")
            >>> print(f"Dataset saved to: {result.saved_path}")
        """
        if self._b3platform_client is None:
            self._b3platform_client = self._create_platform_client()
        return self._b3platform_client
    
    def _create_platform_client(self) -> B3PlatformClient:
        """Фабричный метод для создания platform client."""
        from b3sdk._core.platform.client import B3PlatformClient
        from b3sdk._core.platform.adapter import PortalBuilderAdapter
        
        adapter = PortalBuilderAdapter(
            transport=self.transport,
            api_prefix="/api/portal-builder"
        )
        return B3PlatformClient(adapter)
    
    def dataset(self, dataset_code: str, model_name: Optional[str] = None) -> DatasetRepository:
        """
        Получение репозитория для работы с указанным dataset.
        
        Args:
            dataset_code: Код dataset (DocType.code) без префикса wf__
            model_name: Deprecated parameter, will raise ValueError if provided
            
        Returns:
            DatasetRepository для выполнения CRUD операций
        
        Raises:
            SchemaNotFoundError: Если схема для dataset не найдена
            ValueError: Если передан параметр model_name
            
        Example:
            >>> # Схема должна быть в ./datasets/ или ~/datasets/
            >>> territories = client.dataset("territories")
            >>> 
            >>> # Доступ к Platform API через property
            >>> dataset = client.dataset("users")
            >>> 
            >>> # Проверить существование в платформе
            >>> if dataset.b3platform.exists():
            ...     print("Dataset exists in platform")
            >>> 
            >>> # Отправить схему датасета на платформу (идемпотентно)
            >>> result = dataset.b3platform.push()
            >>> print(result.message)
            >>> 
            >>> # Валидировать схему датасета
            >>> validation = dataset.b3platform.validate()
            >>> if not validation.is_valid:
            ...     for error in validation.errors:
            ...         print(f"{error.field}: {error.message}")
        """
        # Проверяем что model_name не используется
        if model_name is not None:
            raise ValueError("model_name is deprecated. Use dataset_code only. Model name is now determined from the dataset schema.")
        
        # Ключ кеша теперь без model_name (он всегда из схемы)
        cache_key = dataset_code
        
        if cache_key not in self._dataset_repositories:
            # Загружаем схему через DatasetRegistry
            schema = DatasetRegistry.get_schema(dataset_code)
            
            if schema is None:
                raise SchemaNotFoundError(dataset_code)
            
            self._dataset_repositories[cache_key] = DatasetRepository(
                dataset_code=dataset_code,
                transport=self.transport,
                schema=schema
            )
        
        return self._dataset_repositories[cache_key]
    
    def get_available_schemas(self) -> Dict[str, Any]:
        """
        Получение списка доступных схем датасетов.
        
        Returns:
            Словарь с доступными схемами {dataset_code: DatasetSchema}
            
        Example:
            >>> schemas = client.get_available_schemas()
            >>> for code, schema in schemas.items():
            ...     print(f"{code}: {schema.dataset_name}")
        """
        try:
            return DatasetRegistry.discover_datasets()
        except Exception:
            # Если схем нет, возвращаем пустой словарь
            return {}
    
    
    @classmethod
    def from_token(
        cls, 
        base_url: str, 
        token: str, 
        *,
        use_mock: Optional[bool] = None,
        verify_ssl: bool = True,
        **kwargs
    ) -> 'B3Client':
        """
        Создание клиента с готовым Bearer токеном.
        
        Args:
            base_url: Базовый URL API  
            token: Готовый Bearer токен
            use_mock: Режим работы транспорта:
                - None (default): автоопределение по URL (deprecated)
                - False: всегда реальные запросы
                - True: всегда mock режим
            verify_ssl: Проверять SSL сертификаты (default: True)
            **kwargs: Дополнительные параметры для B3Client
            
        Returns:
            Настроенный B3Client
            
        Example:
            >>> client = B3Client.from_token("https://api.big3.ru", "abc123...")
            >>> # Отключение SSL проверки для самоподписанных сертификатов
            >>> client = B3Client.from_token("https://api.big3.ru", "abc123...", verify_ssl=False)
        """
        # Преобразование пользовательского параметра в системные флаги
        force_real_requests = (use_mock is False)
        force_mock_mode = (use_mock is True)
        
        auth_provider = TokenAuthProvider(token)
        
        # Создание transport с контролем режима и SSL верификации
        base_transport = HttpTransport(
            base_url=base_url,
            token="",  # Управляется через AuthProvider
            timeout=kwargs.get('timeout', 30.0),
            force_real_requests=force_real_requests,
            force_mock_mode=force_mock_mode,
            verify_ssl=verify_ssl
        )
        
        transport = AuthenticatedTransport(base_transport, auth_provider)
        
        # Удаляем verify_ssl из kwargs, чтобы не передавать его в конструктор B3Client
        kwargs.pop('verify_ssl', None)
        
        return cls(base_url, auth_provider=auth_provider, transport=transport, **kwargs)
        
    @classmethod
    def from_credentials(
        cls, 
        base_url: str, 
        username: str, 
        password: str,
        *,
        use_mock: Optional[bool] = None,
        verify_ssl: bool = True,
        timeout: float = 30.0,
        **kwargs
    ) -> 'B3Client':
        """
        Создание клиента с авторизацией через логин/пароль.
        
        Args:
            base_url: Базовый URL API
            username: Имя пользователя
            password: Пароль
            use_mock: Режим работы транспорта:
                - None (default): автоопределение по URL (deprecated)
                - False: всегда реальные запросы
                - True: всегда mock режим
            verify_ssl: Проверять SSL сертификаты (default: True)
            timeout: Таймаут запросов в секундах
            **kwargs: Дополнительные параметры для B3Client
            
        Returns:
            Настроенный B3Client
            
        Example:
            # Для интеграционных тестов
            client = B3Client.from_credentials(
                "https://app.test.oc.big3.ru",
                "admin",
                "password",
                use_mock=False  # Явно указываем использовать реальные запросы
            )
            
            # Отключение SSL проверки
            client = B3Client.from_credentials(
                "https://api.example.com",
                "admin",
                "password",
                verify_ssl=False
            )
        """
        # Преобразование пользовательского параметра в системные флаги
        force_real_requests = (use_mock is False)
        force_mock_mode = (use_mock is True)
        
        # Создание auth provider с поддержкой мокирования
        if use_mock is True:
            # Используем mock HTTP клиент для авторизации
            from b3sdk._transport.auth.mock_http import MockHttpClient
            http_client = MockHttpClient()
        else:
            http_client = None  # Будет использован дефолтный httpx.Client
            
        auth_provider = CredentialsAuthProvider(
            base_url, 
            username, 
            password,
            http_client=http_client
        )
        
        # Создание transport с контролем режима и SSL верификации
        base_transport = HttpTransport(
            base_url=base_url,
            token="",  # Управляется через AuthProvider
            timeout=timeout,
            force_real_requests=force_real_requests,
            force_mock_mode=force_mock_mode,
            verify_ssl=verify_ssl
        )
        
        transport = AuthenticatedTransport(base_transport, auth_provider)
        
        # Удаляем verify_ssl из kwargs, чтобы не передавать его в конструктор B3Client
        kwargs.pop('verify_ssl', None)
        
        return cls(base_url, auth_provider=auth_provider, transport=transport, **kwargs)
        
    @classmethod  
    def from_jwt(
        cls,
        base_url: str,
        jwt_payload: Dict[str, Any],
        private_key: Union[str, bytes],
        *,
        use_mock: Optional[bool] = None,
        verify_ssl: bool = True,
        **kwargs
    ) -> 'B3Client':
        """
        Создание клиента с JWT сквозной авторизацией.
        
        Args:
            base_url: Базовый URL API
            jwt_payload: Данные для JWT (user, roles, org и т.д.)
            private_key: Приватный ключ для подписи JWT (строка или байты)
            use_mock: Режим работы транспорта:
                - None (default): автоопределение по URL (deprecated)
                - False: всегда реальные запросы
                - True: всегда mock режим
            verify_ssl: Проверять SSL сертификаты (default: True)
            **kwargs: Дополнительные параметры для B3Client
            
        Returns:
            Настроенный B3Client
            
        Example:
            >>> payload = {
            ...     "user": {"esiaId": "123", "email": "user@example.com"},
            ...     "roles": ["carrier_company"],
            ...     "org": {"inn": "123456789"}
            ... }
            >>> client = B3Client.from_jwt(
            ...     "https://api.big3.ru",
            ...     payload, 
            ...     private_key_content
            ... )
            >>> # Отключение SSL проверки
            >>> client = B3Client.from_jwt(
            ...     "https://api.big3.ru",
            ...     payload,
            ...     private_key_content,
            ...     verify_ssl=False
            ... )
        """
        # Преобразование пользовательского параметра в системные флаги
        force_real_requests = (use_mock is False)
        force_mock_mode = (use_mock is True)
        
        auth_provider = JWTAuthProvider(base_url, jwt_payload, private_key)
        
        # Создание transport с контролем режима и SSL верификации
        base_transport = HttpTransport(
            base_url=base_url,
            token="",  # Управляется через AuthProvider
            timeout=kwargs.get('timeout', 30.0),
            force_real_requests=force_real_requests,
            force_mock_mode=force_mock_mode,
            verify_ssl=verify_ssl
        )
        
        transport = AuthenticatedTransport(base_transport, auth_provider)
        
        # Удаляем verify_ssl из kwargs, чтобы не передавать его в конструктор B3Client
        kwargs.pop('verify_ssl', None)
        
        return cls(base_url, auth_provider=auth_provider, transport=transport, **kwargs)
    
    
    def get_dataset_structure(self, dataset_code: str) -> Dict[str, Any]:
        """
        Получение структуры dataset.
        
        Args:
            dataset_code: Код dataset
            
        Returns:
            Структура dataset со схемой полей
            
        Example:
            >>> structure = client.get_dataset_structure("territories")
            >>> print(structure["name"])  # "Территории"
            >>> for field_name, field_info in structure["fields"].items():
            ...     print(f"{field_name}: {field_info['type']}")
        """
        try:
            # Загружаем схему через DatasetRegistry
            schema = DatasetRegistry.get_schema(dataset_code)
            
            if schema is None:
                return self._empty_structure(dataset_code)
            
            # Используем публичный API схемы
            return {
                "code": dataset_code,
                "name": schema.dataset_name,
                "description": schema.get_description(),
                "fields": self._extract_fields_info(schema)
            }
            
        except SchemaNotFoundError:
            # Graceful degradation при отсутствии схемы
            return self._empty_structure(dataset_code)
    
    def get_request_history(self, last: Optional[int] = None) -> List[HistoryEntry]:
        """
        Получить историю HTTP запросов этого клиента.
        
        Args:
            last: Количество последних запросов (None = все)
            
        Returns:
            Список запросов с информацией о каждом
            
        Example:
            >>> history = client.get_request_history(last=5)
            >>> for req in history:
            ...     print(f"{req['method']} {req['url']} -> {req['status_code']}")
            
        Note:
            Если транспорт еще не создан (нет запросов), возвращает пустой список
            без инициализации транспорта для экономии ресурсов.
        """
        # Проверяем существование транспорта без его создания
        if self._transport is None:
            return []
        
        return self.transport.get_request_history(last=last)
    
    def test_connection(self) -> Dict[str, Any]:
        """
        Проверить подключение к API.
        
        Выполняет тестовый запрос к API для проверки:
        - Доступности сервера
        - Корректности авторизации
        
        Returns:
            Словарь с информацией о подключении
            
        Example:
            >>> status = client.test_connection()
            >>> if status['status'] == 'ok':
            ...     print(f"API доступен")
            ...     print(f"Время ответа: {status['response_time_ms']}ms")
            >>> else:
            ...     print(f"Ошибка: {status['error_message']}")
        """
        # Endpoint для проверки подключения
        endpoint = '/api/'
        
        # Измеряем время выполнения
        start_time = time.time()
        
        try:
            # Выполняем легковесный GET запрос
            response = self.transport.request(
                'GET',
                endpoint,
                headers={'X-Connection-Test': 'true'}
            )
            
            # Вычисляем время ответа
            response_time_ms = (time.time() - start_time) * 1000
            
            # Формируем успешный ответ
            return {
                "status": "ok",
                "response_time_ms": response_time_ms,
                "auth_valid": True,
                "endpoint": endpoint
            }
            
        except Exception as e:
            # Вычисляем время даже при ошибке
            response_time_ms = (time.time() - start_time) * 1000
            
            # Определяем тип ошибки
            error_type = self._classify_connection_error(e)
            
            # Формируем ответ с ошибкой
            return {
                "status": "error",
                "error_message": str(e),
                "error_type": error_type,
                "endpoint": endpoint
            }
    
    def is_connected(self) -> bool:
        """
        Простая проверка доступности API.
        
        Returns:
            True если API доступен, False в противном случае
            
        Example:
            >>> if client.is_connected():
            ...     print("API доступен")
            ... else:
            ...     print("Проблемы с подключением")
        """
        try:
            result = self.test_connection()
            return result.get('status') == 'ok'
        except Exception:
            # Обрабатываем любые неожиданные исключения
            return False
    
    def _classify_connection_error(self, error: Exception) -> str:
        """
        Классифицирует тип ошибки подключения.
        
        Args:
            error: Исключение для классификации
            
        Returns:
            Тип ошибки: 'network', 'auth', 'server'
        """
        from b3sdk._types.exceptions import (
            NetworkError, PermissionDeniedError, AuthenticationError,
            TokenExpiredError, InvalidCredentialsError, JWTError,
            ServerError
        )
        
        # Проверяем тип исключения
        if isinstance(error, NetworkError):
            return 'network'
        elif isinstance(error, (PermissionDeniedError, AuthenticationError, 
                              TokenExpiredError, InvalidCredentialsError, JWTError)):
            return 'auth'
        elif isinstance(error, ServerError):
            return 'server'
        else:
            # По умолчанию считаем сетевой ошибкой
            return 'network'
    
    def close(self):
        """Закрывает все ресурсы клиента и освобождает соединения."""
        # Закрываем транспорт если он создан
        if self._transport is not None:
            # Проверяем есть ли метод close у транспорта
            if hasattr(self._transport, 'close'):
                self._transport.close()
            # Для AuthenticatedTransport нужно закрыть базовый транспорт
            elif hasattr(self._transport, 'base_transport'):
                base = self._transport.base_transport
                if hasattr(base, 'close'):
                    base.close()
    
    def __enter__(self):
        """Context manager входа."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager выхода - закрывает ресурсы."""
        self.close()
    
    def __del__(self):
        """Закрытие ресурсов при удалении объекта."""
        try:
            self.close()
        except Exception:
            pass  # Игнорируем ошибки при сборке мусора
    
    def _empty_structure(self, dataset_code: str) -> Dict[str, Any]:
        """
        Создает пустую структуру датасета.
        
        Используется когда схема не найдена для graceful degradation.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            Словарь с базовой структурой
        """
        return {
            "code": dataset_code,
            "name": dataset_code.replace('_', ' ').title(),
            "fields": {},
            "description": None
        }
    
    def _extract_field_info(self, field) -> Dict[str, Any]:
        """
        Извлекает информацию о поле.
        
        Args:
            field: Объект Field из схемы
            
        Returns:
            Словарь с информацией о поле
        """
        field_info = {
            "type": field.type_string,
            "required": field.required
        }
        
        # Добавляем опциональные поля из метаданных
        if field.metadata:
            # Описание поля
            if "description" in field.metadata:
                field_info["description"] = field.metadata["description"]
                
            # Варианты значений
            # Поддерживаем два названия для обратной совместимости:
            # - choices (предпочтительное)
            # - enum_values (legacy)
            if "choices" in field.metadata:
                field_info["choices"] = field.metadata["choices"]
            elif "enum_values" in field.metadata:
                field_info["choices"] = field.metadata["enum_values"]
                
        return field_info
    
    def _extract_fields_info(self, schema) -> Dict[str, Dict[str, Any]]:
        """
        Извлекает информацию о всех полях из схемы.
        
        Фильтрует служебные поля (начинающиеся с _).
        
        Args:
            schema: Объект DatasetSchema
            
        Returns:
            Словарь где ключ - код поля, значение - информация о поле
        """
        fields_info = {}
        fields = schema.get_fields()
        
        for field in fields:
            # Фильтруем служебные поля
            if field.code.startswith('_'):
                continue
                
            fields_info[field.code] = self._extract_field_info(field)
            
        return fields_info
    
    def __repr__(self) -> str:
        """Строковое представление клиента."""
        return f"B3Client(base_url='{self.base_url}', api_version='{self.api_version}')"
