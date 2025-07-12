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
from typing import Dict, Any, List, Optional, Union, Tuple, TYPE_CHECKING, NamedTuple
from b3sdk._transport.base import Transport
from b3sdk._types.exceptions import ValidationError, ResourceNotFoundError, PermissionDeniedError

if TYPE_CHECKING:
    from b3sdk._core.query_builder import QuerySet, FilterExpression
    from b3sdk._core.dataset_schema import DatasetSchema


class DataValidationResult(NamedTuple):
    """
    Результат валидации данных датасета.
    
    Attributes:
        is_valid: Прошла ли валидация успешно
        missing_fields: Список отсутствующих обязательных полей
        invalid_fields: Словарь с ошибками валидации (поле -> сообщение об ошибке)
    """
    is_valid: bool
    missing_fields: List[str]
    invalid_fields: Dict[str, str]


class DatasetRepository:
    """Репозиторий для работы с dataset через универсальный эндпоинт."""
    
    def __init__(self, dataset_code: str, transport: Transport, schema: 'DatasetSchema'):
        """
        Инициализация репозитория.
        
        Args:
            dataset_code: Код dataset (DocType.code) без префикса wf__
            transport: Транспорт для HTTP запросов
            schema: Схема датасета (обязательна)
        """
        if schema is None:
            raise ValueError("Schema is required for DatasetRepository")
            
        self.dataset_code = dataset_code
        self.transport = transport
        self._prefix = "wf__"
        self._schema = schema
        # Model name всегда берем из схемы
        self.model_name = schema.model_code
        self._b3platform_api = None  # Lazy initialization
    
    @property
    def full_dataset_code(self) -> str:
        """
        Полный код dataset с префиксом wf__ в формате:
        wf__<model_name>__<dataset_code>
        
        Например: wf__waste_site__waste_site
        """
        return f"{self._prefix}{self.model_name}__{self.dataset_code}"
    
    @property
    def b3platform(self) -> 'B3PlatformAPI':
        """
        Доступ к API операций с Платформой Big3.
        
        Returns:
            B3PlatformAPI для операций с платформой
        """
        if self._b3platform_api is None:
            from b3sdk._core.platform import B3PlatformAPI, PortalBuilderAdapter
            from b3sdk._core.dataset_registry import DatasetRegistry
            
            # Создаем адаптер для Portal Builder
            adapter = PortalBuilderAdapter(
                transport=self.transport,
                api_prefix="/api/portal-builder"
            )
            
            # Создаем platform API
            self._b3platform_api = B3PlatformAPI(
                adapter=adapter,
                dataset_registry=DatasetRegistry,
                dataset_code=self.dataset_code
            )
        return self._b3platform_api
    
    @property
    def platform(self) -> 'B3PlatformAPI':
        """DEPRECATED: Используйте b3platform вместо platform."""
        import warnings
        warnings.warn(
            "dataset.platform deprecated, используйте dataset.b3platform",
            DeprecationWarning,
            stacklevel=2
        )
        return self.b3platform
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Создание нового объекта в dataset.
        
        Args:
            data: Данные для создания объекта
            
        Returns:
            Созданный объект с присвоенным ID
            
        Raises:
            ValidationError: При ошибках валидации
            DatasetFieldValidationError: При ошибках валидации полей
            PermissionDeniedError: При недостатке прав
        """
        # Валидация данных через схему
        self._schema.validate_data(data)
        
        response = self.transport.request(
            'POST',
            f'/api/{self.full_dataset_code}/',
            json=data,
            headers={'Content-Type': 'application/json'}
        )
        
        # Проверяем успешность запроса
        if not response.get('success', True):
            # Если есть информация об ошибке в ответе
            error_info = response.get('json', {})
            error_msg = error_info.get('error', 'Creation failed')
            raise ValidationError(f"Failed to create object: {error_msg}")
        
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
            ResourceNotFoundError: Если объект не найден
        """
        params = {}
        if only:
            # Формирование GraphQL-подобного запроса полей
            params['query'] = '{' + ','.join(only) + '}'
        
        response = self.transport.request(
            'GET',
            f'/api/{self.full_dataset_code}/{obj_id}/',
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
            ResourceNotFoundError: Если объект не найден
            ValidationError: При ошибках валидации
            DatasetFieldValidationError: При ошибках валидации полей
        """
        # Частичная валидация при update
        self._schema.validate_data(data, partial=True)
        
        response = self.transport.request(
            'PUT',
            f'/api/{self.full_dataset_code}/{obj_id}/',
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
            ResourceNotFoundError: Если объект не найден
            PermissionDeniedError: При недостатке прав
        """
        self.transport.request(
            'DELETE',
            f'/api/{self.full_dataset_code}/{obj_id}/'
        )
    
    def validate_data(self, data: Dict[str, Any], *, partial: bool = False) -> DataValidationResult:
        """
        Валидировать данные на соответствие схеме датасета.
        
        Проверяет:
        - Наличие обязательных полей
        - Базовую проверку типов (где возможно)
        - Соответствие constraints (если определены)
        
        Args:
            data: Словарь с данными для валидации
            partial: True для частичной валидации (только переданные поля)
                    False для полной валидации (проверка обязательных полей)
            
        Returns:
            DataValidationResult с информацией об ошибках
            
        Example:
            >>> data = {"name": "Москва", "type": "city"}
            >>> result = dataset.validate_data(data)
            >>> if not result.is_valid:
            ...     print(f"Отсутствуют поля: {result.missing_fields}")
            ...     for field, error in result.invalid_fields.items():
            ...         print(f"{field}: {error}")
        """
        from b3sdk._types.exceptions import DatasetFieldValidationError
        
        missing_fields: List[str] = []
        invalid_fields: Dict[str, str] = {}
        
        try:
            # Пытаемся выполнить валидацию через схему
            self._schema.validate_data(data, partial=partial)
            # Если исключение не выброшено, валидация прошла успешно
            return DataValidationResult(
                is_valid=True,
                missing_fields=[],
                invalid_fields={}
            )
        except DatasetFieldValidationError as e:
            # Обрабатываем ошибки валидации полей
            if "Required field" in str(e):
                # Извлекаем имя поля из сообщения об ошибке
                field_name = e.field_name or str(e).split("'")[1]
                missing_fields.append(field_name)
            elif "Unknown field" in str(e):
                # Неизвестное поле
                invalid_fields[e.field_name] = str(e)
            else:
                # Другие ошибки валидации (неверный тип и т.д.)
                invalid_fields[e.field_name] = str(e)
        
        # Если не partial, проверяем все обязательные поля
        if not partial:
            fields = self._schema.get_fields()
            for field in fields:
                if field.required and field.code not in data and field.code not in missing_fields:
                    missing_fields.append(field.code)
        
        # Проверяем типы для переданных полей
        fields = self._schema.get_fields()
        field_map = {field.code: field for field in fields}
        
        for field_code, value in data.items():
            if field_code in invalid_fields:
                continue  # Уже обработано
                
            field = field_map.get(field_code)
            if not field:
                invalid_fields[field_code] = f"Unknown field '{field_code}' in dataset '{self.dataset_code}'"
                continue
            
            # Базовая проверка типов
            expected_type = field.field_type
            type_valid = False
            
            if expected_type == str:
                type_valid = isinstance(value, str)
                type_name = "string"
            elif expected_type == int:
                type_valid = isinstance(value, int) and not isinstance(value, bool)
                type_name = "int"
            elif expected_type == float:
                type_valid = isinstance(value, (int, float)) and not isinstance(value, bool)
                type_name = "float"
            elif expected_type == bool:
                type_valid = isinstance(value, bool)
                type_name = "bool"
            else:
                # Для других типов пока пропускаем валидацию
                type_valid = True
            
            if not type_valid:
                invalid_fields[field_code] = f"Expected {type_name} but got {type(value).__name__}"
        
        return DataValidationResult(
            is_valid=(len(missing_fields) == 0 and len(invalid_fields) == 0),
            missing_fields=missing_fields,
            invalid_fields=invalid_fields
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
            f'/api/{self.full_dataset_code}/',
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
            from b3sdk import F
            
            territories.filter(F("population") > 1000000)
            territories.filter(
                (F("type") == "city") & (F("population") > 500000)
            )
            
            # Старый синтаксис (обратная совместимость)
            territories.filter(status="active", type="city")
        """
        from b3sdk._core.query_builder import QuerySet
        
        # Создаем QuerySet
        qs = QuerySet(self.full_dataset_code, self.transport)
        
        # Обрабатываем F() объекты
        if args:
            qs = qs.filter(*args)
        
        # Обрабатываем kwargs - передаем их напрямую в QuerySet
        if kwargs:
            qs = qs.filter(**kwargs)
        
        return qs
    
    def exclude(self, *args, **kwargs) -> 'QuerySet':
        """
        Создание QuerySet с исключающими фильтрами.
        
        ВАЖНО: Из-за ограничений API, exclude() поддерживает только простые 
        исключения через kwargs. F выражения и Q объекты не поддерживаются.
        
        Args:
            **kwargs: Простые условия исключения (field=value или field__lookup=value)
            
        Returns:
            QuerySet объект с исключающими фильтрами
            
        Examples:
            # Простое исключение
            territories.exclude(status="deleted")
            
            # Исключение из списка  
            territories.exclude(type__in=["archived", "draft"])
        """
        from b3sdk._core.query_builder import QuerySet
        
        # Создаем QuerySet и передаем параметры напрямую
        qs = QuerySet(self.full_dataset_code, self.transport)
        return qs.exclude(*args, **kwargs)
    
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
        from b3sdk._core.query_builder import QuerySet
        
        qs = QuerySet(self.full_dataset_code, self.transport)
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
        from b3sdk._core.query_builder import QuerySet
        fields_names = self._schema.get_fields_names()
        
        # Всегда включаем id, даже если его нет в схеме
        # Без id невозможна корректная пагинация и идентификация записей
        if 'id' not in fields_names:
            fields_names = ['id'] + fields_names
            
        return QuerySet(self.full_dataset_code, self.transport).only(*fields_names)
    
    def simple_filter(self, **conditions) -> List[Dict[str, Any]]:
        """
        DEPRECATED: Используйте filter().execute() вместо simple_filter().
        
        Простая фильтрация объектов (legacy метод).
        
        Args:
            **conditions: Условия фильтрации
            
        Returns:
            Список объектов, соответствующих условиям
            
        Example:
            >>> # Deprecated:
            >>> results = dataset.simple_filter(type="city", population=1000000)
            >>> 
            >>> # Рекомендуется:
            >>> results = dataset.filter(type="city", population=1000000).execute()
            
        Note:
            Устаревший метод. Используйте filter().execute() для новых проектов.
        """
        import warnings
        warnings.warn(
            "simple_filter() deprecated, используйте filter().execute()",
            DeprecationWarning,
            stacklevel=2
        )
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
            f'/api/{self.full_dataset_code}/',
            params=params
        )
        
        # Возвращаем только данные без метаинформации
        result = response['json']
        return result.get('data', result)
    
    def bulk_create(
        self, 
        data_list: List[Dict[str, Any]], 
        *, 
        batch_size: Optional[int] = None,
        ignore_errors: bool = False
    ) -> Union[List[Dict[str, Any]], Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]]:
        """
        Массовое создание объектов в dataset.
        
        ВАЖНО: Текущая реализация использует цикл с отдельными POST запросами.
        В будущем будет оптимизирована при поддержке bulk эндпоинта платформой.
        
        Args:
            data_list: Список словарей с данными для создания
            batch_size: Размер батча (зарезервировано для будущего использования)
            ignore_errors: Если True, продолжает при ошибках и возвращает (успешные, ошибки)
            
        Returns:
            Если ignore_errors=False: список созданных объектов
            Если ignore_errors=True: кортеж (успешные_объекты, список_ошибок)
            
        Raises:
            ValidationError: При ошибках валидации (если ignore_errors=False)
            DatasetFieldValidationError: При ошибках валидации полей
            
        Examples:
            # Простое использование
            objects = dataset.bulk_create([
                {"name": "Объект 1", "status": 1},
                {"name": "Объект 2", "status": 1}
            ])
            
            # С обработкой ошибок
            success, errors = dataset.bulk_create(data_list, ignore_errors=True)
            for error in errors:
                print(f"Ошибка в записи {error['index']}: {error['error']}")
        """
        if not data_list:
            return [] if not ignore_errors else ([], [])
        
        created_objects = []
        errors = []
        
        # TODO: Когда платформа поддержит bulk эндпоинт, заменить на:
        # POST /api/wf__model__dataset/bulk/
        # с телом: {"objects": data_list}
        
        for index, data in enumerate(data_list):
            try:
                # Создание через обычный create (он сам валидирует)
                created_obj = self.create(data)
                created_objects.append(created_obj)
                
            except Exception as e:
                if ignore_errors:
                    errors.append({
                        "index": index,
                        "data": data,
                        "error": str(e)
                    })
                else:
                    # При первой ошибке прерываем выполнение
                    raise
        
        if ignore_errors:
            return created_objects, errors
        return created_objects
    
    def get_schema(self) -> Optional['DatasetSchema']:
        """
        Возвращает схему датасета.
        
        Returns:
            DatasetSchema или None если схемы нет (для обратной совместимости)
        """
        return self._schema
    
    def get_fields(self) -> Dict[str, Dict[str, Any]]:
        """
        Получить информацию о полях датасета.
        
        Returns:
            Словарь где ключ - имя поля, значение - характеристики поля
            
        Example:
            >>> fields = dataset.get_fields()
            >>> for name, info in fields.items():
            ...     print(f"{name}: {info['type']} {'(required)' if info['required'] else ''}")
        """
        if not self._schema:
            return {}
            
        fields = self._schema.get_fields()
        result = {}
        
        for field in fields:
            # Фильтруем служебные поля (начинающиеся с _ или __)
            if field.code.startswith('_'):
                continue
                
            field_info = {
                "type": field.type_string,
                "required": field.required
            }
            
            # Добавляем опциональные поля из метаданных
            if field.metadata:
                # Описание поля
                if "description" in field.metadata:
                    field_info["description"] = field.metadata["description"]
                    
                # Варианты значений
                # Приоритет: choices > enum_values
                if "choices" in field.metadata:
                    field_info["choices"] = field.metadata["choices"]
                elif "enum_values" in field.metadata:
                    field_info["choices"] = field.metadata["enum_values"]
            
            result[field.code] = field_info
            
        return result
