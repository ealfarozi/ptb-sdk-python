"""Calls every endpoint against a mock server generated from spec/openapi.json (Prism).

Run the mock first:  npx @stoplight/prism-cli mock -p 4010 spec/openapi.json
then:                PTB_MOCK_URL=http://127.0.0.1:4010 pytest
"""

import json
import keyword
import os
import pathlib

import httpx
import pytest

import ptb_sdk

MOCK = os.environ.get("PTB_MOCK_URL")
pytestmark = pytest.mark.skipif(not MOCK, reason="PTB_MOCK_URL not set (Prism mock not running)")
SPEC = json.loads((pathlib.Path(__file__).parent.parent / "spec" / "openapi.json").read_text())


def _cases():
    for path, item in SPEC["paths"].items():
        for method, op in item.items():
            yield pytest.param(method.upper(), path, op, id=f"{method.upper()} {path}")


def _resolve(client, dotted):
    obj = client
    for part in dotted.split("."):
        obj = getattr(obj, part)
    return obj


@pytest.mark.parametrize("method,path,op", list(_cases()))
def test_endpoint_against_mock(method, path, op):
    c = ptb_sdk.PTB("ptbk_test_dummy", base_url=MOCK, max_retries=0)
    fn = _resolve(c, ptb_sdk._endpoints._OPERATIONS[f"{method} {path}"])
    # The mock cannot match "/" inside a path parameter (journal "theses/<id>").
    args = [str(p["schema"].get("example", "BBCA")).split("/")[0] for p in op["parameters"] if p["in"] == "path"]
    kw = {
        p["name"] + ("_" if keyword.iskeyword(p["name"]) else ""): p["schema"].get("example", "BBCA,BBRI")
        for p in op["parameters"]
        if p["in"] == "query" and p.get("required")
    }
    if "requestBody" in op:
        args.append(op["requestBody"]["content"]["application/json"].get("example", {}))
    elif method in ("POST", "PUT", "PATCH"):
        args.append(None)  # writes always take a body; the mock rejects one the spec does not declare
    res = fn(*args, **kw)
    assert res.status == 200
    assert res.data is not None or method == "DELETE"  # DELETE /me/alerts/{id} answers data: null
    # /quota/estimate is free and carries no billing block; the credit header is always present.
    assert res.billing.charged is not None
    assert res.billing.header_charged is not None


def test_mock_rate_limited_is_typed():
    c = ptb_sdk.PTB(
        "ptbk_test_dummy", base_url=MOCK, max_retries=1, backoff_base=0, http_client=httpx.Client(headers={"Prefer": "code=429"})
    )
    with pytest.raises(ptb_sdk.RateLimitedError):
        c.stocks.quote("BBCA")


def test_mock_rejects_missing_auth():
    c = ptb_sdk.PTB("ptbk_test_dummy", base_url=MOCK, max_retries=0, http_client=httpx.Client(headers={"Prefer": "code=401"}))
    with pytest.raises(ptb_sdk.UnauthorizedError):
        c.account.get()


def test_mock_paging_param_roundtrip():
    c = ptb_sdk.PTB("ptbk_test_dummy", base_url=MOCK, max_retries=0)
    first = c.stocks.trades("BBCA", date="2026-11-26", limit=1000)
    nxt = c.stocks.trades("BBCA", date="2026-11-26", limit=1000, cursor=first.next_cursor)
    assert nxt.status == 200
