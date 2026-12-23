"""Transparent keyword rules: relevance, category, sectors, companies, impact, score. No AI needed."""
import csv, re
from pathlib import Path

def R(p):
    return re.compile(r"\b(?:%s)\b" % p, re.I)

CATEGORIES = {
 "Indian Stock Market": R(r"sensex|nifty|stock markets?|share markets?|equit(?:y|ies)|dalal street|midcaps?|smallcaps?|sebi|nse|bse"),
 "Nifty 50": R(r"nifty(?! bank)(?: ?50)?"), "Bank Nifty": R(r"bank nifty|nifty bank"), "Sensex": R(r"sensex"),
 "FII and DII Activity": R(r"fiis?|diis?|fpis?|foreign (?:portfolio |institutional )?(?:investors?|inflows?|outflows?)"),
 "Company Results and Earnings": R(r"q[1-4](?: ?fy\d+)?|quarterly (?:results?|earnings)|net (?:profit|loss)|earnings|financial results?|ebitda"),
 "Corporate Announcements": R(r"board meeting|dividend|buyback|stock split|bonus (?:issue|shares?)|rights issue|record date|appoints?|resigns?|order win|bags? (?:an? )?orders?"),
 "Mergers and Acquisitions": R(r"merger|merge[sd]?|acqui(?:re[sd]?|sition)|takeover|demerger|stake (?:sale|buy|purchase)|open offer"),
 "IPO and FPO News": R(r"ipos?|fpos?|initial public offer(?:ing)?|drhp|grey market premium|public issue"),
 "Government Policies and Budget": R(r"cabinet|union budget|budget 20\d\d|finance ministry|ministry of|gst|government (?:approves|notifies|announces)|pli scheme|disinvestment|policy"),
 "RBI and Interest Rate Decisions": R(r"rbi|reserve bank|repo rate|monetary policy|mpc|crr|slr"),
 "Inflation and GDP": R(r"inflation|cpi|wpi|gdp|iip|pmi|fiscal deficit|current account"),
 "Banking and Financial Sector": R(r"banks?|banking|nbfcs?|insurers?|insurance|lenders?|credit growth|deposits?|npas?"),
 "IT and Technology": R(r"it (?:services|sector|stocks|companies)|software|tech(?:nology)?|semiconductors?|ai|h-?1b|data cent(?:re|er)s?"),
 "Automobile and EV": R(r"auto(?:mobile|makers?)?s?|vehicles?|evs?|two[- ]wheelers?|passenger vehicles?|tractors?"),
 "Pharma and Healthcare": R(r"pharma(?:ceuticals?)?|drugs?|usfda|hospitals?|healthcare|vaccines?"),
 "Infrastructure and Construction": R(r"infrastructure|infra|highways?|railways?|construction|cement|ports?|defence|capex"),
 "Real Estate": R(r"real estate|realty|housing|property|rera"),
 "Energy, Oil and Gas": R(r"crude|oil|gas|lng|opec\+?|refiner(?:y|ies)|power|renewables?|solar|coal|petrol|diesel"),
 "Gold, Silver and Commodities": R(r"gold|silver|commodit(?:y|ies)|metals?|steel|copper|alumin(?:i)?um|bullion"),
 "Rupee and Currency Movements": R(r"rupee|forex|usd ?/ ?inr|currency|dollar index|forex reserves"),
 "International Markets": R(r"wall street|dow(?: jones)?|nasdaq|s&p ?500|nikkei|hang seng|asian (?:markets|stocks|shares)|european (?:markets|stocks|shares)|global markets?"),
 "US Federal Reserve and Global Economic Events": R(r"federal reserve|fed|fomc|powell|warsh|ecb|bank of japan|imf|world bank|us (?:inflation|jobs|economy|gdp)|treasury yields?"),
 "Geopolitical Developments": R(r"war|ceasefire|sanctions?|missile|conflict|geopolitic\w*|attack on|strait of hormuz|red sea"),
 "Trade Tariffs and International Trade": R(r"tariffs?|trade (?:deal|war|deficit|pact|talks)|exports?|imports?|anti[- ]dumping|wto|fta"),
}
SECTOR_OF_CATEGORY = {"Banking and Financial Sector": "Banking", "IT and Technology": "IT", "Automobile and EV": "Automobile",
    "Pharma and Healthcare": "Pharma", "Infrastructure and Construction": "Infrastructure", "Real Estate": "Real Estate",
    "Energy, Oil and Gas": "Energy", "Gold, Silver and Commodities": "Metals"}
