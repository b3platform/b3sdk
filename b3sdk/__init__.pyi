# Минимальный stub для контроля автокомплита
from .client import B3Client as B3Client
from .datasets import F as F
from .exceptions import (
    B3SDKException as B3SDKException,
    ValidationError as ValidationError,
    ResourceNotFoundError as ResourceNotFoundError,
    NetworkError as NetworkError,
    AuthenticationError as AuthenticationError,
)

__version__: str
__author__: str
__all__: list[str]