# Changelog

## 0.7.0 — 2026-12-30

- `market.net_flow` takes `from_` and `to` (YYYY-MM-DD, up to 370 days, instead of `date`): Aggressive Buy (HAKA), Aggressive Sell (HAKI), auction value and Big Trade counts of every session in the range, today's included, summed per stock. New fields: `sessions`, `first_session`, `last_session`, `missing_sessions` (sessions whose data is not ready and is therefore not summed yet) and `rows[].sessions_traded`. Still 1 Kredit per hit.
- Docs: descriptions of the chart quiz endpoints (`/me/episodes`) synced with the API.

## 0.6.0 — 2026-12-30

- Parameters now match exactly what the API reads:
  - Added: `limit`/`cursor` on daily and per-minute series (`/market/foreign-flow`, `/reference/calendar`; already present on OHLCV, stock foreign flow, index candles, pressure and broker inventory, where the API now applies them), `from`/`to` on both quadrants and `/picks/stats`, `order` on `/account/usage`, and the filters of `/stocks/{symbol}/scripless` (`event_type`, `min_lots`, `min_pct_outstanding`, `sort`, `order`).
  - `/radar/technical` reads `date`, so past sessions work.
  - Removed parameters the API never read, so they only looked like they worked: `fields` everywhere except `/market/eod` and `/stocks/{symbol}/trades`, `sector` on `/market/eod`, `date` on broker flow, `period` on stock foreign flow, `limit`/`cursor` on volume profile. Remove them from your calls when upgrading; results do not change.
- Docs: `GET /stocks/{symbol}/quote`: `board_type` can now be `acceleration` (Papan Akselerasi), whose `ara`/`arb` are 10% up/down; on the Acceleration and Special Monitoring boards, prices of Rp1–10 move at most Rp1. The regular board `arb` text now says 7%.

## 0.5.1 — 2026-12-22

- Docs only, no API or behaviour change. Pricing text matches the current PTB Developers rules: a 304 (ETag match) is billed like a full response (README, docstrings, `etag` example, and spec no longer say "0 Kredit"); README lists the other REST rates (finished-session trades/Order Flow/Big Trade 4 Kredit per page, `/market/eod` 10 per page, broker summary 3 per hit), WebSocket per-second/per-minute rates, the minimum 1 Kredit per minute per channel per symbol while subscribed, and the 15-minute `idle_timeout`, with a link to https://developers.papertobillion.com/docs/pricing.
- `batch` item limits now use the current plan names: Starter 10, Builder 25, Scale 50, Business 100.
- Spec synced with the PTB Public API (adds `x-codeSamples`).

## 0.5.0 — 2026-12-21

- Field names that say their data basis (old names stay as aliases, nothing removed):
  - Foreign Investor (investor type on each trade): `foreign_investor_buy`/`_sell`/`_net` (EOD, foreign flow per stock and per symbol, trades `investors`), `foreign_investor_today`/`_week`/`_month`/`_history` (market flow), `foreignInvestorNet`/`foreignInvestorNet5` (episodes).
  - Foreign Broker (FOREIGN_BROKER list, by ownership of the securities firm): `is_foreign_broker` (brokers summary/flow/top, reference brokers), `foreign_broker_net`/`non_foreign_broker_net` (brokers flow), `isBestBrokerForeignBroker` (screener).
- Docs say "Foreign Investor" or "Foreign Broker" instead of a bare "foreign/asing". `GET /brokers/foreign` is the Foreign Broker list and is not the basis of foreign flow.

- `stocks.ohlcv`: `interval` now accepts `1w` (weekly) and `1mo` (monthly) besides `1d`. Weekly/monthly rows add `start` (first trading day) and `days` (trading days); `date` is the period's last trading day, `prev` the close before it, `value` the sum over the period. Range per request: up to 730 days (1w) or 1,830 days (1mo). Spec synced with the PTB Public API.

## 0.4.3 — 2026-12-18

- New `PTB.live_windows(path, params=None, *, max_pages, idempotency_key=None)` generator of `Response` (and `AsyncPTB.live_windows` async generator) that walks today's session backwards over `meta.live_window`, setting `before_seq = next_before_seq` on each request. Every page is a 5 Kredit hit, so `max_pages` is a required keyword (values below 1 mean 1). Stops when `has_older` is false, `next_before_seq` is null, the cap is reached, or the response has no `live_window` (finished session: that one response is yielded). `idempotency_key` is sent per page as `f"{key}:{page}"`.

## 0.4.2 — 2026-12-17

