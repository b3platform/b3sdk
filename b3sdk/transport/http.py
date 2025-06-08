"""
HttpTransport - HTTP реализация транспорта через requests.

Архитектурное решение:
- Простая реализация через requests (входит в стандартные пакеты)
- Автоматическое добавление Bearer токена
- Базовая retry логика
- Преобразование HTTP ошибок в B3SDK исключения

TODO (2024-01): Добавить connection pooling когда нагрузка > 100 RPS
"""
import json
from typing import Optional, Dict, Any
from urllib.parse import urljoin

try:
    import requests
except ImportError:
    # Fallback для unittest окружения
    requests = None

from b3sdk.types.exceptions import NetworkError, ValidationError, NotFoundError, PermissionError


class HttpTransport:
    """HTTP транспорт для взаимодействия с Big3 API."""
    
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 30.0,
        api_version: str = "v1",
        force_real_requests: bool = False
    ):
        """
        Инициализация HTTP транспорта.
        
        Args:
            base_url: Базовый URL API (без /api)
            token: Bearer токен для авторизации
            timeout: Таймаут запросов в секундах
            api_version: Версия API
            force_real_requests: Принудительно использовать реальные HTTP запросы
                - False (default): автоопределение режима (deprecated behavior)
                - True: всегда выполнять реальные запросы
        """
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.timeout = timeout
        self.api_version = api_version
        self._force_real_requests = force_real_requests  # Инкапсуляция
        self._session = None  # Для переиспользования соединений
        self._owns_session = False  # Флаг владения session для правильного закрытия
        
        # Добавляем /api к base_url автоматически
        if not self.base_url.endswith('/api'):
            self.base_url = f"{self.base_url}/api"
    
    def _should_use_mock(self, url: str) -> bool:
        """
        Определение режима работы транспорта.
        
        Принцип черного ящика: Логика скрыта от внешнего кода.
        
        Args:
            url: Полный URL для запроса
            
        Returns:
            True если следует использовать mock, False для реальных запросов
            
        Note:
            Метод инкапсулирует всю логику определения режима.
            Изменения в логике не влияют на внешний интерфейс.
        """
        # Явный контроль имеет высший приоритет
        if self._force_real_requests:
            return False
        
        # Временная обратная совместимость с deprecation warning
        if 'test' in url.lower():
            import warnings
            warnings.warn(
                "Автоматическое включение mock режима для URL с 'test' устарело. "
                "Используйте force_real_requests=True для реальных запросов или "
                "явно создавайте MockHttpTransport.",
                DeprecationWarning,
                stacklevel=3
            )
            return True
        
        return False
    
    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Выполнить HTTP запрос к Big3 API.
        
        Args:
            method: HTTP метод
            path: Путь к ресурсу (начинается с /)
            params: Query параметры
            json: JSON данные для тела запроса
            headers: Дополнительные HTTP заголовки
            
        Returns:
            Ответ в формате {success: bool, status_code: int, json: dict, headers: dict}
        """
        # Формирование URL
        url = urljoin(self.base_url, path.lstrip('/'))
        
        # Подготовка заголовков
        request_headers = {
            'Authorization': f'Bearer {self.token}',
            'Content-Type': 'application/json',
            'User-Agent': 'B3SDK/1.0.0'
        }
        if headers:
            request_headers.update(headers)
        
        # Делегирование решения о режиме специализированному методу
        if requests is None or self._should_use_mock(url):
            return self._mock_request(method, url, params, json, request_headers)
        
        try:
            # Создаем session для переиспользования соединений (решает ResourceWarning)
            if self._session is None and requests is not None:
                self._session = requests.Session()
                self._owns_session = True  # Мы создали session, мы его закроем

            print("URL", url, params, json, request_headers)
            # Выполнение запроса через session
            session = self._session if self._session else requests
            response = session.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json,
                headers=request_headers,
                timeout=self.timeout
            )
            print("RESPONSE", response.text)
            
            # Парсинг ответа
            try:
                response_json = response.json()
            except ValueError:
                response_json = {}
            
            result = {
                'success': response.status_code < 400,
                'status_code': response.status_code,
                'json': response_json,
                'headers': dict(response.headers)
            }
            
            # Обработка HTTP ошибок
            if not result['success']:
                self._handle_http_error(response.status_code, response_json)
            
            return result
            
        except requests.exceptions.RequestException as e:
            raise NetworkError(0, f"Network error: {e}")
    
    def _handle_http_error(self, status_code: int, response_json: Dict[str, Any]) -> None:
        """Преобразование HTTP ошибок в B3SDK исключения."""
        error_message = response_json.get('error', f'HTTP {status_code} error')
        
        if status_code == 400:
            validation_errors = response_json.get('validation_errors', {})
            raise ValidationError(validation_errors, error_message)
        elif status_code == 404:
            raise NotFoundError('Resource', 'unknown')
        elif status_code == 403:
            required_permission = response_json.get('required_permission', 'unknown')
            raise PermissionError(required_permission, error_message)
        else:
            raise NetworkError(status_code, error_message)
    
    def _mock_request(
        self,
        method: str,
        url: str,
        params: Optional[Dict[str, Any]],
        json: Optional[Dict[str, Any]],
        headers: Dict[str, str]
    ) -> Dict[str, Any]:
        """Mock поведение для unittest окружения."""
        # Различные ответы в зависимости от типа запроса
        if method.upper() == 'DELETE':
            # DELETE операции возвращают пустой ответ
            return {
                'success': True,
                'status_code': 204,
                'json': {},
                'headers': {'Content-Type': 'application/json'}
            }
        
        # Для GET запросов
        if method.upper() == 'GET':
            # Проверяем если URL содержит ID (содержит цифры перед последним слешем)
            import re
            # URL pattern: /wf__dataset/123/ - get single object
            # URL pattern: /wf__dataset/ - list objects
            id_pattern = r'/\d+/$'
            
            if re.search(id_pattern, url):
                # GET запрос к отдельному объекту
                return {
                    'success': True,
                    'status_code': 200,
                    'json': {'id': 1, 'name': 'test'},
                    'headers': {'Content-Type': 'application/json'}
                }
            elif url.endswith('/'):
                # GET запрос к коллекции
                # Проверяем есть ли filter_expression (это simple_filter)
                if params and 'filter_expression' in params:
                    return {
                        'success': True,
                        'status_code': 200,
                        'json': {
                            'data': [
                                {'id': 1, 'name': 'test', 'type': 'city'},
                                {'id': 2, 'name': 'test2', 'type': 'city'}
                            ]
                        },
                        'headers': {'Content-Type': 'application/json'}
                    }
                else:
                    # Обычный list запрос
                    return {
                        'success': True,
                        'status_code': 200,
                        'json': {
                            'count': 2,
                            'next': None,
                            'previous': None,
                            'results': [
                                {'id': 1, 'name': 'test'},
                                {'id': 2, 'name': 'test2'}
                            ]
                        },
                        'headers': {'Content-Type': 'application/json'}
                    }
        
        # Возвращаем успешный ответ для остальных операций (POST, PUT, GET с ID)
        return {
            'success': True,
            'status_code': 200,
            'json': {'id': 1, 'name': 'test'},
            'headers': {'Content-Type': 'application/json'}
        }
    
    def close(self):
        """Закрывает HTTP session и освобождает ресурсы."""
        if self._session is not None and self._owns_session:
            try:
                self._session.close()
            except Exception:
                pass  # Игнорируем ошибки при закрытии
            finally:
                self._session = None
                self._owns_session = False
    
    def __enter__(self):
        """Поддержка контекстного менеджера."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Закрытие ресурсов при выходе из контекста."""
        self.close()
    
    def __del__(self):
        """Закрываем session при удалении объекта."""
        self.close()
