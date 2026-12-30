import json

import httpx
import pytest

import ptb_sdk
from ptb_sdk import PTB, AsyncPTB


def make(handler, **kw):
    kw.setdefault("backoff_base", 0)
    return PTB("ptbk_test_dummy", base_url="https://api.test/v1", http_client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def ok(data, meta=None, **headers):
    body = {
        "data": data,
        "meta": meta or {},
        "billing": {"credits_charged": 1, "balance_after": 99, "free": False, "rule": "hit"},
        "request_id": "req_1",
    }
    h = {"X-PTB-Credits-Charged": "1", "X-PTB-Credits-Remaining": "99", "ETag": '"abc"', "RateLimit-Remaining": "149"}
    h.update(headers)
    return httpx.Response(200, json=body, headers=h)


def test_missing_key(monkeypatch):
    monkeypatch.delenv("PTB_API_KEY", raising=False)
    with pytest.raises(ptb_sdk.PTBError):
        PTB()


def test_env_key_and_bearer(monkeypatch):
    monkeypatch.setenv("PTB_API_KEY", "ptbk_test_env")
    seen = {}

    def h(req):
        seen["auth"] = req.headers["authorization"]
        seen["url"] = str(req.url)
        return ok({"last": 9850})

    c = PTB(base_url="https://api.test/v1", http_client=httpx.Client(transport=httpx.MockTransport(h)))
    r = c.stocks.orderbook("BBCA", depth=5)
    assert seen["auth"] == "Bearer ptbk_test_env"
    assert seen["url"] == "https://api.test/v1/stocks/BBCA/orderbook?depth=5"
    assert r.data == {"last": 9850}
    assert r.billing.credits_charged == 1 and r.billing.header_remaining == 99 and r.billing.remaining == 99
    assert r.etag == '"abc"' and r.rate_limit.remaining == 149 and r.request_id == "req_1"


def test_reserved_param_names():
    seen = {}

    def h(req):
        seen.update(dict(req.url.params))
        return ok([])

    make(h).stocks.ohlcv("BBCA", from_="2026-11-01", to="2026-11-27", interval="1d")
    assert seen == {"from": "2026-11-01", "to": "2026-11-27", "interval": "1d"}


def test_retry_after_429_then_ok(monkeypatch):
    sleeps = []
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: sleeps.append(s))
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(429, json={"error": {"code": "rate_limited", "message": "slow"}}, headers={"Retry-After": "2"})
        return ok({"x": 1})

    r = make(h).market.flow()
    assert calls["n"] == 3 and sleeps == [2.0, 2.0] and r.data == {"x": 1}


