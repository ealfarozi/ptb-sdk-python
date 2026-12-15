"""Typed errors matching the PTB Public API error catalog."""

from __future__ import annotations

from typing import Any, Dict, Optional, Type


class PTBError(Exception):
    """Base class for every error raised by the SDK."""


class PTBConnectionError(PTBError):
    """The request could not reach the API (network failure or timeout).

    Named ``PTBConnectionError`` so it does not shadow the builtin ``ConnectionError``.
    """


class APIError(PTBError):
    """The API answered with an error body ``{"error": {...}, "request_id": ...}``."""

    code: str = "api_error"

    def __init__(
        self,
        message: str,
        *,
        status: int,
        code: Optional[str] = None,
        docs_url: Optional[str] = None,
        request_id: Optional[str] = None,
        retry_after: Optional[float] = None,
        body: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        if code:
            self.code = code
        self.docs_url = docs_url
        self.request_id = request_id
        self.retry_after = retry_after
        self.body = body

    def __str__(self) -> str:
        rid = f" (request_id={self.request_id})" if self.request_id else ""
        return f"[{self.status} {self.code}] {self.message}{rid}"


class InvalidParamsError(APIError):
    code = "invalid_params"


class RangeTooLargeError(InvalidParamsError):
    code = "range_too_large"


class UnauthorizedError(APIError):
    code = "unauthorized"


class InsufficientCreditsError(APIError):
    code = "insufficient_credits"


class AccessBlockedError(APIError):
    """HTTP 403 ``access_blocked``: the key or account is blocked."""

    code = "access_blocked"


class IdempotencyInProgressError(APIError):
    """HTTP 409 ``idempotency_in_progress``: a request with the same Idempotency-Key is still running."""

    code = "idempotency_in_progress"


class NotFoundError(APIError):
    code = "not_found"


class SymbolNotFoundError(NotFoundError):
    code = "symbol_not_found"


class RateLimitedError(APIError):
    code = "rate_limited"


class DataPreparingError(APIError):
    """HTTP 503 ``preparing``: data is being prepared; retried automatically until ``max_retries``.

    A bare HTTP 202 with an error body is also mapped here (and retried) for robustness.
    """

    code = "preparing"


class ServerError(APIError):
    code = "server_error"


class StreamError(PTBError):
    """An ``{"type": "error"}`` message from the stream (e.g. ``insufficient_credits``)."""

    def __init__(self, message: Dict[str, Any]) -> None:
        self.message = message
        inner = message.get("error")
        err: Dict[str, Any] = inner if isinstance(inner, dict) else message
        self.code = err.get("code")
        super().__init__(f"stream error {self.code}: {err.get('message')}")


ERROR_CODES: Dict[str, Type[APIError]] = {
    "invalid_params": InvalidParamsError,
    "invalid_param": InvalidParamsError,  # legacy singular spelling from older servers
    "range_too_large": RangeTooLargeError,
    "unauthorized": UnauthorizedError,
    "insufficient_credits": InsufficientCreditsError,
    "symbol_not_found": SymbolNotFoundError,
    "rate_limited": RateLimitedError,
    "access_blocked": AccessBlockedError,
    "idempotency_in_progress": IdempotencyInProgressError,
    "preparing": DataPreparingError,
}

_BY_STATUS: Dict[int, Type[APIError]] = {
    400: InvalidParamsError,
    401: UnauthorizedError,
    402: InsufficientCreditsError,
    404: NotFoundError,
    429: RateLimitedError,
    202: DataPreparingError,
}


def error_from_response(status: int, body: Any, request_id: Optional[str], retry_after: Optional[float]) -> APIError:
    err = body.get("error") if isinstance(body, dict) else None
    code = message = docs = None
    if isinstance(err, dict):
        code, message, docs = err.get("code"), err.get("message"), err.get("docs_url")
    if isinstance(body, dict):
        request_id = body.get("request_id") or request_id
    cls = ERROR_CODES.get(code or "") or _BY_STATUS.get(status) or (ServerError if status >= 500 else APIError)
    return cls(
        message or f"HTTP {status}",
        status=status,
        code=code,
        docs_url=docs,
        request_id=request_id,
        retry_after=retry_after,
        body=body,
    )