- Live REST billed per hit: today's session on `trades`, `trades/summary`, `orderflow`, `big-trades`, `volume-profile`, `auction`, `flow-summary` and `pressure` costs a flat 5 Kredit per hit and uses at most 1,000 trades (default the latest; or the latest inside `from_time`/`to_time`). Repeat hits are charged in full; there is no more "already paid" deduction. Book events today: 5 Kredit per hit. Finished sessions stay 1 Kredit per page; WebSocket is unchanged.
- New optional query parameter `before_seq` on those 8 endpoints: pass `meta.live_window.next_before_seq` to fetch the next older 1,000 trades (5 Kredit per page). The iterators follow `next_cursor` only and do not follow `before_seq`.
- New `Response.live_window` and `Response.next_before_seq` for `meta.live_window` = `{from_seq, to_seq, trades, session_trades, has_older, next_before_seq}`.
- Spec synced with the Public API of 2026-12-17: `cursor` on `/market/premarket-auction` and `/indices/activity`; WebSocket snapshot descriptions (max 1,000 rows per message).

## 0.4.1 — 2026-12-16

- Spec synced: member history has no time window anymore (every stored day); one request returns at most 1,000 rows, and daily per-broker/stock series take at most 180 days per request. Endpoint descriptions updated.

## 0.4.0 — 2026-12-16

- Spec synced with the Public API of 2026-12-16: 16 new operations.
- Member features (`/me`), for the account that owns the API key and with the same access rules as the web app and MCP: an account whose Prime ended and that has no tokens gets 403 until renewed; Journal and quiz are for active Prime and staff only. 1 Kredit per hit; refused requests are not charged.
  - Watchlist: `me.update_watchlist(body)`.
  - Alert Autopilot: `me.alerts()`, `me.create_alert(body)`, `me.update_alert(id, body)`, `me.delete_alert(id)`.
  - Notifications: `me.notifications()`, `me.mark_notifications_read(body)`.
  - Chart quiz: `me.create_episode(body)`, `me.reveal_episode(id, body)`.
  - Journal: `me.journal(path)`, `me.create_journal(path, body)`, `me.update_journal(path, body)`, `me.delete_journal(path)`. `path` may contain `/` (e.g. `theses/<id>`) and is sent unescaped; empty, `.` and `..` segments and characters other than letters, digits, `_`, `-`, `.` raise `ValueError` before any request.
- `guide.get()` (`GET /guide`, 0 Kredit), `screener.brokers(from_=..., to=...)`, `reference.extreme_results()`.
- PUT/PATCH/DELETE operations; every write accepts `idempotency_key=` (generated automatically when omitted, reused across retries).
- New typed errors: `AccessBlockedError` (403 `access_blocked`) and `IdempotencyInProgressError` (409 `idempotency_in_progress`).
- The legacy code `invalid_param` maps to `InvalidParamsError`.

## 0.3.0 — 2026-12-09

Pre-1.0 breaking release. Migration notes inline.

### Breaking

- `Response.next_cursor` no longer treats a missing `meta.has_more` as true: a cursor is returned only when `has_more` is true **and** `next_cursor` is a non-empty string. New `Response.has_more` (missing means `False`). `*_iter` also stops if the server repeats a cursor.
- `ConnectionError` renamed to `PTBConnectionError` (it shadowed the builtin). The old name is no longer exported: `except ptb_sdk.ConnectionError` → `except ptb_sdk.PTBConnectionError`.
- `OPERATIONS` is private (`ptb_sdk._endpoints._OPERATIONS`) and removed from `ptb_sdk`. `CHANNELS` stays public and is a tuple.
- `Stream.last_seq` (now a read-only mapping) and `Stream.connects` are read-only properties. Use `Stream.resume()` to set a resume point.
- The legacy `data_preparing` error code is no longer mapped; the server sends 503 `preparing` (`DataPreparingError`). A bare HTTP 202 is still retried.
- `Retry-After` is capped at `backoff_max` (default 30 s) instead of being honoured without limit.
- `websockets` is now optional: `pip install 'ptb-sdk[stream]'`. Importing `Stream` without it raises `ImportError` with that hint. `StreamError` moved to `ptb_sdk._errors` (still exported as `ptb_sdk.StreamError`).
- Requires Python 3.10+ (3.9 dropped).
- `batch()` / `quota.estimate()` bodies are typed (`BatchRequest`, `QuotaEstimateRequest`, `RequestItem`) and `batch()` returns `Response[BatchData]` (`status`, `results: List[BatchResult]`); type checkers may flag previously accepted untyped dicts.

### Other

- Package type-checks under `mypy --strict`; CI runs ruff, mypy and pytest on 3.10/3.11/3.13 with the `[stream]` extra.
- README: dates are permanently ISO strings; `close()`/`aclose()` naming documented.

## 0.2.6

- New: `GET /brokers/top` (broker teraktif: largest buy + sell value over the last 1, 5 or 20 exchange days; `type` all/foreign/domestic, `limit` up to 20) as `brokers.top()`. 70 operations.

## 0.2.4 — 2026-12-04

