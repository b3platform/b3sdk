"""Client for platform-level operations."""
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from b3sdk._core.platform.adapter import PortalBuilderAdapter
from b3sdk._core.platform.storage_service import DatasetStorageService
from b3sdk._core.platform.types import GetDatasetResult, DatasetInfo
from b3sdk._types.exceptions import (
    DatasetNotFoundError, 
    DatasetExistsError, 
    ValidationError
)

logger = logging.getLogger(__name__)


class B3PlatformClient:
    """
    Клиент для операций с удалённым проектом на Платформе Б3.
    
    Предоставляет методы для загрузки датасетов, синхронизации
    и других операций с платформой.
    
    Note:
        Не путать с B3PlatformAPI (DatasetB3PlatformAPI), который 
        работает на уровне конкретного датасета (dataset.b3platform).
        B3PlatformClient работает на уровне клиента (client.b3platform).
    """
    
    def __init__(self, adapter: PortalBuilderAdapter):
        """
        Инициализация клиента.
        
        Args:
            adapter: Адаптер для работы с Portal Builder API
        """
        self._adapter = adapter
        self._storage_service = DatasetStorageService()
    
    def get_dataset(
        self,
        dataset_code: str,
        save_path: Optional[str] = None,
        overwrite: bool = False
    ) -> GetDatasetResult:
        """
        Получить датасет из платформы и сохранить локально.
        
        Загружает схему датасета из удаленного проекта на Платформе Б3
        и сохраняет её в виде JSON файла.
        
        Args:
            dataset_code: Код датасета для загрузки
            save_path: Путь для сохранения (по умолчанию ./datasets/)
                      Может быть файлом или директорией.
                      Альтернативные названия: dest, output_path
            overwrite: Перезаписать существующий файл
            
        Returns:
            GetDatasetResult с информацией о результате операции
            
        Raises:
            ValidationError: Невалидный dataset_code
            DatasetNotFoundError: Датасет не найден на платформе
            DatasetExistsError: Файл существует и overwrite=False
            NetworkError: Проблемы с сетью
            
        Example:
            >>> result = client.b3platform.get_dataset("orders")
            >>> print(f"Saved to: {result.saved_path}")
            ./datasets/orders.json
            
            >>> # С указанием пути
            >>> result = client.b3platform.get_dataset(
            ...     "orders", 
            ...     save_path="./schemas/"
            ... )
        """
        # Валидация dataset_code
        if not dataset_code:
            raise ValidationError(
                {"dataset_code": ["Dataset code cannot be empty"]},
                "Dataset code cannot be empty"
            )
        
        # Проверка на невалидные символы (разрешены только буквы, цифры и подчеркивания)
        if not re.match(r'^[a-zA-Z0-9_]+$', dataset_code):
            raise ValidationError(
                {"dataset_code": ["Dataset code contains invalid characters"]},
                f"Dataset code '{dataset_code}' contains invalid characters. "
                "Only letters, numbers and underscores are allowed."
            )
        
        try:
            # Получаем схему через адаптер
            logger.info(f"Fetching dataset '{dataset_code}' from platform")
            schema_data = self._adapter._export_dataset_schema(dataset_code)
            
            # Сохраняем датасет (storage service сам проверит существование)
            saved_path = self._storage_service.save_dataset(
                dataset_code=dataset_code,
                data=schema_data,
                save_path=save_path,
                overwrite=overwrite
            )
            
            # Формируем сообщение об успехе
            # Проверяем был ли файл перезаписан
            message = f"Dataset '{dataset_code}' successfully saved to {saved_path}"
            if overwrite:
                # Если overwrite=True, могла быть перезапись
                message = f"Dataset '{dataset_code}' successfully overwritten at {saved_path}"
            
            # Возвращаем результат
            return GetDatasetResult(
                success=True,
                dataset_code=dataset_code,
                saved_path=saved_path,
                message=message,
                timestamp=datetime.now()
            )
            
        except (DatasetNotFoundError, DatasetExistsError):
            # Пробрасываем известные исключения
            raise
        except Exception as e:
            # Логируем неожиданные ошибки
            logger.error(f"Error fetching dataset '{dataset_code}': {e}")
            raise
    
    def sync_dataset(self, dataset_code: str):
        """
        Синхронизировать датасет с платформой.
        
        Placeholder для будущей функциональности.
        
        Args:
            dataset_code: Код датасета
            
        Raises:
            NotImplementedError: Функция еще не реализована
        """
        raise NotImplementedError("sync_dataset will be implemented in v1.1")
    
    def list_datasets(self) -> List[DatasetInfo]:
        """
        Получить список доступных датасетов на платформе.
        
        Использует универсальный API для получения списка всех
        датасетов (DocType) в системе.
        
        Returns:
            Список информации о датасетах
            
        Raises:
            NetworkError: Проблемы с сетью
            ValidationError: Ошибка при обработке ответа
            
        Example:
            >>> datasets = client.b3platform.list_datasets()
            >>> for ds in datasets:
            ...     print(f"{ds.code}: {ds.name}")
            orders: Заказы
            products: Товары
        """
        try:
            # Получаем список датасетов через адаптер
            logger.info("Fetching datasets list from platform")
            raw_datasets = self._adapter._list_datasets()
            
            # Преобразуем в DatasetInfo объекты
            datasets = []
            for raw_ds in raw_datasets:
                # Извлекаем данные из raw response
                # Ожидаемый формат: {"name": "orders", "label": "Заказы", "description": "..."}
                dataset_info = DatasetInfo(
                    code=raw_ds.get("name", ""),
                    name=raw_ds.get("label", raw_ds.get("name", "")),  # fallback на name если нет label
                    description=raw_ds.get("description"),
                    available=True  # Все датасеты в списке считаем доступными
                )
                datasets.append(dataset_info)
            
            logger.info(f"Found {len(datasets)} datasets on platform")
            return datasets
            
        except Exception as e:
            logger.error(f"Error fetching datasets list: {e}")
            raise
    
    def delete_dataset(self, dataset_code: str):
        """
        Удалить датасет из платформы.
        
        Placeholder для будущей функциональности.
        
        Args:
            dataset_code: Код датасета
            
        Raises:
            NotImplementedError: Функция еще не реализована
        """
        raise NotImplementedError("delete_dataset will be implemented in v1.2")