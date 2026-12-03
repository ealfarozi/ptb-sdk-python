import asyncio
import json

import pytest
import websockets

from ptb_sdk import Stream, StreamError


class FakeStream:
    """Minimal /v1/stream: records ops, emits trades, drops the first connection after 2 events."""

    def __init__(self):
        self.ops = []
        self.auth = []
        self.conns = 0

    async def handler(self, ws):
        self.conns += 1
        conn = self.conns
        self.auth.append(ws.request.headers.get("Authorization"))
        seq = 0
        async for raw in ws:
            m = json.loads(raw)
            self.ops.append((conn, m))
            if m["op"] == "subscribe":
                for _i in range(2):
                    seq += 1
                    await ws.send(
                        json.dumps(
                            {"type": "event", "channel": m["channel"], "symbol": m["symbols"][0], "seq": seq, "data": {"price": 9850}}
                        )
                    )
                if conn == 1:
                    await ws.close()
                    return
            elif m["op"] == "resume":
                await ws.send(
                    json.dumps({"type": "event", "channel": m["channel"], "symbol": m["symbol"], "seq": m["from_seq"] + 1, "data": {}})
                )
                await ws.send(json.dumps({"type": "error", "error": {"code": "insufficient_credits", "message": "top up"}}))
            elif m["op"] == "ping":
                await ws.send(json.dumps({"type": "pong"}))


@pytest.fixture
async def server():
    fs = FakeStream()
    async with websockets.serve(fs.handler, "127.0.0.1", 0) as srv:
        port = srv.sockets[0].getsockname()[1]
        yield fs, f"ws://127.0.0.1:{port}"


async def test_subscribe_reconnect_resume(server):
    fs, url = server
    got = []
    async with Stream("ptbk_test_dummy", url=url, backoff_base=0.01) as s:
        await s.subscribe("trades", ["bbca"])
        async for msg in s:
            got.append(msg)
            if msg["type"] == "error":
                break
    assert fs.auth[0] == "Bearer ptbk_test_dummy"
    assert fs.conns == 2
    # first connection: subscribe; second: resume from last seq then re-subscribe
    first = [m for c, m in fs.ops if c == 1]
    second = [m for c, m in fs.ops if c == 2]
    assert first[0] == {"op": "subscribe", "channel": "trades", "symbols": ["BBCA"]}
    assert second[0] == {"op": "resume", "channel": "trades", "symbol": "BBCA", "from_seq": 2}
    assert second[1]["op"] == "subscribe"
    seqs = [m["seq"] for m in got if m["type"] == "event"]
    assert seqs[:3] == [1, 2, 3]
    assert got[-1]["error"]["code"] == "insufficient_credits"


async def test_unsubscribe_and_raise_errors(server):
    fs, url = server
    s = Stream("ptbk_test_dummy", url=url, backoff_base=0.01, raise_errors=True)
    await s.subscribe("trades", ["BBRI"])
    with pytest.raises(StreamError) as e:
        async for _ in s:
            pass
    assert e.value.code == "insufficient_credits"
    await s.unsubscribe("trades", ["BBRI"])
    assert s.last_seq == {}
    await asyncio.sleep(0.1)
    assert fs.ops[-1][1] == {"op": "unsubscribe", "channel": "trades", "symbols": ["BBRI"]}
    await s.close()


async def test_ping_when_idle(server):
    fs, url = server
    s = Stream("ptbk_test_dummy", url=url, ping_interval=0.05)
    task = asyncio.ensure_future(s.__anext__())
    await asyncio.sleep(0.2)
    task.cancel()
    await s.close()
    assert any(m == {"op": "ping"} for _, m in fs.ops)


async def test_reconnect_resumes_only_trades(server):
    """The server answers invalid_resume for non-trades channels: only trades may be resumed."""
    fs, url = server
    s = Stream("ptbk_test_dummy", url=url, backoff_base=0.01)
    await s.subscribe("orderflow", ["TLKM"])
    got = []
    async for msg in s:
        got.append(msg)
        if len([m for m in got if m["type"] == "event"]) >= 4:
            break
    await s.close()
    assert fs.conns == 2
    assert s.last_seq.get(("orderflow", "TLKM")) is not None
    assert not any(m["op"] == "resume" for _c, m in fs.ops)
    second = [m for c, m in fs.ops if c == 2]
    assert second[0] == {"op": "subscribe", "channel": "orderflow", "symbols": ["TLKM"]}


async def test_explicit_resume_rejects_other_channels():
    s = Stream("ptbk_test_dummy", url="ws://127.0.0.1:9")
    with pytest.raises(ValueError):
        await s.resume("orderflow", "TLKM", 5)
