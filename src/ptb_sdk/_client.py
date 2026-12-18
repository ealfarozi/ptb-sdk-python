"""HTTP transport: auth, retries with backoff, idempotency, billing headers, paging."""

from __future__ import annotations

import asyncio
import os
import random
import time
import uuid
from email.utils import parsedate_to_datetime
from typing import Any, AsyncIterator, Dict, Iterator, Mapping, Optional, Tuple

import httpx

from . import _errors
from ._endpoints import _AsyncEndpoints, _Endpoints
from ._response import Billing, RateLimit, Response
from ._version import __version__

DEFAULT_BASE_URL = "https://api.papertobillion.com/v1"
#: 202 is retried as "not ready yet" (an accepted-but-pending answer); 503 ``preparing`` likewise.
RETRY_STATUSES = {202, 429, 500, 502, 503, 504}


def _int(v: Optional[str]) -> Optional[int]:
    try:
        return int(v) if v is not None and v != "" else None
    except ValueError:
        return None


def _retry_after(headers: Mapping[str, str]) -> Optional[float]:
    v = headers.get("retry-after")
    if not v:
        return None
    try:
        return max(0.0, float(v))
    except ValueError:
        try:
            return max(0.0, parsedate_to_datetime(v).timestamp() - time.time())
        except (TypeError, ValueError):
            return None


