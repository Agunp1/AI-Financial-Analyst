"""Tests for Day 97 world markets and economies (fake sources; no network)."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import world_markets as wm
from multi_asset_universe import MarketSource

AS_OF = pd.Timestamp("2026-12-31")


def fake_history(symbols, start):
    idx = pd.bdate_range(end=AS_OF, periods=600)
    rng = np.random.default_rng(7)
    common = rng.normal(0.0003, 0.01, len(idx))
    data = {s: 100 * np.exp(np.cumsum(0.7 * common + rng.normal(0, 0.006, len(idx)))) for s in symbols}
    return pd.DataFrame(data, index=idx)


def fake_wb(indicator, code):
    years = pd.to_datetime(["2023-12-31", "2024-12-31", "2025-12-31"])
    base = {"NY.GDP.MKTP.KD.ZG": 2.0, "FP.CPI.TOTL.ZG": 3.0, "SL.UEM.TOTL.ZS": 5.0, "BN.CAB.XOKA.GD.ZS": -1.0,
            "NY.GDP.MKTP.CD": 1e12}[indicator]
    return pd.Series([base, base, base + len(code) / 10], index=years)


def fake_fred(series_id):
    return pd.Series([4.0, 4.2], index=pd.to_datetime(["2026-10-01", "2026-11-01"]))


class WorldMarketsTests(unittest.TestCase):

    def test_markets_run_and_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = wm.run_markets(AS_OF, MarketSource(history=fake_history, fred=fake_fred), Path(tmp), verbose=False)
            self.assertTrue((Path(tmp) / wm.OUT_MARKETS).exists())
            self.assertTrue((Path(tmp) / wm.OUT_HISTORY).exists())
            self.assertTrue(out["price"].notna().all())
            acwi = out.set_index("symbol").loc["ACWI"]
            self.assertAlmostEqual(acwi["beta_to_world"], 1.0, places=6)
            v = pd.read_csv(Path(tmp) / wm.OUT_VALIDATION)
            self.assertTrue(v["passed"].all())

    def test_every_region_and_usd_etf_present(self):
        m = wm.master()
        for region in ("Americas", "Europe", "Asia-Pacific", "Middle East & Africa", "Currencies"):
            self.assertIn(region, set(m["region"]))
        for etf in m["usd_etf"]:
            if etf:
                self.assertIn(etf, set(m["symbol"]))
        self.assertFalse(m["symbol"].duplicated().any())

    def test_no_data_keeps_old_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = MarketSource(history=lambda t, s: pd.DataFrame(), fred=fake_fred)
            wm.run_markets(AS_OF, empty, Path(tmp), verbose=False)
            self.assertFalse((Path(tmp) / wm.OUT_MARKETS).exists())

    def test_economies(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = wm.run_economies(fake_wb, fake_fred, Path(tmp), AS_OF, verbose=False)
            self.assertEqual(len(out), len(wm.ECONOMIES))
            self.assertTrue((Path(tmp) / wm.OUT_ECONOMIES).exists())
            us = out.set_index("code").loc["USA"]
            self.assertEqual(us["gdp_growth_year"], 2025)
            self.assertAlmostEqual(us["real_yield_10y"], 4.2 - us["inflation"])
            self.assertTrue(pd.isna(out.set_index("code").loc["CHN", "yield_10y"]))   # no free series listed

    def test_failed_source_is_blank_not_invented(self):
        def broken(indicator, code):
            raise RuntimeError("down")
        out = wm.build_economies(broken, fake_fred, AS_OF)
        self.assertTrue(out["gdp_growth"].isna().all())
        with tempfile.TemporaryDirectory() as tmp:
            wm.run_economies(broken, fake_fred, Path(tmp), AS_OF, verbose=False)
            self.assertFalse((Path(tmp) / wm.OUT_ECONOMIES).exists())


if __name__ == "__main__":
    unittest.main()
