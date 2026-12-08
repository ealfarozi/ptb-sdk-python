"""Behaviour introduced or changed in 0.3.0."""

import subprocess
import sys
import textwrap

import httpx
import pytest

import ptb_sdk
from ptb_sdk import PTB, AsyncPTB, Response


def make(handler, **kw):
    kw.setdefault("backoff_base", 0)
    return PTB("ptbk_test_dummy", base_url="https://api.test/v1", http_client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def amake(handler, **kw):
    kw.setdefault("backoff_base", 0)
    return AsyncPTB(
        "ptbk_test_dummy", base_url="https://api.test/v1", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), **kw
    )


def ok(data, meta=None, status=200):
    return httpx.Response(status, json={"data": data, "meta": meta or {}, "request_id": "req_1"})


def err(status, code, **headers):
    body = {"error": {"code": code, "message": "msg", "docs_url": f"https://docs/{code}"}, "request_id": "req_e"}
    return httpx.Response(status, json=body, headers=headers)


# -- errors -------------------------------------------------------------------


@pytest.mark.parametrize(
    "status,code,cls",
    [
        (400, "invalid_params", ptb_sdk.InvalidParamsError),
        (401, "unauthorized", ptb_sdk.UnauthorizedError),
        (402, "insufficient_credits", ptb_sdk.InsufficientCreditsError),
        (404, "not_found", ptb_sdk.NotFoundError),
        (404, "symbol_not_found", ptb_sdk.SymbolNotFoundError),
    ],
)
def test_error_mapping_attributes(status, code, cls):
    with pytest.raises(cls) as e:
        make(lambda r: err(status, code)).stocks.quote("ZZZZ")
    v = e.value
    assert (v.status, v.code, v.message, v.docs_url, v.request_id) == (status, code, "msg", f"https://docs/{code}", "req_e")
    assert v.body["error"]["code"] == code
    assert f"[{status} {code}]" in str(v) and "req_e" in str(v)


def test_error_mapping_by_status_without_code():
    with pytest.raises(ptb_sdk.InsufficientCreditsError) as e:
        make(lambda r: httpx.Response(402, json={})).account.get()
    assert e.value.status == 402 and e.value.code == "insufficient_credits"


def test_symbol_not_found_is_not_found():
    assert issubclass(ptb_sdk.SymbolNotFoundError, ptb_sdk.NotFoundError)


def test_legacy_data_preparing_code_not_special():
    assert "data_preparing" not in ptb_sdk._errors.ERROR_CODES


def test_connection_error_renamed_and_not_shadowing_builtin():
    assert not hasattr(ptb_sdk, "ConnectionError")
    assert "ConnectionError" not in ptb_sdk.__all__
    assert issubclass(ptb_sdk.PTBConnectionError, ptb_sdk.PTBError)
    assert not issubclass(ptb_sdk.PTBConnectionError, ConnectionError)


