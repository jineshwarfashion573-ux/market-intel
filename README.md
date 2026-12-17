# Indian Market Intelligence

News aggregation, rule-based market impact analysis and a mobile-first dashboard. No paid APIs,
no login, no Python packages to install (Python 3.10+).

**Status:** run against the live sources on 16 Dec 2026: all enabled direct feeds worked (about 1,000
stories). The six "via GDELT index" sources are often rate-limited and may show as failed. IMF is
switched off (its site refuses the request). Check Settings > Data health for the current state.

## A. Run on your own computer (private, recommended first)

    python serve.py            # http://localhost:8000, collects every 20 minutes
    python serve.py --lan      # also open from a phone: http://<computer-ip>:8000

On Windows just double-click `start.bat`. For phones on the same Wi-Fi, double-click `start-phones.bat`: it shows the address to type. It only collects while the computer is on. Over plain http on a
phone, install-to-Home-Screen offline mode and browser notifications do not work (use ntfy).

## B. Free hosting on GitHub (works with your computer off)

1. Create a **public** repository (free Pages and free Actions minutes need it) and upload these
   files, including the hidden `.github` folder. Branch: `main`.
2. Settings > Pages > Source: **GitHub Actions**.
3. Actions tab > "Collect and publish" > Run workflow. Your address is shown on the run.

The schedule is every 30 minutes; GitHub often starts scheduled runs late and may pause the
schedule on a quiet repository. A public site means your headlines are visible to anyone, and some
publishers limit their feeds to personal use: prefer option A if that matters. Some sites,
NSE especially, may refuse cloud servers; those show as failed, and option A usually does better.

## Stocks that could be impacted

Each story and sector page lists the companies in the affected sectors. Out of the box this covers
the major companies in `config/companies.csv`, not every listed stock. With NSE_EOD=1 it extends to
the Nifty 500. Being listed means the company is in that sector, not that its price will move.

## Optional settings (environment variables, or GitHub Variables / Secrets)

| Name | Type | What it does |
|---|---|---|
| CONTACT | variable | Your email, sent in the User-Agent (SEC asks for one) |
| FRED_API_KEY | secret | Free key from fred.stlouisfed.org: US indices, Nikkei, Brent, USD/INR (daily) |
| NSE_EOD=1 | variable | NSE end-of-day files: Nifty 50, Bank Nifty, VIX, gainers/losers, sectors, bulk/block deals, full NSE company list. NSE restricts reuse of its data: read its terms first and do not use this to republish data |
| NTFY_TOPIC | secret | Phone push: install the free ntfy app, subscribe to a long random topic name, put it here. Anyone who knows the name can read it |
| WATCHLIST | secret | e.g. `TITAN,TRENT` for push alerts. NOTIFY_KINDS, NOTIFY_MIN (55), NOTIFY_MAX (5 per run) control frequency |
| LLM_BASE_URL, LLM_MODEL, LLM_API_KEY | | Any OpenAI-compatible endpoint: Ollama (`http://localhost:11434/v1`) or a provider's free tier. Without it, or when it fails, rule-based analysis is used. LLM_MAX (12) caps calls per run |

## What is not available for free

- **Sensex, GIFT Nifty, gold, live intraday prices:** shown as unavailable. Optional TradingView
  widgets (Settings) display Sensex, gold, crude and USD/INR.
- **FII/DII figures:** only as reported in news. **BSE company filings:** only BSE notices.
- **Reuters, Bloomberg, NDTV Profit, OPEC, World Bank, US Treasury:** headlines via the free GDELT
  index; the time shown is when GDELT first saw them. No paywall is bypassed.
- **BSE-only companies** are not in the company list (keyword search still finds mentions).

## How to read the results

Impact, sectors, stocks, level and score come from keyword rules (or your AI model) and can be
wrong. "Sector exposure" stocks are not named in the story. The score measures relevance, not
the chance of a price rise. Not investment advice.

## Maintain

Sources: `config/sources.json` (set `enabled` false to drop one). Companies: `config/companies.csv`.
Scheduled events (RBI, Fed): `config/events.json`, update when new calendars are published.
History: `web/data/archive/`, one file per day, kept 365 days. Tests: `python -m unittest discover -s tests`.

## Market Kahani (daily stories)

Once a morning (after 6am IST) the collector asks Google Gemini to turn the top news into five short Hinglish stories with a quiz. It is off until a free Gemini key is added:

1. Create a key at https://aistudio.google.com/apikey
2. In this GitHub repository: Settings → Secrets and variables → Actions → New repository secret. Name `GEMINI_API_KEY`, value the key.
3. Actions → Collect and publish → Run workflow.

Settings → Data health in the app shows whether the stories were written. The model can be changed with the repository variable `GEMINI_MODEL`. The "guess the market" game uses NSE's public end-of-day index file and needs no key. Streaks and guesses are stored on each phone.
