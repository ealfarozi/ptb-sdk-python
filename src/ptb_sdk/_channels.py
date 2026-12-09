"""WebSocket constants that do not need the optional ``websockets`` dependency."""

from __future__ import annotations

from typing import Tuple

DEFAULT_STREAM_URL = "wss://api.papertobillion.com/v1/stream"

#: Channels defined in spec/asyncapi.json (immutable)
CHANNELS: Tuple[str, ...] = (
    "trades",
    "orderflow",
    "orderbook",
    "heatmap",
    "bigtrades",
    "bookevents",
    "quote",
    "index",
    "market",
    "picks",
)
#: Channels the server accepts ``op: resume`` for (it answers ``invalid_resume`` for any other)
RESUMABLE: Tuple[str, ...] = ("trades",)
