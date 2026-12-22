**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**PTB Public API** 公式 Python SDK：インドネシア証券取引所の株式データと分析（REST + WebSocket）。

ドキュメント：https://developers.papertobillion.com

---

### インストール

```bash
pip install ptb-sdk            # REST のみ
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+。依存関係：`httpx`。`websockets` は `[stream]` extra でのみ入ります。この extra がない場合、`from ptb_sdk import Stream` はインストールコマンドを含む `ImportError` を送出します。

### クイックスタート

**developers.papertobillion.com → API Keys** で API key を作成し、環境変数に保存してください。key をコードに書かないでください。

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # PTB_API_KEY を読み込む
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # billing ブロック
print(q.billing.header_charged, q.billing.header_remaining)  # X-PTB-Credits-* ヘッダー
```

key を直接渡すこともできます：`PTB(api_key=os.environ["KEY_LAIN"])`。

### 全エンドポイント

すべての `/v1` エンドポイントに型付き method があり、パスのプレフィックスごとにまとめられています：

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

operation は全部で 86 個です。`from` パラメータは `from_` と書きます。各レスポンスの `data` には専用の `TypedDict` があるため、エディタでカラム名を補完できます。`batch` と `quota.estimate` の body の型は `BatchRequest` / `QuotaEstimateRequest`（item：`path` と任意の `id`、`params` を持つ `RequestItem`）、`batch` の結果の型は `BatchData`（`status`、`results: List[BatchResult]`）です。

日付と時刻は、パラメータでもレスポンスでも常に ISO 8601 文字列です（`"2026-11-26"`、`"2026-12-02T15:37:00+07:00"`）。これは恒久的な決定で、SDK がこれらを `datetime` に変換することはありません。

### メンバー機能

`ptb.me.*` メソッドは API キー所有者のアカウントのデータ（Watchlist、Alert Autopilot、通知、チャートクイズ、Journal）を読み書きします。アクセスルールは Web と MCP と同じです。Prime が終了しトークンのないアカウントは更新まで 403 になります。Journal とクイズは有効な Prime とスタッフのみ。1 ヒット 1 Kredit、拒否されたリクエストは課金されません。Alert Autopilot の通知は 1 件ごとに Play トークン 2 枚を消費するため、作成・再開時は `acceptCost: true` が必須です。

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # テーシス一覧
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # "/" 可、".." は拒否
ptb.guide.get()  # 機能ガイド、0 Kredit
```

Journal のパスには `/` を含められ（例: `theses/<id>`、`daily/2026-12-16`）、エスケープせずに送信されます。空、`.`、`..` のセグメントや、英数字・`_`・`-`・`.` 以外の文字はリクエスト前に `ValueError` で拒否されます。その他の新エンドポイント: `screener.brokers`、`reference.extreme_results`。

### ページング

一覧系エンドポイントは 1 ページあたり最大 1,000 行を返します。`*_iter` method は同じフィルタで `meta.next_cursor` を最後までたどります。料金は 1 ページあたり 1 クレジットですが、本日のセッションの約定データ（`trades`、`trades/summary`、`orderflow`、`big-trades`、`volume-profile`、`auction`、`flow-summary`、`pressure`）は例外です：1 hit あたり 5 クレジットで、1 hit が使う約定は最大 1,000 件です（既定は直近 1,000 件、または `from_time`/`to_time` 内の直近分）。それより古い約定は `before_seq` = `r.next_before_seq` で取得し、1 ページあたり 5 クレジットです。同じ約定でも再度の hit は全額課金されます。このページングは `next_cursor` を使わないため、iterator は追跡しません。

その他の料金：終了したセッションの trades・Order Flow・Big Trade は 1 ページ 4 クレジット、`/market/eod` は 1 ページ 10 クレジット、`/stocks/{symbol}/brokers/summary` は 1 回 3 クレジットです。304 レスポンスも通常のレスポンスと同じく課金されます。WebSocket：`trades`/`orderflow`/`bigtrades`/`bookevents` は毎秒 5 クレジット、`orderbook` は毎秒 1 クレジット、`quote`/`index`/`picks` は毎分 1 クレジット、`heatmap`/`market` は毎分 5 クレジットです。購読中はデータのない 1 分ごとにも、チャネル・銘柄ごとに最低 1 クレジットが課金されます。購読のない接続は 15 分後に切断されます（`idle_timeout`）。料金一覧とクレジットプラン：https://developers.papertobillion.com/docs/pricing

`ptb.live_windows` は本日のセッションを 1,000 件ずつ過去へさかのぼり、`before_seq` を自動で設定します。**1 ページ 5 クレジット**のため `max_pages` は必須です（1 未満は 1）。`has_older` が false、`next_before_seq` が null、上限到達、または `live_window` のない応答（終了済みセッション：1 応答のみ）で停止します。

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = finished session
```

