"""Tests for the Day 94 analyst agents: evidence, honesty about missing data, no execution."""

import tempfile
import unittest
from pathlib import Path

import pandas as pd

import analyst_agents as aa


class WorldTodayTests(unittest.TestCase):

    def _write(self, tmp):
        pd.DataFrame([
            {"symbol": "ACWI", "name": "MSCI All-Country World (ETF)", "country": "World", "kind": "Benchmark",
             "return_1d": 0.004, "return_12m": 0.1, "as_of": "2026-12-31"},
            {"symbol": "^N225", "name": "Nikkei 225", "country": "Japan", "kind": "Index", "return_1d": 0.012,
             "return_12m": 0.2, "as_of": "2026-12-31"},
            {"symbol": "^FTSE", "name": "FTSE 100", "country": "United Kingdom", "kind": "Index", "return_1d": -0.006,
             "return_12m": 0.05, "as_of": "2026-12-31"},
            {"symbol": "KSA", "name": "MSCI Saudi Arabia (ETF)", "country": "Saudi Arabia", "kind": "Country ETF",
             "return_1d": -0.02, "return_12m": 0.0, "as_of": "2026-12-31"},
        ]).to_csv(Path(tmp) / "day97_world_markets.csv", index=False)

    def test_world_section_cites_every_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(tmp)
            run = aa.investment_analyst(Path(tmp))
            world = run.sections["World today"]
            self.assertIn("+0.40%", world[0].text)
            self.assertEqual(world[0].value, 0.004)
            asia = next(f for f in world if f.text.startswith("Asia-Pacific"))
            self.assertEqual(asia.value, {"^N225": 0.012})
            self.assertIn("Nikkei +1.20%", asia.text)
            best = world[-1]
            self.assertIn("Japan", best.text)
            self.assertIn("Saudi Arabia", best.text)              # stand-alone country fund counts as a market
            self.assertTrue(all(f.source == "day97_world_markets.csv" for f in world))

    def test_missing_world_data_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = aa.investment_analyst(Path(tmp))
            self.assertNotIn("World today", run.sections)
            self.assertIn("missing", [s["result"] for s in run.steps if s["action"] == "Read world markets"][0])

    def test_ordinal(self):
        self.assertEqual([aa._ordinal(v) for v in (1, 2, 3, 11, 12, 13, 21, 93)],
                         ["1st", "2nd", "3rd", "11th", "12th", "13th", "21st", "93rd"])


class AnalystAgentTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.runs = aa.morning_pack()

    def test_every_agent_delivers_with_steps(self):
        self.assertEqual(len(self.runs), len(aa.AGENTS))
        for run in self.runs:
            self.assertTrue(run.sections, run.agent)
            self.assertTrue(run.steps, run.agent)

    def test_numbers_cite_their_source(self):
        for run in self.runs:
            for f in run.findings():
                if any(ch.isdigit() for ch in f["text"]):
                    self.assertTrue(f["source"] and f["field"], f"{run.agent}: {f['text']}")
                    self.assertTrue((aa.BASE_DIR / f["source"]).exists(), f["source"])

    def test_cited_values_match_the_source(self):
        run = aa.investment_analyst()
        assets = pd.read_csv(aa.BASE_DIR / "day76c_asset_analytics.csv").set_index("symbol")
        for f in run.findings():
            if f["source"] == "day76c_asset_analytics.csv" and f["field"].endswith(".return_1d"):
                symbol = f["field"].split(".return_1d")[0]
                self.assertAlmostEqual(f["value"], float(assets.at[symbol, "return_1d"]), places=5)

    def test_human_judgment_and_limits_are_stated(self):
        for run in self.runs:
            self.assertTrue(run.judgment and run.limits, run.agent)

    def test_unknown_company_is_not_invented(self):
        run = aa.equity_research("ZZZZZQ")
        text = aa.to_markdown(run)
        self.assertIn("not in Vittantra", text)
        self.assertFalse(any(ch.isdigit() for ch in "".join(f.text for s in run.sections.values() for f in s)))

    def test_missing_data_is_reported_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for fn in (aa.portfolio_construction, aa.portfolio_manager, aa.portfolio_analyst, aa.risk_analyst):
                run = fn(Path(tmp))
                self.assertIn("Result", run.sections, fn.__name__)

    def test_validation_and_no_execution(self):
        validation = aa.validate(self.runs)
        self.assertTrue(validation["passed"].all(), validation)
        text = Path(aa.__file__).read_text().lower()
        for word in ("submit_order", "place_order", "requests.post", "broker"):
            self.assertNotIn(word, text)

    def test_agent_reviews_count_in_the_job_tracker(self):
        import job_tracker as jt
        progress = {"records": [{"time": "2026-10-20T09:00", "role": "trader", "task": "Agent review: Trader",
                                 "score": 100, "xp": 100, "answer": {}, "review": ""}]}
        rows = {r["responsibility"]: r["status"] for r in jt.responsibility_status(progress, "trader")}
        self.assertEqual(rows["Review the agent's trading plan"], "Demonstrated")


if __name__ == "__main__":
    unittest.main()
