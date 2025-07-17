"""
DatasetRegistry - сервис обнаружения и загрузки схем датасетов.

Архитектурное решение:
- Статические методы для простоты использования
- Кеширование через @lru_cache для производительности
- Простая валидация структуры схем
- Migration path: при росте сложности выделить в отдельные классы

Упрощение:
- Фиксированные пути поиска (./datasets/, ~/datasets/)
- Синхронная загрузка всех схем при первом вызове
- Migration path: добавить конфигурацию путей и lazy loading при необходимости
"""
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional, List, Any
import json
import logging
import os
import time

from b3sdk._core.dataset_schema import DatasetSchema
from b3sdk._types.exceptions import SchemaDiscoveryError, SchemaConflictError


class DatasetRegistry:
    """Реестр схем датасетов с автоматическим обнаружением."""
    
    _logger = logging.getLogger(__name__)
    
    # Константы безопасности
    MAX_PATHS = 20
    MAX_PATH_LENGTH = 500
    PATH_CHECK_TIMEOUT = 5.0  # секунд
    
    # Для диагностики
    _configured_paths: List[str] = []
    _valid_paths: List[Path] = []
    _conflicts: Dict[str, List[str]] = {}
    _load_time_ms: float = 0.0
    
    @staticmethod
    @lru_cache(maxsize=32)
    def discover_datasets() -> Dict[str, DatasetSchema]:
        """
        Сканирует стандартные директории и возвращает найденные схемы.
        
        Returns:
            Dict[dataset_code, DatasetSchema] - словарь схем по коду датасета
            
        Raises:
            SchemaDiscoveryError: Если ни одной схемы не найдено
            
        Архитектурная заметка:
        - Простое сканирование всех файлов при первом вызове
        - TODO (2024-02): При > 100 схем добавить индексацию
        """
        schemas: Dict[str, DatasetSchema] = {}
        schema_files: Dict[str, Path] = {}
        processed_files: set = set()
        
        # Очищаем старые конфликты перед новым сканированием
        DatasetRegistry._conflicts = {}
        
        # Сканируем все пути поиска
        for search_path in DatasetRegistry._get_search_paths():
            # Получаем список файлов схем в директории
            found_files = DatasetRegistry._scan_directory(search_path, processed_files)
            
            # Обрабатываем каждый найденный файл
            for schema_file in found_files:
                # Загружаем и валидируем файл
                schema_dict = DatasetRegistry._process_schema_file(schema_file)
                if not schema_dict:
                    continue
                
                # Обрабатываем все датасеты из файла
                for dataset in schema_dict.get("datasets", []):
                    dataset_code = dataset.get("code")
                    if not dataset_code:
                        continue
                    
                    # Создаем DatasetSchema для конкретного датасета
                    schema = DatasetSchema(schema_dict, dataset_code)
                    
                    # Регистрируем датасет
                    DatasetRegistry._register_dataset(
                        dataset_code, schema, schema_file,
                        schemas, schema_files
                    )
        
        # Проверяем что хоть что-то нашли
        if not schemas:
            searched_paths = [str(p) for p in DatasetRegistry._get_search_paths()]
            raise SchemaDiscoveryError.no_schemas(searched_paths)
        
        return schemas
    
    @staticmethod
    def get_schema(dataset_code: str) -> Optional[DatasetSchema]:
        """
        Получает схему по коду датасета.
        
        Args:
            dataset_code: Уникальный код датасета
            
        Returns:
            DatasetSchema или None если не найдена
        """
        try:
            schemas = DatasetRegistry.discover_datasets()
            return schemas.get(dataset_code)
        except SchemaDiscoveryError:
            # Если схем вообще нет, возвращаем None
            return None
    
    @classmethod
    def _find_schema_file(cls, dataset_code: str) -> Optional[str]:
        """
        Находит файл схемы для указанного датасета.
        
        Args:
            dataset_code: Код датасета
            
        Returns:
            Путь к файлу схемы или None если не найден
        """
        search_paths = cls._get_search_paths()
        
        for search_path in search_paths:
            if not search_path.exists():
                continue
                
            # Ищем файлы с подходящим именем
            patterns = [
                f"{dataset_code}_dataset.json",
                f"{dataset_code}.json",
                f"{dataset_code}_schema.json"
            ]
            
            for pattern in patterns:
                file_path = search_path / pattern
                if file_path.exists() and file_path.is_file():
                    return str(file_path)
        
        return None
    
    @classmethod
    def _get_search_paths(cls) -> List[Path]:
        """Получить пути поиска из переменной окружения или использовать значения по умолчанию."""
        start_time = time.time()
        
        try:
            paths_env = os.getenv('B3SDK_DATASET_PATHS')
            
            if paths_env and paths_env.strip():  # Проверяем что не пустая строка
                # Определить разделитель на основе ОС
                separator = ';' if os.name == 'nt' else ':'
                paths = paths_env.split(separator)
                cls._configured_paths = paths
                
                # Ограничение количества путей
                if len(paths) > cls.MAX_PATHS:
                    cls._logger.warning(
                        f"Too many paths configured ({len(paths)}), "
                        f"using first {cls.MAX_PATHS}"
                    )
                    paths = paths[:cls.MAX_PATHS]
            else:
                # Значения по умолчанию для обратной совместимости
                paths = ["./datasets", "~/datasets"]
                cls._configured_paths = paths
            
            # Валидация путей с таймаутом
            valid_paths = []
            seen_paths = set()
            
            for path_str in paths:
                # Проверка таймаута
                if time.time() - start_time > cls.PATH_CHECK_TIMEOUT:
                    cls._logger.warning("Path validation timeout, using discovered paths")
                    break
                
                # Валидация пути
                validated_path = cls._validate_path(path_str, seen_paths)
                if validated_path:
                    valid_paths.append(validated_path)
            
            # Fallback если нет валидных путей
            if not valid_paths:
                cls._logger.warning("No valid paths found, using default ./datasets")
                default_path = Path("./datasets").resolve()
                # Для тестов и совместимости возвращаем путь даже если он не существует
                valid_paths = [default_path]
            
            # Добавляем путь к b3sdk/datasets_schemas
            # Определяем путь относительно текущего модуля
            try:
                current_file = Path(__file__)
                # Поднимаемся на два уровня вверх: _core/dataset_registry.py -> b3sdk
                package_root = current_file.parent.parent
                datasets_schemas_path = (package_root / 'datasets_schemas').resolve()
                
                # Добавляем только если путь существует и еще не в списке
                if datasets_schemas_path.exists() and datasets_schemas_path.is_dir():
                    # Проверяем что этого пути еще нет в списке
                    if datasets_schemas_path not in valid_paths:
                        valid_paths.append(datasets_schemas_path)
                        cls._logger.info(f"Added package datasets_schemas path: {datasets_schemas_path}")
            except Exception as e:
                cls._logger.warning(f"Failed to add datasets_schemas path: {e}")
            
            cls._valid_paths = valid_paths
            cls._load_time_ms = (time.time() - start_time) * 1000
            
            # Логирование загруженных путей
            if paths_env:
                cls._logger.info("Loading dataset search paths from environment")
                cls._logger.info("Dataset search paths:")
                for path in valid_paths:
                    cls._logger.info(f"  - {path} (found)")
            
            return valid_paths
            
        except Exception as e:
            cls._logger.error(f"Error loading dataset paths: {e}")
            # Безопасный fallback
            return [Path("./datasets").resolve()]
    
    @classmethod
    def _validate_path(cls, path_str: str, seen_paths: set) -> Optional[Path]:
        """Безопасная валидация одного пути."""
        # Пропуск пустых строк
        if not path_str.strip():
            return None
        
        # Проверка длины
        if len(path_str) > cls.MAX_PATH_LENGTH:
            cls._logger.warning(f"Path too long (>{cls.MAX_PATH_LENGTH}): {path_str[:50]}...")
            return None
        
        try:
            # Нормализация и резолв
            path = Path(path_str).expanduser().resolve()
            
            # Проверка дубликатов
            if path in seen_paths:
                cls._logger.debug(f"Duplicate path ignored: {path}")
                return None
            
            # Проверка существования и типа
            if not path.exists():
                cls._logger.warning(f"Path does not exist: {path_str}")
                return None
                
            if not path.is_dir():
                cls._logger.warning(f"Path is not a directory: {path_str}")
                return None
            
            # Проверка доступа
            if not os.access(path, os.R_OK):
                cls._logger.warning(f"No read access to directory: {path_str}")
                return None
            
            # Добавляем в seen_paths здесь, если все проверки пройдены
            seen_paths.add(path)
            
            cls._logger.info(f"Dataset search path added: {path}")
            return path
            
        except Exception as e:
            cls._logger.warning(f"Invalid path '{path_str}': {e}")
            return None
    
    @staticmethod
    def _load_schema_file(path: Path) -> Dict:
        """
        Загружает и обрабатывает JSON файл схемы.
        
        Raises:
            json.JSONDecodeError: При невалидном JSON
        """
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        return data
    
    @staticmethod
    def _scan_directory(search_path: Path, processed_files: set) -> List[Path]:
        """
        Сканирует директорию на наличие файлов схем.
        
        Args:
            search_path: Путь для сканирования
            processed_files: Множество уже обработанных файлов
            
        Returns:
            Список найденных файлов схем
        """
        schema_files = []
        
        if not search_path.exists():
            DatasetRegistry._logger.debug(f"Search path does not exist: {search_path}")
            return schema_files
        
        # Ищем файлы *_dataset.json
        for schema_file in search_path.glob("*_dataset.json"):
            # Пропускаем если файл уже обработан
            abs_path = schema_file.resolve()
            if abs_path not in processed_files:
                schema_files.append(schema_file)
                processed_files.add(abs_path)
                
        return schema_files
    
    @staticmethod
    def _process_schema_file(schema_file: Path) -> Optional[Dict]:
        """
        Загружает и валидирует файл схемы.
        
        Args:
            schema_file: Путь к файлу схемы
            
        Returns:
            Словарь схемы или None если файл невалидный
        """
        try:
            # Загружаем и парсим схему
            schema_dict = DatasetRegistry._load_schema_file(schema_file)
            
            # Нормализуем формат (поддержка doc_type схем)
            schema_dict = DatasetRegistry._normalize_schema_format(schema_dict)
            
            # Валидируем структуру
            if not DatasetRegistry._validate_schema_structure(schema_dict):
                DatasetRegistry._logger.warning(
                    f"Invalid schema structure in {schema_file}, skipping"
                )
                return None
                
            return schema_dict
            
        except json.JSONDecodeError as e:
            DatasetRegistry._logger.warning(
                f"Invalid JSON in {schema_file}: {e}, skipping"
            )
            return None
        except Exception as e:
            DatasetRegistry._logger.warning(
                f"Error loading schema from {schema_file}: {e}, skipping"
            )
            return None
    
    @classmethod
    def _register_dataset(
        cls,
        dataset_code: str,
        schema: DatasetSchema,
        schema_file: Path,
        schemas: Dict[str, DatasetSchema],
        schema_files: Dict[str, Path]
    ) -> None:
        """
        Регистрирует датасет с проверкой на конфликты.
        
        Args:
            dataset_code: Код датасета
            schema: Объект схемы
            schema_file: Путь к файлу схемы
            schemas: Словарь зарегистрированных схем
            schema_files: Словарь путей к файлам схем
        """
        if dataset_code in schemas:
            # Нашли дубликат - собираем пути для логирования
            paths = [str(schema_files[dataset_code]), str(schema_file)]
            
            # Сохраняем информацию о конфликте для диагностики
            if dataset_code not in cls._conflicts:
                cls._conflicts[dataset_code] = []
            cls._conflicts[dataset_code].extend(paths)
            
            cls._logger.warning(
                f"Schema conflict for dataset '{dataset_code}': found in {paths}. "
                f"Using schema from {paths[0]}"
            )
        else:
            # Регистрируем новую схему
            schemas[dataset_code] = schema
            schema_files[dataset_code] = schema_file
            # Добавляем путь к схеме для диагностики
            schema.schema_path = schema_file
    
    @staticmethod
    def clear_cache() -> None:
        """Очищает кеш найденных схем."""
        DatasetRegistry.discover_datasets.cache_clear()
        # Очищаем диагностическую информацию при очистке кеша
        DatasetRegistry._configured_paths = []
        DatasetRegistry._valid_paths = []
        DatasetRegistry._conflicts = {}
        DatasetRegistry._load_time_ms = 0.0
    
    @classmethod
    def get_diagnostics(cls) -> Dict[str, Any]:
        """Возвращает диагностическую информацию о конфигурации."""
        # Обеспечиваем что схемы загружены для получения актуальной диагностики
        try:
            schemas = cls.discover_datasets()
        except SchemaDiscoveryError:
            schemas = {}
        
        return {
            "configured_paths": cls._configured_paths,
            "valid_paths": [str(p) for p in cls._valid_paths],
            "discovered_schemas": {
                code: str(schema.schema_path) if hasattr(schema, 'schema_path') else "unknown"
                for code, schema in schemas.items()
            },
            "load_time_ms": cls._load_time_ms,
            "conflicts": cls._conflicts,
            "env_value": os.getenv('B3SDK_DATASET_PATHS', 'not set'),
            "max_paths": cls.MAX_PATHS,
            "max_path_length": cls.MAX_PATH_LENGTH,
            "path_check_timeout": cls.PATH_CHECK_TIMEOUT
        }
    
    @staticmethod
    def _normalize_schema_format(schema_dict: Dict) -> Dict:
        """
        Нормализует формат схемы к единому виду.
        
        Преобразует разные форматы схем к единому виду:
        - doc_type формат (файл = один датасет) -> добавляется обертка datasets
        - multi-dataset формат (файл с полем datasets) -> остается как есть
        
        Args:
            schema_dict: Словарь схемы (может быть doc_type или multi-dataset формат)
            
        Returns:
            Нормализованный словарь схемы в новом формате
            
        Архитектурное решение:
        - Простая нормализация на месте загрузки
        - Схемы doc_type формата (один датасет в файле) - основной формат для гибких датасетов
        - Схемы с полем datasets (несколько датасетов в файле) - для связанных моделей
        - Все схемы без явного model получают model="doc_item" по умолчанию
        - Migration path: при добавлении новых форматов выделить в SchemaAdapter
        """
        # Если есть поле datasets - это уже новый формат
        if "datasets" in schema_dict:
            # Добавляем model по умолчанию если отсутствует
            if 'model' not in schema_dict:
                schema_dict['model'] = 'doc_item'
            return schema_dict
        # Формат doc_type (один датасет в файле) - преобразуем к единой структуре
        # Определяем model: если явно указан - используем, иначе doc_type
        model = schema_dict.get("model", "doc_item")
        
        # Создаем новую структуру
        normalized = {
            "model": model,
            "datasets": [schema_dict.copy()]  # Весь старый формат становится одним датасетом
        }
        
        # Удаляем model из датасета если был (он теперь на верхнем уровне)
        if "model" in normalized["datasets"][0]:
            del normalized["datasets"][0]["model"]
        
        # Добавляем пустой список attributes если его нет
        if "attributes" not in normalized["datasets"][0]:
            normalized["datasets"][0]["attributes"] = []
            
        return normalized

    @staticmethod
    def _validate_schema_structure(schema_dict: Dict) -> bool:
        """
        Валидирует базовую структуру схемы.
        
        Returns:
            True если схема валидна, False если нет
            
        Упрощение:
        - Проверяем только наличие обязательных полей
        - Migration path: использовать JSON Schema при усложнении
        """
        # Проверяем обязательное поле datasets
        if "datasets" not in schema_dict:
            return False
        
        # Проверяем что datasets - это список
        if not isinstance(schema_dict["datasets"], list):
            return False
        
        # Проверяем что есть хотя бы один датасет
        if not schema_dict["datasets"]:
            return False
        
        # Проверяем структуру каждого датасета
        for dataset in schema_dict["datasets"]:
            if not isinstance(dataset, dict):
                return False
            if "code" not in dataset:
                return False
            
        return True