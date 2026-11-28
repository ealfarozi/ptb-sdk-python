"""Iterate every done trade of a finished session (1 Kredit per 1,000-row page)."""

from ptb_sdk import PTB

ptb = PTB()
total = 0
for trade in ptb.stocks.trades_iter("BBCA", date="2026-11-26", fields="time,price,lots,side"):
    total += trade.get("lots") or 0
print("total lots:", total)
