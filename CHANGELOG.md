# Changelog

## 0.1.1

- Security: require `anyio>=4.14.2` on Python 3.10+ (transitive via httpx) to exclude known CVEs.

## 0.1.0 (unreleased)

- First version, generated from the PTB Public API contract (OpenAPI 1.0.0, AsyncAPI 1.0.0).
- Typed client for all 71 `/v1` operations, cursor paging iterators, retries with backoff honouring `Retry-After`,
  automatic `Idempotency-Key` for POST, billing block and credit headers, typed errors for the error catalog.
- WebSocket client for `/v1/stream` with subscribe/unsubscribe/resume and automatic reconnect.
