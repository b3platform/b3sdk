"""
Построители параметров для QuerySet.

Паттерн Strategy для декомпозиции логики построения URL параметров.
Каждый builder отвечает за конкретный тип параметров.

Архитектурное решение:
- Разделение ответственности по типам параметров
- Единая точка сборки через build_all()
- Цикломатическая сложность < 5 для каждого builder
"""
from typing import Any, Dict, List, Optional, Protocol, Tuple


class FilterConditionProtocol(Protocol):
    """Протокол для объектов с методом to_param."""
    def to_param(self) -> Tuple[str, Any]: ...


class ParamBuilders:
    """Фасад для построения всех типов параметров."""
    
    @staticmethod
    def build_all(
        filters: Optional[List[FilterConditionProtocol]] = None,
        excludes: Optional[List[Any]] = None,
        only_fields: Optional[List[str]] = None,
        order_by_fields: Optional[List[str]] = None,
        limit_value: Optional[int] = None,
        offset_value: int = 0,
        search_query: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Построение всех параметров для запроса.
        
        Args:
            filters: Список условий фильтрации
            excludes: Список исключений (deprecated)
            only_fields: Поля для выборки
            order_by_fields: Поля для сортировки
            limit_value: Ограничение количества
            offset_value: Смещение
            search_query: Поисковый запрос
            
        Returns:
            Словарь URL параметров
        """
        params = {}
        
        # Строим параметры по категориям
        ParamBuilders._build_filter_params(params, filters)
        ParamBuilders._build_exclude_params(params, excludes)
        ParamBuilders._build_field_params(params, only_fields)
        ParamBuilders._build_ordering_params(params, order_by_fields)
        ParamBuilders._build_pagination_params(params, limit_value, offset_value)
        ParamBuilders._build_search_params(params, search_query)
        
        return params
    
    @staticmethod
    def _build_filter_params(params: Dict[str, Any], filters: Optional[List[FilterConditionProtocol]]) -> None:
        """
        Построение параметров фильтрации.
        
        Args:
            params: Словарь для добавления параметров
            filters: Список условий фильтрации
        """
        if not filters:
            return
            
        for f in filters:
            if hasattr(f, 'to_param'):
                # FilterCondition правильно генерирует URL параметры
                param_name, param_value = f.to_param()
                params[param_name] = param_value
            elif hasattr(f, 'to_filter_expression') or hasattr(f, 'to_params'):
                # Q объекты и другие сложные выражения не поддерживаются
                raise NotImplementedError(
                    "Универсальный эндпоинт не поддерживает Q объекты и сложные выражения с OR/NOT. "
                    "Используйте простые фильтры или __in для OR логики. "
                    "Пример: filter(type__in=['city', 'town']) вместо Q(type='city') | Q(type='town')"
                )
            else:
                # Неизвестный тип фильтра
                raise TypeError(
                    f"Неподдерживаемый тип фильтра: {type(f).__name__}. "
                    f"Ожидается FilterCondition."
                )
    
    @staticmethod
    def _build_exclude_params(params: Dict[str, Any], excludes: Optional[List[Any]]) -> None:
        """
        Проверка использования deprecated _excludes.
        
        Args:
            params: Словарь для добавления параметров
            excludes: Список исключений (не должен использоваться)
        """
        if excludes:
            raise NotImplementedError(
                "Внутренняя ошибка: _excludes не должен использоваться. "
                "exclude() теперь преобразует в __not lookups."
            )
    
    @staticmethod
    def _build_field_params(params: Dict[str, Any], only_fields: Optional[List[str]]) -> None:
        """
        Построение параметров выборки полей.
        
        Args:
            params: Словарь для добавления параметров
            only_fields: Список полей для выборки
        """
        if only_fields:
            params['query'] = '{' + ','.join(only_fields) + '}'
    
    @staticmethod
    def _build_ordering_params(params: Dict[str, Any], order_by_fields: Optional[List[str]]) -> None:
        """
        Построение параметров сортировки.
        
        Args:
            params: Словарь для добавления параметров
            order_by_fields: Поля для сортировки
        """
        if order_by_fields:
            params['ordering'] = ','.join(order_by_fields)
    
    @staticmethod
    def _build_pagination_params(params: Dict[str, Any], limit_value: Optional[int], offset_value: int) -> None:
        """
        Построение параметров пагинации.
        
        Args:
            params: Словарь для добавления параметров
            limit_value: Ограничение количества
            offset_value: Смещение
        """
        if limit_value is not None:
            params['limit'] = str(limit_value)
        if offset_value > 0:
            params['offset'] = str(offset_value)
    
    @staticmethod
    def _build_search_params(params: Dict[str, Any], search_query: Optional[str]) -> None:
        """
        Построение параметров поиска.
        
        Args:
            params: Словарь для добавления параметров
            search_query: Поисковый запрос
        """
        if search_query:
            params['search'] = search_query