"""Optional phone push through ntfy.sh (free, no account). Set NTFY_TOPIC to a long random name."""
import json, os, urllib.request

def wanted(it, watch, kinds, min_score):
    if it["routine"] and not watch & {s["symbol"] for s in it["stocks"]}:
        return False
    cats = set(it["categories"])
    return any((
        "critical" in kinds and it["level"] == "Critical",
        "watchlist" in kinds and it["score"] >= min_score and watch & {s["symbol"] for s in it["stocks"] if s["basis"] == "named"},
        "rbi" in kinds and it["score"] >= min_score and any(s["id"].startswith("rbi") for s in it["sources"]),
        "policy" in kinds and it["score"] >= min_score and "Government Policies and Budget" in cats,
        "results" in kinds and it["level"] in ("High", "Critical") and "Company Results and Earnings" in cats,
        "global" in kinds and it["level"] in ("High", "Critical") and cats & {"US Federal Reserve and Global Economic Events", "Geopolitical Developments"},
    ))

def push(new_items):
    topic = os.getenv("NTFY_TOPIC")
    if not topic:
        return "off"
    watch = {s.strip().upper() for s in os.getenv("WATCHLIST", "").split(",") if s.strip()}
    kinds = set(os.getenv("NOTIFY_KINDS", "critical,watchlist,rbi,policy,results,global").split(","))
    picks = [i for i in sorted(new_items, key=lambda i: -i["score"]) if wanted(i, watch, kinds, int(os.getenv("NOTIFY_MIN", "55")))]
    picks = picks[:int(os.getenv("NOTIFY_MAX", "5"))]
    sent = 0
    for it in picks:
        body = {"topic": topic, "title": f"{it['level']} · {it['impact']}", "message": it["title"], "click": it["url"]}
        try:
            urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode()), timeout=15).close()
            sent += 1
        except Exception:
            pass
    return f"{sent} of {len(picks)} sent"
