"""Invented SAMPLE stories in the real feed shapes. Used only by tests; never shipped as app data."""
import functools, http.server, json, tempfile, threading
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

def build(folder):
    now = datetime.now(timezone.utc)
    ist = (now - timedelta(minutes=40)).astimezone(timezone(timedelta(hours=5, minutes=30)))
    def rss(items):
        body = "".join(f"<item><title>{escape(t)}</title><link>{escape(u)}</link><description>{escape(d)}</description><pubDate>{p}</pubDate></item>" for t, u, d, p in items)
        return f'<?xml version="1.0"?><rss version="2.0"><channel>{body}</channel></rss>'
    d = format_datetime(now - timedelta(hours=1)); old = format_datetime(now - timedelta(days=30))
    files = {
     "a.xml": rss([("SAMPLE: RBI cuts repo rate by 25 bps", "https://a.example/rbi?utm_source=x", "Sample text.", d),
                   ("SAMPLE: Infosys shares jump 4% after raising revenue guidance", "https://a.example/infy", "Sample text.", d),
                   ("SAMPLE: Reliance Industries reportedly in talks to buy stake in retailer", "https://a.example/ril", "Sources said.", d),
                   ("SAMPLE: Crude oil prices surge 5% on supply fears", "https://a.example/oil", "Sample.", d),
                   ("SAMPLE: Bollywood film tops box office", "https://a.example/film", "Entertainment.", d),
                   ("SAMPLE: Month-old Sensex story", "https://a.example/old", "Old.", old)]),
     "b.xml": rss([("SAMPLE: RBI cuts repo rate by 25 bps", "https://b.example/rbi", "Sample text.", d),
                   ("SAMPLE: Crude oil prices surge 3% on supply fears", "https://b.example/oil", "Sample.", d),
                   ("SAMPLE: FIIs sell Indian equities worth Rs 2,000 crore", "https://b.example/fii", "Sample.", d)]),
     "nse.xml": rss([("SAMPLE Widgets Limited", "", "SAMPLE Widgets Limited has informed the Exchange about a large order |SUBJECT: Bagging of order", ist.strftime("%d-%b-%Y %H:%M:%S")),
                     ("Sample Fund", "", "Net Asset Value is Rs. 10 |SUBJECT: Declaration of NAV", ist.strftime("%d-%b-%Y %H:%M:%S"))]),
     "sebi.xml": rss([("SAMPLE: SEBI circular on disclosures", "https://www.sebi.gov.in/https://www.sebi.gov.in/sample.html", "", ist.strftime("%d %b, %Y +0530"))]),
     "broken.xml": "<html>not a feed",
    }
    for n, t in files.items():
        Path(folder, n).write_text(t)

def serve():
    folder = Path(tempfile.mkdtemp())
    build(folder)
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    s = lambda i, n, f, kind="media": {"id": i, "name": n, "url": base + f, "kind": kind, "credibility": 15 if kind == "official" else 12, "enabled": True}
    srcs = [s("a", "Sample Daily", "a.xml"), s("b", "Sample Wire", "b.xml"), {**s("nse-ann", "NSE Announcements", "nse.xml", "official"), "exchange": "ann"},
            s("sebi", "SEBI", "sebi.xml", "official"), s("broken", "Broken Source", "broken.xml"), s("gone", "Missing Source", "404.xml")]
    Path(folder, "sources.json").write_text(json.dumps(srcs))
    return srv, folder
