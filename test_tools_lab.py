"""Tests for the Day 96 Tools Lab: SQL sandbox safety, grading, exercises and the Excel workbook."""

import io
import math
import tempfile
import unittest
from pathlib import Path

import pandas as pd

import tools_lab as tl


class SqlSandboxTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.conn = tl.connect(tl.practice_tables())

    def test_every_reference_query_runs_and_solves_itself(self):
        for ex in tl.SQL_EXERCISES:
            ref = tl.sql_reference(self.conn, ex)
            self.assertGreater(len(ref), 0, ex["id"])
            self.assertTrue(tl.same_result(ref, ref, ex["ordered"]), ex["id"])

    def test_equivalent_query_passes_and_wrong_one_fails(self):
        ex = next(e for e in tl.SQL_EXERCISES if e["id"] == "SQL4")
        ref = tl.sql_reference(self.conn, ex)
        alt = tl.run_sql(self.conn, "select v.ticker, s.name, v.upside from valuation v join stocks s using (ticker) "
                                    "where s.rating='Overweight' and v.valuation_signal='Undervalued' order by 3")
        self.assertTrue(tl.same_result(alt, ref, ex["ordered"]))
        wrong = tl.run_sql(self.conn, "select ticker, name, score from stocks")
        self.assertFalse(tl.same_result(wrong, ref, ex["ordered"]))

    def test_ordered_exercise_needs_the_order(self):
        ex = next(e for e in tl.SQL_EXERCISES if e["id"] == "SQL1")
        ref = tl.sql_reference(self.conn, ex)
        self.assertFalse(tl.same_result(ref.iloc[::-1].reset_index(drop=True), ref, True))

    def test_writes_and_tricks_are_refused(self):
        for sql in ["DROP TABLE stocks", "DELETE FROM stocks", "UPDATE stocks SET score = 0",
                    "SELECT 1; DROP TABLE stocks", "PRAGMA table_info(stocks)", "ATTACH DATABASE 'x.db' AS x",
                    "CREATE TABLE t (a)", "SELECT load_extension('x')"]:
            with self.assertRaises(ValueError, msg=sql):
                tl.run_sql(self.conn, sql)
        self.assertEqual(len(tl.run_sql(self.conn, "SELECT COUNT(*) FROM stocks")), 1)

    def test_long_queries_stop_and_rows_are_capped(self):
        with self.assertRaises(ValueError):
            tl.run_sql(self.conn, "SELECT count(*) FROM companies a, companies b, companies c")
        self.assertLessEqual(len(tl.run_sql(self.conn, "SELECT * FROM companies")), tl.MAX_ROWS)


class NumericExerciseTests(unittest.TestCase):

    def test_reference_answers_are_finite_and_self_grading(self):
        for ex in tl.NUMERIC:
            ref = tl.reference(ex)
            if ex.get("text"):
                self.assertTrue(tl.grade_numeric(ex, ref.upper()), ex["id"])
                self.assertFalse(tl.grade_numeric(ex, "nonsense"), ex["id"])
            else:
                self.assertTrue(math.isfinite(ref), ex["id"])
                self.assertTrue(tl.grade_numeric(ex, f"{ref:.4f}"), ex["id"])
                self.assertFalse(tl.grade_numeric(ex, f"{ref * 1.2 + 1:.4f}"), ex["id"])
                self.assertFalse(tl.grade_numeric(ex, "abc"), ex["id"])

    def test_rounded_answers_pass(self):
        ex = tl.NUMERIC_BY_ID["PY3"]
        self.assertTrue(tl.grade_numeric(ex, f"{tl.reference(ex):.2f}%"))
        fm = tl.NUMERIC_BY_ID["FM1"]
        self.assertTrue(tl.grade_numeric(fm, f"${tl.reference(fm):,.1f}"))

    def test_finance_maths(self):
        self.assertAlmostEqual(tl._payment(300_000, 0.06, 30), 1798.65, places=2)      # textbook PMT
        self.assertAlmostEqual(tl._irr([-100, 110]), 0.10, places=6)
        interest = tl._first_year_interest(300_000, 0.06, 30)
        self.assertTrue(17_800 < interest < 18_000)
        self.assertAlmostEqual(tl._two_asset_vol(1.0, "SPY", "AGG"),
                               tl._pair("SPY", "AGG")["SPY"].std() * math.sqrt(252), places=10)

    def test_missing_data_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(tl.MissingData):
                tl.practice_prices(Path(tmp))
            self.assertEqual(tl.practice_tables(Path(tmp)), {})


class LevelTwoTests(unittest.TestCase):

    def test_level_two_exists_in_every_track(self):
        self.assertTrue(any(e.get("level") == 2 for e in tl.SQL_EXERCISES))
        for track in ("Python", "Excel", "Data"):
            self.assertTrue(any(e["track"] == track and e.get("level") == 2 for e in tl.NUMERIC), track)

    def test_textbook_values(self):
        self.assertAlmostEqual(tl.reference(tl.NUMERIC_BY_ID["XL12"]), 421.24, places=2)     # PV annuity 5y @ 6%
        self.assertEqual(tl.reference(tl.NUMERIC_BY_ID["XL13"]), 400)
        import private_markets as pm
        deal = pm.lbo(10e6, 10.0, 5.0, 0.08, 0.05, 5, 10.0)
        self.assertAlmostEqual(tl.reference(tl.NUMERIC_BY_ID["XL11"]), deal["irr"] * 100, places=8)

    def test_no_look_ahead_in_the_backtest(self):
        import pandas as pd
        s = tl.practice_prices()["SPY"].dropna()
        sig = (s.rolling(50).mean() > s.rolling(200).mean()).shift(1, fill_value=False)
        self.assertFalse(bool(sig.iloc[:200].any()))                                        # no signal before 200 days

    def test_min_variance_weight_minimises(self):
        w = tl._min_var_weight("SPY", "AGG")
        for other in (w - 0.05, w + 0.05):
            if 0 <= other <= 1:
                self.assertLess(tl._two_asset_vol(w, "SPY", "AGG"), tl._two_asset_vol(other, "SPY", "AGG") + 1e-12)

    def test_data_hunting_details_name_the_date(self):
        for i in ("DH1", "DH2", "DH5", "DH6", "PY12"):
            self.assertTrue(tl.detail(tl.NUMERIC_BY_ID[i]), i)


class WorkbookAndProgressTests(unittest.TestCase):

    def test_workbook_has_the_sheets(self):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(tl.workbook_bytes()))
        self.assertEqual(wb.sheetnames, ["Tasks", "Prices", "Stocks", "Loan", "CashFlows", "Company", "LBO", "Lease",
                                         "Inventory"])
        self.assertGreater(wb["Prices"].max_row, 200)

    def test_progress(self):
        p = {}
        tl.record(p, "SQL1", False)
        tl.record(p, "SQL1", True)
        tl.record(p, "SQL1", False)                     # a later miss keeps the solved mark
        self.assertEqual(tl.solved(p), ["SQL1"])
        self.assertEqual(p["tools_done"]["SQL1"]["attempts"], 3)
        self.assertEqual(tl.track_progress(p)["SQL"], (1, len(tl.SQL_EXERCISES)))
        self.assertEqual(len(tl.all_exercise_ids()), len(set(tl.all_exercise_ids())))


if __name__ == "__main__":
    unittest.main()
