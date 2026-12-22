"""Puts dashboard.html into the firmware, as DASHBOARD_HTML in buddy/web.h.

Run after editing the page, then build and flash as usual. The page is stored
as a C++ raw string, so it must not contain the closing marker )HTML".
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB_H = HERE.parent / "buddy" / "web.h"
OPEN, CLOSE = 'R"HTML(', ')HTML"'

page = (HERE / "dashboard.html").read_text(encoding="utf-8").rstrip("\n")
if CLOSE in page:
    raise SystemExit(f"dashboard.html contains {CLOSE}, which would end the C++ string early")
web = WEB_H.read_text(encoding="utf-8")
a = web.index(OPEN) + len(OPEN)
b = web.index(CLOSE, a)
if web[a:b] == page:
    print("web.h already has this page")
else:
    WEB_H.write_text(web[:a] + page + web[b:], encoding="utf-8", newline="")
    print(f"web.h updated ({len(page.encode())} bytes of page)")