OFFTOPIC = R(r"cricket|ipl (?:match|auction)|bollywood|box office|movie|film|celebrit\w+|horoscope|recipe|wedding|football|tennis|web series|fashion week|lifestyle")
POLITICS = R(r"election rally|campaign trail|mla|by-?poll|party workers|assembly session")
ECONOMIC = R(r"market|econom\w+|tax|tariff|budget|rate|invest\w*|stock|share|compan\w+|bank|trade|export|import|price|industry|revenue|fiscal|rupee|oil")
RUMOUR = R(r"rumou?rs?|sources? (?:say|said)|according to sources|reportedly|may |might |could |likely to|in talks|mulls?|considering|speculat\w+|unconfirmed|buzz")
ROUTINE = R(r"trading window|declaration of nav|net asset value|loss of share certificate|duplicate share|newspaper publication|certificate under|investor meet|analysts?.{0,20}meet|copy of newspaper")

# World news that matters to Indians, sorted into topics. Used only for the general news streams.
WORLD_TOPICS = {
 "Travel and Visas": R(r"flights?|airlines?|airports?|aviation|air india|travel\w*|touris\w+|visas?|passports?|immigration|green cards?|hajj|h-?1b|students? abroad|nris?|diaspora|indians? (?:in|abroad|stranded)"),
 "Climate and Environment": R(r"climate|heat ?waves?|floods?|cyclones?|hurricanes?|typhoons?|earthquakes?|tsunami|wildfires?|monsoon|droughts?|pollution|emissions|global warming|cop ?\d+|storms?|glaciers?|sea levels?"),
 "Crisis and Conflict": R(r"wars?|ceasefire|conflict|missiles?|air ?strikes?|sanctions?|crisis|refugees?|famine|evacuat\w+|hostages?|strait of hormuz|red sea|coup|blockade"),
 "Health Outbreaks": R(r"pandemic|outbreak|virus|epidemic|bird flu|measles|cholera|dengue|who warns"),
}
WORLD_REL = R(r"india\w*|indians?|modi|pakistan|china|bangladesh|nepal|sri lanka|maldives|afghanistan|iran|israel|gaza|ukraine|russia|gulf|oil prices?|tariffs?|trade deal|" + "|".join(p.pattern[len("\\b(?:"):-len(")\\b")] for p in WORLD_TOPICS.values()))

TIPS = R(r"""(?:stocks?|shares?|picks?|ideas?|bets?) (?:to|you (?:can|should)) (?:buy|sell|add|bet on|accumulate|invest in|trade)|buy or sell|buy,? sell,? or hold|(?:should|would) you (?:buy|sell|invest|subscribe)|(?:top|best|hot) (?:\w+ ){0,2}(?:picks?|bets?|stocks? for)|stock (?:picks?|recommendations?|tips?|ideas?)|\bis an? (?:buy|sell)\b|\ban? (?:buy|sell) (?:ahead|before|on)\b|which .{0,60}\b(?:stock|share)s? (?:is|are|to) (?:a )?(?:buy|sell)|trading (?:ideas?|calls?|picks?)|technical (?:picks?|calls?)|multibaggers? (?:picks?|stocks? (?:to|for))|(?:buy|sell|accumulate|add|reduce|hold) [^;:]{2,60}[;,:] target|(?:recommends?|suggests?) (?:buying|selling|to buy|to sell|a buy)|up to \d+% upside|\d+% upside""")

def is_tip(title):
    """Articles that tell the reader what to buy or sell."""
    return bool(TIPS.search(title))

