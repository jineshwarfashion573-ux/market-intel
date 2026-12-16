"""Merge reports of one event. Repeats from one publisher never count as confirmation."""
import hashlib, re
from datetime import timedelta
from urllib.parse import urlsplit

STOP = set("a an the of to in on for and or as at by with from its is are be after amid over says said will new shares share stock stocks india indian today live updates news limited ltd".split())
SYN = {"surges": "up", "surge": "up", "jumps": "up", "jump": "up", "rises": "up", "rise": "up", "gains": "up", "soars": "up", "climbs": "up",
       "falls": "down", "fall": "down", "drops": "down", "drop": "down", "slumps": "down", "plunges": "down", "declines": "down", "slides": "down"}

def tokens(t):
    return {SYN.get(w, w) for w in re.findall(r"[a-z0-9][a-z0-9&.]*[a-z0-9%]|[a-z0-9]", t.lower().replace(",", "")) if w not in STOP}

def numbers(t):
    return set(re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))

def canonical(u):
    p = urlsplit(u)
    q = "&".join(x for x in p.query.split("&") if x and not x.lower().startswith(("utm_", "from=", "ref=", "src=")))
    return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/')}" + (f"?{q}" if q else "")

def publisher(source_name):
    n = source_name.split(" (")[0]
    for p in ("Economic Times", "Business Standard", "Mint", "NSE", "RBI"):
        if n.startswith(p):
            return p
    return n

def make_id(url, title):
    return hashlib.sha1((canonical(url) if url else title.lower()).encode()).hexdigest()[:14]

def same_event(a, b):
    if abs(a["_when"] - b["_when"]) > timedelta(hours=36):
        return False
    ca, cb = a.get("company"), b.get("company")        # exchange filings share boilerplate subjects
    if ca and cb and ca.casefold() != cb.casefold():
        return False
    ta, tb = a["_tok"], b["_tok"]
    if not ta or not tb:
        return False
    sa = {s["symbol"] for s in a["stocks"] if s["basis"] == "named"}
    sb = {s["symbol"] for s in b["stocks"] if s["basis"] == "named"}
    if sa and sb and not sa & sb:
        return False
    j = len(ta & tb) / len(ta | tb)
    return j >= 0.6 or (bool(sa & sb) and j >= 0.42 and ("up" in ta) == ("up" in tb) and ("down" in ta) == ("down" in tb))

def conflicts(sources):
    """Different figures or opposite direction across the merged headlines."""
    out, toks = [], [tokens(s["title"]) for s in sources]
    if any("up" in t and "down" not in t for t in toks) and any("down" in t and "up" not in t for t in toks):
        out.append("Reports disagree on direction")
    pct = [set(re.findall(r"\d+(?:\.\d+)?\s?%", s["title"])) for s in sources]
    pct = [p for p in pct if p]
    if len(pct) > 1 and not set.intersection(*pct):
        out.append("Reports give different percentage figures")
    return out

def merge(into, new):
    urls = {canonical(s["url"]) + s["id"] for s in into["sources"]}
    for s in new["sources"]:
        if canonical(s["url"]) + s["id"] not in urls:
            into["sources"].append(s)
    official_new = any(s["official"] for s in new["sources"]) and not any(s["official"] for s in into["sources"][:1])
    if official_new:                                   # official disclosure becomes the headline
        into["sources"].sort(key=lambda s: not s["official"])
        for k in ("title", "url", "summary", "what"):
            into[k] = new.get(k, into.get(k))
    if new.get("image"):
        into.setdefault("image", new["image"])
    for k in ("categories", "sectors"):
        into[k] = list(dict.fromkeys(into[k] + new[k]))[:8]
    have = {s["symbol"] for s in into["stocks"]}
    into["stocks"] += [s for s in new["stocks"] if s["symbol"] not in have]
