"""Member features of the account that owns the key. Run: PTB_API_KEY=... python examples/member.py

1 Kredit per hit (guide: 0). Journal and quiz need active Prime or staff; other accounts get 403.
"""

from ptb_sdk import PTB, PTBError

with PTB() as ptb:  # reads PTB_API_KEY
    print(ptb.guide.get().data)  # feature list, 0 Kredit
    print("watchlist:", ptb.me.watchlist().data)
    print("alerts:", ptb.me.alerts(symbol="BBCA").data)
    print("unread:", ptb.me.notifications(unread_only=True).data)
    try:
        theses = ptb.me.journal("theses")  # "theses/<id>" reads one thesis; ".." is rejected
        print("theses:", theses.data)
    except PTBError as e:  # 403 without active Prime
        print("journal:", e.code, e.docs_url)
