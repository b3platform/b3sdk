"""Service for dataset storage operations."""
import json
import logging
import tempfile
from pathlib import Path
from typing import Optional, Union

from b3sdk._types.exceptions import DatasetExistsError, ValidationError

logger = logging.getLogger(__name__)


class DatasetStorageService:
    """
    Сервис для сохранения датасетов в файловую систему.
    
    Инкапсулирует всю логику работы с файлами:
    - Резолюция путей
    - Валидация безопасности
    - Создание директорий
    - Атомарная запись
    """
    
    DEFAULT_DATASETS_DIR = "./datasets"
    
    def save_dataset(
        self,
        dataset_code: str,
        data: dict,
        save_path: Optional[str] = None,
        overwrite: bool = False
    ) -> Path:
        """
        Сохранить датасет в файл.
        
        Выполняет атомарную запись через временный файл для обеспечения
        целостности данных.
        
        Args:
            dataset_code: Код датасета
            data: Данные для сохранения
            save_path: Путь для сохранения (файл или директория)
            overwrite: Перезаписать существующий файл
            
        Returns:
            Path: Путь к сохраненному файлу
            
        Raises:
            DatasetExistsError: Файл существует и overwrite=False
            ValidationError: Невалидный путь
            OSError: Ошибка файловой системы
        """
        # Определение пути
        resolved_path = self.resolve_path(dataset_code, save_path)
        
        # Проверка существования
        if resolved_path.exists() and not overwrite:
            raise DatasetExistsError(
                f"Dataset file already exists: {resolved_path}. "
                f"Use overwrite=True to replace."
            )
        
        # Создание директории
        self._ensure_directory(resolved_path.parent)
        
        # Атомарная запись
        self._atomic_write(resolved_path, data)
        
        logger.info(f"Dataset '{dataset_code}' saved to: {resolved_path}")
        return resolved_path
    
    def resolve_path(
        self, 
        dataset_code: str, 
        custom_path: Optional[str] = None
    ) -> Path:
        """
        Определить путь для сохранения датасета.
        
        Args:
            dataset_code: Код датасета
            custom_path: Пользовательский путь (файл или директория)
            
        Returns:
            Path: Абсолютный путь для сохранения
            
        Example:
            >>> resolve_path("orders", None)
            Path("./datasets/orders_dataset.json")
            
            >>> resolve_path("orders", "./schemas/")
            Path("./schemas/orders_dataset.json")
            
            >>> resolve_path("orders", "./data/my_orders.json")
            Path("./data/my_orders.json")
        """
        if custom_path:
            path = Path(custom_path)
            # Если это директория - добавляем имя файла
            if path.is_dir() or custom_path.endswith(('/', '\\')):
                return (path / f"{dataset_code}_dataset.json").resolve()
            # Иначе используем как есть
            return path.resolve()
        else:
            # Путь по умолчанию
            return (Path(self.DEFAULT_DATASETS_DIR) / f"{dataset_code}_dataset.json").resolve()
    
    def _ensure_directory(self, directory: Path):
        """
        Создать директорию если не существует.
        
        Args:
            directory: Путь к директории
            
        Raises:
            OSError: Невозможно создать директорию
        """
        try:
            directory.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            logger.error(f"Failed to create directory {directory}: {e}")
            raise
    
    def _atomic_write(self, path: Path, data: dict):
        """
        Атомарная запись данных в файл.
        
        Использует временный файл и rename для обеспечения
        атомарности операции.
        
        Args:
            path: Путь к целевому файлу
            data: Данные для записи
            
        Raises:
            OSError: Ошибка записи
        """
        # Создаем временный файл в той же директории
        temp_fd, temp_path = tempfile.mkstemp(
            dir=path.parent,
            prefix=f".{path.stem}_",
            suffix=".tmp"
        )
        
        try:
            # Записываем данные
            with open(temp_fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            # Атомарный rename
            Path(temp_path).replace(path)
            
        except Exception:
            # Удаляем временный файл при ошибке
            try:
                Path(temp_path).unlink()
            except:
                pass
            raise
    
    def _validate_path(self, path: Union[str, Path]) -> Path:
        """
        Безопасная валидация пути.
        
        Проверяет на directory traversal атаки.
        
        Args:
            path: Путь для проверки
            
        Returns:
            Path: Валидированный путь
            
        Raises:
            ValidationError: Небезопасный путь
        """
        # Проверка на очевидные попытки directory traversal
        path_str = str(path)
        if ".." in path_str:
            # Проверяем, действительно ли путь выходит за пределы текущей директории
            resolved = Path(path).resolve()
            try:
                resolved.relative_to(Path.cwd())
            except ValueError:
                raise ValidationError(
                    {"path": [f"Path must be within project directory: {path}"]},
                    f"Path must be within project directory: {path}"
                )
        
        return Path(path).resolve()