"""Prices from official/permitted sources only. Anything not obtained stays absent ("unavailable").
FRED (free key): US indices, Nikkei, Brent, USD/INR - daily, delayed.
NSE_EOD=1 (opt-in, read NSE's terms first): end-of-day index, Nifty 50 movers, bulk/block deals."""
import csv, io, json, os
from datetime import datetime, timedelta
from . import fetch
from .parse import IST

FRED = {"SP500": "S&P 500", "DJIA": "Dow Jones", "NASDAQCOM": "Nasdaq", "NIKKEI225": "Nikkei 225",
        "DCOILBRENTEU": "Crude Oil (Brent)", "DEXINUS": "USD/INR"}
NSE = "https://nsearchives.nseindia.com/"

def fred(key, failures):
    out = {}
    for sid, label in FRED.items():
        try:
            url = f"https://api.stlouisfed.org/fred/series/observations?series_id={sid}&api_key={key}&file_type=json&sort_order=desc&limit=10"
            obs = [o for o in json.loads(fetch.get(url, check_robots=False))["observations"] if o["value"] != "."]
            v, prev = float(obs[0]["value"]), float(obs[1]["value"])
            out[label] = {"value": v, "change_pct": round((v - prev) / prev * 100, 2), "as_of": obs[0]["date"],
                          "delay": "daily, delayed", "source": "FRED (St. Louis Fed)", "url": f"https://fred.stlouisfed.org/series/{sid}"}
        except Exception as e:                      # never echo the URL: it holds the key
            failures.append({"id": "fred-" + sid, "name": "FRED " + label, "error": type(e).__name__})
    return out

def _rows(url):
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
            for r in csv.DictReader(io.StringIO(fetch.get(url).decode("utf-8-sig", "replace")))]

def nse_eod(failures, today=None):
    today = today or datetime.now(IST).date()
    q, extra = {}, {}
    wanted = {"Nifty 50": "Nifty 50", "Nifty Bank": "Bank Nifty", "India VIX": "India VIX"}
    sectors = ["Nifty IT", "Nifty Auto", "Nifty Pharma", "Nifty Metal", "Nifty Realty", "Nifty FMCG", "Nifty Energy",
               "Nifty PSU Bank", "Nifty Private Bank", "Nifty Media", "Nifty Infrastructure", "Nifty Financial Services"]
    day = None
    for back in range(0, 7):                                       # latest published trading day
        d = today - timedelta(days=back)
        if d.weekday() > 4:
            continue
        try:
            rows = _rows(NSE + f"content/indices/ind_close_all_{d:%d%m%Y}.csv")
        except Exception as e:
            last = type(e).__name__
            continue
        day = d
        for r in rows:
            name = r.get("Index Name", "")
            match = next((w for w in wanted if w.lower() == name.lower()), None)
            sec = next((s for s in sectors if s.lower() == name.lower()), None)
            try:
                val, pct = float(r["Closing Index Value"]), float(r["Change(%)"])
            except (KeyError, ValueError):
                continue
            rec = {"value": val, "change_pct": pct, "as_of": d.isoformat(), "delay": "end of day",
                   "source": "NSE index close file", "url": "https://www.nseindia.com/all-reports"}
            if match:
                q[wanted[match]] = rec
            if sec:
                extra.setdefault("sectors", []).append({"name": sec, "change_pct": pct, "as_of": d.isoformat()})
        break
    if not day:
        failures.append({"id": "nse-eod", "name": "NSE end-of-day index file", "error": last})
        return q, extra
    try:
        n50 = {r["Symbol"] for r in _rows(NSE + "content/indices/ind_nifty50list.csv")}
        moves = []
        for r in _rows(NSE + f"products/content/sec_bhavdata_full_{day:%d%m%Y}.csv"):
            if r.get("SERIES") == "EQ":
                try:
                    c, p = float(r["CLOSE_PRICE"]), float(r["PREV_CLOSE"])
                    moves.append({"symbol": r["SYMBOL"], "close": c, "change_pct": round((c - p) / p * 100, 2)})
                except (KeyError, ValueError, ZeroDivisionError):
                    pass
        extra["moves"] = {m["symbol"]: m for m in moves}
        top = sorted((m for m in moves if m["symbol"] in n50), key=lambda m: m["change_pct"])
        extra["gainers"], extra["losers"] = [m for m in top[::-1][:5] if m["change_pct"] > 0], [m for m in top[:5] if m["change_pct"] < 0]
        extra["as_of"] = day.isoformat()
    except Exception as e:
        failures.append({"id": "nse-bhav", "name": "NSE bhavcopy", "error": type(e).__name__})
    deals = []
    for kind in ("bulk", "block"):
        try:
            for r in _rows(NSE + f"content/equities/{kind}.csv"):
                if r.get("Symbol"):
                    deals.append({"type": kind, "date": r.get("Date"), "symbol": r["Symbol"], "client": r.get("Client Name"),
                                  "side": r.get("Buy/Sell") or r.get("Buy / Sell"), "qty": r.get("Quantity Traded"),
                                  "price": r.get("Trade Price / Wght. Avg. Price")})
        except Exception as e:
            failures.append({"id": "nse-" + kind, "name": f"NSE {kind} deals", "error": type(e).__name__})
    extra["deals"] = deals
    return q, extra

INDUSTRY = {"Information Technology": "IT", "Automobile and Auto Components": "Automobile", "Healthcare": "Pharma",
            "Oil Gas & Consumable Fuels": "Energy", "Power": "Energy", "Construction": "Infrastructure", "Construction Materials": "Infrastructure",
            "Capital Goods": "Infrastructure", "Realty": "Real Estate", "Metals & Mining": "Metals", "Fast Moving Consumer Goods": "Consumer",
            "Consumer Durables": "Consumer", "Consumer Services": "Consumer", "Telecommunication": "Telecom", "Financial Services": "Financial Services"}

def industries(failures):
    """symbol -> sector for the Nifty 500, from NSE's constituent file."""
    try:
        out = {}
        for r in _rows(NSE + "content/indices/ind_nifty500list.csv"):
            industry = r.get("Industry", "")
            sector = INDUSTRY.get(industry, industry)
            if sector == "Financial Services" and "Bank" in r.get("Company Name", ""):
                sector = "Banking"
            out[r["Symbol"]] = sector
        return out
    except Exception as e:
        failures.append({"id": "nse-500", "name": "NSE Nifty 500 list", "error": type(e).__name__})
        return {}

def company_master(cache, failures):
    try:
        return {r["SYMBOL"]: r["NAME OF COMPANY"] for r in _rows(NSE + "content/equities/EQUITY_L.csv")}
    except Exception as e:
        failures.append({"id": "nse-master", "name": "NSE company list", "error": type(e).__name__})
        return {}
