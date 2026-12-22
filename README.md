**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

SDK resmi **PTB Public API**: data & analitik saham Bursa Efek Indonesia (REST + WebSocket).
Official Python SDK for the **PTB Public API**: Indonesia Stock Exchange data & analytics (REST + WebSocket).

[Bahasa Indonesia](#bahasa-indonesia) · [English](#english) · Docs: https://developers.papertobillion.com

---

## Bahasa Indonesia

### Instalasi

```bash
pip install ptb-sdk            # REST saja
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+. Dependensi: `httpx`; `websockets` hanya lewat extra `[stream]`. Tanpa extra itu, `from ptb_sdk import Stream` melempar `ImportError` berisi perintah instalnya.

### Mulai cepat

Buat API key di **developers.papertobillion.com → API Keys**, lalu simpan di environment. Jangan menulis key di kode.

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # membaca PTB_API_KEY
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # blok billing
print(q.billing.header_charged, q.billing.header_remaining)  # header X-PTB-Credits-*
```

Key juga bisa diberikan langsung: `PTB(api_key=os.environ["KEY_LAIN"])`.

### Semua endpoint

Setiap endpoint `/v1` punya method bertipe, dikelompokkan per awalan path:

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

Ada 86 operasi. Parameter `from` ditulis `from_`. Bentuk `data` tiap respons punya `TypedDict` sendiri, jadi editor bisa melengkapi nama kolom. Body `batch` dan `quota.estimate` bertipe `BatchRequest` / `QuotaEstimateRequest` (item: `RequestItem` dengan `path`, opsional `id` dan `params`); hasil `batch` bertipe `BatchData` (`status`, `results: List[BatchResult]`).

Tanggal dan waktu selalu string ISO 8601 (`"2026-11-26"`, `"2026-12-02T15:37:00+07:00"`), baik di parameter maupun di respons. Ini keputusan permanen: SDK tidak akan mengubahnya menjadi `datetime`.

### Fitur member

Method `ptb.me.*` membaca dan mengubah data milik akun pemilik API key (Watchlist, Alert Autopilot, notifikasi, kuis chart, Jurnal), dengan aturan akses yang sama seperti web dan MCP. Akun yang Prime-nya berakhir dan tidak punya token ditolak 403 sampai diperpanjang; Jurnal dan kuis hanya untuk Prime aktif dan staf. Biaya 1 Kredit per hit; permintaan yang ditolak tidak dipotong. Setiap notifikasi Alert Autopilot memotong 2 token Play, jadi `acceptCost: true` wajib saat membuat atau mengaktifkan lagi.

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # daftar tesis
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # "/" boleh, ".." ditolak
ptb.guide.get()  # panduan fitur, 0 Kredit
```

Path jurnal boleh berisi `/` (mis. `theses/<id>`, `daily/2026-12-16`) dan dikirim tanpa di-escape. Segmen kosong, `.`, `..`, atau karakter selain huruf, angka, `_`, `-`, `.` ditolak dengan `ValueError` sebelum request dikirim. Endpoint baru lain: `screener.brokers`, `reference.extreme_results`.

### Paging

Endpoint daftar mengembalikan maksimal 1.000 baris per halaman. Method `*_iter` mengikuti `meta.next_cursor` sampai habis dengan filter yang sama. Biayanya 1 Kredit per halaman, kecuali data trade sesi hari ini (`trades`, `trades/summary`, `orderflow`, `big-trades`, `volume-profile`, `auction`, `flow-summary`, `pressure`): 5 Kredit per hit. Satu hit memakai maksimal 1.000 trade (default 1.000 trade terakhir, atau yang terakhir di dalam `from_time`/`to_time`). Trade lebih lama diambil dengan `before_seq` = `r.next_before_seq` (`meta.live_window.next_before_seq`), 5 Kredit per halaman. Hit ulang tetap ditagih penuh walau trade-nya sama. Halaman ini tidak lewat `next_cursor`, jadi `*Iter`/`*_iter` tidak mengikutinya.

Tarif lain: trade, Order Flow, dan Big Trade sesi yang sudah selesai 4 Kredit per halaman; `/market/eod` 10 Kredit per halaman; `/stocks/{symbol}/brokers/summary` 3 Kredit per hit. Respons 304 ditagih seperti respons penuh. WebSocket: `trades`/`orderflow`/`bigtrades`/`bookevents` 5 Kredit per detik, `orderbook` 1 Kredit per detik, `quote`/`index`/`picks` 1 Kredit per menit, `heatmap`/`market` 5 Kredit per menit; selama berlangganan, setiap menit penuh tanpa data tetap ditagih minimal 1 Kredit per channel per saham, dan koneksi tanpa langganan ditutup setelah 15 menit (`idle_timeout`). Daftar tarif lengkap dan paket Kredit: https://developers.papertobillion.com/docs/pricing

`ptb.live_windows` menelusuri sesi hari ini mundur per jendela 1.000 trade dengan mengisi `before_seq` otomatis. **Setiap halaman 5 Kredit**, jadi batas `max_pages` wajib diisi (di bawah 1 dianggap 1). Berhenti saat `has_older` false, `next_before_seq` null, batas tercapai, atau respons tanpa `live_window` (sesi selesai: satu respons saja).

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = sesi selesai
```

Versi async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

Untuk paging manual, kirim `cursor=r.next_cursor`. `r.has_more` bernilai `True` hanya kalau server mengirim `meta.has_more: true`; `r.next_cursor` bernilai `None` kalau `has_more` tidak ada/false atau cursor kosong, jadi paging selalu berhenti.

### Kredit, ETag, dan 304

- `r.billing`: `credits_charged`, `balance_after`, `free`, `rule`, serta header `header_charged`/`header_remaining`.
- `r.rate_limit`: `limit`, `remaining`, `reset`.
- Kirim `if_none_match=r.etag`. Kalau data belum berubah, server membalas 304: `r.not_modified` bernilai `True`, `r.data` bernilai `None`, dan tetap ditagih seperti respons penuh (304 hanya menghemat bandwidth).

### Retry dan idempotency

- Status 429, 5xx (termasuk 503 `preparing` saat data sedang disiapkan), dan error jaringan diulang otomatis (`max_retries=3`) dengan backoff eksponensial + jitter. Kalau server mengirim `Retry-After`, SDK menunggu selama itu, tetapi tidak lebih dari `backoff_max` (default 30 detik). Respons HTTP 202 ("belum siap") juga diulang dengan cara yang sama.
- Setiap request (GET, POST, PUT, PATCH, DELETE) otomatis membawa `Idempotency-Key`, dan kunci yang sama dipakai ulang di setiap retry sehingga tidak ditagih dobel. Bisa diisi sendiri: `ptb.batch(body, idempotency_key="...")`.

### Error

Semua error turunan `ptb_sdk.PTBError`. Error dari API (`APIError`) punya `status`, `code`, `message`, `docs_url`, `request_id`, dan `retry_after`.

| Kode | HTTP | Kelas |
|---|---|---|
| `invalid_params` (juga `invalid_param` lama) | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError` (turunan `InvalidParamsError`) |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `access_blocked` | 403 | `AccessBlockedError` |
| `idempotency_in_progress` | 409 | `IdempotencyInProgressError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError` (turunan `NotFoundError`) |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| jaringan / timeout | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # data awal: hanya 1.000 trade terakhir
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

Kalau koneksi putus, SDK menyambung ulang dengan backoff lalu `subscribe` lagi ke semua channel. Hanya channel `trades` yang di-`resume` dari `seq` terakhir per saham (trade yang dikirim ulang ditagih 5 Kredit per 1.000); channel lain cukup di-subscribe ulang dan melanjutkan dari data live. Tarif channel tercantum di `spec/asyncapi.json`; misalnya `picks` 1 Kredit per menit (satu langganan, tanpa `symbols`) dan `bookevents` 5 Kredit per detik per saham tanpa data awal dan tanpa resume. `ping` dikirim saat koneksi diam. Pesan `{"type":"error"}` (misalnya `insufficient_credits`) diteruskan ke loop. Pakai `raise_errors=True` kalau ingin error itu dilempar sebagai `StreamError`. Channel yang tersedia ada di tuple `ptb_sdk.CHANNELS`: `trades`, `orderflow`, `orderbook`, `heatmap`, `bigtrades`, `bookevents`, `quote`, `index`, `market`, `picks`. `s.last_seq` (seq terakhir per `(channel, symbol)`) dan `s.connects` hanya-baca; pakai `s.resume(...)` untuk mengubah titik lanjut.

### Async dan lain-lain

- `AsyncPTB` punya method yang sama dengan `PTB`, dipanggil dengan `await` (`async for` untuk `*_iter`).
- Tutup klien dengan `ptb.close()` / `await aptb.aclose()` (konvensi Python, sama seperti `httpx`), atau pakai `with PTB() as ptb:` / `async with AsyncPTB() as ptb:`. `Stream` ditutup dengan `await s.close()` atau `async with`.
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})` mengembalikan respons mentah (tanpa parsing dan retry).
- `ptb.request("GET", "/path-baru")` memanggil endpoint yang belum ada di SDK.
- `PTB_BASE_URL` dan `PTB_STREAM_URL` mengganti URL default (berguna untuk mock).

Contoh lengkap ada di [`examples/`](examples).

---

## English

### Install

```bash
pip install ptb-sdk            # REST only
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+. Depends on `httpx`; `websockets` comes with the `[stream]` extra. Without it, `from ptb_sdk import Stream` raises an `ImportError` with the install command.

### Quickstart

Create a key at **developers.papertobillion.com → API Keys** and keep it in the environment. Never hard-code it.

```python
from ptb_sdk import PTB

ptb = PTB()  # reads PTB_API_KEY
q = ptb.stocks.quote("BBCA")
print(q.data["last"], q.billing.credits_charged, q.billing.balance_after)
```

### Features

- **Every `/v1` endpoint** as a typed method, grouped by path prefix (`ptb.stocks.*`, `ptb.market.*`, `ptb.indices.*`, ...). 86 operations. `from` is spelled `from_`. `batch` / `quota.estimate` bodies are typed (`BatchRequest`, `QuotaEstimateRequest`, `RequestItem`); `batch` returns `Response[BatchData]`.
- **Dates** are always ISO 8601 strings, in parameters and responses. This is permanent; the SDK will not convert them to `datetime`.
- **Paging:** `*_iter` methods follow `meta.next_cursor` only while `meta.has_more` is true (`r.has_more`; missing means `False`) (1,000 rows and 1 Kredit per page) with the same filters. Exception: today's trade data (`trades`, `trades/summary`, `orderflow`, `big-trades`, `volume-profile`, `auction`, `flow-summary`, `pressure`) costs 5 Kredit per hit and uses at most 1,000 trades; older trades page backwards with `before_seq` = `r.next_before_seq` (`meta.live_window.next_before_seq`) (5 Kredit per page, not followed by the iterators; use `ptb.live_windows(path, params, max_pages=N)` to walk them with an explicit page cap). Repeat hits are charged in full. Other rates: finished-session trades/Order Flow/Big Trade 4 Kredit per page, `/market/eod` 10 per page, broker summary 3 per hit; WebSocket channels bill per second or per minute, every full minute without data while subscribed costs at least 1 Kredit per channel per symbol, and idle connections close after 15 minutes (`idle_timeout`). See https://developers.papertobillion.com/docs/pricing.
- **Credits:** `r.billing` exposes the `billing` block and the `X-PTB-Credits-Charged/Remaining` headers. `r.rate_limit` exposes the `RateLimit-*` headers.
- **ETag:** pass `if_none_match=r.etag`. A 304 sets `r.not_modified=True`, returns `data=None`, and is billed like a full response.
- **Retries:** 429, 5xx (including 503 `preparing` while data is being prepared), and network errors are retried with exponential backoff and jitter. `Retry-After` is honoured, capped at `backoff_max` (default 30 s). HTTP 202 ("not ready yet") is retried the same way.
- **Idempotency:** every request (GET, POST, PUT, PATCH, DELETE) gets an automatic `Idempotency-Key`, reused across retries.
- **Typed errors:** `InvalidParamsError`, `RangeTooLargeError`, `UnauthorizedError`, `InsufficientCreditsError`, `AccessBlockedError`, `IdempotencyInProgressError`, `SymbolNotFoundError`, `RateLimitedError`, `DataPreparingError` (503 `preparing`), `ServerError`, and `PTBConnectionError` (network failure or timeout; does not shadow the builtin `ConnectionError`), all subclasses of `PTBError`, with `code`, `docs_url`, and `request_id`.
- **WebSocket:** `Stream` supports subscribe/unsubscribe/resume, reconnects automatically, and pings when idle. Only `trades` is resumed from the last `seq` per symbol (resent trades cost 5 Kredit per 1,000); other channels are simply re-subscribed. Per-channel rates are listed in `spec/asyncapi.json` (e.g. `picks` costs 1 Kredit per minute; `bookevents` 5 Kredit per second per symbol, with no initial data and no resume). `ptb_sdk.CHANNELS` is a tuple of channel names; `s.last_seq` and `s.connects` are read-only.
- **Async:** `AsyncPTB` has the same API with `await`.
- **Closing:** `close()` for `PTB`, `aclose()` for `AsyncPTB` (the Python convention, as in `httpx`), or use them as (async) context managers.

Upgrading from 0.2? See [CHANGELOG.md](CHANGELOG.md) for the 0.3.0 breaking changes.

See [`examples/`](examples).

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
