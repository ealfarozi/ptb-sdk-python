"""Quickstart: quote, balance and credit usage. Run: PTB_API_KEY=... python examples/quickstart.py"""

from ptb_sdk import PTB, InsufficientCreditsError

with PTB() as ptb:  # reads PTB_API_KEY
    q = ptb.stocks.quote("BBCA")
    print("BBCA last:", q.data["last"] if q.data else None)
    print("charged:", q.billing.charged, "remaining:", q.billing.remaining)

    try:
        eod = ptb.market.eod(date="2026-11-27", fields="code,close,value,foreign_investor_buy,foreign_investor_sell")
        print("rows:", len(eod.data or []))
    except InsufficientCreditsError as e:
        print("top up first:", e.docs_url)
