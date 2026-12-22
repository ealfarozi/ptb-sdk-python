**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**PTB Public API** 官方 Python SDK：印尼证券交易所股票数据与分析（REST + WebSocket）。

文档：https://developers.papertobillion.com

---

### 安装

```bash
pip install ptb-sdk            # 仅 REST
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+。依赖：`httpx`；`websockets` 仅通过 `[stream]` extra 安装。未安装该 extra 时，`from ptb_sdk import Stream` 会抛出包含安装命令的 `ImportError`。

### 快速开始

在 **developers.papertobillion.com → API Keys** 创建 API key，然后保存在环境变量中。切勿把 key 写进代码。

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # 读取 PTB_API_KEY
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # billing 区块
print(q.billing.header_charged, q.billing.header_remaining)  # X-PTB-Credits-* header
```

也可以直接传入 key：`PTB(api_key=os.environ["KEY_LAIN"])`。

### 所有端点

每个 `/v1` 端点都有带类型的 method，按路径前缀分组：

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

共有 86 个操作。参数 `from` 写作 `from_`。每个响应的 `data` 都有自己的 `TypedDict`，编辑器可以自动补全字段名。`batch` 和 `quota.estimate` 的 body 类型为 `BatchRequest` / `QuotaEstimateRequest`（item：`RequestItem`，含 `path`，可选 `id` 和 `params`）；`batch` 的结果类型为 `BatchData`（`status`、`results: List[BatchResult]`）。

日期和时间始终是 ISO 8601 字符串（`"2026-11-26"`、`"2026-12-02T15:37:00+07:00"`），参数和响应中都是如此。这是永久决定：SDK 不会把它们转换为 `datetime`。

### 会员功能

`ptb.me.*` 方法读取和修改 API 密钥所属账户的数据（Watchlist、Alert Autopilot、通知、图表测验、Journal），访问规则与网页版和 MCP 相同。Prime 已到期且没有代币的账户在续费前返回 403；Journal 和测验仅限有效 Prime 会员和员工。每次调用 1 Kredit，被拒绝的请求不扣费。每条 Alert Autopilot 通知扣 2 个 Play 代币，因此创建或恢复时必须传 `acceptCost: true`。

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # 论点列表
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # 允许 "/"，拒绝 ".."
ptb.guide.get()  # 功能指南，0 Kredit
```

Journal 路径可以包含 `/`（例如 `theses/<id>`、`daily/2026-12-16`），发送时不转义。空段、`.`、`..`，或字母、数字、`_`、`-`、`.` 以外的字符会在发出请求前以 `ValueError` 拒绝。其他新端点：`screener.brokers`、`reference.extreme_results`。

### 分页

列表端点每页最多返回 1,000 行。`*_iter` method 以相同筛选条件跟随 `meta.next_cursor` 直到取完。每页收费 1 积分，但今日交易时段的成交数据除外（`trades`、`trades/summary`、`orderflow`、`big-trades`、`volume-profile`、`auction`、`flow-summary`、`pressure`）：每次 hit 收取 5 积分，每次最多使用 1,000 笔成交（默认为最新 1,000 笔，或 `from_time`/`to_time` 内的最新成交）。更早的成交用 `before_seq` = `r.next_before_seq` 获取，每页 5 积分。重复 hit 即使成交相同也全额收费。这种分页不使用 `next_cursor`，iterator 不会跟随。

其他费率：已结束交易时段的 trades、Order Flow 与 Big Trade 每页 4 积分；`/market/eod` 每页 10 积分；`/stocks/{symbol}/brokers/summary` 每次 3 积分。304 响应与完整响应同样计费。WebSocket：`trades`/`orderflow`/`bigtrades`/`bookevents` 每秒 5 积分，`orderbook` 每秒 1 积分，`quote`/`index`/`picks` 每分钟 1 积分，`heatmap`/`market` 每分钟 5 积分；订阅期间，每个没有数据的完整分钟仍按每个频道每只股票至少 1 积分计费；没有订阅的连接会在 15 分钟后关闭（`idle_timeout`）。完整费率与积分套餐：https://developers.papertobillion.com/docs/pricing

`ptb.live_windows` 按每 1,000 笔成交的窗口向前回溯今日时段，并自动填入 `before_seq`。**每页 5 积分**，因此必须设置 `max_pages`（小于 1 视为 1）。当 `has_older` 为 false、`next_before_seq` 为 null、达到上限，或响应没有 `live_window`（已结束时段：只返回一个响应）时停止。

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = finished session
```

