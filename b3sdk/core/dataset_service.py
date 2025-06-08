"""
DatasetRepository - репозиторий для CRUD операций с datasets.

Архитектурное решение:
- Простой класс вместо generic репозитория (YAGNI)
- Автоматическое добавление префикса wf__
- Прямое маппирование на универсальный эндпоинт
- Работа с dict структурами (native datasets)
- Интеграция с QuerySet для сложных запросов

Query Builder интеграция:
- filter() возвращает QuerySet для fluent API
- exclude(), search(), all() для удобства
- Обратная совместимость с существующими методами
"""
from typing import Dict, Any, List, Optional, Union, TYPE_CHECKING
from b3sdk.transport.base import Transport
from b3sdk.types.exceptions import ValidationError, NotFoundError, PermissionError

if TYPE_CHECKING:
    from b3sdk.core.query_builder import QuerySet, FilterExpression


class DatasetRepository:
    """Репозиторий для работы с dataset через универсальный эндпоинт."""
    
    def __init__(self, dataset_code: str, transport: Transport, model_name: Optional[str] = None):
        """
        Инициализация репозитория.
        
        Args:
            dataset_code: Код dataset (DocType.code) без префикса wf__
            transport: Транспорт для HTTP запросов
            model_name: Имя модели/таблицы (если отличается от dataset_code)
        """
        self.dataset_code = dataset_code
        self.transport = transport
        self._prefix = "wf__"
        # Если model_name не указан, используем dataset_code
        self.model_name = model_name or dataset_code
    
    @property
    def full_dataset_code(self) -> str:
        """
        Полный код dataset с префиксом wf__ в формате:
        wf__<model_name>__<dataset_code>
        
        Например: wf__waste_site__waste_site
        """
        return f"{self._prefix}{self.model_name}__{self.dataset_code}"
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Создание нового объекта в dataset.
        
        Args:
            data: Данные для создания объекта
            
        Returns:
            Созданный объект с присвоенным ID
            
        Raises:
            ValidationError: При ошибках валидации
            PermissionError: При недостатке прав
        """
        response = self.transport.request(
            'POST',
            f'/{self.full_dataset_code}/',
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        
        return response['json']
    
    def get(self, obj_id: Union[int, str], *, only: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Получение объекта по ID.
        
        Args:
            obj_id: ID объекта
            only: Список полей для выборки (GraphQL-style)
            
        Returns:
            Данные объекта
            
        Raises:
            NotFoundError: Если объект не найден
        """
        params = {}
        if only:
            # Формирование GraphQL-подобного запроса полей
            params['query'] = '{' + ','.join(only) + '}'
        
        response = self.transport.request(
            'GET',
            f'/{self.full_dataset_code}/{obj_id}/',
            params=params
        )
        
        return response['json']
    
    def update(self, obj_id: Union[int, str], data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Обновление объекта.
        
        Args:
            obj_id: ID объекта
            data: Новые данные
            
        Returns:
            Обновленный объект
            
        Raises:
            NotFoundError: Если объект не найден
            ValidationError: При ошибках валидации
        """
        response = self.transport.request(
            'PUT',
            f'/{self.full_dataset_code}/{obj_id}/',
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        
        return response['json']
    
    def delete(self, obj_id: Union[int, str]) -> None:
        """
        Удаление объекта.
        
        Args:
            obj_id: ID объекта
            
        Raises:
            NotFoundError: Если объект не найден
            PermissionError: При недостатке прав
        """
        self.transport.request(
            'DELETE',
            f'/{self.full_dataset_code}/{obj_id}/'
        )
    
    def list(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        only: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Получение списка объектов с пагинацией.
        
        Args:
            page: Номер страницы (начиная с 1)
            limit: Количество объектов на странице
            search: Строка для текстового поиска
            only: Список полей для выборки
            
        Returns:
            Словарь с данными и метаинформацией о пагинации
        """
        params = {
            'page': page,
            'limit': limit
        }
        
        if search:
            params['search'] = search
        
        if only:
            params['query'] = '{' + ','.join(only) + '}'
        
        response = self.transport.request(
            'GET',
            f'/{self.full_dataset_code}/',
            params=params
        )
        
        return response['json']
    
    def filter(self, *args, **kwargs) -> 'QuerySet':
        """
        Создание QuerySet с фильтрами для сложных запросов.
        
        Args:
            *args: FilterExpression объекты (F() выражения)
            **kwargs: Простые условия фильтрации для обратной совместимости
            
        Returns:
            QuerySet объект для построения сложных запросов
            
        Examples:
            # Новый синтаксис с F() объектами
            from b3sdk.api.query import F
            
            territories.filter(F("population") > 1000000)
            territories.filter(
                (F("type") == "city") & (F("population") > 500000)
            )
            
            # Старый синтаксис (обратная совместимость)
            territories.filter(status="active", type="city")
        """
        from b3sdk.core.query_builder import QuerySet
        
        # Создаем QuerySet
        qs = QuerySet(self.dataset_code, self.transport)
        
        # Обрабатываем F() объекты
        if args:
            qs = qs.filter(*args)
        
        # Обрабатываем kwargs для обратной совместимости
        if kwargs:
            from b3sdk.core.query_builder import F
            for field, value in kwargs.items():
                qs = qs.filter(F(field) == value)
        
        return qs
    
    def exclude(self, *args, **kwargs) -> 'QuerySet':
        """
        Создание QuerySet с исключающими фильтрами.
        
        Args:
            *args: FilterExpression объекты для исключения
            **kwargs: Простые условия исключения
            
        Returns:
            QuerySet объект с исключающими фильтрами
            
        Examples:
            from b3sdk.api.query import F
            
            territories.exclude(F("is_deleted") == True)
            territories.exclude(status="deleted")
        """
        from b3sdk.core.query_builder import QuerySet
        
        # Создаем QuerySet
        qs = QuerySet(self.dataset_code, self.transport)
        
        # Обрабатываем F() объекты
        if args:
            qs = qs.exclude(*args)
        
        # Обрабатываем kwargs
        if kwargs:
            from b3sdk.core.query_builder import F
            for field, value in kwargs.items():
                qs = qs.exclude(F(field) == value)
        
        return qs
    
    def search(self, query: str) -> 'QuerySet':
        """
        Создание QuerySet с текстовым поиском.
        
        Args:
            query: Поисковый запрос
            
        Returns:
            QuerySet объект с текстовым поиском
            
        Examples:
            territories.search("Москва")
            territories.search("город").filter(F("population") > 100000)
        """
        from b3sdk.core.query_builder import QuerySet
        
        qs = QuerySet(self.dataset_code, self.transport)
        return qs.search(query)
    
    def all(self) -> 'QuerySet':
        """
        Получение всех записей через QuerySet.
        
        Returns:
            QuerySet объект без фильтров
            
        Examples:
            # Все записи
            territories.all().execute()
            
            # С сортировкой
            territories.all().order_by("-created_at").execute()
            
            # С пагинацией
            territories.all().limit(10).offset(20).execute()
        """
        from b3sdk.core.query_builder import QuerySet
        
        return QuerySet(self.dataset_code, self.transport)
    
    def simple_filter(self, **conditions) -> List[Dict[str, Any]]:
        """
        Простая фильтрация объектов (legacy метод).
        
        Args:
            **conditions: Условия фильтрации
            
        Returns:
            Список объектов, соответствующих условиям
            
        Note:
            Устаревший метод. Используйте filter().execute() для новых проектов.
        """
        # Формирование простых фильтров
        filter_expressions = []
        for field, value in conditions.items():
            if isinstance(value, str):
                filter_expressions.append(f'data.{field} == "{value}"')
            else:
                filter_expressions.append(f'data.{field} == {value}')
        
        params = {}
        if filter_expressions:
            params['filter_expression'] = ' AND '.join(filter_expressions)
        
        response = self.transport.request(
            'GET',
            f'/{self.full_dataset_code}/',
            params=params
        )
        
        # Возвращаем только данные без метаинформации
        result = response['json']
        return result.get('data', result)
