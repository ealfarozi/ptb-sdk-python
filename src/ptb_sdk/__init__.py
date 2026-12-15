"""Official Python SDK for the PTB Public API (Bursa Efek Indonesia data & analytics)."""

from importlib.util import find_spec
from typing import TYPE_CHECKING, Any

from ._channels import CHANNELS, DEFAULT_STREAM_URL
from ._client import DEFAULT_BASE_URL, PTB, AsyncPTB
from ._endpoints import BatchData, BatchItemError, BatchRequest, BatchResult, QuotaEstimateRequest, RequestItem
from ._errors import (
    AccessBlockedError,
    APIError,
    DataPreparingError,
    IdempotencyInProgressError,
    InsufficientCreditsError,
    InvalidParamsError,
    NotFoundError,
    PTBConnectionError,
    PTBError,
    RangeTooLargeError,
    RateLimitedError,
    ServerError,
    StreamError,
    SymbolNotFoundError,
    UnauthorizedError,
)
from ._response import Billing, RateLimit, Response
from ._version import __version__

if TYPE_CHECKING:  # pragma: no cover
    from ._stream import Stream


def __getattr__(name: str) -> Any:
    # Stream needs the optional "websockets" extra; import it lazily so the REST client works without it.
    if name == "Stream":
        from ._stream import Stream

        return Stream
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "PTB",
    "AsyncPTB",
    "Stream",
    "StreamError",
    "Response",
    "Billing",
    "RateLimit",
    "BatchRequest",
    "BatchData",
    "BatchResult",
    "BatchItemError",
    "QuotaEstimateRequest",
    "RequestItem",
    "CHANNELS",
    "DEFAULT_BASE_URL",
    "DEFAULT_STREAM_URL",
    "PTBError",
    "APIError",
    "PTBConnectionError",
    "InvalidParamsError",
    "RangeTooLargeError",
    "UnauthorizedError",
    "InsufficientCreditsError",
    "AccessBlockedError",
    "IdempotencyInProgressError",
    "NotFoundError",
    "SymbolNotFoundError",
    "RateLimitedError",
    "DataPreparingError",
    "ServerError",
    "__version__",
]


def _has_websockets() -> bool:
    try:
        return find_spec("websockets") is not None
    except (ImportError, ValueError, AttributeError):  # e.g. sys.modules["websockets"] = None
        return False


if not _has_websockets():  # keep ``from ptb_sdk import *`` working without the [stream] extra
    __all__.remove("Stream")