def _clean(params: Mapping[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in params.items():
        if v is None:
            continue
        if isinstance(v, bool):
            v = "true" if v else "false"
        elif isinstance(v, (list, tuple)):
            v = ",".join(str(x) for x in v)
        out[k] = v
    return out


class _Base:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: float,
        max_retries: int,
        backoff_base: float,
        backoff_max: float,
        user_agent: Optional[str],
    ) -> None:
        key = api_key or os.environ.get("PTB_API_KEY")
        if not key:
            raise _errors.PTBError("API key missing: pass api_key=... or set the PTB_API_KEY environment variable")
        self.api_key = key
        self.base_url = (base_url or os.environ.get("PTB_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self.user_agent = user_agent or f"ptb-sdk-python/{__version__}"

    def _headers(self, method: str, idempotency_key: Optional[str], if_none_match: Optional[str]) -> Dict[str, str]:
        h = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        # One key per logical call (GET included), reused on every retry of that call.
        h["Idempotency-Key"] = idempotency_key or str(uuid.uuid4())
        if if_none_match:
            h["If-None-Match"] = if_none_match
        return h

    def _delay(self, attempt: int, retry_after: Optional[float]) -> float:
        if retry_after is not None:
            # Honour the server's Retry-After, but never sleep longer than backoff_max.
            return min(retry_after, self.backoff_max)
        d: float = min(self.backoff_max, self.backoff_base * (2**attempt))
        return d * (0.5 + random.random() / 2)

    def _should_retry(self, status: int, attempt: int) -> bool:
        return status in RETRY_STATUSES and attempt < self.max_retries

    def _parse(self, r: httpx.Response) -> Response[Any]:
        hdr = {k.lower(): v for k, v in r.headers.items()}
        rl = RateLimit(_int(hdr.get("ratelimit-limit")), _int(hdr.get("ratelimit-remaining")), _int(hdr.get("ratelimit-reset")))
        bh = Billing(header_charged=_int(hdr.get("x-ptb-credits-charged")), header_remaining=_int(hdr.get("x-ptb-credits-remaining")))
        rid = hdr.get("x-request-id")
        if r.status_code == 304:
            return Response(
                data=None, billing=bh, rate_limit=rl, request_id=rid, etag=hdr.get("etag"), status=304, not_modified=True, headers=hdr
            )
        ctype = hdr.get("content-type", "")
        body: Any
        if "json" in ctype:
            try:
                body = r.json()
            except ValueError:
                body = r.text
        else:
            body = r.text
        if r.status_code >= 400 or (r.status_code == 202 and isinstance(body, dict) and "error" in body):
            raise _errors.error_from_response(r.status_code, body, rid, _retry_after(hdr))
        if not isinstance(body, dict):
            return Response(data=body, billing=bh, rate_limit=rl, request_id=rid, etag=hdr.get("etag"), status=r.status_code, headers=hdr)
        b = body.get("billing") or {}
        bh.credits_charged = b.get("credits_charged")
        bh.balance_after = b.get("balance_after")
        bh.free = b.get("free")
        bh.rule = b.get("rule")
        # POST /batch answers {status, results, billing} without a "data" envelope: expose the rest as data.
        data = body["data"] if "data" in body else {k: v for k, v in body.items() if k not in ("billing", "meta", "request_id")} or None
        return Response(
            data=data,
            meta=body.get("meta") or {},
            billing=bh,
            rate_limit=rl,
            request_id=body.get("request_id") or rid,
            etag=hdr.get("etag"),
            status=r.status_code,
            headers=hdr,
        )

    def _prep(
        self, method: str, path: str, params: Optional[Mapping[str, Any]], idempotency_key: Optional[str], if_none_match: Optional[str]
    ) -> Tuple[str, Dict[str, Any], Dict[str, str]]:
        return self.base_url + path, _clean(params or {}), self._headers(method, idempotency_key, if_none_match)


class SyncTransport(_Base):
    def __init__(self, http: Optional[httpx.Client] = None, **kw: Any) -> None:
        super().__init__(**kw)
        self._http = http or httpx.Client(timeout=self.timeout)

    def request(
        self,
        method: str,
        path: str,
        params: Optional[Mapping[str, Any]] = None,
        *,
        body: Any = None,
        idempotency_key: Optional[str] = None,
        if_none_match: Optional[str] = None,
    ) -> Response[Any]:
        url, q, h = self._prep(method, path, params, idempotency_key, if_none_match)
        attempt = 0
        while True:
            try:
                r = self._http.request(method, url, params=q, headers=h, json=body)
            except httpx.TransportError as e:
                if attempt < self.max_retries:
                    time.sleep(self._delay(attempt, None))
                    attempt += 1
                    continue
                raise _errors.PTBConnectionError(str(e)) from e
            if self._should_retry(r.status_code, attempt):
                time.sleep(self._delay(attempt, _retry_after(r.headers)))
                attempt += 1
                continue
            return self._parse(r)

    def raw(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        url, q, h = self._prep(method, path, params, None, None)
        return self._http.request(method, url, params=q, headers=h)

    def paginate(self, path: str, params: Mapping[str, Any]) -> Iterator[Any]:
        p = dict(params)
        while True:
            res = self.request("GET", path, p)
            yield from res.data or []
            cur = res.next_cursor
            if not cur or cur == p.get("cursor"):  # last page, or a server repeating itself
                return
            p["cursor"] = cur

    def live_windows(self, path: str, params: Mapping[str, Any], max_pages: int, idempotency_key: Optional[str]) -> Iterator[Response[Any]]:
        p = dict(params)
        for page in range(max(1, int(max_pages))):
            key = f"{idempotency_key}:{page}" if idempotency_key else None
            res = self.request("GET", path, p, idempotency_key=key)
            yield res
            nxt = res.next_before_seq
            if nxt is None:
                return
            p["before_seq"] = nxt

    def close(self) -> None:
        self._http.close()


class AsyncTransport(_Base):
    def __init__(self, http: Optional[httpx.AsyncClient] = None, **kw: Any) -> None:
        super().__init__(**kw)
        self._http = http or httpx.AsyncClient(timeout=self.timeout)

    async def request(
        self,
        method: str,
        path: str,
        params: Optional[Mapping[str, Any]] = None,
        *,
        body: Any = None,
        idempotency_key: Optional[str] = None,
        if_none_match: Optional[str] = None,
    ) -> Response[Any]:
        url, q, h = self._prep(method, path, params, idempotency_key, if_none_match)
        attempt = 0
        while True:
            try:
                r = await self._http.request(method, url, params=q, headers=h, json=body)
            except httpx.TransportError as e:
                if attempt < self.max_retries:
                    await asyncio.sleep(self._delay(attempt, None))
                    attempt += 1
                    continue
                raise _errors.PTBConnectionError(str(e)) from e
            if self._should_retry(r.status_code, attempt):
                await asyncio.sleep(self._delay(attempt, _retry_after(r.headers)))
                attempt += 1
                continue
            return self._parse(r)

    async def raw(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        url, q, h = self._prep(method, path, params, None, None)
        return await self._http.request(method, url, params=q, headers=h)

    async def paginate(self, path: str, params: Mapping[str, Any]) -> AsyncIterator[Any]:
        p = dict(params)
        while True:
            res = await self.request("GET", path, p)
            for row in res.data or []:
                yield row
            cur = res.next_cursor
            if not cur or cur == p.get("cursor"):  # last page, or a server repeating itself
                return
            p["cursor"] = cur

    async def live_windows(
        self, path: str, params: Mapping[str, Any], max_pages: int, idempotency_key: Optional[str]
    ) -> AsyncIterator[Response[Any]]:
        p = dict(params)
        for page in range(max(1, int(max_pages))):
            key = f"{idempotency_key}:{page}" if idempotency_key else None
            res = await self.request("GET", path, p, idempotency_key=key)
            yield res
            nxt = res.next_before_seq
            if nxt is None:
                return
            p["before_seq"] = nxt

    async def aclose(self) -> None:
        await self._http.aclose()


class PTB(_Endpoints):
    """Synchronous client for the PTB Public API.

    >>> from ptb_sdk import PTB
    >>> ptb = PTB()  # reads PTB_API_KEY
    >>> ptb.stocks.quote("BBCA").data
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_base: float = 0.5,
        backoff_max: float = 30.0,
        user_agent: Optional[str] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._transport = SyncTransport(
            http=http_client,
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            backoff_base=backoff_base,
            backoff_max=backoff_max,
            user_agent=user_agent,
        )
        self._init_endpoints(self._transport)

    def request(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None, **kw: Any) -> Response[Any]:
        """Low-level call for any ``/v1`` path (e.g. a newer endpoint not yet in the SDK)."""
        return self._transport.request(method, path, params, **kw)

    def raw(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        """Unparsed response (no JSON parsing). No retries."""
        return self._transport.raw(method, path, params)

    def live_windows(
        self,
        path: str,
        params: Optional[Mapping[str, Any]] = None,
        *,
        max_pages: int,
        idempotency_key: Optional[str] = None,
    ) -> Iterator[Response[Any]]:
        """Walk today's session backwards, one live window (at most 1,000 trades) per page.

        For the trade endpoints that return ``meta.live_window``: ``/stocks/{symbol}/trades``,
        ``trades/summary``, ``orderflow``, ``big-trades``, ``volume-profile``, ``auction``,
        ``flow-summary`` and ``pressure``.

        **Cost:** every page is a separate 5 Kredit hit, so ``max_pages`` is required (values below 1
        mean 1). Each next page repeats the request with ``before_seq = meta.live_window.next_before_seq``.
        Stops after ``max_pages``, when ``has_older`` is false or ``next_before_seq`` is null, or when the
        response has no ``live_window`` (finished session: that one response is yielded; use the
        ``*_iter`` methods for its ``next_cursor`` pages). ``idempotency_key`` is sent as ``f"{key}:{page}"``.

        >>> for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
        ...     print(res.live_window, len(res.data or []))
        """
        return self._transport.live_windows(path, params or {}, max_pages, idempotency_key)

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> PTB:
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


class AsyncPTB(_AsyncEndpoints):
    """Asyncio client for the PTB Public API. Same surface as :class:`PTB`, with ``await``."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        backoff_base: float = 0.5,
        backoff_max: float = 30.0,
        user_agent: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._transport = AsyncTransport(
            http=http_client,
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            backoff_base=backoff_base,
            backoff_max=backoff_max,
            user_agent=user_agent,
        )
        self._init_endpoints(self._transport)
        self.api_key = self._transport.api_key
        self.base_url = self._transport.base_url

    async def request(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None, **kw: Any) -> Response[Any]:
        return await self._transport.request(method, path, params, **kw)

    async def raw(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None) -> httpx.Response:
        return await self._transport.raw(method, path, params)

    def live_windows(
        self,
        path: str,
        params: Optional[Mapping[str, Any]] = None,
        *,
        max_pages: int,
        idempotency_key: Optional[str] = None,
    ) -> AsyncIterator[Response[Any]]:
        """Walk today's session backwards, one live window (at most 1,000 trades) per page.

        For the trade endpoints that return ``meta.live_window``: ``/stocks/{symbol}/trades``,
        ``trades/summary``, ``orderflow``, ``big-trades``, ``volume-profile``, ``auction``,
        ``flow-summary`` and ``pressure``.

        **Cost:** every page is a separate 5 Kredit hit, so ``max_pages`` is required (values below 1
        mean 1). Each next page repeats the request with ``before_seq = meta.live_window.next_before_seq``.
        Stops after ``max_pages``, when ``has_older`` is false or ``next_before_seq`` is null, or when the
        response has no ``live_window`` (finished session: that one response is yielded; use the
        ``*_iter`` methods for its ``next_cursor`` pages). ``idempotency_key`` is sent as ``f"{key}:{page}"``.

        >>> async for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
        ...     print(res.live_window, len(res.data or []))
        """
        return self._transport.live_windows(path, params or {}, max_pages, idempotency_key)

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def __aenter__(self) -> AsyncPTB:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()