def test_5xx_exhausts_retries(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return httpx.Response(503, json={"error": {"code": "unavailable", "message": "down"}})

    with pytest.raises(ptb_sdk.ServerError) as e:
        make(h, max_retries=2).market.flow()
    assert calls["n"] == 3 and e.value.status == 503


def test_202_retried(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(202, json={"error": {"code": "preparing", "message": "wait"}}, headers={"Retry-After": "1"})
        return ok([{"broker": "YP"}])

    assert make(h).stocks.brokers_inventory("BBCA").data == [{"broker": "YP"}]


def test_preparing_503_retried(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": {"code": "preparing", "message": "wait"}}, headers={"Retry-After": "1"})
        return ok([{"broker": "YP"}])

    assert make(h).stocks.brokers_inventory("BBCA").data == [{"broker": "YP"}]
    assert calls["n"] == 2


def test_preparing_503_exhausted_is_data_preparing(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return httpx.Response(503, json={"error": {"code": "preparing", "message": "wait"}})

    with pytest.raises(ptb_sdk.DataPreparingError) as e:
        make(h, max_retries=1).stocks.brokers_inventory("BBCA")
    assert calls["n"] == 2 and e.value.status == 503 and e.value.code == "preparing"


@pytest.mark.parametrize(
    "status,code,cls",
    [
        (400, "invalid_params", ptb_sdk.InvalidParamsError),
        (400, "invalid_param", ptb_sdk.InvalidParamsError),
        (403, "access_blocked", ptb_sdk.AccessBlockedError),
        (409, "idempotency_in_progress", ptb_sdk.IdempotencyInProgressError),
        (400, "range_too_large", ptb_sdk.RangeTooLargeError),
        (401, "unauthorized", ptb_sdk.UnauthorizedError),
        (402, "insufficient_credits", ptb_sdk.InsufficientCreditsError),
        (404, "symbol_not_found", ptb_sdk.SymbolNotFoundError),
        (404, "something_else", ptb_sdk.NotFoundError),
        (429, "rate_limited", ptb_sdk.RateLimitedError),
    ],
)
def test_typed_errors(status, code, cls, monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)

    def h(req):
        return httpx.Response(status, json={"error": {"code": code, "message": "m", "docs_url": "https://d"}, "request_id": "req_9"})

    with pytest.raises(cls) as e:
        make(h).stocks.quote("XXXX")
    assert e.value.code == code and e.value.request_id == "req_9" and e.value.docs_url == "https://d"
    assert isinstance(e.value, ptb_sdk.APIError)


def test_idempotency_key_stable_across_retries(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    keys = []

    def h(req):
        keys.append(req.headers.get("idempotency-key"))
        assert json.loads(req.content) == {"items": []}
        if len(keys) == 1:
            return httpx.Response(500, json={})
        return ok({"status": "COMPLETE", "results": []})

    c = make(h)
    c.batch({"items": []})
    assert len(keys) == 2 and keys[0] and keys[0] == keys[1]
    c.batch({"items": []}, idempotency_key="mine")
    assert keys[-1] == "mine"


def test_get_idempotency_key_stable_across_retries(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    keys = []

    def h(req):
        keys.append(req.headers.get("idempotency-key"))
        if len(keys) == 1:
            return httpx.Response(503, json={})
        return ok({})

    c = make(h)
    c.account.get()
    assert len(keys) == 2 and keys[0] and keys[0] == keys[1]
    c.account.get()
    assert keys[2] and keys[2] != keys[0]  # new logical call, new key
    c._transport.request("GET", "/account", idempotency_key="mine")
    assert keys[-1] == "mine"


def test_net_flow_range_sends_from_and_to():
    def h(req):
        assert dict(req.url.params) == {"from": "2026-12-01", "to": "2026-12-29"}
        return httpx.Response(200, json={"data": {"sessions": 19, "missing_sessions": [], "rows": []}, "meta": {}})

    r = make(h).market.net_flow(from_="2026-12-01", to="2026-12-29")
    assert r.data["sessions"] == 19 and r.data["missing_sessions"] == []


def test_304_not_modified():
    def h(req):
        assert req.headers["if-none-match"] == '"abc"'
        return httpx.Response(304, headers={"ETag": '"abc"', "X-PTB-Credits-Charged": "0"})

    r = make(h).market.net_flow(if_none_match='"abc"')
    assert r.not_modified and r.data is None and r.billing.charged == 0


def test_paging_iterates_all_pages():
    pages = {None: (["a", "b"], "c1"), "c1": (["c"], "c2"), "c2": (["d"], None)}
    seen = []

    def h(req):
        cur = req.url.params.get("cursor")
        seen.append((cur, req.url.params.get("date")))
        rows, nxt = pages[cur]
        return ok(rows, {"next_cursor": nxt, "has_more": nxt is not None})

    rows = list(make(h).stocks.trades_iter("BBCA", date="2026-11-26"))
    assert rows == ["a", "b", "c", "d"]
    assert seen == [(None, "2026-11-26"), ("c1", "2026-11-26"), ("c2", "2026-11-26")]


def test_live_window_before_seq():
    seen = []

    def h(req):
        seen.append(req.url.params.get("before_seq"))
        lw = {"from_seq": 4001, "to_seq": 5000, "trades": 1000, "session_trades": 5000, "has_older": True, "next_before_seq": 4001}
        return ok([], {"live_window": lw})

    r = make(h).stocks.trades("BBCA", before_seq=5001)
    assert seen == ["5001"]
    assert r.live_window is not None and r.live_window["trades"] == 1000
    assert r.next_before_seq == 4001

    assert (
        make(lambda req: ok([], {"live_window": {"has_older": False, "next_before_seq": None}})).stocks.trades("BBCA").next_before_seq
        is None
    )
    assert make(lambda req: ok([])).stocks.trades("BBCA").live_window is None


def test_network_error_retried_then_raised(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)

    def h(req):
        raise httpx.ConnectError("boom")

    with pytest.raises(ptb_sdk.PTBConnectionError):
        make(h, max_retries=1).account.get()


def test_every_operation_has_a_method():
    c = make(lambda r: ok({}))
    assert len(ptb_sdk._endpoints._OPERATIONS) == 86
    assert callable(c.compare) and callable(c.batch) and callable(c.indices.list)


async def test_async_client_and_paging():
    pages = {None: ([1], "n"), "n": ([2], None)}

    def h(req):
        rows, nxt = pages[req.url.params.get("cursor")]
        return ok(rows, {"next_cursor": nxt, "has_more": nxt is not None})

    c = AsyncPTB("ptbk_test_dummy", base_url="https://api.test/v1", http_client=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    assert (await c.account.get()).billing.credits_charged == 1
    assert [x async for x in c.picks.history_iter()] == [1, 2]
    await c.aclose()


def test_batch_body_without_data_envelope():
    body = {"status": "ok", "results": [{"id": "a", "status": 200}], "billing": {"credits_charged": 1, "balance_after": 9}}
    c = make(lambda r: httpx.Response(200, json=body))
    r = c.batch({"items": [{"id": "a", "path": "/stocks/BBCA/quote"}]})
    assert r.data == {"status": "ok", "results": [{"id": "a", "status": 200}]}
    assert r.billing.charged == 1
