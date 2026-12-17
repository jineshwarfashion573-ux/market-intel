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

class KahaniTest(unittest.TestCase):
    def setUp(self):
        from collector import kahani
        self.k = kahani
        self.now = run.datetime(2026, 12, 17, 2, 0, tzinfo=run.timezone.utc)      # 07:30 IST
        self.items = [{"id": f"s{n}", "title": f"Story {n}", "summary": "", "url": f"https://x.example/{n}", "score": 80,
                       "published": None, "routine": False, "_when": self.now, "stocks": [{"symbol": "TCS", "basis": "named"}],
                       "sources": [{"id": "et", "name": "ET"}]} for n in range(5)]

    def story(self, sid, **kw):
        return {"id": sid, "title": "T", "scenes": [{"text": "a"}] * 3,
                "quiz": {"q": "?", "options": ["a", "b", "c"], "answer": 1}, **kw}

    def test_validate(self):
        by_id = {i["id"]: i for i in self.items}
        bad_quiz = self.story("s1", quiz={"q": "?", "options": ["a", "b", "c"], "answer": 7})
        out = self.k.validate({"stories": [self.story("s0", url="https://evil.example"), self.story("invented"), bad_quiz, "junk"]}, by_id)
        self.assertEqual([s["id"] for s in out], ["s0"])
        self.assertEqual(out[0]["url"], "https://x.example/0")
        self.assertEqual(out[0]["symbols"], ["TCS"])

    def test_reads_messy_reply(self):
        def reply(t):
            return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": t}]}}]}
        self.assertEqual(self.k.parse_reply(reply('```json\n{"a":"line\nbreak"}\n``` done }')), {"a": "line\nbreak"})
        with self.assertRaises(self.k.BadReply):
            self.k.parse_reply(reply('{"a":'))

    def test_voice_records_once_and_survives_outage(self):
        from unittest import mock
        from collector import voice
        def fake(text, path): path.write_bytes(b"x" * 2000)
        with tempfile.TemporaryDirectory() as d:
            self.k.save(Path(d, "2026-12-17.json"), [{"id": "s0", "scenes": [{"text": "a", "say": "क"}] * 1}])
            self.k.save(Path(d, "index.json"), ["2026-12-17"])
            with mock.patch.object(voice, "synthesize", side_effect=OSError("down")):
                self.assertIn("waiting", voice.record(d))
            with mock.patch.object(voice, "synthesize", side_effect=fake) as tts:
                self.assertEqual(voice.record(d), "1 scenes recorded")
                self.assertEqual(voice.record(d), "1 scenes recorded")
                self.assertEqual(tts.call_count, 1)
            scene = self.k.load(Path(d, "2026-12-17.json"), [])[0]["scenes"][0]
            self.assertEqual(scene["audio"], "kahani/audio/2026-12-17/s0-0-v2.mp3")

    def test_voice_moods(self):
        from collector.voice import segments
        self.assertEqual(segments("[fun] arre [fun] beta! [sad] market gira. [weird] theek"),
                         [("fun", "arre beta!"), ("sad", "market gira."), ("calm", "theek")])
        self.assertEqual(segments("no tags"), [("calm", "no tags")])

    def test_writes_once_a_day(self):
        from unittest import mock
        reply = {"stories": [self.story(f"s{n}") for n in range(5)]}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test"}), \
             mock.patch.object(self.k, "call", return_value=reply) as call:
            self.assertIn("5 stories", self.k.write_stories(Path(d), self.items, self.now))
            self.assertIn("ready", self.k.write_stories(Path(d), self.items, self.now))
            self.assertEqual(call.call_count, 1)
            self.assertEqual(json.loads(Path(d, "index.json").read_text()), ["2026-12-17"])

    def test_off_without_key_and_stops_retrying(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
                self.assertIn("off", self.k.write_stories(Path(d), self.items, self.now))
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test"}), \
                 mock.patch.object(self.k, "call", side_effect=OSError("boom")) as call:
                for _ in range(10):
                    self.k.write_stories(Path(d), self.items, self.now)
                self.assertEqual(call.call_count, self.k.MAX_TRIES * len(self.k.MODELS))

if __name__ == "__main__":
    unittest.main()
