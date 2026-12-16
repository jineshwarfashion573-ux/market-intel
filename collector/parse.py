"""RSS / Atom / GDELT parsing into plain dicts. Never invents a date: unknown stays None."""
import html, json, re, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30))

def clean(s, limit=None):
    s = html.unescape(re.sub(r"<[^>]*>", " ", html.unescape(s or "")))
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0] + "…"
    return s

def parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d %b, %Y %z", "%Y%m%dT%H%M%SZ", "%d-%b-%Y"):
        try:
            d = datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc if fmt.endswith("Z") else IST)
            return d.astimezone(timezone.utc)
        except ValueError:
            pass
    for f in (parsedate_to_datetime, lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))):
        try:
            d = f(s)
            return (d if d.tzinfo else d.replace(tzinfo=IST)).astimezone(timezone.utc)
        except (ValueError, TypeError):
            pass
    return None

def fix_url(u):
    u = (u or "").strip()
    m = re.match(r"^https?://[^/]+/(https?://.*)$", u)   # SEBI repeats its domain
    u = m.group(1) if m else u
    return u if re.match(r"^https?://", u) else ""

def _tag(e):
    return e.tag.rsplit("}", 1)[-1].lower()

def find_image(node):
    """The photo a publisher attached to the feed entry, if any (https only)."""
    found = []
    for c in node.iter():
        t, u = _tag(c), c.get("url") or ""
        kind = (c.get("type") or c.get("medium") or "").lower()
        if u and (t == "thumbnail" or t in ("content", "enclosure") and (kind.startswith("image") or re.search(r"\.(?:jpe?g|png|webp|gif)(?:[?#]|$)", u, re.I))):
            found.append(u)
        elif t == "image" and c.text:
            found.append(c.text)
        elif t in ("description", "summary", "encoded"):
            m = re.search(r"""<img[^>]+src=["']([^"']+)""", html.unescape("".join(c.itertext())), re.I)
            if m:
                found.append(m.group(1))
    return next((u.strip() for u in found if u.strip().startswith("https://")), "")

def parse_feed(data):
    head = data[:2000].lower()
    if b"<!entity" in head:
        raise ValueError("XML entity declarations are refused")
    data = data.strip()
    try:
        root = ET.fromstring(data)
    except ET.ParseError:          # some publishers leave "&" unescaped, which is invalid XML
        root = ET.fromstring(re.sub(rb"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", b"&amp;", data))
    out = []
    for it in root.iter():
        if _tag(it) not in ("item", "entry"):
            continue
        f = {}
        for c in it:
            t = _tag(c)
            if t == "link" and c.get("href"):
                if c.get("rel", "alternate") == "alternate":
                    f["link"] = c.get("href")
            else:
                f.setdefault(t, "".join(c.itertext()))
        title = clean(f.get("title"))
        if title:
            out.append({"title": title, "url": fix_url(f.get("link")),
                        "summary": clean(f.get("description") or f.get("summary"), 280), "image": find_image(it),
                        "published": parse_date(f.get("pubdate") or f.get("published") or f.get("updated") or f.get("date"))})
    return out

def parse_gdelt(data):
    arts = json.loads(data.decode("utf-8", "replace") or "{}").get("articles", [])
    # GDELT gives the time it first saw the article, not the publisher's time.
    return [{"title": clean(a.get("title")), "url": fix_url(a.get("url")), "summary": "",
             "published": parse_date(a.get("seendate")), "date_is_seen": True}
            for a in arts if a.get("title") and a.get("language", "English") == "English"]
