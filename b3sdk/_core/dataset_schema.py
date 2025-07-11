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

from b3sdk._types.field import Field
from b3sdk._types.exceptions import DatasetFieldValidationError


class DatasetSchema:
    """Инкапсуляция схемы датасета формата Big3."""
    
    def __init__(self, schema_dict: Dict[str, Any], dataset_code: str):
        """
        Создает схему для конкретного датасета.
        
        Args:
            schema_dict: Полный словарь схемы Big3
            dataset_code: Код конкретного датасета из массива datasets
            
        Архитектурная заметка:
        - Работаем с конкретным датасетом, а не ищем "основной"
        - Поддерживаем множественные датасеты в одном файле
        """
        self._schema = schema_dict
        # Если model не указан, используем docitem по умолчанию (ADR-012)
        self._model_code = schema_dict.get("model", "docitem")
        self._dataset_code = dataset_code
        self._fields_cache: Optional[List[Field]] = None
        self._dataset_info: Optional[Dict] = None
    
    @property
    def model_code(self) -> str:
        """Код модели из поля 'model' или 'docitem' по умолчанию."""
        return self._model_code
    
    @property
    def dataset_code(self) -> str:
        """Код датасета."""
        return self._dataset_code
    
    @property
    def dataset_name(self) -> str:
        """Человекочитаемое название датасета."""
        dataset = self._get_dataset_info()
        return dataset.get("name", self._dataset_code)
    
    def get_fields(self) -> List[Field]:
        """
        Возвращает список типизированных полей датасета.
        
        TODO (2024-01): Добавить параметр force_reload для сброса кеша
        """
        if self._fields_cache is None:
            self._fields_cache = self._build_fields()
        return self._fields_cache
    
    def get_fields_names(self) -> List[str]:
        """
        Возвращает список кодов (имен) полей датасета.
        
        Returns:
            Список строк с кодами полей в порядке их определения в схеме
            
        Example:
            >>> schema.get_fields_names()
            ['id', 'name', 'description', 'is_active']
        """
        return [field.code for field in self.get_fields()]
    
    def get_description(self) -> Optional[str]:
        """
        Получить описание датасета из схемы.
        
        Returns:
            Описание датасета или None если отсутствует
            
        Example:
            >>> schema = DatasetSchema(schema_data, "territories")
            >>> description = schema.get_description()
            >>> print(description)
            'Территории для демонстрации'
        """
        dataset_info = self._get_dataset_info()
        return dataset_info.get("description", None)
    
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
                raise DatasetFieldValidationError(
                    field_name=field_code,
                    message=f"Unknown field '{field_code}' in dataset '{self.dataset_code}'"
                )
    
    def _get_dataset_info(self) -> Dict[str, Any]:
        """
        Получает информацию о конкретном датасете по его коду.
        
        Returns:
            Словарь с информацией о датасете
            
        Raises:
            ValueError: Если датасет не найден
        """
        if self._dataset_info is None:
            datasets = self._schema.get("datasets", [])
            
            # Проверка на наличие датасетов
            if not datasets:
                raise ValueError(f"No datasets found in schema")
            
            # Ищем конкретный датасет по коду
            for dataset in datasets:
                if dataset.get("code") == self._dataset_code:
                    self._dataset_info = dataset
                    break
            
            if self._dataset_info is None:
                raise ValueError(f"Dataset with code '{self._dataset_code}' not found")
        
        return self._dataset_info
    
    def _build_fields(self) -> List[Field]:
        """
        Строит список Field объектов из attributes датасета.
        
        Архитектурная заметка:
        - Простой цикл вместо функционального подхода для читаемости
        - При добавлении трансформаций выделить в FieldBuilder
        """
        dataset = self._get_dataset_info()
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
            "number": float,  # Общий числовой тип
            "text": str,
            "string": str,  # Алиас для text
            "date_time": str,  # TODO (2024-02): использовать datetime
            "date": str,  # Алиас для date_time
            "bool": bool,
            "boolean": bool,  # Алиас для bool
            "float": float,
            "json": dict,
            "object": dict,
            "array": list,  # Массивы
            "enum": str
        }
        return type_mapping.get(type_string, str)  # По умолчанию str
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Возвращает словарь с информацией о датасете для экспорта.
        
        Returns:
            Словарь с полной информацией о датасете
        """
        return self._get_dataset_info()
    
    def get_full_schema(self) -> Dict[str, Any]:
        """
        Возвращает полную схему включая статусы, модель и другие элементы.
        
        Returns:
            Полный словарь схемы Big3 со всеми элементами
            
        Note:
            Используется для Platform API при импорте схемы в Portal Builder.
            Portal Builder требует статусы на верхнем уровне схемы.
        """
        return self._schema