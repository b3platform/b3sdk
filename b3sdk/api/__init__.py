# Обратная совместимость: реэкспорт из новых публичных модулей
# TODO (2025-03): Deprecated - удалить в версии 1.0

import warnings

# Предупреждение о депрекейшне
warnings.warn(
    "Importing from b3sdk.api is deprecated. "
    "Use 'from b3sdk.datasets import F, DatasetRepository' and "
    "'from b3sdk.exceptions import FieldError, QueryError' instead.",
    DeprecationWarning,
    stacklevel=2
)

# Реэкспорт для обратной совместимости
from b3sdk.datasets import DatasetRepository, F
from b3sdk.exceptions import FieldError, QueryError

__all__ = ['DatasetRepository', 'F', 'FieldError', 'QueryError']