**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**PTB Public API** 官方 Python SDK：印尼證券交易所股票數據及分析（REST + WebSocket）。

文件：https://developers.papertobillion.com

---

### 安裝

```bash
pip install ptb-sdk            # 只有 REST
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+。依賴：`httpx`；`websockets` 只會透過 `[stream]` extra 安裝。未安裝該 extra 時，`from ptb_sdk import Stream` 會拋出附有安裝指令的 `ImportError`。

### 快速開始

在 **developers.papertobillion.com → API Keys** 建立 API key，然後存放在環境變數中。切勿把 key 寫在程式碼裏。

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # 讀取 PTB_API_KEY
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # billing 區塊
print(q.billing.header_charged, q.billing.header_remaining)  # X-PTB-Credits-* header
```

亦可直接傳入 key：`PTB(api_key=os.environ["KEY_LAIN"])`。

### 所有端點

每個 `/v1` 端點都有帶型別的 method，按路徑前綴分組：

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

共有 86 個操作。參數 `from` 寫作 `from_`。每個回應的 `data` 都有自己的 `TypedDict`，編輯器可自動補全欄位名稱。`batch` 及 `quota.estimate` 的 body 型別為 `BatchRequest` / `QuotaEstimateRequest`（item：`RequestItem`，含 `path`，可選 `id` 及 `params`）；`batch` 的結果型別為 `BatchData`（`status`、`results: List[BatchResult]`）。

日期和時間一律是 ISO 8601 字串（`"2026-11-26"`、`"2026-12-02T15:37:00+07:00"`），參數和回應皆然。這是永久決定：SDK 不會把它們轉換成 `datetime`。

### 會員功能

`ptb.me.*` 方法讀取及修改 API 密鑰所屬帳戶的資料（Watchlist、Alert Autopilot、通知、圖表測驗、Journal），存取規則與網頁版及 MCP 相同。Prime 已到期且沒有代幣的帳戶在續期前會收到 403；Journal 及測驗只限有效 Prime 會員及員工。每次呼叫 1 Kredit，被拒絕的請求不扣費。每則 Alert Autopilot 通知扣 2 個 Play 代幣，因此建立或恢復時必須傳 `acceptCost: true`。

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # 論點列表
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # 容許 "/"，拒絕 ".."
ptb.guide.get()  # 功能指南，0 Kredit
```

Journal 路徑可以包含 `/`（例如 `theses/<id>`、`daily/2026-12-16`），傳送時不轉義。空段、`.`、`..`，或字母、數字、`_`、`-`、`.` 以外的字元會在發出請求前以 `ValueError` 拒絕。其他新端點：`screener.brokers`、`reference.extreme_results`。

### 分頁

列表端點每頁最多回傳 1,000 行。`*_iter` method 會以相同篩選條件跟隨 `meta.next_cursor` 直至取完。每頁收費 1 積分，但今日交易時段的成交數據除外（`trades`、`trades/summary`、`orderflow`、`big-trades`、`volume-profile`、`auction`、`flow-summary`、`pressure`）：每次 hit 收取 5 積分，每次最多使用 1,000 筆成交（預設為最新 1,000 筆，或 `from_time`/`to_time` 內的最新成交）。更早的成交以 `before_seq` = `r.next_before_seq` 取得，每頁 5 積分。重複 hit 即使成交相同亦全額收費。此分頁不使用 `next_cursor`，iterator 不會跟隨。

其他收費：已結束交易時段的 trades、Order Flow 及 Big Trade 每頁 4 積分；`/market/eod` 每頁 10 積分；`/stocks/{symbol}/brokers/summary` 每次 3 積分。304 回應與完整回應同樣收費。WebSocket：`trades`/`orderflow`/`bigtrades`/`bookevents` 每秒 5 積分，`orderbook` 每秒 1 積分，`quote`/`index`/`picks` 每分鐘 1 積分，`heatmap`/`market` 每分鐘 5 積分；訂閱期間，每個沒有數據的完整分鐘仍按每個頻道每隻股票最少 1 積分收費；沒有訂閱的連線會在 15 分鐘後關閉（`idle_timeout`）。完整收費表及積分套餐：https://developers.papertobillion.com/docs/pricing

`ptb.live_windows` 按每 1,000 筆成交的窗口向前回溯今日時段，並自動填入 `before_seq`。**每頁 5 積分**，因此必須設定 `max_pages`（小於 1 視為 1）。當 `has_older` 為 false、`next_before_seq` 為 null、達到上限，或回應沒有 `live_window`（已結束時段：只返回一個回應）時停止。

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = finished session
```