Async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

手動でページングするには `cursor=r.next_cursor` を送ります。`r.has_more` はサーバーが `meta.has_more: true` を返した場合のみ `True` です。`has_more` がない/false の場合や cursor が空の場合、`r.next_cursor` は `None` になるため、ページングは必ず止まります。

### クレジット、ETag、304

- `r.billing`：`credits_charged`、`balance_after`、`free`、`rule`、およびヘッダー `header_charged`/`header_remaining`。
- `r.rate_limit`：`limit`、`remaining`、`reset`。
- `if_none_match=r.etag` を送ってください。データが変わっていなければサーバーは 304 を返します：`r.not_modified` は `True`、`r.data` は `None` となり、クレジットは通常のレスポンスと同じく消費されます（304 で節約できるのは帯域のみ）。

### リトライと冪等性

- ステータス 429、5xx（データ準備中の 503 `preparing` を含む）、ネットワークエラーは、指数バックオフ + jitter で自動的にリトライされます（`max_retries=3`）。サーバーが `Retry-After` を返した場合、SDK はその時間だけ待ちますが、`backoff_max`（デフォルト 30 秒）を超えることはありません。HTTP 202（「まだ準備できていない」）のレスポンスも同様にリトライされます。
- すべての request（GET、POST、PUT、PATCH、DELETE）には `Idempotency-Key` が自動で付与され、リトライのたびに同じ key が再利用されるため、二重課金されません。自分で指定することもできます：`ptb.batch(body, idempotency_key="...")`。

### エラー

すべてのエラーは `ptb_sdk.PTBError` を継承します。API エラー（`APIError`）は `status`、`code`、`message`、`docs_url`、`request_id`、`retry_after` を持ちます。

| コード | HTTP | クラス |
|---|---|---|
| `invalid_params` | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError`（`InvalidParamsError` のサブクラス） |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError`（`NotFoundError` のサブクラス） |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| ネットワーク / タイムアウト | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # 初期データ：直近 1,000 件の約定のみ
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

接続が切れると、SDK はバックオフしながら再接続し、すべての channel に再度 `subscribe` します。銘柄ごとの最後の `seq` から `resume` されるのは `trades` channel のみです（再送された約定は 1,000 件あたり 5 クレジット）。他の channel は単に再購読され、リアルタイムデータから続きます。channel ごとの料金は `spec/asyncapi.json` に記載されています。例えば `picks` は 1 分あたり 1 クレジット（購読は 1 つ、`symbols` なし）、`bookevents` は銘柄ごとに 1 秒あたり 5 クレジットで、初期データも resume もありません。接続がアイドル状態のときは `ping` を送ります。`{"type":"error"}` メッセージ（例：`insufficient_credits`）はループに渡されます。これらのエラーを `StreamError` として送出したい場合は `raise_errors=True` を使ってください。利用可能な channel はタプル `ptb_sdk.CHANNELS` にあります：`trades`、`orderflow`、`orderbook`、`heatmap`、`bigtrades`、`bookevents`、`quote`、`index`、`market`、`picks`。`s.last_seq`（`(channel, symbol)` ごとの最後の seq）と `s.connects` は読み取り専用です。再開位置を変えるには `s.resume(...)` を使ってください。

### Async その他

- `AsyncPTB` は `PTB` と同じ method を持ち、`await` で呼び出します（`*_iter` は `async for`）。
- クライアントは `ptb.close()` / `await aptb.aclose()` で閉じるか（`httpx` と同じ Python の慣例）、`with PTB() as ptb:` / `async with AsyncPTB() as ptb:` を使ってください。`Stream` は `await s.close()` または `async with` で閉じます。
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})` は生のレスポンスを返します（パースもリトライもなし）。
- `ptb.request("GET", "/path-baru")` は SDK にまだないエンドポイントを呼び出します。
- `PTB_BASE_URL` と `PTB_STREAM_URL` はデフォルト URL を置き換えます（mock に便利）。

0.2 からのアップグレードですか？0.3.0 の破壊的変更は [CHANGELOG.md](CHANGELOG.md) を参照してください。

完全な例は [`examples/`](examples) にあります。

---

## 開発

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev,stream]'
npx @stoplight/prism-cli@5.14.2 mock -p 4010 spec/openapi.json &   # mock server from the contract
PTB_MOCK_URL=http://127.0.0.1:4010 .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy src
python3 scripts/generate.py --lang python --out src/ptb_sdk/_endpoints.py   # after spec/ changes
```

`src/ptb_sdk/_endpoints.py` は `spec/openapi.json` から生成されます。最新でない場合、CI は失敗します。

この SDK は薄いクライアントにすぎず、PTB の分析ロジックは含みません。市場データは情報であり、投資助言ではありません。

## ライセンス

MIT
