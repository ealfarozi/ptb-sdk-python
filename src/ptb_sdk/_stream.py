"""WebSocket client for ``wss://api.papertobillion.com/v1/stream``.

Keeps the subscription set and the last ``seq`` per (channel, symbol). After a
dropped connection it reconnects with backoff and re-subscribes every channel.
For ``trades`` (the only channel the server can resume) it first sends ``resume``
from the last ``seq`` it saw, so no trade is skipped (resent trades are billed
5 credits per 1,000). Other channels simply continue from the live feed.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
from types import MappingProxyType
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple

try:
    import websockets
except ImportError as e:  # pragma: no cover - exercised via a subprocess test
    raise ImportError("ptb_sdk.Stream needs the optional 'websockets' dependency. Install it with: pip install 'ptb-sdk[stream]'") from e

from . import _errors
from ._channels import CHANNELS, DEFAULT_STREAM_URL, RESUMABLE
from ._errors import StreamError
from ._version import __version__

__all__ = ["CHANNELS", "DEFAULT_STREAM_URL", "RESUMABLE", "Stream", "StreamError"]


class Stream:
    """Async WebSocket client with automatic reconnect and resume.

    >>> async with Stream() as s:
    ...     await s.subscribe("trades", ["BBCA", "BBRI"])
    ...     async for msg in s:
    ...         if msg["type"] == "event":
    ...             print(msg["symbol"], msg["data"])
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        url: Optional[str] = None,
        ping_interval: float = 20.0,
        backoff_base: float = 0.5,
        backoff_max: float = 30.0,
        max_reconnects: Optional[int] = None,
        raise_errors: bool = False,
    ) -> None:
        key = api_key or os.environ.get("PTB_API_KEY")
        if not key:
            raise _errors.PTBError("API key missing: pass api_key=... or set the PTB_API_KEY environment variable")
        self._key = key
        self.url = url or os.environ.get("PTB_STREAM_URL") or DEFAULT_STREAM_URL
        self.ping_interval = ping_interval
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self.max_reconnects = max_reconnects
        self.raise_errors = raise_errors
        #: (channel, tf) -> symbols ; symbol "" for market-wide channels
        self._subs: Dict[Tuple[str, Optional[str]], Set[str]] = {}
        self._opts: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}
        #: (channel, symbol) -> last seq seen
        self._last_seq: Dict[Tuple[str, str], int] = {}
        self._ws: Any = None
        self._closed = False
        self._reconnects = 0
        self._connects = 0

    @property
    def last_seq(self) -> Mapping[Tuple[str, str], int]:
        """Read-only view of the last ``seq`` seen per ``(channel, symbol)``. Use :meth:`resume` to change it."""
        return MappingProxyType(self._last_seq)

    @property
    def connects(self) -> int:
        """Number of connection attempts made so far (successful or not)."""
        return self._connects

    # -- public API -------------------------------------------------------
    async def subscribe(self, channel: str, symbols: Optional[Iterable[str]] = None, *, tf: Optional[str] = None, **extra: Any) -> None:
        syms = [s.upper() for s in (symbols or [])]
        key = (channel, tf)
        self._subs.setdefault(key, set()).update(syms or [""])
        if extra:
            self._opts[key] = dict(extra)
        await self._send_if_open(self._op("subscribe", channel, syms, tf, extra))

    async def unsubscribe(self, channel: str, symbols: Optional[Iterable[str]] = None, *, tf: Optional[str] = None) -> None:
        syms = [s.upper() for s in (symbols or [])]
        key = (channel, tf)
        cur = self._subs.get(key, set())
        if syms:
            cur.difference_update(syms)
        else:
            cur.clear()
        if not cur:
            self._subs.pop(key, None)
            self._opts.pop(key, None)
        for s in syms:
            self._last_seq.pop((channel, s), None)
        await self._send_if_open(self._op("unsubscribe", channel, syms, tf, {}))

    async def resume(self, channel: str, symbol: str, from_seq: int) -> None:
        """Explicitly resume one ``trades`` symbol from ``from_seq`` (normally automatic).

        Only the ``trades`` channel can be resumed; other channels raise ``ValueError``.
        """
        if channel not in RESUMABLE:
            raise ValueError(f"resume is only supported for channel 'trades', not {channel!r}")
        self._last_seq[(channel, symbol.upper())] = from_seq
        await self._send_if_open({"op": "resume", "channel": channel, "symbol": symbol.upper(), "from_seq": from_seq})

    async def close(self) -> None:
        self._closed = True
        if self._ws is not None:
            await self._ws.close()
            self._ws = None

    async def __aenter__(self) -> Stream:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    def __aiter__(self) -> Stream:
        return self

    async def __anext__(self) -> Dict[str, Any]:
        while not self._closed:
            if self._ws is None:
                await self._connect()
                if self._ws is None:
                    continue
            try:
                raw = await asyncio.wait_for(self._ws.recv(), timeout=self.ping_interval)
            except asyncio.TimeoutError:
                await self._send_if_open({"op": "ping"})
                continue
            except websockets.ConnectionClosed:
                self._ws = None
                continue
            try:
                decoded: Any = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(decoded, dict):
                continue
            msg: Dict[str, Any] = decoded
            self._reconnects = 0
            t = msg.get("type")
            if t == "event":
                seq, sym, ch = msg.get("seq"), msg.get("symbol"), msg.get("channel")
                if isinstance(seq, int) and ch:
                    self._last_seq[(ch, sym or "")] = seq
            elif t == "pong":
                continue
            elif t == "error" and self.raise_errors:
                raise StreamError(msg)
            return msg
        raise StopAsyncIteration

    # -- internals --------------------------------------------------------
    def _op(self, op: str, channel: str, syms: List[str], tf: Optional[str], extra: Dict[str, Any]) -> Dict[str, Any]:
        m: Dict[str, Any] = {"op": op, "channel": channel}
        if syms:
            m["symbols"] = syms
        if tf:
            m["tf"] = tf
        m.update(extra)
        return m

    async def _send_if_open(self, msg: Dict[str, Any]) -> None:
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps(msg))
            except Exception:  # connection dropped; replayed on reconnect
                self._ws = None

    async def _connect(self) -> None:
        if self._connects > 0:
            if self.max_reconnects is not None and self._reconnects >= self.max_reconnects:
                raise _errors.PTBConnectionError("stream: max_reconnects reached")
            d = min(self.backoff_max, self.backoff_base * (2**self._reconnects)) * (0.5 + random.random() / 2)
            self._reconnects += 1
            await asyncio.sleep(d)
        headers = {"Authorization": f"Bearer {self._key}", "User-Agent": f"ptb-sdk-python/{__version__}"}
        try:
            self._ws = await websockets.connect(self.url, additional_headers=headers, ping_interval=None)
        except Exception as e:  # noqa: BLE001
            self._connects += 1
            self._ws = None
            if getattr(getattr(e, "response", None), "status_code", None) == 401:
                raise _errors.UnauthorizedError("stream: key rejected", status=401) from e
            return
        self._connects += 1
        # Same order as the official guide: resume trades we already saw, then subscribe everything.
        for (ch, tf), syms in list(self._subs.items()):
            for s in sorted(syms):
                seq = self._last_seq.get((ch, s))
                if s and seq is not None and ch in RESUMABLE:
                    await self._send_if_open({"op": "resume", "channel": ch, "symbol": s, "from_seq": seq})
            await self._send_if_open(self._op("subscribe", ch, sorted(x for x in syms if x), tf, self._opts.get((ch, tf), {})))