# (name, pattern, impact, base points 0-35, horizon, why, {sector: direction}, [(symbol, direction)])
EVENTS = [
 ("rate_cut", R(r"(?:repo|policy|interest) rates?.{0,30}(?:cut|reduc\w+|lower\w*)|(?:cuts?|reduces?|lowers?) .{0,20}(?:repo|policy|interest) rates?"), "Positive", 34, "Medium term",
  "Lower rates reduce borrowing costs and usually support credit demand and valuations.", {"Banking": 0, "Real Estate": 1, "Automobile": 1, "Financial Services": 1}, []),
 ("rate_hike", R(r"(?:repo|policy|interest) rates?.{0,30}(?:hike[sd]?|rais\w+|increas\w+)|(?:hikes?|raises?) .{0,20}(?:repo|policy|interest) rates?"), "Negative", 34, "Medium term",
  "Higher rates raise borrowing costs and can weigh on rate-sensitive demand.", {"Banking": 0, "Real Estate": -1, "Automobile": -1, "Financial Services": -1}, []),
 ("rate_hold", R(r"(?:repo|policy) rates? unchanged|holds? .{0,15}rates?|keeps? .{0,20}rates? unchanged"), "Neutral", 28, "Short term",
  "The stance and guidance matter for the rate path.", {"Banking": 0, "Real Estate": 0}, []),
 ("oil_up", R(r"(?:crude|oil|brent).{0,30}(?:surge[sd]?|jumps?|jumped|rises?|rose|spikes?|soars?|climbs?)"), "Negative", 26, "Short term",
  "India imports most of its crude, so higher oil can lift inflation, weaken the rupee and squeeze margins.", {"Energy": 0, "Consumer": -1},
  [("ONGC",1),("OIL",1),("IOC",-1),("BPCL",-1),("HINDPETRO",-1),("INDIGO",-1),("ASIANPAINT",-1)]),
 ("oil_down", R(r"(?:crude|oil|brent).{0,30}(?:falls?|fell|drops?|dropped|slumps?|plunge[sd]?|eases?|declines?)"), "Positive", 24, "Short term",
  "Cheaper crude eases India's import bill and input costs.", {"Energy": 0, "Consumer": 1},
  [("ONGC",-1),("OIL",-1),("IOC",1),("BPCL",1),("HINDPETRO",1),("INDIGO",1),("ASIANPAINT",1)]),
 ("rupee_weak", R(r"rupee.{0,30}(?:falls?|fell|weakens?|record low|slides?|drops?|depreciat\w+)"), "Uncertain", 24, "Short term",
  "A weaker rupee raises import costs but helps exporters' rupee revenue.", {"IT": 1, "Pharma": 1, "Energy": -1}, []),
 ("rupee_strong", R(r"rupee.{0,30}(?:rises?|rose|gains?|strengthens?|appreciat\w+)"), "Uncertain", 18, "Short term",
  "A stronger rupee lowers import costs but trims exporters' rupee revenue.", {"IT": -1, "Pharma": -1, "Energy": 1}, []),
 ("tariff", R(r"tariffs?|anti[- ]dumping|trade war|export (?:ban|curbs?)"), "Uncertain", 27, "Medium term",
  "Trade barriers change the competitiveness and costs of exposed exporters and importers.", {}, []),
 ("war", R(r"war|missile|military strikes?|strait of hormuz|sanctions?"), "Negative", 26, "Short term",
  "Conflict and sanctions can move oil, currencies and global risk appetite.", {"Energy": 0}, []),
 ("crash", R(r"(?:sensex|nifty).{0,40}(?:crash\w*|plunge[sd]?|tank[sd]?|slumps?)|market (?:crash|rout|sell-?off)"), "Negative", 34, "Intraday",
  "A sharp index move affects most portfolios.", {}, []),
 ("results", CATEGORIES["Company Results and Earnings"], None, 20, "Short term", "Results reset expectations for earnings and valuation.", {}, []),
 ("mna", CATEGORIES["Mergers and Acquisitions"], "Uncertain", 21, "Medium term", "Deal terms, price and funding decide who benefits.", {}, []),
 ("order", R(r"(?:bags?|wins?|secures?|receives?) .{0,30}(?:order|contract)"), "Positive", 17, "Short term", "New orders add to revenue visibility.", {}, []),
 ("payout", R(r"dividend|buyback|bonus (?:issue|shares?)|stock split"), "Positive", 14, "Short term", "Corporate actions affect shareholder returns and record-date holdings.", {}, []),
 ("regulatory_action", R(r"penalt(?:y|ies)|fined?|ban(?:s|ned)|probe|raid|fraud|default|downgrade[sd]?|show[- ]cause|insolvency"), "Negative", 22, "Medium term",
  "Regulatory or credit trouble can hurt earnings, funding and confidence.", {}, []),
 ("approval", R(r"usfda approval|(?:receives?|gets?|wins?) .{0,20}approval"), "Positive", 17, "Medium term", "Approvals can open new revenue.", {}, []),
 ("flows", CATEGORIES["FII and DII Activity"], None, 20, "Short term", "Institutional flows influence index direction and liquidity.", {}, []),
 ("macro", CATEGORIES["Inflation and GDP"], None, 24, "Medium term", "Growth and inflation data shape RBI policy and earnings expectations.", {}, []),
 ("fed", R(r"federal reserve|fomc|the fed|fed (?:rate|chair|cuts?|hikes?|holds?)"), None, 27, "Short term", "US rates drive global liquidity, the rupee and foreign flows into India.", {"IT": 0, "Banking": 0}, []),
 ("policy", R(r"union budget|cabinet approves|gst (?:rate|council)|pli scheme|sebi (?:board|circular|proposes|bars)"), None, 23, "Medium term", "Government and regulator decisions can change sector economics.", {}, []),
]
POS = R(r"surge[sd]?|jumps?|jumped|rall(?:y|ies|ied)|gains?|gained|rises?|rose|soars?|record high|net buyers?|(?:fiis?|diis?|fpis?) (?:buy|bought)|beats?|upgrade[sd]?|profit (?:up|rises?|jumps?|grows?)|growth|approval|wins?|bags?|boost\w*|inflows?|recover\w+")
NEG = R(r"falls?|fell|drops?|dropped|slumps?|plunge[sd]?|crash\w*|declines?|misses?|downgrade[sd]?|loss(?:es)?|weak\w*|outflows?|penalty|fraud|default|probe|cuts? (?:guidance|jobs|forecast)|slows?|record low|net sellers?|(?:fiis?|diis?|fpis?) (?:sell|sold)")
LEVELS = ["Low", "Medium", "High", "Critical"]

