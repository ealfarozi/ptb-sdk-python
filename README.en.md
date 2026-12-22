**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Official Python SDK for the **PTB Public API**: Indonesia Stock Exchange data & analytics (REST + WebSocket).

Docs: https://developers.papertobillion.com

---

### Install

```bash
pip install ptb-sdk            # REST only
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+. Dependency: `httpx`; `websockets` only via the `[stream]` extra. Without that extra, `from ptb_sdk import Stream` raises an `ImportError` containing the install command.

### Quickstart

Create an API key at **developers.papertobillion.com → API Keys**, then keep it in the environment. Never write the key in code.

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # reads PTB_API_KEY
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # billing block
print(q.billing.header_charged, q.billing.header_remaining)  # X-PTB-Credits-* headers
```

The key can also be passed directly: `PTB(api_key=os.environ["OTHER_KEY"])`.

### All endpoints

Every `/v1` endpoint has a typed method, grouped by path prefix:

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

There are 86 operations. The `from` parameter is spelled `from_`. The `data` of each response has its own `TypedDict`, so editors can complete column names. The `batch` and `quota.estimate` bodies are typed `BatchRequest` / `QuotaEstimateRequest` (items: `RequestItem` with `path`, optional `id` and `params`); the `batch` result is typed `BatchData` (`status`, `results: List[BatchResult]`).

Dates and times are always ISO 8601 strings (`"2026-11-26"`, `"2026-12-02T15:37:00+07:00"`), in both parameters and responses. This is a permanent decision: the SDK will not convert them to `datetime`.

### Member features

`ptb.me.*` methods read and change the data of the account that owns the API key (Watchlist, Alert Autopilot, notifications, chart quiz, Journal), with the same access rules as the web app and MCP. An account whose Prime ended and that has no tokens gets 403 until renewed; Journal and quiz are for active Prime and staff only. 1 Kredit per hit; refused requests are not charged. Every Alert Autopilot notification costs 2 Play tokens, so `acceptCost: true` is required to create or resume one.

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # list theses
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # "/" allowed, ".." rejected
ptb.guide.get()  # feature guide, 0 Kredit
```

A journal path may contain `/` (e.g. `theses/<id>`, `daily/2026-12-16`) and is sent unescaped. Empty, `.` and `..` segments, or characters other than letters, digits, `_`, `-`, `.`, are rejected with `ValueError` before any request. Other new endpoints: `screener.brokers`, `reference.extreme_results`.

### Paging

List endpoints return at most 1,000 rows per page. The `*_iter` methods follow `meta.next_cursor` until exhausted, with the same filters. The cost is 1 credit per page, except for today's session trade data (`trades`, `trades/summary`, `orderflow`, `big-trades`, `volume-profile`, `auction`, `flow-summary`, `pressure`): 5 credits per hit. One hit uses at most 1,000 trades (default the latest 1,000, or the latest inside `from_time`/`to_time`). Fetch older trades with `before_seq` = `r.next_before_seq` (`meta.live_window.next_before_seq`), 5 credits per page. Repeat hits are charged in full even for the same trades. These pages do not use `next_cursor`, so the iterators do not follow them.

Other rates: trades, Order Flow, and Big Trade of a finished session cost 4 credits per page; `/market/eod` 10 credits per page; `/stocks/{symbol}/brokers/summary` 3 credits per hit. A 304 response is billed like a full response. WebSocket: `trades`/`orderflow`/`bigtrades`/`bookevents` 5 credits per second, `orderbook` 1 credit per second, `quote`/`index`/`picks` 1 credit per minute, `heatmap`/`market` 5 credits per minute; while subscribed, every full minute without data still costs at least 1 credit per channel per symbol, and a connection with no subscriptions is closed after 15 minutes (`idle_timeout`). Full rate list and credit plans: https://developers.papertobillion.com/docs/pricing

`ptb.live_windows` walks today's session backwards one 1,000-trade window at a time and fills `before_seq` for you. **Each page costs 5 Kredit**, so `max_pages` is required (below 1 means 1). It stops when `has_older` is false, `next_before_seq` is null, the cap is reached, or the response has no `live_window` (finished session: one response only).

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = finished session
```