Async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

手動分頁時，傳送 `cursor=r.next_cursor`。只有伺服器傳回 `meta.has_more: true` 時，`r.has_more` 才是 `True`；當 `has_more` 不存在/為 false 或 cursor 為空時，`r.next_cursor` 為 `None`，因此分頁一定會停止。

### 積分、ETag 及 304

- `r.billing`：`credits_charged`、`balance_after`、`free`、`rule`，以及 header `header_charged`/`header_remaining`。
- `r.rate_limit`：`limit`、`remaining`、`reset`。
- 傳送 `if_none_match=r.etag`。若數據未有變更，伺服器回覆 304：`r.not_modified` 為 `True`，`r.data` 為 `None`，積分照常扣除，與完整回應相同（304 只節省頻寬）。

### 重試及冪等性

- 狀態 429、5xx（包括數據準備中時的 503 `preparing`）及網絡錯誤會自動重試（`max_retries=3`），採用指數退避 + jitter。若伺服器傳回 `Retry-After`，SDK 會等候該時間，但不超過 `backoff_max`（預設 30 秒）。HTTP 202（「尚未就緒」）回應亦以同樣方式重試。
- 每個 request（GET、POST、PUT、PATCH、DELETE）自動附帶 `Idempotency-Key`，每次重試都沿用同一個 key，因此不會重複收費。亦可自行指定：`ptb.batch(body, idempotency_key="...")`。

### 錯誤

所有錯誤都繼承自 `ptb_sdk.PTBError`。API 錯誤（`APIError`）具有 `status`、`code`、`message`、`docs_url`、`request_id` 及 `retry_after`。

| 代碼 | HTTP | 類別 |
|---|---|---|
| `invalid_params` | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError`（`InvalidParamsError` 的子類別） |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError`（`NotFoundError` 的子類別） |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| 網絡 / 逾時 | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # 初始數據：只有最近 1,000 筆成交
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

連線中斷時，SDK 會以退避方式重新連線，再對所有 channel 重新 `subscribe`。只有 `trades` channel 會由每隻股票最後的 `seq` 進行 `resume`（重發的成交每 1,000 筆收取 5 積分）；其他 channel 只會重新訂閱並從即時數據繼續。各 channel 收費列於 `spec/asyncapi.json`；例如 `picks` 每分鐘 1 積分（單一訂閱，不需 `symbols`），`bookevents` 每隻股票每秒 5 積分，沒有初始數據亦不支援 resume。連線閒置時會傳送 `ping`。`{"type":"error"}` 訊息（例如 `insufficient_credits`）會傳到迴圈中。若想把這些錯誤以 `StreamError` 拋出，請使用 `raise_errors=True`。可用 channel 列於 tuple `ptb_sdk.CHANNELS`：`trades`、`orderflow`、`orderbook`、`heatmap`、`bigtrades`、`bookevents`、`quote`、`index`、`market`、`picks`。`s.last_seq`（每個 `(channel, symbol)` 的最後 seq）及 `s.connects` 為唯讀；請用 `s.resume(...)` 更改續接點。

### Async 及其他

- `AsyncPTB` 的 method 與 `PTB` 相同，以 `await` 呼叫（`*_iter` 用 `async for`）。
- 以 `ptb.close()` / `await aptb.aclose()` 關閉客戶端（Python 慣例，與 `httpx` 相同），或使用 `with PTB() as ptb:` / `async with AsyncPTB() as ptb:`。`Stream` 以 `await s.close()` 或 `async with` 關閉。
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})` 回傳原始回應（不解析、不重試）。
- `ptb.request("GET", "/path-baru")` 可呼叫 SDK 尚未收錄的端點。
- `PTB_BASE_URL` 及 `PTB_STREAM_URL` 可取代預設 URL（適用於 mock）。

由 0.2 升級？0.3.0 的破壞性變更請參閱 [CHANGELOG.md](CHANGELOG.md)。

完整範例見 [`examples/`](examples)。

---

## 開發

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev,stream]'
npx @stoplight/prism-cli@5.14.2 mock -p 4010 spec/openapi.json &   # mock server from the contract
PTB_MOCK_URL=http://127.0.0.1:4010 .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy src
python3 scripts/generate.py --lang python --out src/ptb_sdk/_endpoints.py   # after spec/ changes
```

`src/ptb_sdk/_endpoints.py` 由 `spec/openapi.json` 產生。若未更新，CI 會失敗。

此 SDK 只是輕量客戶端，不含任何 PTB 分析邏輯。市場數據僅供參考，並非投資建議。

## 授權

MIT
