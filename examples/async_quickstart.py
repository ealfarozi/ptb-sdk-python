"""Asyncio client."""

import asyncio

from ptb_sdk import AsyncPTB


async def main() -> None:
    async with AsyncPTB() as ptb:
        quotes = await asyncio.gather(*(ptb.stocks.quote(s) for s in ["BBCA", "BBRI", "TLKM"]))
        for sym, q in zip(["BBCA", "BBRI", "TLKM"], quotes, strict=True):
            print(sym, q.data and q.data.get("last"))


asyncio.run(main())