def load_companies(path, extra=None):
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["aliases"] = r["aliases"].split(";")
    have = {r["symbol"] for r in rows}
    for sym, name in (extra or {}).items():
        if sym not in have:
            short = re.sub(r"\s+(Limited|Ltd\.?)$", "", name)
            rows.append({"symbol": sym, "name": short, "sector": "", "aliases": [short] if len(short) > 5 else []})
    return rows

class Matcher:
    """Longest alias first, so 'SBI Life' is not also read as 'SBI'. Case-sensitive on purpose."""
    def __init__(self, companies):
        self.by_symbol = {c["symbol"]: c for c in companies}
        self.alias = {}
        for c in companies:
            for a in c["aliases"]:
                self.alias[a] = c["symbol"]
                self.alias.setdefault(a.upper() if len(a) > 6 else a, c["symbol"])
        keys = sorted(self.alias, key=len, reverse=True)
        self.rx = re.compile(r"(?<![\w&])(?:%s)(?![\w&])" % "|".join(map(re.escape, keys))) if keys else None

    def find(self, text):
        if not self.rx:
            return []
        venue = lambda m: m.group(0) in ("MCX", "BSE", "NSE") and re.search(r"\b(?:on|at)\s+(?:the\s+)?$", text[:m.start()], re.I)
        return list(dict.fromkeys(self.alias[m.group(0)] for m in self.rx.finditer(text)
                                  if not venue(m) and not re.match(r"\s+(?:gold|silver|futures)\b", text[m.end():], re.I)))

def relevant(title, summary, source, named=False):
    text = f"{title} {summary}"
    if OFFTOPIC.search(title) and not re.search(r"\b(?:stock|shares?|ipo|revenue|profit)\b", text, re.I):
        return False
    if source.get("world"):                     # world news: only what touches Indians (travel, climate, crises, India links)
        return bool(WORLD_REL.search(text))
    if source.get("general"):                   # general India news: kept unless it is entertainment or sport
        return True
    if POLITICS.search(title) and not ECONOMIC.search(text):
        return False
    if source.get("exchange") or source["id"].startswith(("rbi", "sebi")):
        return "Net Asset Value" not in text and "Declaration of NAV" not in text
    return named or any(p.search(text) for p in CATEGORIES.values())

def level_for(score):
    return "Critical" if score >= 80 else "High" if score >= 62 else "Medium" if score >= 42 else "Low"

