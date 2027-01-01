"""Findability: search targets, role focus and the menu."""

import re
import unittest
from pathlib import Path

import vittantra_chrome as chrome
import vittantra_search as vs

APP = Path(__file__).resolve().parent / "vittantra_app.py"
LABELS = dict(re.findall(r'"([^"]+)": "([^"]+)"',
                         re.search(r"NAV_LABELS\s*=\s*\{(.*?)\}", APP.read_text(), re.S).group(1)))
PAGES = [p for _, ps in chrome.NAV_GROUPS for p in ps]


class SearchTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.targets = vs.TOPICS + vs.page_targets(LABELS) + vs.company_targets()

    def test_every_target_points_at_a_real_page(self):
        for t in self.targets:
            self.assertIn(t.page, PAGES, t.label)

    def test_tab_targets_name_real_tabs(self):
        sources = " ".join(Path(f).read_text() for f in Path(APP.parent).glob("vittantra_*.py"))
        for t in vs.TOPICS:
            for tab in t.tabs:
                self.assertIn(f'"{tab}"', sources, f"{t.label}: tab {tab!r} not found in any page")

    def test_common_searches(self):
        expect = {"dcf": "Research", "var": "Risk Intelligence", "sql": "Tools Lab", "lbo": "Academy",
                  "india inflation": "Economy", "brinson": "Portfolio Manager", "sahm": "Economy",
                  "glossary": "Guide", "aapl": "Research"}
        for query, page in expect.items():
            hits = vs.find(query, self.targets, 1)
            self.assertTrue(hits, query)
            self.assertEqual(hits[0].page, page, query)

    def test_company_target_fills_the_research_ticker(self):
        apple = vs.find("aapl", self.targets, 1)[0]
        self.assertEqual(apple.state_dict()["any-ticker"], "AAPL")
        self.assertEqual(apple.state_dict()["research-view"], "Valuation & reports")
        self.assertGreater(len(vs.company_targets()), 1000)

    def test_market_topics_pick_their_view(self):
        india = vs.find("india inflation", self.targets, 1)[0]
        self.assertEqual(india.market, "India")
        fx = next(t for t in vs.TOPICS if t.tabs == ("FX",))
        self.assertEqual(fx.market, "US")

    def test_focus_lists_are_real_pages_and_keep_home(self):
        for name, pages in vs.FOCUS.items():
            for p in pages:
                self.assertIn(p, PAGES, name)
            shown = vs.focus_pages(name)
            if pages:
                self.assertIn("Home", shown)
            else:
                self.assertIsNone(shown)

    def test_menu_has_six_areas_covering_every_page_once(self):
        self.assertEqual(len(chrome.NAV_GROUPS), 6)
        self.assertEqual(len(PAGES), len(set(PAGES)))


if __name__ == "__main__":
    unittest.main()
