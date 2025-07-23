"""
Иерархия исключений B3SDK.

Архитектурное решение:
- Простая иерархия с базовым B3SDKException
- Каждое исключение содержит детали для отладки
- Совместимость с unittest.TestCase assertions
"""
from typing import Any, Dict, List, Optional


class B3SDKException(Exception):
    """Базовое исключение для всех ошибок B3SDK."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(B3SDKException):
    """Ошибка валидации данных на стороне API."""
    
    def __init__(self, validation_errors: Dict[str, List[str]], message: str = "Validation failed"):
        super().__init__(message, {'validation_errors': validation_errors})
        self.validation_errors = validation_errors


class ResourceNotFoundError(B3SDKException):
    """Запрашиваемый ресурс не найден."""
    
    def __init__(self, resource_type: str, resource_id: Any):
        message = f"{resource_type} with id {resource_id} not found"
        super().__init__(message, {
            'resource_type': resource_type,
            'resource_id': resource_id
        })





class NetworkError(B3SDKException):
    """Сетевая ошибка при выполнении запроса."""
    
    def __init__(self, status_code: int, message: str):
        super().__init__(message, {'status_code': status_code})
        self.status_code = status_code


class ServerError(B3SDKException):
    """Серверная ошибка при выполнении запроса."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message, {'status_code': status_code})
        self.status_code = status_code


class SchemaValidationError(B3SDKException):
    """Ошибка валидации схемы интеграции."""
    
    def __init__(self, errors: List[str]):
        message = "Schema validation failed: " + "; ".join(errors)
        super().__init__(message, {'errors': errors})
        self.errors = errors


class PermissionDeniedError(B3SDKException):
    """Доступ запрещен - недостаточно прав для выполнения операции."""
    
    def __init__(self, required_permission: str = None, message: str = "Permission denied"):
        """
        Инициализация исключения.
        
        Args:
            required_permission: Требуемое право (опционально для обратной совместимости)
            message: Сообщение об ошибке
        """
        if required_permission is not None:
            super().__init__(message, {'required_permission': required_permission})
            self.required_permission = required_permission
        else:
            super().__init__(message)


class ConfigurationError(B3SDKException):
    """Ошибка конфигурации интеграции."""
    pass


class InitializationError(B3SDKException):
    """Ошибка инициализации интеграции."""
    pass


# Исключения для системы авторизации

class AuthenticationError(B3SDKException):
    """Базовая ошибка авторизации."""
    pass


class TokenExpiredError(AuthenticationError):
    """Токен истек и требует обновления."""
    pass


class InvalidCredentialsError(AuthenticationError):
    """Неверные учетные данные (логин/пароль)."""
    pass


class JWTError(AuthenticationError):
    """Ошибка работы с JWT токенами."""
    pass


# Исключения для работы со схемами датасетов

class SchemaDiscoveryError(B3SDKException):
    """Ошибка обнаружения схемы датасета."""
    
    def __init__(self, message: str, dataset_code: Optional[str] = None, 
                 searched_paths: Optional[List[str]] = None):
        super().__init__(message)
        self.dataset_code = dataset_code
        self.searched_paths = searched_paths or []
    
    @classmethod
    def not_found(cls, dataset_code: str, searched_paths: List[str]) -> 'SchemaDiscoveryError':
        """Создать ошибку для случая, когда схема не найдена."""
        message = (
            f"Schema for dataset '{dataset_code}' not found. "
            f"Searched in: {', '.join(searched_paths)}"
        )
        return cls(message, dataset_code=dataset_code, searched_paths=searched_paths)
    
    @classmethod
    def no_schemas(cls, searched_paths: List[str]) -> 'SchemaDiscoveryError':
        """Создать ошибку для случая, когда не найдено ни одной схемы."""
        message = f"No dataset schemas found. Searched in: {', '.join(searched_paths)}"
        return cls(message, dataset_code=None, searched_paths=searched_paths)


class SchemaConflictError(SchemaDiscoveryError):
    """Конфликт схем - найдено несколько схем для одного датасета."""
    
    def __init__(self, dataset_code: str, conflicting_paths: List[str]):
        self.conflicting_paths = conflicting_paths
        message = (
            f"Multiple schemas found for dataset '{dataset_code}' in: "
            f"{', '.join(conflicting_paths)}. Please remove duplicates."
        )
        super().__init__(message, dataset_code=dataset_code, searched_paths=conflicting_paths)


class SchemaNotFoundError(B3SDKException):
    """Схема датасета не найдена и не может быть загружена."""
    
    def __init__(self, dataset_code: str):
        self.dataset_code = dataset_code
        message = (
            f"Schema for dataset '{dataset_code}' is required but not found. "
            f"Please create a schema file in ./datasets/ or ~/datasets/"
        )
        super().__init__(message)


class DatasetFieldValidationError(B3SDKException):
    """Ошибка валидации поля датасета."""
    
    def __init__(self, field_name: str, message: str, value: Any = None):
        self.field_name = field_name
        self.message = message
        self.value = value
        full_message = f"Validation error in field '{field_name}': {message}"
        super().__init__(full_message)
        # Сохраняем оригинальное сообщение для обратной совместимости
        self.message = message


class DatasetNotFoundError(B3SDKException):
    """Датасет не найден на платформе."""
    pass


class DatasetExistsError(B3SDKException):
    """Датасет или файл уже существует."""
    pass


# Исключения для Query API

class FieldError(B3SDKException):
    """
    Ошибка обращения к несуществующему полю в запросе.
    
    Возникает когда в фильтре используется поле, которого нет в датасете.
    """
    
    def __init__(self, field: str, available_fields: List[str]):
        """
        Инициализация ошибки поля.
        
        Args:
            field: Имя несуществующего поля
            available_fields: Список доступных полей в датасете
        """
        self.field = field
        self.available_fields = available_fields
        super().__init__(f"Field '{field}' does not exist in dataset")


class QueryError(B3SDKException):
    """
    Ошибка в построении или выполнении запроса.
    
    Возникает при синтаксических ошибках в filter_expression или других проблемах запроса.
    """
    
    def __init__(self, message: str, problematic_expression: str = ""):
        """
        Инициализация ошибки запроса.
        
        Args:
            message: Описание ошибки
            problematic_expression: Проблемное выражение фильтра (если доступно)
        """
        self.message = message
        self.problematic_expression = problematic_expression
        super().__init__(message)
