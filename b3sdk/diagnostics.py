"""
Модуль диагностики B3SDK.

Предоставляет инструменты для диагностики и отладки работы с датасетами.
Помогает разработчикам выяснить почему датасет не находится или не загружается.

Основная функциональность:
- Проверка путей поиска датасетов
- Диагностика проблем загрузки схем
- Обнаружение конфликтов имен датасетов
- Информация о времени загрузки и конфигурации

Пример использования:
    >>> from b3sdk.diagnostics import get_registry_diagnostics
    >>> info = get_registry_diagnostics()
    >>> 
    >>> # Проверка загруженных датасетов
    >>> print(f"Найдено датасетов: {len(info['discovered_schemas'])}")
    >>> for dataset_name, path in info['discovered_schemas'].items():
    ...     print(f"  - {dataset_name}: {path}")
    >>> 
    >>> # Диагностика проблем
    >>> if not info['valid_paths']:
    ...     print("ВНИМАНИЕ: Нет доступных путей для поиска датасетов!")
    ...     print(f"Переменная окружения B3SDK_DATASET_PATHS: {info['env_value']}")
"""
import os
from typing import Dict, Any

from b3sdk._core.dataset_registry import DatasetRegistry


def get_registry_diagnostics() -> Dict[str, Any]:
    """
    Получить диагностическую информацию о загрузке схем датасетов.
    
    Помогает выяснить почему датасет не находится или не загружается.
    Функция безопасна и не падает даже при ошибках загрузки схем.
    
    Returns:
        Словарь с диагностической информацией:
        
        - **configured_paths** (List[str]): Все пути из конфигурации (включая несуществующие)
        - **valid_paths** (List[str]): Только существующие и доступные для чтения пути
        - **discovered_schemas** (Dict[str, str]): Найденные датасеты {код: путь_к_файлу}
        - **load_time_ms** (float): Время загрузки схем в миллисекундах
        - **conflicts** (Dict[str, List[str]]): Конфликты имен {код: [пути_к_файлам]}
        - **env_value** (str): Значение переменной окружения B3SDK_DATASET_PATHS
        - **max_paths** (int): Максимальное количество путей поиска
        - **max_path_length** (int): Максимальная длина пути
        - **path_check_timeout** (float): Таймаут проверки путей в секундах
        - **error** (str, optional): Описание ошибки, если что-то пошло не так
        
    Example:
        >>> from b3sdk.diagnostics import get_registry_diagnostics
        >>> info = get_registry_diagnostics()
        >>> 
        >>> # Базовая диагностика
        >>> print(f"Найдено датасетов: {len(info['discovered_schemas'])}")
        >>> print(f"Время загрузки: {info['load_time_ms']:.1f} мс")
        >>> print(f"Пути поиска: {info['valid_paths']}")
        >>> 
        >>> # Проверка конкретного датасета
        >>> if 'territories' not in info['discovered_schemas']:
        ...     print("Датасет 'territories' не найден!")
        ...     print("Проверьте:")
        ...     print(f"1. Существуют ли пути: {info['valid_paths']}")
        ...     print(f"2. Есть ли файл territories_dataset.json в этих путях")
        ...     print(f"3. Настройка переменной окружения: B3SDK_DATASET_PATHS={info['env_value']}")
        >>> 
        >>> # Обнаружение конфликтов
        >>> if info['conflicts']:
        ...     print("ВНИМАНИЕ: Обнаружены конфликты имен датасетов!")
        ...     for dataset, paths in info['conflicts'].items():
        ...         print(f"  Датасет '{dataset}' найден в нескольких местах:")
        ...         for path in paths:
        ...             print(f"    - {path}")
        >>> 
        >>> # Проверка ошибок загрузки
        >>> if 'error' in info:
        ...     print(f"Ошибка при загрузке схем: {info['error']}")
        ...     print("Диагностическая информация может быть неполной")
    """
    try:
        return DatasetRegistry.get_diagnostics()
    except Exception as e:
        # В случае ошибки возвращаем базовую структуру с информацией об ошибке
        return {
            "configured_paths": [],
            "valid_paths": [],
            "discovered_schemas": {},
            "load_time_ms": 0.0,
            "conflicts": {},
            "env_value": os.getenv('B3SDK_DATASET_PATHS', 'not set'),
            "max_paths": getattr(DatasetRegistry, 'MAX_PATHS', 20),
            "max_path_length": getattr(DatasetRegistry, 'MAX_PATH_LENGTH', 500),
            "path_check_timeout": getattr(DatasetRegistry, 'PATH_CHECK_TIMEOUT', 5.0),
            "error": str(e)
        }