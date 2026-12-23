import json, os, tempfile, unittest
from pathlib import Path
from datetime import date
from unittest import mock
import urllib.robotparser
from collector import ai, fetch, parse, quotes, rules, run
from tests import sample_feeds

class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, folder = sample_feeds.serve()
        cls.saved = dict(os.environ)
        for k in ("FRED_API_KEY", "NSE_EOD", "LLM_BASE_URL", "NTFY_TOPIC"):
            os.environ.pop(k, None)
        os.environ.update(SOURCES=str(folder / "sources.json"), no_proxy="127.0.0.1", NO_PROXY="127.0.0.1")
        cls.data, cls.cache = Path(tempfile.mkdtemp()), tempfile.mkdtemp()
        cls.status = run.run(cls.data, cls.cache)
        cls.items = json.loads((cls.data / "latest.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()
        os.environ.clear(); os.environ.update(cls.saved)

    def find(self, word):
        got = [i for i in self.items if word in i["title"]]
        self.assertEqual(len(got), 1, f"{word}: {[i['title'] for i in self.items]}")
        return got[0]

    def test_failed_sources_recorded(self):
        self.assertEqual({f["id"] for f in self.status["failed"]}, {"broken", "gone"})
        self.assertTrue(self.status["last_success"])

    def test_noise_removed(self):
        for word in ("Bollywood", "Month-old", "NAV", "Sample Fund"):
            self.assertFalse([i for i in self.items if word in i["title"]], word)

    def test_duplicates_merged(self):
        i = self.find("repo rate")
        self.assertEqual((i["publishers"], len(i["sources"]), i["impact"], i["status"]), (2, 2, "Positive", "multi-source"))

    def test_conflict_flagged(self):
        self.assertIn("Reports give different percentage figures", self.find("Crude oil")["flags"])

    def test_rumour_is_uncertain(self):
        i = self.find("Reliance")
        self.assertEqual((i["status"], i["impact"], i["confidence"]), ("unverified", "Uncertain", "Low"))
        self.assertEqual(i["stocks"][0]["symbol"], "RELIANCE")

    def test_company_and_observed_move(self):
        i = self.find("Infosys")
        self.assertEqual(i["stocks"][0]["symbol"], "INFY")
        self.assertIn("4%", i["observed"])

    def test_official_formats(self):
        nse = self.find("Bagging of order")
        self.assertEqual(nse["status"], "official")
        self.assertTrue(nse["published"])
        self.assertEqual(self.find("SEBI circular")["url"], "https://www.sebi.gov.in/sample.html")

    def test_second_run_adds_nothing(self):
        before = len(self.items)
        s = run.run(self.data, self.cache)
        after = json.loads((self.data / "latest.json").read_text())
        self.assertEqual((s["new_items"], len(after)), (0, before))
        self.assertEqual(max(len(i["sources"]) for i in after), 2)

class Units(unittest.TestCase):
    def test_longest_company_alias_wins(self):
        m = rules.Matcher(rules.load_companies(run.ROOT / "config" / "companies.csv"))
        self.assertEqual(m.find("SBI Life and SBI report"), ["SBILIFE", "SBIN"])

    def test_nse_end_of_day_files(self):
        def fake(url):
            if "ind_close_all" in url:
                if "15122026" not in url:
                    raise OSError
                return [{"Index Name": "Nifty 50", "Closing Index Value": "100.5", "Change(%)": "-1.2"}, {"Index Name": "Nifty IT", "Closing Index Value": "50", "Change(%)": "2"}]
            if "nifty50list" in url:
                return [{"Symbol": "INFY"}, {"Symbol": "TCS"}]
            if "bhavdata" in url:
                return [{"SYMBOL": s, "SERIES": "EQ", "CLOSE_PRICE": c, "PREV_CLOSE": "100"} for s, c in (("INFY", "103"), ("TCS", "98"))]
            return []
        with mock.patch.object(quotes, "_rows", fake):
            fails = []
            q, x = quotes.nse_eod(fails, date(2026, 12, 16))
        self.assertEqual((q["Nifty 50"]["value"], q["Nifty 50"]["as_of"], fails), (100.5, "2026-12-15", []))
        self.assertEqual((x["gainers"][0]["symbol"], x["losers"][0]["symbol"], x["sectors"][0]["name"]), ("INFY", "TCS", "Nifty IT"))

    def test_nifty500_sectors(self):
        rows = [{"Symbol": "X", "Company Name": "X Bank Ltd.", "Industry": "Financial Services"}, {"Symbol": "Y", "Company Name": "Y Ltd.", "Industry": "Realty"}]
        with mock.patch.object(quotes, "_rows", lambda url: rows):
            self.assertEqual(quotes.industries([]), {"X": "Banking", "Y": "Real Estate"})

    def test_dates(self):
        for s in ("16-Dec-2026 09:40:05", "16-Dec-2026 11:59", "15 Dec, 2026 +0530", "Wed, 16 Dec 2026 10:00:00 +0530", "20261216T043000Z", "2026-12-16T10:00:00+05:30"):
            self.assertIsNotNone(parse.parse_date(s), s)
        self.assertIsNone(parse.parse_date("soon"))

    def test_unescaped_ampersand(self):
        e = parse.parse_feed(b"<rss><channel><item><title>Wire & cable &amp; pipes</title><link>https://x.example/a</link></item></channel></rss>")
        self.assertEqual(e[0]["title"], "Wire & cable & pipes")

    def test_robots_encoded_slash(self):
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(fetch.robots_lines(b"User-agent: *\nDisallow: /*%2F\nDisallow: /private/\n"))
        self.assertTrue(rp.can_fetch("x", "https://x.example/feeds/market.xml"))
        self.assertFalse(rp.can_fetch("x", "https://x.example/private/a"))

    def test_filings_from_different_companies_not_merged(self):
        src = {"id": "nse-ann", "name": "NSE Announcements", "kind": "official", "credibility": 15, "exchange": "ann"}
        now = run.datetime.now(run.timezone.utc)
        e = lambda c: {"title": c, "url": "", "summary": "informed |SUBJECT: Acquisition (including agreement to acquire)-XBRL", "published": now}
        m = rules.Matcher(rules.load_companies(run.ROOT / "config" / "companies.csv"))
        items, _ = run.build([(src, [e("Alpha Chemical Industries Limited"), e("Beta Chemical Industries Limited")], None)], [], m, {}, now)
        self.assertEqual(len(items), 2)

    def test_exchange_as_venue_is_not_a_company(self):
        m = rules.Matcher(rules.load_companies(run.ROOT / "config" / "companies.csv"))
        self.assertEqual(m.find("Gold, silver fall up to 2% on MCX"), [])
        self.assertEqual(m.find("MCX shares jump 5%"), ["MCX"])
        self.assertEqual(m.find("LIC Housing Finance loan probe"), ["LICHSGFIN"])

    def test_feed_images(self):
        def img(body):
            return parse.parse_feed(('<rss xmlns:media="m"><channel><item><title>T</title>' + body + '</item></channel></rss>').encode())[0]["image"]
        self.assertEqual(img('<media:content url="https://i.example/a" medium="image"/>'), "https://i.example/a")
        self.assertEqual(img('<enclosure url="https://i.example/b.jpg" type="image/jpeg"/>'), "https://i.example/b.jpg")
        self.assertEqual(img('<description>&lt;img src="https://i.example/c.png"&gt; text</description>'), "https://i.example/c.png")
        self.assertEqual(img('<enclosure url="https://i.example/d.mp3" type="audio/mpeg"/>'), "")
        self.assertEqual(img('<media:thumbnail url="javascript:alert(1)"/>'), "")

    def test_entity_bomb_refused(self):
        with self.assertRaises(ValueError):
            parse.parse_feed(b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "y">]><rss/>')

    def test_ai_cannot_add_numbers_or_stocks(self):
        good = {"headline": "H", "what": "Rate cut by 25", "why": "Cheaper loans", "impact": "Positive", "horizon": "Short term", "stocks": [{"symbol": "FAKE", "why": "x"}]}
        self.assertEqual(ai.validate(dict(good), "cuts 25 bps", {"SBIN"})["stocks"], [])
        self.assertIsNone(ai.validate(dict(good, what="Profit up 40%"), "cuts 25 bps", set()))

    def test_ai_outage_falls_back(self):
        os.environ.update(LLM_BASE_URL="http://127.0.0.1:9", LLM_MODEL="x", no_proxy="127.0.0.1")
        try:
            items = [{"analysis_by": "rules", "score": 90, "title": "t", "sources": [{}], "stocks": []} for _ in range(5)]
            self.assertIn("unavailable", ai.enrich(items, None))
        finally:
            del os.environ["LLM_BASE_URL"], os.environ["LLM_MODEL"]

class BriefTest(unittest.TestCase):
    def item(self, title="Infosys wins deal, brokerage sees target of 1800"):
        from datetime import datetime, timezone
        return {"id": "a1", "title": title, "summary": "Brokerage X expects growth from a $2 billion contract.",
                "sources": [{"id": "et", "title": title}], "stocks": [{"symbol": "INFY", "basis": "named"}],
                "_when": datetime.now(timezone.utc), "score": 50}

    def test_tip_articles_are_recognised(self):
        from collector.rules import is_tip
        for t in ["5 stocks to buy today", "Buy or sell: Sumeet Bagadia picks three", "Should you buy Zomato after results?",
                  "Buy Tata Motors; target of Rs 900: Motilal Oswal", "Top stock picks for 2027", "RVNL, IRFC, Jupiter Wagons: Which railway stock is a buy ahead of Budget 2027?", "This PSU stock has 35% upside"]:
            self.assertTrue(is_tip(t), t)
        for t in ["RBI keeps repo rate unchanged", "Infosys Q3 profit rises 8%", "FIIs sell shares worth Rs 3,000 crore",
                  "Reliance to buy 40% stake in solar firm", "Sensex falls 600 points as crude jumps", "Tata Motors to sell stake in arm"]:
            self.assertFalse(is_tip(t), t)

    def test_invented_numbers_are_dropped(self):
        from datetime import datetime, timezone
        from collector import brief
        it = self.item()
        now = datetime.now(timezone.utc)
        out = brief.validate({"stories": [{"id": "a1", "why": "A $2 billion contract.", "basis": "They expect 45% growth.",
                              "target": 1800, "target_by": "X", "say": "इनफ़ोसिस को डील मिली।"}, {"id": "nope"}]}, {"a1": it}, now)
        self.assertEqual(list(out), ["a1"])
        self.assertEqual(out["a1"]["why"], "A $2 billion contract.")
        self.assertEqual(out["a1"]["basis"], "")
        self.assertEqual(out["a1"]["target"], 1800)
        out = brief.validate({"stories": [{"id": "a1", "target": 2500}]}, {"a1": it}, now)
        self.assertNotIn("target", out["a1"])

    def test_update_survives_outages(self):
        import os
        from datetime import datetime, timezone
        from unittest import mock
        from collector import brief
        now = datetime.now(timezone.utc)
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test"}):
            with mock.patch.object(brief, "call", side_effect=OSError), mock.patch.object(brief, "price", side_effect=OSError), \
                 mock.patch("collector.survey.index", side_effect=OSError):
                self.assertIn("0 of 1 prices", brief.update(d, [self.item()], now))
            reply = {"stories": [{"id": "a1", "why": "A contract.", "say": "डील मिली।"}]}
            def fake(text, path): path.write_bytes(b"x" * 2000)
            with mock.patch.object(brief, "call", return_value=reply), mock.patch.object(brief, "price", return_value={"price": 1500}), \
                 mock.patch.object(brief.voice, "synthesize", side_effect=fake), mock.patch("collector.survey.index", side_effect=OSError):
                self.assertIn("1 of 1 voice clips", brief.update(d, [self.item()], now))
            self.assertEqual(brief.load(Path(d, "brief.json"), {})["a1"]["audio"], "audio/a1.mp3")
            self.assertEqual(brief.load(Path(d, "radar.json"), {})["stocks"]["INFY"]["price"], 1500)

    def test_focus_and_movers(self):
        from datetime import datetime, timezone
        from collector import focus
        now = datetime.now(timezone.utc)
        def story(i, impact="Positive", score=60, **kw):
            it = dict(self.item(), id=i, impact=impact, score=score, routine=False, rumour=False, status="reported", publishers=2,
                      collected=now.isoformat(), published=now.isoformat(), url="https://x.test/a")
            it["sources"] = [{"id": "et", "name": "ET", "official": False, "title": "t"}]
            return dict(it, **kw)
        stocks = {"INFY": {"price": 1500.0, "day": 2.5, "at": now.isoformat()}, "TCS": {"price": 3000.0, "day": -3.1, "at": now.isoformat()}}
        names = {"INFY": "Infosys", "TCS": "TCS"}
        m = focus.movers(stocks, names, now)
        self.assertEqual([r["symbol"] for r in m["gainers"]], ["INFY"])
        self.assertEqual([r["symbol"] for r in m["losers"]], ["TCS"])
        many = story("m", stocks=[{"symbol": x, "basis": "named"} for x in ("INFY", "TCS", "ITC")])
        picked = focus.picks([story("a"), story("b", impact="Negative"), story("c", rumour=True), many], stocks, names, {}, now)
        self.assertEqual([p["symbol"] for p in picked], ["INFY"])
        self.assertEqual([r["id"] for r in picked[0]["reasons"]], ["a"])
        self.assertTrue(focus.is_customer("Ion Exchange bags Rs 199 crore order from Adani Power", "Adani Power"))
        self.assertFalse(focus.is_customer("Adani Power bags Rs 199 crore order from NTPC", "Adani Power"))
        self.assertTrue(focus.other_company("Vedanta Aluminium announces buyback", "Vedanta"))
        self.assertFalse(focus.other_company("Bajaj Finance shares jump", "Bajaj Finance"))
        self.assertFalse(focus.other_company("Vedanta shares jump", "Vedanta"))
        out = focus.validate({"stocks": [{"symbol": "INFY", "bull": "Up 40%.", "base": "A $2 billion contract.", "bear": "", "watch": "Results."}]},
                             {"INFY": '{"news": ["a $2 billion contract"], "today_pct": 2.5}'})
        self.assertEqual(out["INFY"]["bull"], "")
        self.assertEqual(out["INFY"]["base"], "A $2 billion contract.")

    def test_survey_keeps_only_grounded_lines(self):
        from datetime import datetime, timezone
        from collector import survey
        now = datetime.now(timezone.utc)
        it = {"url": "https://x.test/1", "sources": [{"name": "ET"}]}
        known = '{"indices": [{"name": "Nifty 50", "value": 24350, "change_pct": -1.2}], "STORIES": {"1": "Crude rises 4% | oil"}}'
        out = survey.validate({"headline": "Nifty 50 fell 1.2% as crude rose 4%.", "mood": "Negative", "cues": "Crude is up 4%.",
                               "moved": [{"point": "Crude rose 4%.", "story": "1"}, {"point": "Crude rose 9%.", "story": "1"},
                                         {"point": "Oil hurts margins.", "story": "1"}, {"point": "No such story.", "story": "7"}],
                               "stocks": [], "watch": ["RBI minutes"], "remember": ["Crude up 4%", "Nifty down 1.2%", "Oil is the driver", "Crude up 99%"],
                               "say": "x"}, known, {"1": it}, {}, now)
        self.assertEqual([m["point"] for m in out["moved"]], ["Crude rose 4%.", "Oil hurts margins.", "No such story."])
        self.assertEqual(out["moved"][2]["url"], "")
        self.assertEqual(len(out["remember"]), 3)
        with self.assertRaises(survey.Unusable):
            survey.validate({"headline": "Nifty 50 fell 7%.", "moved": [], "remember": []}, known, {"1": it}, {}, now)
        self.assertTrue(survey.grounded("Nifty 50 fell about 1% to 24,350 on 3 factors in 2026", known))
        self.assertFalse(survey.grounded("Nifty 50 fell 7%", known))
        self.assertEqual(survey.edition(datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc)), "morning")   # 7:30 IST
        self.assertEqual(survey.edition(datetime(2026, 12, 23, 11, 0, tzinfo=timezone.utc)), "close")    # 16:30 IST
        self.assertIsNone(survey.edition(datetime(2026, 12, 23, 0, 30, tzinfo=timezone.utc)))            # 6:00 IST

    def test_general_india_news_is_kept_apart(self):
        from collector import rules
        gen = {"id": "ht-india", "general": True}
        mkt = {"id": "et-markets"}
        self.assertTrue(rules.relevant("Delhi High Court grants time to Jain", "", gen))
        self.assertFalse(rules.relevant("Delhi High Court grants time to Jain", "", mkt))
        self.assertFalse(rules.relevant("Bollywood star's new film earns Rs 100 crore at box office", "", gen))

    def test_world_news_only_when_it_touches_indians(self):
        from collector import rules
        w = {"id": "bbc-world", "general": True, "world": True}
        for t in ["Air India flight diverted after bird strike", "Heatwave grips Australia as floods hit Queensland", "UK immigration changes hit Indian students"]:
            self.assertTrue(rules.relevant(t, "", w), t)
        self.assertFalse(rules.relevant("Trump confirms deal to sell historic property", "", w))
        it = rules.analyse({"title": "UK immigration changes hit Indian students", "summary": "visa rules"}, rules.Matcher([]), w)
        self.assertEqual(it["categories"], ["Travel and Visas"])
        self.assertTrue(it["world"] and it["general"])

    def test_voice_moods(self):
        from collector.voice import segments
        self.assertEqual(segments("plain text"), [("calm", "plain text")])
        self.assertEqual(segments("[fun] a [sad] b"), [("fun", "a"), ("sad", "b")])


if __name__ == "__main__":
    unittest.main()
