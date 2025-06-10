"""
DatasetSchema - инкапсуляция схемы датасета Big3.

Архитектурное решение:
- Простой класс вместо сложной иерархии моделей
- Кеширование через приватное поле вместо декораторов
- Прямой маппинг типов через словарь
- Migration path: при усложнении логики выделить TypeMapper

Упрощение:
- Валидация встроена в класс (не вынесена в отдельный валидатор)
- Игнорирование неизвестных полей без strict mode
- Migration path: добавить SchemaValidator когда логика усложнится
"""
from typing import Dict, List, Any, Optional

from b3sdk.core.field import Field
from b3sdk.types.exceptions import DatasetFieldValidationError


class DatasetSchema:
    """Инкапсуляция схемы датасета формата Big3."""
    
    def __init__(self, schema_dict: Dict[str, Any]):
        """
        Создает схему из словаря Big3.
        
        Args:
            schema_dict: Полный словарь схемы Big3
            
        Архитектурная заметка:
        - Вместо сложного парсера используем простую инициализацию
        - При росте форматов схем > 3 выделить в SchemaParser
        """
        self._schema = schema_dict
        # Если model не указан, используем docitem по умолчанию (ADR-012)
        self._model_code = schema_dict.get("model", "docitem")
        self._fields_cache: Optional[List[Field]] = None
        self._dataset_info: Optional[Dict] = None
    
    @property
    def model_code(self) -> str:
        """Код модели из поля 'model' или 'docitem' по умолчанию."""
        return self._model_code
    
    @property
    def dataset_code(self) -> str:
        """Код основного датасета (обычно совпадает с model_code)."""
        dataset = self._get_main_dataset()
        return dataset.get("code", self._model_code)
    
    @property
    def dataset_name(self) -> str:
        """Человекочитаемое название датасета."""
        dataset = self._get_main_dataset()
        return dataset.get("name", self._model_code)
    
    def get_fields(self) -> List[Field]:
        """
        Возвращает список типизированных полей основного датасета.
        
        TODO (2024-01): Добавить параметр force_reload для сброса кеша
        """
        if self._fields_cache is None:
            self._fields_cache = self._build_fields()
        return self._fields_cache
    
    def validate_data(self, data: Dict[str, Any], partial: bool = False) -> None:
        """
        Валидирует данные по схеме.
        
        Args:
            data: Данные для валидации
            partial: True для частичной валидации (только переданные поля)
                    False для полной валидации (проверка required полей)
        
        Raises:
            DatasetFieldValidationError: Если данные не соответствуют схеме
            
        HACK: Игнорируем неизвестные поля для обратной совместимости.
        TODO (2024-02): Добавить strict_mode параметр
        """
        fields = self.get_fields()
        
        # При полной валидации проверяем обязательные поля
        if not partial:
            for field in fields:
                if field.required and field.code not in data:
                    raise DatasetFieldValidationError(
                        field_name=field.code,
                        message=f"Required field '{field.name}' is missing"
                    )
        
        # Валидируем только переданные поля
        for field_code, value in data.items():
            field = self._get_field_by_code(field_code)
            if field:
                field.validate(value)
            else:
                # Строгий режим - неизвестные поля вызывают ошибку
                raise ValueError(f"Unknown field '{field_code}' in dataset '{self.dataset_code}'")
    
    def _get_main_dataset(self) -> Dict[str, Any]:
        """
        Находит основной датасет по совпадению model и code.
        
        Returns:
            Словарь с информацией о датасете
            
        Raises:
            ValueError: Если основной датасет не найден
        """
        if self._dataset_info is None:
            datasets = self._schema.get("datasets", [])
            
            # Проверка на наличие датасетов
            if not datasets:
                raise ValueError(f"No datasets found in schema")
            
            for dataset in datasets:
                if dataset.get("code") == self._model_code:
                    self._dataset_info = dataset
                    break
            
            if self._dataset_info is None:
                raise ValueError(f"Main dataset with code '{self._model_code}' not found")
        
        return self._dataset_info
    
    def _build_fields(self) -> List[Field]:
        """
        Строит список Field объектов из attributes основного датасета.
        
        Архитектурная заметка:
        - Простой цикл вместо функционального подхода для читаемости
        - При добавлении трансформаций выделить в FieldBuilder
        """
        dataset = self._get_main_dataset()
        attributes = dataset.get("attributes", [])
        fields = []
        
        for attr in attributes:
            field = Field(
                code=attr["code"],
                name=attr["name"],
                field_type=self._map_type(attr["type"]),
                type_string=attr["type"],  # Сохраняем оригинальный тип
                required=attr.get("required", False),
                metadata=attr  # Сохраняем все метаданные
            )
            fields.append(field)
        
        return fields
    
    def _get_field_by_code(self, code: str) -> Optional[Field]:
        """Находит поле по коду."""
        for field in self.get_fields():
            if field.code == code:
                return field
        return None
    
    def _map_type(self, type_string: str) -> type:
        """
        Маппинг типов Big3 в Python типы.
        
        Типы Big3:
        - "int" → int
        - "text" → str  
        - "date_time" → str (TODO: datetime в будущем)
        - "bool" → bool
        - "float" → float
        - "json" → dict
        - "object" → dict
        - "enum" → str (одно из значений)
        
        Упрощение:
        - Простой словарь вместо TypeRegistry
        - Migration path: при > 15 типов выделить в отдельный класс
        """
        type_mapping = {
            "int": int,
            "text": str,
            "date_time": str,  # TODO (2024-02): использовать datetime
            "bool": bool,
            "float": float,
            "json": dict,
            "object": dict,
            "enum": str
        }
        return type_mapping.get(type_string, str)  # По умолчанию str