# Обратная совместимость: реэкспорт из нового публичного модуля
# TODO (2025-03): Deprecated - используйте b3sdk.datasets

import warnings

warnings.warn(
    "Importing from b3sdk.api.datasets is deprecated. "
    "Use 'from b3sdk.datasets import DatasetRepository' instead.",
    DeprecationWarning,
    stacklevel=2
)

from b3sdk.datasets import DatasetRepository

__all__ = ['DatasetRepository']
