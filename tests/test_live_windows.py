import httpx

from ptb_sdk import PTB, AsyncPTB

# session of 2,500 trades: windows 1501-2500, 501-1500, 1-500
WINDOWS = {
    None: {"from_seq": 1501, "to_seq": 2500, "trades": 1000, "has_older": True, "next_before_seq": 1501},
    "1501": {"from_seq": 501, "to_seq": 1500, "trades": 1000, "has_older": True, "next_before_seq": 501},
    "501": {"from_seq": 1, "to_seq": 500, "trades": 500, "has_older": False, "next_before_seq": None},
}


def ok(data, meta):
    return httpx.Response(200, json={"data": data, "meta": meta, "billing": {"credits_charged": 5}, "request_id": "r"})


def live_handler(seen):
    def h(req):
        bs = req.url.params.get("before_seq")
        seen.append((req.url.path, bs, req.url.params.get("date"), req.headers["idempotency-key"]))
        return ok([{"seq": 1}], {"live_window": {**WINDOWS[bs], "session_trades": 2500}})

    return h


def make(h):
    return PTB(
        "ptbk_test_dummy", base_url="https://api.test/v1", backoff_base=0, http_client=httpx.Client(transport=httpx.MockTransport(h))
    )


def test_three_windows_chain():
    seen = []
    c = make(live_handler(seen))
    got = [
        r.live_window["from_seq"] for r in c.live_windows("/stocks/BBCA/trades", {"date": "2026-12-18"}, max_pages=10, idempotency_key="k")
    ]
    assert got == [1501, 501, 1]
    assert [s[1] for s in seen] == [None, "1501", "501"]
    assert all(s[0] == "/v1/stocks/BBCA/trades" and s[2] == "2026-12-18" for s in seen)
    assert [s[3] for s in seen] == ["k:0", "k:1", "k:2"]


def test_cap_stops_early():
    seen = []
    c = make(live_handler(seen))
    assert len(list(c.live_windows("/stocks/BBCA/trades", max_pages=2))) == 2
    assert len(seen) == 2
    seen.clear()
    assert len(list(c.live_windows("/stocks/BBCA/trades", max_pages=0))) == 1
    assert len(seen) == 1


def test_finished_session_yields_once():
    hits = []

    def h(req):
        hits.append(1)
        return ok([{"seq": 1}], {"next_cursor": "c1", "has_more": True})

    res = list(make(h).live_windows("/stocks/BBCA/trades", {"date": "2026-12-17"}, max_pages=5))
    assert len(res) == 1 and res[0].live_window is None and len(hits) == 1


def test_starts_from_given_before_seq():
    seen = []
    c = make(live_handler(seen))
    assert len(list(c.live_windows("/stocks/BBCA/trades", {"before_seq": 1501}, max_pages=5))) == 2
    assert [s[1] for s in seen] == ["1501", "501"]


async def test_async_live_windows():
    seen = []
    c = AsyncPTB(
        "ptbk_test_dummy", base_url="https://api.test/v1", http_client=httpx.AsyncClient(transport=httpx.MockTransport(live_handler(seen)))
    )
    got = [r.live_window["to_seq"] async for r in c.live_windows("/stocks/BBCA/trades", max_pages=2)]
    assert got == [2500, 1500]
    assert [s[1] for s in seen] == [None, "1501"]
    await c.aclose()
