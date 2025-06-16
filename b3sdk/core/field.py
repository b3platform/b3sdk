"""
Field - типизированное представление поля датасета Big3.

Архитектурное решение:
- Immutable через @dataclass(frozen=True)
- Хранит всю метаинформацию из схемы
- Валидирует значения с учетом типа Big3
- Следует принципу единственной ответственности

Упрощение:
- Вместо сложной иерархии типов используем простой dataclass
- Валидация встроена прямо в класс (не вынесена в отдельные валидаторы)
- Migration path: при росте типов > 10 выделить валидаторы в стратегии
"""
from dataclasses import dataclass, field as dataclass_field
from typing import Any, Dict

from b3sdk.types.exceptions import DatasetFieldValidationError


@dataclass(frozen=True)
class Field:
    """Immutable представление поля датасета Big3."""
    
    code: str                          # Код поля (например, "address")
    name: str                          # Название поля (например, "Адрес")
    field_type: type                   # Python тип (например, str)
    type_string: str                   # Оригинальный тип Big3 (например, "text")
    required: bool = False             # Обязательность поля
    metadata: Dict[str, Any] = dataclass_field(default_factory=dict)  # Все данные из схемы
    
    def validate(self, value: Any) -> None:
        """
        Валидирует значение поля.
        
        Raises:
            DatasetFieldValidationError: Если значение не прошло валидацию
        """
        # Проверка на обязательность
        if self.required and (value is None or value == ""):
            raise DatasetFieldValidationError(
                field_name=self.code,
                message=f"Required field '{self.name}' is missing",
                value=value
            )
        
        # Пропускаем None для необязательных полей
        if value is None:
            return
        
        # Проверка типа
        if not self._check_type(value):
            raise DatasetFieldValidationError(
                field_name=self.code,
                message=f"Field '{self.name}' expects type '{self.type_string}' but got '{type(value).__name__}'",
                value=value
            )
        
        # Специфичные проверки для типов Big3
        if self.type_string == "enum" and "enum_values" in self.metadata:
            allowed_values = self.metadata["enum_values"]
            if value not in allowed_values:
                raise DatasetFieldValidationError(
                    field_name=self.code,
                    message=f"Field '{self.name}' must be one of {allowed_values}",
                    value=value
                )
    
    def _check_type(self, value: Any) -> bool:
        """Проверяет соответствие типа с учетом особенностей Big3."""
        if self.type_string in ["int", "float", "number"] and isinstance(value, (int, float)):
            return True  # Числа взаимозаменяемы в Big3
        if self.type_string in ["json", "object"] and isinstance(value, (dict, list)):
            return True  # JSON может быть и dict, и list
        if self.type_string == "array" and isinstance(value, list):
            return True  # Массивы
        if self.type_string in ["string", "text"] and isinstance(value, str):
            return True  # Строковые типы
        if self.type_string in ["bool", "boolean"] and isinstance(value, bool):
            return True  # Булевы типы
        return isinstance(value, self.field_type)