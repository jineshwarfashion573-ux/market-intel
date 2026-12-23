"""One collection cycle: python -m collector.run"""
import json, os, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from . import ai, brief, dedupe, fetch, notify, parse, quotes, rules

ROOT = Path(__file__).resolve().parent.parent
KEEP_DAYS = int(os.getenv("KEEP_DAYS", "365"))

def load(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for attempt in range(20):               # on Windows this fails while the web server is reading p
        try:
            return tmp.replace(p)
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.1)

def fetch_all(sources, cache):
    """Sources on one host run one after another; different hosts run side by side."""
    hosts = {}
    for s in sources:
        hosts.setdefault(urlsplit(s["url"]).netloc, []).append(s)
    def one_host(group):
        out = []
        for s in group:
            try:
                data = fetch.get(s["url"], cache)
                entries = parse.parse_gdelt(data) if s.get("format") == "gdelt" else parse.parse_feed(data)
                out.append((s, entries, None))
            except Exception as e:
                out.append((s, [], f"{type(e).__name__}: {str(e)[:120]}"))
        return out
    with ThreadPoolExecutor(8) as pool:
        return [r for group in pool.map(one_host, hosts.values()) for r in group]

def to_item(e, src, matcher, now):
    company = None
    if src.get("exchange") and ("|SUBJECT:" in e["summary"] or len(e["title"]) < 80):
        body, _, subject = e["summary"].partition("|SUBJECT:")
        company = e["title"]
        if body.count("|") >= 3:                # machine-readable row: keep the words, drop file names
            fields = [f.strip() for f in body.split("|")]
            body = " · ".join(dict.fromkeys(f for f in fields if f and "." not in f[-6:] and f.casefold() != company.casefold()))
        e = dict(e, summary=body.strip(), title=f"{company}: {subject.strip() or src['name'].removeprefix('NSE ')}")
    url = e["url"] or ("https://www.nseindia.com/static/rss-feed" if src.get("exchange") else "")
    if not url:
        return None
    when = e["published"] or now
    pub = e["published"].isoformat() if e["published"] else None
    it = {"id": dedupe.make_id(e["url"], e["title"] + (pub or "")), "title": e["title"], "url": url, "summary": e["summary"],
          "published": pub, "date_is_seen": e.get("date_is_seen", False), "collected": now.isoformat(), "_when": when,
          "sources": [{"id": src["id"], "name": src["name"], "url": url, "title": e["title"], "published": pub,
                       "official": src["kind"] == "official"}]}
    if company:
        it["company"] = company
    if e.get("image"):
        it["image"] = e["image"]
    return rules.analyse(it, matcher, src)

def when_of(it):
    return parse.parse_date(it["published"]) or parse.parse_date(it["collected"])

def day_of(it):
    return when_of(it).astimezone(parse.IST).date().isoformat()

def build(results, stored, matcher, sources_by_id, now):
    """Merge fetched entries into stored items. Returns (items, new_items)."""
    items = []
    for it in stored:
        it["_when"], it["_tok"] = when_of(it), dedupe.tokens(it["title"])
        items.append(it)
    known = {dedupe.canonical(s["url"]) + "|" + s["title"]: it for it in items for s in it["sources"]}
    new = []
    for src, entries, _ in results:
        for e in entries:
            if e["published"] and not now - timedelta(days=3) <= e["published"] <= now + timedelta(hours=1):
                continue
            if not rules.relevant(e["title"], e["summary"], src, bool(matcher.find(e["title"]))):
                continue
            it = to_item(e, src, matcher, now)
            if not it:
                continue
            key = dedupe.canonical(it["url"]) + "|" + it["title"]
            if key in known:
                if it.get("image"):
                    known[key].setdefault("image", it["image"])
                continue
            known[key] = it
            it["_tok"] = dedupe.tokens(it["title"])
            twin = next((x for x in items if x["id"] == it["id"] or dedupe.same_event(x, it)), None)
            if twin:
                dedupe.merge(twin, it)
                if not it.get("general"):
                    twin["general"] = False             # a market feed carries it too: it is market news
                known[key] = twin
            else:
                items.append(it)
                new.append(it)
    for it in items:
        it["publishers"] = len({dedupe.publisher(s["name"]) for s in it["sources"]})
        it["flags"] = dedupe.conflicts(it["sources"])
        level_before = it.get("analysis_by")
        rules.score(it, sources_by_id, now)
        if level_before == "ai" and it["status"] == "unverified":
            it["impact"] = "Uncertain"
    return items, new

def public(it):
    return {k: v for k, v in it.items() if not k.startswith("_")}