Async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

手动分页时，发送 `cursor=r.next_cursor`。只有服务器返回 `meta.has_more: true` 时，`r.has_more` 才为 `True`；当 `has_more` 不存在/为 false 或 cursor 为空时，`r.next_cursor` 为 `None`，因此分页一定会停止。

### 积分、ETag 与 304

- `r.billing`：`credits_charged`、`balance_after`、`free`、`rule`，以及 header `header_charged`/`header_remaining`。
- `r.rate_limit`：`limit`、`remaining`、`reset`。
- 发送 `if_none_match=r.etag`。如果数据没有变化，服务器返回 304：`r.not_modified` 为 `True`，`r.data` 为 `None`，积分照常扣除，与完整响应相同（304 只节省带宽）。

### 重试与幂等性

- 状态 429、5xx（包括数据准备中时的 503 `preparing`）以及网络错误会自动重试（`max_retries=3`），采用指数退避 + jitter。如果服务器返回 `Retry-After`，SDK 会等待相应时间，但不超过 `backoff_max`（默认 30 秒）。HTTP 202（“尚未就绪”）响应也以同样方式重试。
- 每个 request（GET、POST、PUT、PATCH、DELETE）自动携带 `Idempotency-Key`，每次重试都复用同一个 key，因此不会重复收费。也可以自行指定：`ptb.batch(body, idempotency_key="...")`。

### 错误

所有错误都继承自 `ptb_sdk.PTBError`。API 错误（`APIError`）具有 `status`、`code`、`message`、`docs_url`、`request_id` 和 `retry_after`。

| 代码 | HTTP | 类 |
|---|---|---|
| `invalid_params` | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError`（`InvalidParamsError` 的子类） |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError`（`NotFoundError` 的子类） |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| 网络 / 超时 | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # 初始数据：仅最近 1,000 笔成交
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

连接断开时，SDK 会以退避方式重新连接，然后对所有 channel 重新 `subscribe`。只有 `trades` channel 会从每只股票最后的 `seq` 进行 `resume`（重发的成交每 1,000 笔收取 5 积分）；其他 channel 只会重新订阅并从实时数据继续。各 channel 的收费列在 `spec/asyncapi.json` 中；例如 `picks` 每分钟 1 积分（单个订阅，不需要 `symbols`），`bookevents` 每只股票每秒 5 积分，没有初始数据，也不支持 resume。连接空闲时会发送 `ping`。`{"type":"error"}` 消息（例如 `insufficient_credits`）会传入循环。如果希望把这些错误作为 `StreamError` 抛出，请使用 `raise_errors=True`。可用 channel 在 tuple `ptb_sdk.CHANNELS` 中：`trades`、`orderflow`、`orderbook`、`heatmap`、`bigtrades`、`bookevents`、`quote`、`index`、`market`、`picks`。`s.last_seq`（每个 `(channel, symbol)` 的最后 seq）和 `s.connects` 为只读；请使用 `s.resume(...)` 修改续接点。

### Async 及其他

- `AsyncPTB` 的 method 与 `PTB` 相同，用 `await` 调用（`*_iter` 用 `async for`）。
- 用 `ptb.close()` / `await aptb.aclose()` 关闭客户端（Python 惯例，与 `httpx` 相同），或使用 `with PTB() as ptb:` / `async with AsyncPTB() as ptb:`。`Stream` 用 `await s.close()` 或 `async with` 关闭。
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})` 返回原始响应（不解析、不重试）。
- `ptb.request("GET", "/path-baru")` 调用 SDK 尚未收录的端点。
- `PTB_BASE_URL` 和 `PTB_STREAM_URL` 可替换默认 URL（适用于 mock）。

从 0.2 升级？0.3.0 的破坏性变更请参阅 [CHANGELOG.md](CHANGELOG.md)。

完整示例见 [`examples/`](examples)。

---

## 开发

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev,stream]'
npx @stoplight/prism-cli@5.14.2 mock -p 4010 spec/openapi.json &   # mock server from the contract
PTB_MOCK_URL=http://127.0.0.1:4010 .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy src
python3 scripts/generate.py --lang python --out src/ptb_sdk/_endpoints.py   # after spec/ changes
```

`src/ptb_sdk/_endpoints.py` 由 `spec/openapi.json` 生成。若未更新，CI 会失败。

此 SDK 只是轻量客户端，不包含任何 PTB 分析逻辑。市场数据仅供参考，并非投资建议。

## 许可证

MIT
