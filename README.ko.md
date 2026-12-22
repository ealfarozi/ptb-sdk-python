**Bahasa / Language:** [Indonesia](README.md) · [English](README.en.md) · [繁體中文（香港）](README.zh-hk.md) · [简体中文](README.zh-cn.md) · [한국어](README.ko.md) · [日本語](README.ja.md)

# PTB SDK for Python

[![PyPI](https://img.shields.io/pypi/v/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![Python](https://img.shields.io/pypi/pyversions/ptb-sdk)](https://pypi.org/project/ptb-sdk/) [![CI](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ealfarozi/ptb-sdk-python/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**PTB Public API** 공식 Python SDK: 인도네시아 증권거래소 주식 데이터 및 분석 (REST + WebSocket).

문서: https://developers.papertobillion.com

---

### 설치

```bash
pip install ptb-sdk            # REST만
pip install 'ptb-sdk[stream]'  # + WebSocket (Stream)
```

Python 3.10+. 의존성: `httpx`; `websockets`는 `[stream]` extra로만 설치됩니다. 이 extra가 없으면 `from ptb_sdk import Stream`이 설치 명령이 담긴 `ImportError`를 발생시킵니다.

### 빠른 시작

**developers.papertobillion.com → API Keys**에서 API key를 만든 뒤 환경 변수에 저장하세요. key를 코드에 직접 쓰지 마세요.

```bash
export PTB_API_KEY=ptbk_live_...
```

```python
from ptb_sdk import PTB

ptb = PTB()  # PTB_API_KEY를 읽음
q = ptb.stocks.quote("BBCA")
print(q.data["last"])
print(q.billing.credits_charged, q.billing.balance_after)  # billing 블록
print(q.billing.header_charged, q.billing.header_remaining)  # X-PTB-Credits-* 헤더
```

key를 직접 전달할 수도 있습니다: `PTB(api_key=os.environ["KEY_LAIN"])`.

### 전체 엔드포인트

모든 `/v1` 엔드포인트에는 타입이 지정된 method가 있으며, 경로 접두사별로 묶여 있습니다:

| Path | Method |
|---|---|
| `GET /stocks/{symbol}/trades` | `ptb.stocks.trades("BBCA", date=...)` |
| `GET /stocks/{symbol}/brokers/summary` | `ptb.stocks.brokers_summary("BBCA", ...)` |
| `GET /market/net-flow` | `ptb.market.net_flow(...)` |
| `GET /indices/{code}` | `ptb.indices.get("IHSG", interval="1d")` |
| `GET /compare` | `ptb.compare(symbols="BBCA,BBRI")` |
| `POST /batch` | `ptb.batch({"items": [...]})` |
| `POST /quota/estimate` | `ptb.quota.estimate({"items": [...]})` |

총 86개 operation이 있습니다. `from` 파라미터는 `from_`로 씁니다. 각 응답의 `data`에는 고유한 `TypedDict`가 있어 에디터에서 컬럼 이름을 자동 완성할 수 있습니다. `batch`와 `quota.estimate`의 body 타입은 `BatchRequest` / `QuotaEstimateRequest`입니다(item: `path`와 선택적 `id`, `params`를 가진 `RequestItem`). `batch` 결과 타입은 `BatchData`(`status`, `results: List[BatchResult]`)입니다.

날짜와 시간은 파라미터와 응답 모두에서 항상 ISO 8601 문자열입니다(`"2026-11-26"`, `"2026-12-02T15:37:00+07:00"`). 이는 영구적인 결정이며, SDK는 이를 `datetime`으로 변환하지 않습니다.

### 회원 기능

`ptb.me.*` 메서드는 API 키 소유 계정의 데이터(Watchlist, Alert Autopilot, 알림, 차트 퀴즈, Journal)를 읽고 변경합니다. 접근 규칙은 웹 및 MCP와 같습니다. Prime이 끝났고 토큰이 없는 계정은 갱신할 때까지 403을 받습니다. Journal과 퀴즈는 활성 Prime과 스태프 전용입니다. 히트당 1 Kredit이며 거부된 요청은 차감되지 않습니다. Alert Autopilot 알림은 건당 Play 토큰 2개가 차감되므로 생성·재개 시 `acceptCost: true`가 필요합니다.

```python
ptb.me.update_watchlist({"action": "add", "symbols": ["BBCA", "TLKM"]})
ptb.me.alerts(symbol="BBCA")
ptb.me.create_alert({"kind": "price", "symbol": "BBCA", "condition": "crossing_down", "price": 7000, "expiresDays": 7, "acceptCost": True})
ptb.me.notifications(unread_only=True)
ptb.me.journal("theses")  # 테시스 목록
ptb.me.update_journal("theses/<id>", {"reason": "..."})  # "/" 허용, ".." 거부
ptb.guide.get()  # 기능 가이드, 0 Kredit
```

Journal 경로에는 `/`를 넣을 수 있으며(예: `theses/<id>`, `daily/2026-12-16`) 이스케이프 없이 전송됩니다. 빈 세그먼트, `.`, `..`, 또는 영문자·숫자·`_`·`-`·`.` 이외의 문자는 요청 전에 `ValueError`로 거부됩니다. 그 밖의 새 엔드포인트: `screener.brokers`, `reference.extreme_results`.

### 페이징

목록 엔드포인트는 페이지당 최대 1,000행을 반환합니다. `*_iter` method는 같은 필터로 `meta.next_cursor`를 끝까지 따라갑니다. 비용은 페이지당 1 크레딧이며, 오늘 세션의 체결 데이터(`trades`, `trades/summary`, `orderflow`, `big-trades`, `volume-profile`, `auction`, `flow-summary`, `pressure`)는 예외입니다: hit당 5 크레딧이며, 한 hit는 최대 1,000건의 체결을 사용합니다(기본값은 최근 1,000건, 또는 `from_time`/`to_time` 안의 최근 체결). 더 오래된 체결은 `before_seq` = `r.next_before_seq`로 가져오며 페이지당 5 크레딧입니다. 같은 체결이라도 다시 hit하면 전액 청구됩니다. 이 페이지는 `next_cursor`를 쓰지 않으므로 iterator가 따라가지 않습니다.

기타 요금: 종료된 세션의 trades, Order Flow, Big Trade는 페이지당 4 크레딧, `/market/eod`는 페이지당 10 크레딧, `/stocks/{symbol}/brokers/summary`는 호출당 3 크레딧입니다. 304 응답도 일반 응답과 동일하게 과금됩니다. WebSocket: `trades`/`orderflow`/`bigtrades`/`bookevents`는 초당 5 크레딧, `orderbook`은 초당 1 크레딧, `quote`/`index`/`picks`는 분당 1 크레딧, `heatmap`/`market`은 분당 5 크레딧입니다. 구독 중에는 데이터가 없는 1분마다 채널·종목별로 최소 1 크레딧이 과금되며, 구독이 없는 연결은 15분 후 종료됩니다(`idle_timeout`). 전체 요금표와 크레딧 플랜: https://developers.papertobillion.com/docs/pricing

`ptb.live_windows`는 오늘 세션을 1,000건 단위로 과거 방향으로 순회하며 `before_seq`를 자동으로 채웁니다. **페이지당 5 크레딧**이므로 `max_pages`는 필수입니다(1 미만은 1). `has_older`가 false, `next_before_seq`가 null, 상한 도달, 또는 `live_window`가 없는 응답(종료된 세션: 응답 1개)에서 멈춥니다.

```python
for res in ptb.live_windows("/stocks/BBCA/trades", max_pages=3):
    print(res.live_window, len(res.data or []))  # None = finished session
```

Async: `async for res in aptb.live_windows(...)`.

```python
for t in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    ...
```

수동 페이징은 `cursor=r.next_cursor`를 보내면 됩니다. `r.has_more`는 서버가 `meta.has_more: true`를 보낼 때만 `True`입니다. `has_more`가 없거나 false이거나 cursor가 비어 있으면 `r.next_cursor`는 `None`이므로 페이징은 항상 멈춥니다.

### 크레딧, ETag, 304

- `r.billing`: `credits_charged`, `balance_after`, `free`, `rule`, 그리고 헤더 `header_charged`/`header_remaining`.
- `r.rate_limit`: `limit`, `remaining`, `reset`.
- `if_none_match=r.etag`를 보내세요. 데이터가 바뀌지 않았다면 서버가 304로 응답합니다: `r.not_modified`는 `True`, `r.data`는 `None`이며 크레딧은 일반 응답과 동일하게 차감됩니다(304는 대역폭만 절약합니다).

### 재시도와 멱등성

- 상태 429, 5xx(데이터 준비 중의 503 `preparing` 포함), 네트워크 오류는 지수 백오프 + jitter로 자동 재시도됩니다(`max_retries=3`). 서버가 `Retry-After`를 보내면 SDK는 그만큼 기다리지만 `backoff_max`(기본 30초)를 넘지는 않습니다. HTTP 202("아직 준비되지 않음") 응답도 같은 방식으로 재시도됩니다.
- 모든 request(GET, POST, PUT, PATCH, DELETE)에는 `Idempotency-Key`가 자동으로 붙고, 재시도마다 같은 key가 재사용되므로 이중 청구되지 않습니다. 직접 지정할 수도 있습니다: `ptb.batch(body, idempotency_key="...")`.

### 오류

모든 오류는 `ptb_sdk.PTBError`를 상속합니다. API 오류(`APIError`)에는 `status`, `code`, `message`, `docs_url`, `request_id`, `retry_after`가 있습니다.

| 코드 | HTTP | 클래스 |
|---|---|---|
| `invalid_params` | 400 | `InvalidParamsError` |
| `range_too_large` | 400 | `RangeTooLargeError` (`InvalidParamsError`의 하위 클래스) |
| `unauthorized` | 401 | `UnauthorizedError` |
| `insufficient_credits` | 402 | `InsufficientCreditsError` |
| `symbol_not_found` | 404 | `SymbolNotFoundError` (`NotFoundError`의 하위 클래스) |
| `rate_limited` | 429 | `RateLimitedError` |
| `preparing` | 503 | `DataPreparingError` |
| 5xx | 5xx | `ServerError` |
| 네트워크 / 타임아웃 | – | `PTBConnectionError` |

### WebSocket

```python
import asyncio
from ptb_sdk import Stream


async def main():
    async with Stream() as s:
        await s.subscribe("trades", ["BBCA", "BBRI"])
        await s.subscribe("trades", ["TLKM"], backlog=1000)  # 초기 데이터: 최근 1,000건 체결만
        await s.subscribe("orderflow", ["BBCA"], tf="1m")
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])


asyncio.run(main())
```

연결이 끊기면 SDK는 백오프로 다시 연결한 뒤 모든 channel에 다시 `subscribe`합니다. `trades` channel만 종목별 마지막 `seq`부터 `resume`됩니다(재전송된 체결은 1,000건당 5 크레딧). 다른 channel은 단순히 다시 구독되어 실시간 데이터부터 이어집니다. channel별 요금은 `spec/asyncapi.json`에 있습니다. 예를 들어 `picks`는 분당 1 크레딧(구독 하나, `symbols` 없음), `bookevents`는 종목당 초당 5 크레딧이며 초기 데이터와 resume이 없습니다. 연결이 유휴 상태이면 `ping`을 보냅니다. `{"type":"error"}` 메시지(예: `insufficient_credits`)는 루프로 전달됩니다. 이 오류를 `StreamError`로 발생시키려면 `raise_errors=True`를 사용하세요. 사용 가능한 channel은 튜플 `ptb_sdk.CHANNELS`에 있습니다: `trades`, `orderflow`, `orderbook`, `heatmap`, `bigtrades`, `bookevents`, `quote`, `index`, `market`, `picks`. `s.last_seq`(`(channel, symbol)`별 마지막 seq)와 `s.connects`는 읽기 전용이며, 재개 지점을 바꾸려면 `s.resume(...)`을 사용하세요.

### Async 및 기타

- `AsyncPTB`는 `PTB`와 같은 method를 가지며 `await`로 호출합니다(`*_iter`는 `async for`).
- 클라이언트는 `ptb.close()` / `await aptb.aclose()`로 닫거나(`httpx`와 같은 Python 관례), `with PTB() as ptb:` / `async with AsyncPTB() as ptb:`를 사용하세요. `Stream`은 `await s.close()` 또는 `async with`로 닫습니다.
- `ptb.raw("GET", "/market/eod", {"date": "2026-11-26"})`는 원시 응답을 반환합니다(파싱과 재시도 없음).
- `ptb.request("GET", "/path-baru")`는 SDK에 아직 없는 엔드포인트를 호출합니다.
- `PTB_BASE_URL`과 `PTB_STREAM_URL`은 기본 URL을 대체합니다(mock에 유용).

0.2에서 업그레이드하나요? 0.3.0의 호환성 깨짐 변경은 [CHANGELOG.md](CHANGELOG.md)를 참고하세요.

전체 예제는 [`examples/`](examples)에 있습니다.

---

## 개발

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev,stream]'
npx @stoplight/prism-cli@5.14.2 mock -p 4010 spec/openapi.json &   # mock server from the contract
PTB_MOCK_URL=http://127.0.0.1:4010 .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy src
python3 scripts/generate.py --lang python --out src/ptb_sdk/_endpoints.py   # after spec/ changes
```

`src/ptb_sdk/_endpoints.py`는 `spec/openapi.json`에서 생성됩니다. 최신 상태가 아니면 CI가 실패합니다.

이 SDK는 얇은 클라이언트일 뿐이며 PTB 분석 로직을 포함하지 않습니다. 시장 데이터는 정보이며 투자 조언이 아닙니다.

## 라이선스

MIT
