"""Poll market net flow with ETag: unchanged data answers 304 with no body; it is billed like a full response."""

import time

from ptb_sdk import PTB

ptb = PTB()
etag = None
for _ in range(5):
    r = ptb.market.net_flow(if_none_match=etag)
    if r.not_modified:
        print("unchanged (304, billed like a full response)")
    else:
        etag = r.etag
        print("rows:", len(r.data or []), "charged:", r.billing.charged)
    time.sleep(15)