def analyse(item, matcher, source):
    """Fill categories, sectors, stocks, impact, horizon and the rule-based explanation."""
    title, summary = item["title"], item.get("summary", "")
    text = f"{title}. {summary}"
    cats = [c for c, p in CATEGORIES.items() if p.search(title)] or [c for c, p in CATEGORIES.items() if p.search(summary)][:3]
    if source.get("exchange"):
        cats = list(dict.fromkeys(cats + ["Corporate Announcements"]))
        if source["exchange"] == "res":
            cats.append("Company Results and Earnings")
    if source.get("world"):
        cats = [n for n, p in WORLD_TOPICS.items() if p.search(text)] or ["World news"]
    named = matcher.find(text)[:8]
    events = [e for e in EVENTS if e[1].search(title)] or [e for e in EVENTS if e[1].search(summary)][:1]
    events.sort(key=lambda e: -e[3])
    main = events[0] if events else None
    pos, neg = len(POS.findall(title)), len(NEG.findall(title))
    lexical = "Positive" if pos and not neg else "Negative" if neg and not pos else "Uncertain" if pos and neg else "Neutral"
    impact = main[2] if main and main[2] else lexical
    rumour = bool(RUMOUR.search(title + " "))
    if rumour and source.get("kind") != "official":
        impact = "Uncertain"
    sectors, stocks = [], []
    for s in [SECTOR_OF_CATEGORY[c] for c in cats if c in SECTOR_OF_CATEGORY] + [matcher.by_symbol[x]["sector"] for x in named] + (list(main[6]) if main else []):
        if s and s not in sectors:
            sectors.append(s)
    for sym in named:
        stocks.append({"symbol": sym, "name": matcher.by_symbol[sym]["name"], "basis": "named",
                       "why": "Named in the story, so the development concerns it directly."})
    for sym, d in (main[7] if main else []):
        if sym in matcher.by_symbol and sym not in named:
            stocks.append({"symbol": sym, "name": matcher.by_symbol[sym]["name"], "basis": "exposure",
                           "why": ("Possible benefit" if d > 0 else "Possible pressure") + " from its business exposure; not named in the story."})
    observed = re.search(r"(?:shares?|stock)\b.{0,40}?\b(?:surge[sd]?|jumps?|jumped|falls?|fell|drops?|rises?|rose|gains?|slumps?|plunge[sd]?|rall\w+)\b.{0,20}?\d+(?:\.\d+)?\s?%", title, re.I)
    item.update(
        general=bool(source.get("general")), world=bool(source.get("world")),
        categories=cats[:6] or (["General news"] if source.get("general") else ["Indian Stock Market"]), sectors=sectors[:8], stocks=stocks[:10], impact=impact,
        horizon=main[4] if main else "Short term",
        event_points=main[3] if main else 8, rumour=rumour,
        routine=bool(ROUTINE.search(text)),
        what=summary or title,
        why=main[5] if main else "Relevant to the market; no strong pattern matched, so weigh it on the source text.",
        sector_views={s: ("may benefit" if d > 0 else "may face pressure" if d < 0 else "watch") for s, d in (main[6].items() if main else [])},
        observed=("Price move as reported by the source: " + observed.group(0)) if observed else "",
        analysis_by="rules",
    )
    return item

def score(item, sources_by_id, now):
    """0-100 relevance (NOT a forecast of price direction)."""
    srcs = item["sources"]
    impact = min(item["event_points"], 35)
    amounts = re.search(r"(?:₹|rs\.?\s?|\$)\s?[\d,.]+\s?(?:lakh crore|crore|billion|bn|trillion)|\b\d+ ?(?:bps|basis points)", item["title"] + " " + item.get("summary", ""), re.I)
    financial = 15 if amounts else 8 if re.search(r"\d+(?:\.\d+)?\s?%", item["title"]) else 3
    breadth = min(10, 2 * len(item["sectors"]) + len(item["stocks"]) // 2 + (6 if {"Nifty 50", "Sensex", "RBI and Interest Rate Decisions"} & set(item["categories"]) else 0))
    credibility = min(15, max(sources_by_id.get(s["id"], {}).get("credibility", 8) for s in srcs) + min(3, item["publishers"] - 1))
    age = (now - item["_when"]).total_seconds() / 3600
    recency = 15 if age < 2 else 12 if age < 6 else 9 if age < 12 else 6 if age < 24 else 3 if age < 48 else 0
    india = 10 if re.search(r"\b(?:india\w*|rbi|sebi|nse|bse|sensex|nifty|rupee)\b", item["title"], re.I) or any(s["basis"] == "named" for s in item["stocks"]) else \
            4 if sources_by_id.get(srcs[0]["id"], {}).get("region") == "global" else 7
    total = impact + financial + breadth + credibility + recency + india
    if item["routine"]:
        total = min(total, 25)
    if item["rumour"]:
        total -= 8
    total = max(0, min(100, int(total)))
    item["score"] = total
    item["breakdown"] = {"market impact": impact, "financial significance": financial, "breadth": breadth,
                         "source credibility": credibility, "recency": recency, "India relevance": india}
    item["level"] = level_for(total)
    official = any(s["official"] for s in srcs)
    item["status"] = "official" if official else "unverified" if item["rumour"] else "multi-source" if item["publishers"] > 1 else "reported"
    item["confidence"] = "High" if official and not item["rumour"] else "Low" if item["rumour"] or not item["categories"] else "Medium" if item["publishers"] > 1 or credibility >= 12 else "Low"