Async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

For manual paging, send `cursor=r.next_cursor`. `r.has_more` is `True` only when the server sends `meta.has_more: true`; `r.next_cursor` is `None` when `has_more` is missing/false or the cursor is empty, so paging always stops.

### Credits, ETag, and 304

- `r.billing`: `credits_charged`, `balance_after`, `free`, `rule`, plus the headers `header_charged`/`header_remaining`.
- `r.rate_limit`: `limit`, `remaining`, `reset`.
- Send `if_none_match=r.etag`. If the data has not changed, the server replies 304: `r.not_modified` is `True`, `r.data` is `None`, and it is billed like a full response (304 saves bandwidth, not credits).

### Retry and idempotency

- Status 429, 5xx (including 503 `preparing` while data is being prepared), and network errors are retried automatically (`max_retries=3`) with exponential backoff + jitter. If the server sends `Retry-After`, the SDK waits that long, but no longer than `backoff_max` (default 30 seconds). HTTP 202 ("not ready yet") responses are retried the same way.
- Every request (GET, POST, PUT, PATCH, DELETE) automatically carries an `Idempotency-Key`, and the same key is reused on every retry so you are not billed twice. You can set it yourself: `ptb.batch(body, idempotency_key="...")`.

### Errors

All errors derive from `ptb_sdk.PTBError`. API errors (`APIError`) have `status`, `code`, `message`, `docs_url`, `request_id`, and `retry_after`.

| Code | HTTP | Class |
|---|---|---|
| `invalid_params` | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError` (subclass of `InvalidParamsError`) |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError` (subclass of `NotFoundError`) |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| network / timeout | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # initial data: only the last 1,000 trades
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

If the connection drops, the SDK reconnects with backoff and then `subscribe`s again to every channel. Only the `trades` channel is `resume`d from the last `seq` per symbol (resent trades cost 5 credits per 1,000); other channels are simply re-subscribed and continue from live data. Channel rates are listed in `spec/asyncapi.json`; for example `picks` costs 1 credit per minute (one subscription, no `symbols`) and `bookevents` 5 credits per second per symbol, with no initial data and no resume. `ping` is sent while the connection is idle. `{"type":"error"}` messages (for example `insufficient_credits`) are passed to the loop. Use `raise_errors=True` if you want those errors raised as `StreamError`. Available channels are in the `ptb_sdk.CHANNELS` tuple: `trades`, `orderflow`, `orderbook`, `heatmap`, `bigtrades`, `bookevents`, `quote`, `index`, `market`, `picks`. `s.last_seq` (last seq per `(channel, symbol)`) and `s.connects` are read-only; use `s.resume(...)` to change the resume point.

### Async and more

- `AsyncPTB` has the same methods as `PTB`, called with `await` (`async for` for `*_iter`).
- Close the client with `ptb.close()` / `await aptb.aclose()` (the Python convention, as in `httpx`), or use `with PTB() as ptb:` / `async with AsyncPTB() as ptb:`. `Stream` is closed with `await s.close()` or `async with`.
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})` returns the raw response (no parsing and no retry).
- `ptb.request("GET", "/path-baru")` calls an endpoint that is not in the SDK yet.
- `PTB_BASE_URL` and `PTB_STREAM_URL` override the default URLs (useful for mocks).

Upgrading from 0.2? See [CHANGELOG.md](CHANGELOG.md) for the 0.3.0 breaking changes.

Full examples are in [`examples/`](examples).

---

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev,stream]'
npx @stoplight/prism-cli@5.14.2 mock -p 4010 spec/openapi.json &   # mock server from the contract
PTB_MOCK_URL=http://127.0.0.1:4010 .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy src
python3 scripts/generate.py --lang python --out src/ptb_sdk/_endpoints.py   # after spec/ changes
```

`src/ptb_sdk/_endpoints.py` is generated from `spec/openapi.json`. CI fails if it is out of date.

This SDK is a thin client only. It contains no PTB analytics logic. Market data is information, not investment advice.

## License

MIT
