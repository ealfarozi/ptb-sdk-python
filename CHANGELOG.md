# Changelog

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

## 0.1.0 (unreleased)

- First version, generated from the PTB Public API contract (OpenAPI 1.0.0, AsyncAPI 1.0.0).
- Typed client for all 71 `/v1` operations, cursor paging iterators, retries with backoff honouring `Retry-After`,
  automatic `Idempotency-Key` for POST, billing block and credit headers, typed errors for the error catalog.
- WebSocket client for `/v1/stream` with subscribe/unsubscribe/resume and automatic reconnect.
