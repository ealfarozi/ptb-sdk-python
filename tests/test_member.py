"""Member features (/me), guide, screener brokers and extreme results."""

import json

import httpx
import pytest
from test_client import make, ok

import ptb_sdk
from ptb_sdk import AsyncPTB

BODY = {"symbol": "BBCA"}


def _recorder():
    seen = []

    def h(req: httpx.Request):
        seen.append(req)
        return ok(None)

    return seen, h


@pytest.mark.parametrize(
    "call,method,path,body",
    [
        (lambda c: c.me.update_watchlist(BODY), "POST", "/me/watchlist", BODY),
        (lambda c: c.me.alerts(symbol="BBCA"), "GET", "/me/alerts", None),
        (lambda c: c.me.create_alert(BODY), "POST", "/me/alerts", BODY),
        (lambda c: c.me.update_alert("a1", {"action": "pause"}), "PATCH", "/me/alerts/a1", {"action": "pause"}),
        (lambda c: c.me.delete_alert("a1"), "DELETE", "/me/alerts/a1", None),
        (lambda c: c.me.notifications(), "GET", "/me/notifications", None),
        (lambda c: c.me.mark_notifications_read({"all": True}), "POST", "/me/notifications/read", {"all": True}),
        (lambda c: c.me.create_episode({"mode": "blind"}), "POST", "/me/episodes", {"mode": "blind"}),
        (lambda c: c.me.reveal_episode("e1", {"answer": "up"}), "POST", "/me/episodes/e1/reveal", {"answer": "up"}),
        (lambda c: c.me.journal("theses/abc123"), "GET", "/me/journal/theses/abc123", None),
        (lambda c: c.me.create_journal("notes", BODY), "POST", "/me/journal/notes", BODY),
        (lambda c: c.me.update_journal("theses/abc123", BODY), "PUT", "/me/journal/theses/abc123", BODY),
        (lambda c: c.me.delete_journal("notes/n1"), "DELETE", "/me/journal/notes/n1", None),
        (lambda c: c.guide.get(), "GET", "/guide", None),
        (lambda c: c.screener.brokers(from_="2026-12-01", to="2026-12-15"), "GET", "/screener/brokers", None),
        (lambda c: c.reference.extreme_results(), "GET", "/reference/extreme-results", None),
    ],
)
def test_member_routes(call, method, path, body):
    seen, h = _recorder()
    call(make(h))
    req = seen[-1]
    assert req.method == method
    assert req.url.raw_path.decode().split("?")[0].endswith(path)
    assert req.headers.get("Idempotency-Key")
    if body is None:
        assert req.content == b""
    else:
        assert json.loads(req.content) == body
        assert req.headers["Content-Type"] == "application/json"


def test_query_params_and_keyword_rename():
    seen, h = _recorder()
    make(h).screener.brokers(from_="2026-12-01", to="2026-12-15")
    assert seen[-1].url.params["from"] == "2026-12-01"


def test_write_idempotency_key():
    seen, h = _recorder()
    c = make(h)
    c.me.create_alert(BODY, idempotency_key="alert-1")
    c.me.delete_alert("a1", idempotency_key="del-1")
    assert [r.headers["Idempotency-Key"] for r in seen] == ["alert-1", "del-1"]


@pytest.mark.parametrize(
    "bad",
    ["", "..", "theses/..", "../account", "theses//x", "/theses", "theses/", "a b", "theses/%2e%2e", "x?y=1", "x#y", "a" * 257],
)
def test_journal_path_rejected(bad):
    seen, h = _recorder()
    c = make(h)
    with pytest.raises(ValueError):
        c.me.journal(bad)
    with pytest.raises(ValueError):
        c.me.update_journal(bad, BODY)
    assert seen == []


async def test_async_journal_path():
    seen, h = _recorder()
    c = AsyncPTB("ptbk_test_dummy", base_url="https://x/v1", http_client=httpx.AsyncClient(transport=httpx.MockTransport(h)))
    await c.me.update_journal("daily/2026-12-16", BODY)
    assert seen[-1].method == "PUT" and seen[-1].url.raw_path.decode().endswith("/me/journal/daily/2026-12-16")
    with pytest.raises(ValueError):
        await c.me.journal("theses/../../account")
    assert ptb_sdk._endpoints._OPERATIONS["PUT /me/journal/{path}"] == "me.update_journal"
