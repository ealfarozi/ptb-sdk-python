"""Several requests in one call. Idempotency-Key is added automatically (safe to retry)."""

from ptb_sdk import PTB

ptb = PTB()
r = ptb.batch(
    {
        "items": [
            {"id": "a", "path": "/stocks/BBCA/brokers/summary", "params": {"date": "2026-11-26"}},
            {"id": "b", "path": "/stocks/BBRI/ohlcv", "params": {"from": "2026-11-01", "to": "2026-11-26"}},
        ],
        "max_credits": 50,
    }
)
print(r.data["status"] if r.data else None, r.billing.charged)
