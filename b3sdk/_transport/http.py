"""
HttpTransport - HTTP реализация транспорта через requests.

Архитектурное решение:
- Простая реализация через requests (входит в стандартные пакеты)
- Автоматическое добавление Bearer токена
- Базовая retry логика
- Преобразование HTTP ошибок в B3SDK исключения
- История запросов для отладки

TODO (2024-01): Добавить connection pooling когда нагрузка > 100 RPS
"""
import json
import time
import warnings
from collections import deque
from datetime import datetime
from typing import Optional, Dict, Any, List
from urllib.parse import urljoin, urlparse

from b3sdk._types.history import HistoryEntry


try:
    import requests
except ImportError:
    # Fallback для unittest окружения
    requests = None

from b3sdk._types.exceptions import (
    NetworkError, ValidationError, ResourceNotFoundError, PermissionDeniedError, ServerError
)


class HttpTransport:
    """HTTP транспорт для взаимодействия с Big3 API."""
    
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 30.0,
        api_version: str = "v1",
        force_real_requests: bool = False,
        force_mock_mode: bool = False,
        verify_ssl: bool = True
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
            force_mock_mode: Принудительно использовать mock режим
                - False (default): стандартное поведение
                - True: всегда использовать mock режим (приоритет над force_real_requests)
            verify_ssl: Проверять SSL сертификаты
                - True (default): проверять SSL сертификаты (безопасно)
                - False: отключить проверку SSL (для самоподписанных сертификатов)
        """
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.timeout = timeout
        self.api_version = api_version
        self._force_real_requests = force_real_requests  # Инкапсуляция
        self._force_mock_mode = force_mock_mode  # Явный mock режим
        self.verify_ssl = verify_ssl  # Сохраняем параметр SSL верификации
        self._session = None  # Для переиспользования соединений
        self._owns_session = False  # Флаг владения session для правильного закрытия
        
        # История запросов с ограничением в 1000 записей
        self._request_history: deque = deque(maxlen=1000)
        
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
        # Явный mock режим имеет высший приоритет
        if self._force_mock_mode:
            return True
            
        # Явный контроль реальных запросов
        if self._force_real_requests:
            return False
        
        # Временная обратная совместимость с deprecation warning
        if 'test' in url.lower():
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
        
        # Записываем начало запроса для измерения времени
        start_time = time.time()
        timestamp = datetime.now().isoformat()
        
        # Подготовка записи для истории
        history_entry: HistoryEntry = {
            "timestamp": timestamp,
            "method": method.upper(),
            "url": url,
            "params": params or {},
            "status_code": None,
            "response_time_ms": None,
            "error": None
        }
        
        # Делегирование решения о режиме специализированному методу
        if requests is None or self._should_use_mock(url):
            # Предупреждение при каждом mock запросе
            # Извлекаем путь для более читаемого сообщения
            parsed = urlparse(url)
            path_info = parsed.path if parsed.path else "/"
            
            warnings.warn(
                f"🔄 Mock режим: {method.upper()} {path_info} → используются тестовые данные "
                f"(реальный запрос к {parsed.netloc} не выполняется)",
                UserWarning,
                stacklevel=3
            )
            result = self._mock_request(method, url, params, json, request_headers)
            # Сохраняем в историю для mock запросов
            history_entry["status_code"] = result.get("status_code", 200)
            history_entry["response_time_ms"] = (time.time() - start_time) * 1000
            self._request_history.append(history_entry)
            return result
        
        try:
            # Создаем session для переиспользования соединений (решает ResourceWarning)
            if self._session is None and requests is not None:
                self._session = requests.Session()
                self._owns_session = True  # Мы создали session, мы его закроем

            # Выполнение запроса через session
            session = self._session if self._session else requests

            response = session.request(
                method=method.upper(),
                url=url,
                params=params,
                json=json,
                headers=request_headers,
                timeout=self.timeout,
                verify=self.verify_ssl  # Передаем параметр SSL верификации
            )

            # Парсинг ответа
            try:
                response_json = response.json()
                
                # Отладочный вывод закомментирован
                # if method == "GET":
                #     print(f"GET ответ от сервера {response.status_code}, Content-Length: {response.headers.get('Content-Length')}, Data: {response_json}")
                # elif isinstance(response_json, list):
                #     for i in response_json:
                #         print(i)
                # else:
                #     print("Ответ от сервера", response.status_code, response_json)
                    
            except ValueError:
                # Если тело пустое или не JSON
                response_json = {}
            
            result = {
                'success': response.status_code < 400,
                'status_code': response.status_code,
                'json': response_json,
                'headers': dict(response.headers)
            }
            
            # Сохраняем успешный запрос в историю
            history_entry["status_code"] = response.status_code
            history_entry["response_time_ms"] = (time.time() - start_time) * 1000
            self._request_history.append(history_entry)
            
            # Возвращаем структуру результата
            # Адаптер сам решит как обработать ошибки
            return result
            
        except requests.exceptions.ReadTimeout as e:
            # Специальная обработка таймаута чтения
            history_entry["error"] = f"Read timeout after {self.timeout}s"
            history_entry["response_time_ms"] = (time.time() - start_time) * 1000
            self._request_history.append(history_entry)
            
            # Более информативное сообщение об ошибке
            error_msg = (f"Запрос превысил таймаут {self.timeout}с. "
                        f"URL: {url}, метод: {method}, параметры: {params}")
            raise NetworkError(0, error_msg)
            
        except requests.exceptions.RequestException as e:
            # Сохраняем ошибку в историю
            history_entry["error"] = str(e)
            history_entry["response_time_ms"] = (time.time() - start_time) * 1000
            self._request_history.append(history_entry)
            
            raise NetworkError(0, f"Network error: {e}")
        except Exception as e:
            # Сохраняем любую другую ошибку в историю
            history_entry["error"] = str(e)
            history_entry["response_time_ms"] = (time.time() - start_time) * 1000
            self._request_history.append(history_entry)
            
            raise
    
    def _handle_http_error(self, status_code: int, response_json: Dict[str, Any]) -> None:
        """Преобразование HTTP ошибок в B3SDK исключения."""
        error_message = response_json.get('error', f'HTTP {status_code} error')
        
        if status_code == 400:
            validation_errors = response_json.get('validation_errors', {})
            raise ValidationError(validation_errors, error_message)
        elif status_code == 404:
            raise ResourceNotFoundError('Resource', 'unknown')
        elif status_code == 403:
            required_permission = response_json.get('required_permission', 'unknown')
            raise PermissionDeniedError(required_permission, error_message)
        elif status_code == 500:
            raise ServerError(status_code, str(response_json))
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
        """Mock поведение для unittest окружения с реальными схемами датасетов."""
        # Различные ответы в зависимости от типа запроса
        if method.upper() == 'DELETE':
            # DELETE операции возвращают пустой ответ
            return {
                'success': True,
                'status_code': 204,
                'json': {},
                'headers': {'Content-Type': 'application/json'}
            }
        
        # Определяем тип датасета из URL
        dataset_type = self._extract_dataset_type_from_url(url)
        
        # Специальная обработка для test_connection endpoint
        if url.endswith('/api/') and method.upper() == 'GET':
            # Возвращаем список доступных датасетов для /api/
            return {
                'success': True,
                'status_code': 200,
                'json': {
                    'territories': 'http://api.test.com/api/territories/',
                    'company': 'http://api.test.com/api/company/',
                    'users': 'http://api.test.com/api/users/'
                },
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
                mock_data = self._get_mock_single_object(dataset_type)
                return {
                    'success': True,
                    'status_code': 200,
                    'json': mock_data,
                    'headers': {'Content-Type': 'application/json'}
                }
            elif url.endswith('/'):
                # GET запрос к коллекции
                # Проверяем есть ли filter_expression (это simple_filter)
                if params and 'filter_expression' in params:
                    mock_data = self._get_mock_filtered_data(dataset_type)
                    return {
                        'success': True,
                        'status_code': 200,
                        'json': {'data': mock_data},
                        'headers': {'Content-Type': 'application/json'}
                    }
                else:
                    # Обычный list запрос
                    mock_data = self._get_mock_list_data(dataset_type)
                    return {
                        'success': True,
                        'status_code': 200,
                        'json': {
                            'count': len(mock_data),
                            'next': None,
                            'previous': None,
                            'results': mock_data
                        },
                        'headers': {'Content-Type': 'application/json'}
                    }
        
        # Для POST запросов (создание) возвращаем данные из запроса + ID
        if method.upper() == 'POST' and json:
            result_data = dict(json)
            result_data['id'] = 1
            return {
                'success': True,
                'status_code': 201,
                'json': result_data,
                'headers': {'Content-Type': 'application/json'}
            }
        
        # Для PUT запросов (обновление) возвращаем обновленные данные
        if method.upper() == 'PUT' and json:
            result_data = dict(json)
            result_data['id'] = 1
            return {
                'success': True,
                'status_code': 200,
                'json': result_data,
                'headers': {'Content-Type': 'application/json'}
            }
        
        # Возвращаем базовый ответ для остальных операций
        mock_data = self._get_mock_single_object(dataset_type)
        return {
            'success': True,
            'status_code': 200,
            'json': mock_data,
            'headers': {'Content-Type': 'application/json'}
        }
    
    def _extract_dataset_type_from_url(self, url: str) -> str:
        """Извлекает тип датасета из URL."""
        # URL format: /api/wf__<dataset_code>__<model>/
        import re
        match = re.search(r'/wf__([^_]+)__([^/]+)/', url)
        if match:
            dataset_code = match.group(1)
            return dataset_code
        
        # Fallback - пытаемся найти известные датасеты в URL
        if 'participants' in url:
            return 'participants'
        elif 'regions' in url:
            return 'regions'
        elif 'employees' in url:
            return 'employees'
        elif 'boroughs' in url:
            return 'boroughs'
        elif 'type_company' in url:
            return 'type_company'
        elif 'okved' in url:
            return 'okved'
        
        return 'unknown'
    
    def _get_mock_single_object(self, dataset_type: str) -> Dict[str, Any]:
        """Возвращает mock данные для одного объекта указанного типа."""
        if dataset_type == 'participants':
            return {
                'id': 1,
                'name': 'ООО Московская компания',
                'short_name': 'Моск компания',
                'full_name': 'Общество с ограниченной ответственностью Московская компания',
                'ownership_mode': 'ООО',
                'inn': '7707123456',
                'kpp': '770701001',
                'ogrn': '1027700123456',
                'is_active': True,
                'is_resident': True,
                'registration_date': '2020-01-15'
            }
        elif dataset_type == 'regions':
            return {
                'id': 1,
                'name': 'Московская область',
                'code': '50',
                'federal_district': 'Центральный федеральный округ'
            }
        elif dataset_type == 'employees':
            return {
                'id': 1,
                'name': 'Иванов Иван Иванович',
                'position': 'Менеджер',
                'participant': 1,
                'is_active': True
            }
        elif dataset_type == 'boroughs':
            return {
                'id': 1,
                'name': 'Москва',
                'region': 1,
                'population': 12000000
            }
        elif dataset_type == 'type_company':
            return {
                'id': 1,
                'name': 'Производственная компания',
                'code': 'manufacturing'
            }
        elif dataset_type == 'okved':
            return {
                'id': 1,
                'name': 'Производство пищевых продуктов',
                'code': '10.10'
            }
        else:
            # Fallback для неизвестных датасетов
            return {'id': 1, 'name': 'test'}
    
    def _get_mock_list_data(self, dataset_type: str) -> list:
        """Возвращает mock данные для списка объектов указанного типа."""
        single_object = self._get_mock_single_object(dataset_type)
        # Создаем второй объект с измененными данными
        second_object = dict(single_object)
        second_object['id'] = 2
        
        if dataset_type == 'participants':
            second_object['name'] = 'ПАО Российская компания'
            second_object['ownership_mode'] = 'ПАО'
            second_object['inn'] = '7707654321'
        elif dataset_type == 'regions':
            second_object['name'] = 'Ленинградская область'
            second_object['code'] = '47'
        elif dataset_type == 'employees':
            second_object['name'] = 'Петров Петр Петрович'
            second_object['position'] = 'Директор'
        elif dataset_type == 'boroughs':
            second_object['name'] = 'Санкт-Петербург'
            second_object['population'] = 5000000
        else:
            second_object['name'] = 'test2'
        
        return [single_object, second_object]
    
    def _get_mock_filtered_data(self, dataset_type: str) -> list:
        """Возвращает mock данные для фильтрованного запроса."""
        # Для filtered запросов возвращаем те же данные что и для списка
        # но можем в будущем добавить логику фильтрации
        return self._get_mock_list_data(dataset_type)
    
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
    
    def get_request_history(self, last: Optional[int] = None) -> List[HistoryEntry]:
        """
        Получить историю запросов.
        
        Args:
            last: Количество последних записей. None = вся история.
            
        Returns:
            Список запросов в обратном хронологическом порядке.
            
        Note:
            Thread-safe операция за счет атомарного копирования deque.
        """
        # Thread-safe копирование через list() и последующий reverse
        history_copy = list(self._request_history)
        history_copy.reverse()
        
        if last is not None:
            return history_copy[:last]
        
        return history_copy
