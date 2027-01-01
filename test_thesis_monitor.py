"""Day 98 What Changed: conditions, changes since review, no invented data, saving."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

import thesis_monitor as tm


def _base(tmp: Path, rating="Overweight", upside=0.2, filing="2026-11-03", price=100.0):
    pd.DataFrame([{"ticker": "ABC", "name": "Abc Corp", "rating": rating, "price": price, "trend_vs_200d": 0.05,
                   "as_of": "2027-01-01", "strongest_pillar": "quant"}]).to_csv(tmp / "day77_current_ratings.csv",
                                                                                 index=False)
    pd.DataFrame([{"ticker": "ABC", "upside": upside, "as_of": "2027-01-01"}]).to_csv(tmp / "day78_valuation.csv",
                                                                                     index=False)
    pd.DataFrame([{"ticker": "ABC", "name": "Abc Corp", "revenue_growth": 0.08, "debt_to_equity": 1.0,
                   "latest_filing_date": filing}]).to_csv(tmp / tm.RESEARCH_METRICS, index=False)
    pd.DataFrame([{"ticker": "ABC", "fundamental_score": 62.0}]).to_csv(tmp / tm.RESEARCH_SCORES, index=False)
    pd.DataFrame([{"indicator": "CPI inflation (y/y)", "latest": 3.7, "as_of": "2026-11-01"}]).to_csv(
        tmp / "day95_us_economy.csv", index=False)
    return tmp


class ThesisMonitorTests(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.base = _base(Path(self.dir.name))

    def tearDown(self):
        self.dir.cleanup()

    def thesis(self, *conditions):
        return tm.new_thesis("ABC", "why", "sell if", list(conditions))

    def test_conditions_hold_break_and_cite_source(self):
        t = self.thesis({"metric": "upside", "op": ">=", "value": 0.0},
                        {"metric": "us_cpi", "op": "<=", "value": 3.0},
                        {"metric": "rating", "op": ">=", "value": "Neutral"})
        r = tm.evaluate(t, self.base)
        self.assertEqual([c["status"] for c in r["checks"]], ["holds", "broken", "holds"])
        self.assertEqual(r["overall"], "broken")
        self.assertTrue(r["attention"])
        tm.mark_reviewed(t, r, "Keep", "known")                  # acknowledged: still broken, no longer new
        again = tm.evaluate(t, self.base)
        self.assertEqual(again["overall"], "broken")
        self.assertFalse(again["attention"])
        self.assertEqual(r["checks"][0]["source"], "day78_valuation.csv · upside · +20.0%")
        self.assertEqual(r["name"], "Abc Corp")

    def test_missing_data_is_never_invented(self):
        r = tm.evaluate(self.thesis({"metric": "pe_ratio", "op": "<=", "value": 30.0}), self.base)
        self.assertEqual(r["checks"][0]["status"], "missing")
        self.assertEqual(r["checks"][0]["now"], "No data")
        self.assertIsNone(r["checks"][0]["value"])

    def test_near_the_line(self):
        r = tm.evaluate(self.thesis({"metric": "fundamental_score", "op": ">=", "value": 60.0}), self.base)
        self.assertEqual(r["checks"][0]["status"], "near")       # 62 is within 5 points of 60

    def test_changes_since_review(self):
        t = self.thesis({"metric": "rating", "op": ">=", "value": "Overweight"},
                        {"metric": "upside", "op": ">=", "value": 0.0})
        tm.mark_reviewed(t, tm.evaluate(t, self.base), "Keep", "fine")
        self.assertFalse(tm.evaluate(t, self.base)["attention"])
        _base(self.base, rating="Neutral", upside=0.05, filing="2026-12-20")
        r = tm.evaluate(t, self.base)
        text = " ".join(r["changes"])
        self.assertIn("now broken", text)                    # rating cut below Overweight
        self.assertIn("+20.0% → +5.0%", text)                # material upside move
        self.assertIn("New SEC filing on 2026-12-20", text)
        self.assertTrue(r["attention"])
        self.assertEqual(t["log"][0]["decision"], "Keep")

    def test_thresholds_parse_as_typed(self):
        self.assertAlmostEqual(tm.parse_threshold(tm.METRICS["upside"], "10%"), 0.10)
        self.assertAlmostEqual(tm.parse_threshold(tm.METRICS["upside"], "10"), 0.10)
        self.assertEqual(tm.parse_threshold(tm.METRICS["fundamental_score"], "50"), 50.0)
        self.assertEqual(tm.parse_threshold(tm.METRICS["rating"], "overweight"), "Overweight")
        with self.assertRaises(ValueError):
            tm.parse_threshold(tm.METRICS["rating"], "Buy")

    def test_suggestions_use_only_available_data(self):
        keys = [c["metric"] for c in tm.suggest_conditions("ABC", self.base)]
        self.assertEqual(keys, ["rating", "upside", "fundamental_score", "revenue_growth", "debt_to_equity"])
        self.assertEqual(tm.suggest_conditions("ZZZ", self.base), [])

    def test_save_keeps_portfolio_and_portfolio_save_keeps_theses(self):
        import my_portfolio as mp
        with mock.patch.object(mp, "PORTFOLIO_DIR", self.base / "portfolios"):
            mp.save("tester", [{"symbol": "SPY", "quantity": 1}])
            tm.save("tester", [self.thesis({"metric": "upside", "op": ">=", "value": 0.0})])
            mp.save("tester", [{"symbol": "SPY", "quantity": 2}])
            data = json.loads(mp.portfolio_file("tester").read_text())
            self.assertEqual(data["holdings"][0]["quantity"], 2)
            self.assertEqual(len(data["theses"]), 1)
            self.assertEqual(len(tm.load("tester")), 1)

    def test_examples_on_committed_data(self):
        theses = tm.examples()
        self.assertEqual(len(theses), 3)
        for r in tm.monitor(theses):
            for c in r["checks"]:
                self.assertTrue(c["value"] is None or " · " in c["source"])


if __name__ == "__main__":
    unittest.main()
