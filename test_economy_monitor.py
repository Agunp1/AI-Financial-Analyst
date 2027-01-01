"""Tests for the Day 95 economy monitor (fake sources; no network)."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import economy_monitor as em

TODAY = pd.Timestamp("2027-01-01")


def fake_fred(series_id):
    months = pd.date_range("2015-01-01", "2026-11-01", freq="MS")
    days = pd.bdate_range("2021-01-01", "2026-12-30")
    weeks = pd.date_range("2021-01-02", "2026-12-26", freq="W-SAT")
    n = len(months)
    level = {"CPIAUCSL": 240 * 1.03 ** (np.arange(n) / 12), "PCEPILFE": 110 * 1.025 ** (np.arange(n) / 12),
             "INDPRO": 100 + np.arange(n) * 0.05, "RSAFS": 500 * 1.04 ** (np.arange(n) / 12),
             "PAYEMS": 150000 + np.arange(n) * 150, "UNRATE": np.full(n, 4.0), "FEDFUNDS": np.full(n, 3.9),
             "UMCSENT": np.full(n, 60.0), "SAHMREALTIME": np.full(n, 0.1), "RECPROUSM156N": np.full(n, 2.0)}
    if series_id in level:
        return pd.Series(level[series_id], index=months)
    if series_id == "GDPC1":
        q = pd.date_range("2015-01-01", "2026-07-01", freq="QS")
        return pd.Series(20000 * 1.005 ** np.arange(len(q)), index=q)
    if series_id in ("DGS10", "T10Y3M", "BAMLH0A0HYM2"):
        return pd.Series({"DGS10": 4.5, "T10Y3M": -0.3, "BAMLH0A0HYM2": 3.5}[series_id], index=days)
    if series_id in ("ICSA", "NFCI"):
        return pd.Series(220000.0 if series_id == "ICSA" else -0.4, index=weeks)
    if series_id == "INDIRLTLT01STM":
        return pd.Series(7.0, index=months)
    if series_id == "DEXINUS":
        return pd.Series(90.0, index=days)
    raise KeyError(series_id)


def fake_wb(code):
    years = pd.to_datetime([f"{y}-12-31" for y in range(2000, 2026)])
    return pd.Series({"NY.GDP.MKTP.KD.ZG": 6.5, "FP.CPI.TOTL.ZG": 5.0, "SL.UEM.TOTL.ZS": 4.2,
                      "BN.CAB.XOKA.GD.ZS": -1.0, "FI.RES.TOTL.CD": 6e11}[code], index=years)


def fake_mospi(endpoint, params, max_pages=40):
    year = int(params.get("year", params.get("Year", 2025)))
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]
    if endpoint.startswith("cpi"):
        if year > 2025:
            return []
        return [{"year": year, "month": m, "sector": "Combined", "group": g, "inflation": str(v)}
                for m in months for g, v in (("General", 3.0), ("Consumer Food Price", 1.0))]
    if endpoint.startswith("iip"):
        return [{"year": year, "month": "March", "type": "General", "growth_rate": "4.0"}] if year == 2026 else []
    return []


SOURCES = em.Sources(fred=fake_fred, worldbank=fake_wb, mospi=fake_mospi,
                     rbi=lambda: {"Policy Repo Rate": 6.0, "CRR": 3.0, "SLR": 18.0})


class EconomyTests(unittest.TestCase):

    def test_full_run_writes_both_countries_and_passes_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            us, india, us_sig, in_sig, validation = em.run(SOURCES, TODAY, Path(tmp), verbose=False)
            self.assertTrue(validation["passed"].all(), validation)
            for key in ("us", "us_signals", "us_history", "india", "india_signals", "india_history"):
                self.assertTrue((Path(tmp) / em.OUT[key]).exists(), key)
            self.assertTrue(us["plain"].str.len().gt(20).all())
            self.assertTrue(india["source"].notna().all())

    def test_signals_read_the_data_correctly(self):
        us, india, us_sig, in_sig, _ = em.run(SOURCES, TODAY, Path(tempfile.mkdtemp()), verbose=False)
        s = us_sig.set_index("signal")
        self.assertEqual(s.loc["Yield curve inverted (10y < 3m)", "flag"], "Warning")        # fake curve −0.3
        self.assertEqual(s.loc["Sahm rule (unemployment rise)", "flag"], "OK")
        self.assertEqual(s.loc["CPI vs the 2% goal", "flag"], "Watch")                      # 3% inflation
        i = in_sig.set_index("signal")
        self.assertEqual(i.loc["CPI vs RBI target (4%, band 2–6%)", "flag"], "OK")
        self.assertAlmostEqual(i.loc["Real repo rate (repo − CPI)", "value"], 3.0)
        self.assertIn("Dec 2025", i.loc["CPI vs RBI target (4%, band 2–6%)", "meaning"])

    def test_stale_series_are_flagged(self):
        _, india, _, _, _ = em.run(SOURCES, TODAY, Path(tempfile.mkdtemp()), verbose=False)
        row = india.set_index("indicator").loc["CPI inflation (y/y, base 2012)"]
        self.assertTrue(row["status"].startswith("Stale"))
        repo = india.set_index("indicator").loc["Policy repo rate"]
        self.assertEqual(repo["status"], "Current")

    def test_yoy_and_annualized(self):
        s = pd.Series(100 * 1.02 ** (np.arange(25) / 12), index=pd.date_range("2024-01-01", periods=25, freq="MS"))
        self.assertAlmostEqual(em.yoy(s).iloc[-1], 2.0, places=6)
        self.assertAlmostEqual(em.annualized(s).iloc[-1], 2.0, places=6)

    def test_failed_sources_write_nothing(self):
        dead = em.Sources(fred=lambda s: (_ for _ in ()).throw(OSError()), worldbank=lambda c: pd.Series(dtype=float),
                          mospi=lambda e, p, m=40: [], rbi=lambda: {})
        with tempfile.TemporaryDirectory() as tmp:
            em.run(dead, TODAY, Path(tmp), verbose=False)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_rbi_card_parser(self):
        html = '{"label":"Policy Repo Rate","value":"6.00%","langcode":"en"},{"label":"CRR","value":"3.00%"}'
        orig = em._get
        em._get = lambda url, params=None: html
        try:
            self.assertEqual(em.rbi_rates(), {"Policy Repo Rate": 6.0, "CRR": 3.0})
        finally:
            em._get = orig


if __name__ == "__main__":
    unittest.main()