def test_timeout_raises_ptb_connection_error(monkeypatch):
    monkeypatch.setattr("ptb_sdk._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(ptb_sdk.PTBConnectionError):
        make(h, max_retries=2).account.get()
    assert calls["n"] == 3


def test_operations_private():
    assert not hasattr(ptb_sdk, "OPERATIONS") and "OPERATIONS" not in ptb_sdk.__all__
    assert isinstance(ptb_sdk.CHANNELS, tuple) and "trades" in ptb_sdk.CHANNELS


# -- raw() ---------------------------------------------------------------------


def test_raw_returns_unparsed_and_does_not_raise():
    def h(req):
        assert req.headers["authorization"] == "Bearer ptbk_test_dummy"
        assert req.url.params["date"] == "2026-12-01"
        return httpx.Response(500, text="not json")

    r = make(h).raw("GET", "/stocks/BBCA/quote", {"date": "2026-12-01"})
    assert isinstance(r, httpx.Response) and r.status_code == 500 and r.text == "not json"


# -- has_more / paging ------------------------------------------------------------


@pytest.mark.parametrize(
    "meta,has_more,cursor",
    [
        ({}, False, None),
        ({"next_cursor": "c1"}, False, None),  # missing has_more: do not follow
        ({"has_more": True, "next_cursor": "c1"}, True, "c1"),
        ({"has_more": True}, True, None),  # nothing to follow
        ({"has_more": True, "next_cursor": ""}, True, None),
        ({"has_more": False, "next_cursor": "c1"}, False, None),
        ({"has_more": "yes", "next_cursor": "c1"}, False, None),
    ],
)
def test_response_has_more_and_next_cursor(meta, has_more, cursor):
    r: Response[object] = Response(data=[], meta=meta)
    assert r.has_more is has_more and r.next_cursor == cursor


def test_paging_stops_when_has_more_missing():
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return ok(["a"], {"next_cursor": "again"})

    assert list(make(h).stocks.trades_iter("BBCA", date="2026-11-26")) == ["a"]
    assert calls["n"] == 1


def test_paging_stops_on_repeated_cursor():
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return ok(["x"], {"has_more": True, "next_cursor": "same"})

    assert list(make(h).stocks.trades_iter("BBCA", date="2026-11-26")) == ["x", "x"]
    assert calls["n"] == 2


# -- Retry-After cap ---------------------------------------------------------------


def test_retry_after_capped_at_backoff_max(monkeypatch):
    slept = []
    monkeypatch.setattr("ptb_sdk._client.time.sleep", slept.append)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return err(429, "rate_limited", **{"Retry-After": "3600"}) if calls["n"] == 1 else ok({"ok": True})

    assert make(h, backoff_max=2.5).account.get().data == {"ok": True}
    assert slept == [2.5]


def test_retry_after_below_cap_honoured(monkeypatch):
    slept = []
    monkeypatch.setattr("ptb_sdk._client.time.sleep", slept.append)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return err(503, "preparing", **{"Retry-After": "1"}) if calls["n"] == 1 else ok({"ok": True})

    make(h, backoff_max=30).account.get()
    assert slept == [1.0]


# -- websockets optional -------------------------------------------------------------


def test_missing_websockets_raises_clear_import_error():
    code = textwrap.dedent(
        """
        import sys
        sys.modules["websockets"] = None  # simulate "not installed"
        import ptb_sdk
        assert "Stream" not in ptb_sdk.__all__
        ptb_sdk.PTB("k")  # REST still works
        assert ptb_sdk.CHANNELS
        try:
            from ptb_sdk import Stream
        except ImportError as e:
            assert "pip install 'ptb-sdk[stream]'" in str(e), e
            print("OK")
        """
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "OK", out.stderr


def test_star_import_without_websockets():
    code = 'import sys\nsys.modules["websockets"] = None\nfrom ptb_sdk import *\nprint(PTB.__name__)'
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "PTB", out.stderr


# -- Stream read-only properties ----------------------------------------------------------


def test_stream_props_read_only():
    s = ptb_sdk.Stream("k")
    assert s.connects == 0 and dict(s.last_seq) == {}
    with pytest.raises(AttributeError):
        s.connects = 5  # type: ignore[misc]
    with pytest.raises(AttributeError):
        s.last_seq = {}  # type: ignore[misc]
    with pytest.raises(TypeError):
        s.last_seq[("trades", "BBCA")] = 1  # type: ignore[index]


async def test_stream_resume_updates_last_seq_view():
    s = ptb_sdk.Stream("k")
    view = s.last_seq
    await s.resume("trades", "bbca", 41)
    assert view[("trades", "BBCA")] == 41


# -- async parity ---------------------------------------------------------------------------


async def test_async_client_parity_smoke(monkeypatch):
    async def nosleep(_s):
        return None

    monkeypatch.setattr("ptb_sdk._client.asyncio.sleep", nosleep)
    pages = {None: (["a", "b"], {"has_more": True, "next_cursor": "c1"}), "c1": (["c"], {"has_more": False})}

    def h(req):
        if req.url.path.endswith("/quote"):
            return ok({"last": 9850})
        if req.url.path.endswith("/batch"):
            return httpx.Response(200, json={"status": 200, "results": [{"id": "q", "status": 200, "data": {}}], "billing": {}})
        if req.url.path.endswith("/account"):
            return err(401, "unauthorized")
        if req.url.path.endswith("/balance"):
            raise httpx.ConnectError("down")
        data, meta = pages[req.url.params.get("cursor")]
        return ok(data, meta)

    sync, asy = make(h, max_retries=0), amake(h, max_retries=0)
    async with asy:
        assert (await asy.stocks.quote("BBCA")).data == sync.stocks.quote("BBCA").data
        assert [r async for r in asy.stocks.trades_iter("BBCA", date="2026-11-26")] == list(
            sync.stocks.trades_iter("BBCA", date="2026-11-26")
        )
        b = await asy.batch({"items": [{"id": "q", "path": "/stocks/BBCA/quote"}]})
        assert b.data == sync.batch({"items": [{"id": "q", "path": "/stocks/BBCA/quote"}]}).data
        assert b.data is not None and b.data["results"][0]["id"] == "q"
        with pytest.raises(ptb_sdk.UnauthorizedError):
            await asy.account.get()
        with pytest.raises(ptb_sdk.PTBConnectionError):
            await asy.account.balance()
        assert (await asy.raw("GET", "/stocks/BBCA/quote")).status_code == 200
    sync.close()
