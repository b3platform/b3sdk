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
from typing import Dict, Optional, List
import json
import logging

from b3sdk.core.dataset_schema import DatasetSchema
from b3sdk.types.exceptions import SchemaDiscoveryError, SchemaConflictError


class DatasetRegistry:
    """Реестр схем датасетов с автоматическим обнаружением."""
    
    _logger = logging.getLogger(__name__)
    
    @staticmethod
    @lru_cache(maxsize=32)
    def discover_datasets() -> Dict[str, DatasetSchema]:
        """
        Сканирует стандартные директории и возвращает найденные схемы.
        
        Returns:
            Dict[dataset_code, DatasetSchema] - словарь схем по коду датасета
            
        Raises:
            SchemaDiscoveryError: Если ни одной схемы не найдено
            SchemaConflictError: При обнаружении дубликатов
            
        Архитектурная заметка:
        - Простое сканирование всех файлов при первом вызове
        - TODO (2024-02): При > 100 схем добавить индексацию
        """
        schemas: Dict[str, DatasetSchema] = {}
        # Храним пути к файлам для обнаружения конфликтов
        schema_files: Dict[str, Path] = {}
        # Храним обработанные файлы чтобы избежать дубликатов
        processed_files: set = set()
        
        # Сканируем все пути поиска
        for search_path in DatasetRegistry._get_search_paths():
            if not search_path.exists():
                DatasetRegistry._logger.debug(f"Search path does not exist: {search_path}")
                continue
            
            # Ищем файлы *_dataset.json
            for schema_file in search_path.glob("*_dataset.json"):
                # Пропускаем если файл уже обработан (для случая когда пути пересекаются)
                abs_path = schema_file.resolve()
                if abs_path in processed_files:
                    continue
                processed_files.add(abs_path)
                
                try:
                    # Загружаем и парсим схему
                    schema_dict = DatasetRegistry._load_schema_file(schema_file)
                    
                    # Валидируем структуру
                    if not DatasetRegistry._validate_schema_structure(schema_dict):
                        DatasetRegistry._logger.warning(
                            f"Invalid schema structure in {schema_file}, skipping"
                        )
                        continue
                    
                    # Обрабатываем ВСЕ датасеты из файла
                    for dataset in schema_dict.get("datasets", []):
                        dataset_code = dataset.get("code")
                        if not dataset_code:
                            continue
                        
                        # Создаем DatasetSchema для конкретного датасета
                        schema = DatasetSchema(schema_dict, dataset_code)
                        
                        # Проверяем на дубликаты
                        if dataset_code in schemas:
                            # Нашли дубликат - собираем пути для ошибки
                            paths = [str(schema_files[dataset_code]), str(schema_file)]
                            raise SchemaConflictError(dataset_code, paths)
                        else:
                            schemas[dataset_code] = schema
                            schema_files[dataset_code] = schema_file
                        
                except json.JSONDecodeError as e:
                    DatasetRegistry._logger.warning(
                        f"Invalid JSON in {schema_file}: {e}, skipping"
                    )
                except (ValueError, SchemaConflictError):
                    # Пробрасываем наши ошибки дальше
                    raise
                except Exception as e:
                    DatasetRegistry._logger.warning(
                        f"Error loading schema from {schema_file}: {e}, skipping"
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
    
    @staticmethod
    def _get_search_paths() -> List[Path]:
        """
        Возвращает пути для поиска схем.
        
        TODO (2024-02): Добавить поддержку B3_SCHEMA_PATH env variable
        """
        paths = [
            Path.cwd() / "datasets",
            Path.home() / "datasets",
            Path.home()/ "tests/datasets",
        ]
        
        # Добавляем tests/datasets если мы в тестовом окружении
        # (определяем по наличию tests в текущем пути или по переменной окружения)
        import os
        if 'B3SDK_USE_MOCK_TRANSPORT' in os.environ or 'tests' in str(Path.cwd()):
            test_datasets = Path.cwd() / "tests" / "datasets"
            if test_datasets.exists():
                paths.append(test_datasets)
            # Также проверяем путь относительно корня проекта
            project_root = Path(__file__).parent.parent.parent
            test_datasets_root = project_root / "tests" / "datasets"
            if test_datasets_root.exists() and test_datasets_root not in paths:
                paths.append(test_datasets_root)
        
        return paths
    
    @staticmethod
    def _load_schema_file(path: Path) -> Dict:
        """
        Загружает и обрабатывает JSON файл схемы.
        
        Добавляет model="docitem" если поле отсутствует (ADR-012).
        
        Raises:
            json.JSONDecodeError: При невалидном JSON
        """
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Добавляем model по умолчанию если отсутствует
        if 'model' not in data:
            data['model'] = 'docitem'
            
        return data
    
    @staticmethod
    def clear_cache() -> None:
        """Очищает кеш найденных схем."""
        DatasetRegistry.discover_datasets.cache_clear()
    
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