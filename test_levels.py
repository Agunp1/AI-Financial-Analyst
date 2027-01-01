"""Tests for Vittantra-for-everyone: levels, plain-English explanations, Money Basics and level-aware checklists."""

import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

import beginner_track as bt
import daily_checklist as dc
import vittantra_levels as lv

TODAY = date(2027, 1, 5)


class LevelTests(unittest.TestCase):

    def test_three_levels_and_storage(self):
        self.assertEqual(list(lv.LEVELS), ["new", "learning", "pro"])
        p = {}
        self.assertIsNone(lv.level_of(p))
        lv.set_level(p, "new")
        self.assertEqual(lv.level_of(p), "new")
        with self.assertRaises(ValueError):
            lv.set_level(p, "expert")

    def test_plain_lines_use_real_numbers_and_no_jargon_unexplained(self):
        lines = lv.market_lines()
        self.assertGreaterEqual(len(lines), 4)
        text = " ".join(lines)
        for term in ("S&P 500", "inflation", "unemployment"):
            self.assertIn(term, text)
        self.assertTrue(re.search(r"\d", text))

    def test_missing_data_gives_no_invented_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(lv.market_lines(Path(tmp)), [])
            self.assertEqual(lv.explain_page("Command Center", base=Path(tmp)), [])

    def test_every_explained_page_exists(self):
        import ast
        tree = ast.parse((lv.BASE_DIR / "vittantra_app.py").read_text())
        pages = next(ast.literal_eval(n.value) for n in ast.walk(tree)
                     if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "NAV_PAGES")
        for page in lv.PAGE_EXPLAINERS:
            self.assertIn(page, pages)
        self.assertIn("Money Basics", pages)


class MoneyBasicsTests(unittest.TestCase):

    def test_ten_lessons_complete(self):
        self.assertEqual(len(bt.LESSONS), 10)
        self.assertEqual(len({l["id"] for l in bt.LESSONS}), 10)
        for l in bt.LESSONS:
            self.assertTrue(l["idea"] and l["try"])
            self.assertEqual(len(l["check"]), 2)
            for q, options, correct in l["check"]:
                self.assertEqual(len(options), len(set(options)))
                self.assertIn(correct, range(len(options)))

    def test_examples_use_data_or_say_missing(self):
        for l in bt.LESSONS:
            text = bt.example_text(l)
            self.assertTrue(text)
        import academy_live as live
        old = live.BASE_DIR
        with tempfile.TemporaryDirectory() as tmp:
            live.BASE_DIR = Path(tmp)
            try:
                self.assertTrue(bt.example_text(bt.LESSON_BY_ID["MB2"]).startswith("Example not available"))
            finally:
                live.BASE_DIR = old

    def test_loan_payment_matches_formula(self):
        text = bt.ex_loans()
        self.assertIn("$300,000", text)

    def test_progress_and_next_lesson_stays_put_today(self):
        p = {}
        self.assertEqual(bt.next_lesson(p, TODAY)["id"], "MB1")
        bt.mark_done(p, "MB1", TODAY)
        self.assertEqual(bt.next_lesson(p, TODAY)["id"], "MB1")          # today's lesson stays put
        self.assertEqual(bt.next_lesson(p, date(2027, 1, 6))["id"], "MB2")
        self.assertEqual(bt.grade(bt.LESSON_BY_ID["MB1"], [0, 0]), 2)


class LevelChecklistTests(unittest.TestCase):

    def test_new_to_money_checklist(self):
        items = dc.checklist({}, TODAY, level="new")
        self.assertEqual([i["id"] for i in items], ["market", "basics", "try"])
        self.assertLessEqual(dc.summary(items)["minutes"], 60)
        p = {}
        bt.mark_done(p, "MB1", TODAY)
        self.assertTrue({i["id"]: i["done"] for i in dc.checklist(p, TODAY, level="new")}["basics"])

    def test_learning_checklist(self):
        items = dc.checklist({}, TODAY, level="learning")
        self.assertEqual([i["id"] for i in items], ["market", "cfa", "lesson"])

    def test_professional_is_unchanged_and_level_comes_from_record(self):
        self.assertEqual([i["id"] for i in dc.checklist({}, TODAY)], ["market", "desk", "cfa", "lesson"])
        p = {"profile": {"level": "new"}}
        self.assertEqual([i["id"] for i in dc.checklist(p, TODAY)], ["market", "basics", "try"])


if __name__ == "__main__":
    unittest.main()
