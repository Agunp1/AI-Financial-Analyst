"""The web app reads committed data instead of downloading on page load (polish pass)."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

import multi_factor_rating as mfr


class NoDownloadInAppTests(unittest.TestCase):

    def test_app_mode_never_calls_the_downloader(self):
        def boom(tickers, start):
            raise AssertionError("downloaded in app mode")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"VITTANTRA_NO_DOWNLOAD": "1"}), \
                mock.patch.object(mfr, "PRICE_CACHE", Path(tmp) / "day77_price_history.csv"):
            self.assertFalse(mfr.downloads_allowed())
            self.assertIsNone(mfr.load_yahoo_prices(["AAPL"], fetch=boom))       # no copy → None, no download

    def test_pipeline_saves_the_copy_the_app_reads(self):
        first = pd.read_csv(mfr.RANKINGS_FILE, usecols=["date"], parse_dates=["date"])["date"].min()
        idx = pd.bdate_range(first - pd.DateOffset(months=14), periods=400)
        wide = pd.DataFrame({"AAPL": range(400), "SPY": range(400), "OTHER": range(400)}, index=idx, dtype=float)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(mfr, "PRICE_CACHE", Path(tmp) / "day77_price_history.csv"):
            mfr._save_price_cache(wide, {"AAPL", "SPY"})
            saved = pd.read_csv(mfr.PRICE_CACHE, index_col=0, parse_dates=True)
            self.assertEqual(sorted(saved.columns), ["AAPL", "SPY"])
            self.assertGreaterEqual(saved.index.min(), first - pd.DateOffset(months=13))
            with mock.patch.dict(os.environ, {"VITTANTRA_NO_DOWNLOAD": "1"}):
                long = mfr.load_yahoo_prices(["AAPL", "SPY"])
            self.assertEqual(set(long["ticker"]), {"AAPL", "SPY"})


if __name__ == "__main__":
    unittest.main()