- Fix: the server signals "data is being prepared" with HTTP 503 and error code `preparing`. This now maps to `DataPreparingError` (still retried like any 503); the legacy HTTP 202 `data_preparing` is still accepted.
- Spec: `spec/asyncapi.json` synced (picks 1 Kredit per minute; bookevents without initial data or resume; resume only on `trades`; `delta_pct`/`vwap` are numbers).
- README: retry note and WebSocket rates updated.

## 0.2.1 — 2026-12-03

Synced with the current PTB Public API contract (69 operations).

- New: `GET /brokers/foreign` (Foreign Broker list) as `brokers.foreign`.
- New: `date` parameter on `stocks.orderbook`.
- Breaking: parameters the server never supported have been removed (the server ignored them):
  - `format` on every endpoint (the API returns JSON only; no CSV).
  - `use_net` on `brokers.stalker`; `from`/`to`/`metrics` on `compare`; `since` on `indices.ihsg_flow`;
    `from`/`to`/`sort` on `market.foreign_flow_stocks`; `board` on `market.most_active` and `stocks.trades`;
    `date`/`only_conversions` on `market.scripless`; `days`/`month` on `picks.stats`; `group_by` on
    `stocks.brokers_summary`; `from`/`to`/`sort`/`order` on `stocks.corporate_actions`; `big`/`days` on
    `stocks.orderflow`; `include` on `stocks.profile`; `view` on `stocks.scripless`; `indicators` on
    `stocks.technical`; `days`/`mode`/`tick` on `stocks.volume_profile`.
  - `limit`/`cursor` on `stocks.heatmap` (REST heatmap serves finished sessions only, in one response).
- Breaking: enums narrowed to what the server accepts: `stocks.ohlcv` interval `1d` only; `indices.get` interval
  `1d` or `1m`; `board` is `RG`, `NG` or `TN` (no `ALL`) on `market.eod` and `stocks.ohlcv`; `indices.ihsg_flow`
  step 60 to 3600 seconds.
- Default `order` is `desc` on every endpoint except `market.eod` (`asc`).
- Response shapes follow the contract: several list endpoints (reference, indices, radar, rankings, most-active)
  now return arrays; `market.bubbles`, `market.net_flow`, `indices.ihsg_flow`, `stocks.big_trades`,
  `stocks.volume_profile` and `brokers.stalker` return one object, so their cursor iterators were removed
  (as were the iterators for `stocks.heatmap` and `stocks.scripless`);
  `reference.stocks` gained an iterator.
- Generator: response fields the contract types as `integer` but documents as decimals (`change_pct` on OHLCV,
  most-active and pre-market auction, `delta_pct`/`vwap` on order flow and big trades, `pct_outstanding`, sector
  `pressure`) are typed as floating-point numbers, so real responses decode correctly.
- WebSocket: automatic resume after reconnect is sent only for `trades`, the only channel the server can resume
  (it answered `invalid_resume` for the others). Other channels are re-subscribed and continue from live data.
  `Stream.resume()` on another channel raises `ValueError`.
- Fix: `batch()` now exposes `status` and `results` in `r.data` (the batch response has no `data` envelope, so `r.data` was always `None`).
- Packaging: dropped the "proposed name" note from `pyproject.toml` (`ptb-sdk` is published).
- Docs: today's trade data is billed 5 credits per 1,000 unpaid trades (min 5 per request), shared per
  account + symbol + day; resume costs 5 credits per 1,000 resent trades; CSV mention removed.

## 0.2.0 — 2026-12-02

Synced with the current PTB Public API contract (68 operations).

- Breaking: removed `market.extreme_results`, `brokers.inventory`, `screeners.broker`. The API never served them (404); they are not part of the public API.
- New `board` parameter on market and per-stock foreign flow: `RG` (default), `NG` or `ALL` (RG + NG, matches the web's daily net).
  Broker endpoints accept `board=RG` only and report `meta.board`.
- `market.foreign-flow` now documents `today`/`weekly`/`monthly`/`period` objects with `net_regular` and `net_nego`.
- Updated response fields for `account.usage`, `market.flow`, `market.action`, `market.premarket-auction`,
  `market.scripless/top` (limit max 100) and `indices.activity`; contract updates for `market.bubbles` (`date`),
  `market.net-flow` and `stocks.book-events`.

## 0.1.1

- Security: require `anyio>=4.14.2` on Python 3.10+ (transitive via httpx) to exclude known CVEs.

## 0.1.0 — 2026-11-28

- First version, generated from the PTB Public API contract (OpenAPI 1.0.0, AsyncAPI 1.0.0).
- Typed client for all 71 `/v1` operations, cursor paging iterators, retries with backoff honouring `Retry-After`,
  automatic `Idempotency-Key` for POST, billing block and credit headers, typed errors for the error catalog.
- WebSocket client for `/v1/stream` with subscribe/unsubscribe/resume and automatic reconnect.