def run(data_dir=None, cache_dir=None, now=None, results=None):
    now = now or datetime.now(timezone.utc)
    data, cache = Path(data_dir or ROOT / "web" / "data"), cache_dir or ROOT / ".cache"
    sources = [s for s in json.loads(Path(os.getenv("SOURCES") or ROOT / "config" / "sources.json").read_text()) if s["enabled"]]
    failures = []
    nse_on = os.getenv("NSE_EOD") == "1"
    master = quotes.company_master(cache, failures) if nse_on else {}
    companies = rules.load_companies(ROOT / "config" / "companies.csv", master)
    if nse_on:
        sectors = quotes.industries(failures)
        for c in companies:
            c["sector"] = c["sector"] or sectors.get(c["symbol"], "")
    matcher = rules.Matcher(companies)
    live = results is None
    if live:
        results = fetch_all(sources, cache)
    failures += [{"id": s["id"], "name": s["name"], "error": err} for s, _, err in results if err]
    ok = [{"id": s["id"], "name": s["name"], "entries": len(e)} for s, e, err in results if not err]

    stored = [i for n in range(5) for i in load(data / "archive" / f"{(now.astimezone(parse.IST).date() - timedelta(days=n)).isoformat()}.json", [])]
    stored += load(data / "general.json", [])
    items, new = build(results, stored, matcher, {s["id"]: s for s in sources}, now)
    items = [i for i in items if not rules.is_tip(i["title"])]
    new = [i for i in new if not rules.is_tip(i["title"])]
    general = sorted((i for i in items if i.get("general") and now - i["_when"] < timedelta(days=3)), key=lambda i: i["_when"], reverse=True)
    items = [i for i in items if not i.get("general")]      # general India news is kept apart from the market pipeline
    new = [i for i in new if not i.get("general")]
    save(data / "general.json", [public(i) for i in general[:300]])
    ai_status = ai.enrich([i for i in items if now - i["_when"] < timedelta(hours=36)], matcher)

    recent_day = [i for i in items if now - i["_when"] < timedelta(hours=24) and not i["routine"]]
    bullets = ai.daily_summary(recent_day)
    save(data / "summary.json", {"at": now.isoformat(), "bullets": bullets} if bullets else {})
    q = quotes.fred(os.environ["FRED_API_KEY"], failures) if os.getenv("FRED_API_KEY") else {}
    market = load(data / "market.json", {})
    if nse_on:
        nq, extra = quotes.nse_eod(failures)
        q.update(nq)
        market.update(extra)
    old_q = load(data / "quotes.json", {})
    q = {**old_q, **q}                       # keep last good value; its own as_of date shows its age

    by_day = {}
    for it in items:
        by_day.setdefault(day_of(it), []).append(public(it))
    for day, rows in by_day.items():
        save(data / "archive" / f"{day}.json", sorted(rows, key=lambda i: -i["score"]))
    cutoff = (now - timedelta(days=KEEP_DAYS)).date().isoformat()
    for p in (data / "archive").glob("*.json"):
        if p.stem < cutoff:
            p.unlink()
    recent = sorted((public(i) for i in items if now - i["_when"] < timedelta(days=3)), key=lambda i: (-i["score"], i["collected"]))[:700]
    save(data / "latest.json", recent)
    save(data / "index.json", sorted(p.stem for p in (data / "archive").glob("*.json")))
    save(data / "quotes.json", q)
    save(data / "market.json", market)
    save(data / "companies.json", [{"symbol": c["symbol"], "name": c["name"], "sector": c["sector"], "aliases": c["aliases"]} for c in companies])
    save(data / "events.json", load(ROOT / "config" / "events.json", []))
    shutil.rmtree(data / "kahani", ignore_errors=True)      # the stories feature was removed
    brief_status = brief.update(data, items, now, [(c["symbol"], c["name"]) for c in companies]) if live else "skipped"
    notified = notify.push([i for i in new if now - i["_when"] < timedelta(hours=6)])
    prev = load(data / "status.json", {})
    status = {"last_run": now.isoformat(), "last_success": now.isoformat() if ok else prev.get("last_success"),
              "ok": ok, "failed": failures, "new_items": len(new), "ai": ai_status, "brief": brief_status, "push": notified,
              "history": ([{"at": now.isoformat(), "failed": [f["id"] for f in failures]}] + prev.get("history", []))[:96]}
    save(data / "status.json", status)
    return status

if __name__ == "__main__":
    s = run()
    print(f"sources ok={len(s['ok'])} failed={len(s['failed'])} new={s['new_items']} ai={s['ai']} brief={s['brief']} push={s['push']}")
    for f in s["failed"]:
        print("  FAILED", f["name"], "-", f["error"])
    sys.exit(0)        # partial failure is normal; it is recorded in status.json
