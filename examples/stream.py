"""Live trades for several symbols; reconnects and resumes from the last seq automatically."""

import asyncio

from ptb_sdk import Stream


async def main() -> None:
    async with Stream() as s:  # reads PTB_API_KEY
        await s.subscribe("trades", ["BBCA", "BBRI"])
        async for msg in s:
            if msg["type"] == "event":
                print(msg["symbol"], msg["seq"], msg["data"])
            elif msg["type"] == "error":
                print("error:", msg)


asyncio.run(main())
