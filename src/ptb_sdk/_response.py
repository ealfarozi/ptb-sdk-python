from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Generic, Optional, TypeVar

T = TypeVar("T")


@dataclass
class Billing:
    """The ``billing`` block of a response plus the credit headers."""

    credits_charged: Optional[int] = None
    balance_after: Optional[int] = None
    free: Optional[bool] = None
    rule: Optional[str] = None
    #: ``X-PTB-Credits-Charged`` header
    header_charged: Optional[int] = None
    #: ``X-PTB-Credits-Remaining`` header
    header_remaining: Optional[int] = None

    @property
    def charged(self) -> Optional[int]:
        return self.credits_charged if self.credits_charged is not None else self.header_charged

    @property
    def remaining(self) -> Optional[int]:
        return self.balance_after if self.balance_after is not None else self.header_remaining


@dataclass
class RateLimit:
    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset: Optional[int] = None


@dataclass
class Response(Generic[T]):
    """A decoded API response.

    ``data`` is ``None`` when ``not_modified`` is true (HTTP 304, 0 Kredit).
    """

    data: Optional[T]
    meta: Dict[str, Any] = field(default_factory=dict)
    billing: Billing = field(default_factory=Billing)
    rate_limit: RateLimit = field(default_factory=RateLimit)
    request_id: Optional[str] = None
    etag: Optional[str] = None
    status: int = 200
    not_modified: bool = False
    headers: Dict[str, str] = field(default_factory=dict)

    @property
    def has_more(self) -> bool:
        """``meta.has_more`` from the server; ``False`` when the field is missing."""
        return self.meta.get("has_more") is True

    @property
    def next_cursor(self) -> Optional[str]:
        """Cursor for the next page, or ``None`` when this is the last page.

        A cursor is only returned when ``has_more`` is true *and* ``meta.next_cursor`` is a
        non-empty string, so paging always stops when either field is missing.
        """
        cur = self.meta.get("next_cursor")
        return cur if self.has_more and isinstance(cur, str) and cur else None
