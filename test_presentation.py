"""Presentation polish: readable headers, dashes for empty text, readable chart labels."""

import unittest

import pandas as pd
import plotly.express as px

import vittantra_tooltips as t


class PresentationTests(unittest.TestCase):

    def test_pretty_labels(self):
        self.assertEqual(t.pretty_label("modeled_risk_contribution"), "Modeled risk contribution")
        self.assertEqual(t.pretty_label("var99_1d_parametric"), "VaR 99% 1-day (parametric)")
        self.assertEqual(t.pretty_label("day66_risk_budget_status"), "Risk budget status")
        self.assertEqual(t.pretty_label("quote_rate_pct"), "Quote rate (%)")
        self.assertEqual(t.pretty_label("beta_spy"), "Beta to S&P 500")
        self.assertFalse(t._is_raw("1 day"))
        self.assertFalse(t._is_raw("Price"))
        self.assertTrue(t._is_raw("symbol"))

    def test_column_config_keeps_page_choices(self):
        df = pd.DataFrame({"asset_class": ["x"], "hidden_col": [1], "own_label": [2], "Price": [3.0]})
        config = t._column_help(df, {"hidden_col": None, "own_label": "My label"})
        self.assertIsNone(config["hidden_col"])                      # hidden stays hidden
        self.assertEqual(config["own_label"], "My label")
        self.assertEqual(config["asset_class"]["label"], "Asset class")

    def test_empty_text_cells_get_a_dash(self):
        df = pd.DataFrame({"name": ["a", None], "value": [1.0, None]})
        out = t._dash_empty_text(df)
        self.assertEqual(out["name"].tolist(), ["a", "—"])
        self.assertTrue(pd.isna(out["value"].iloc[1]))               # numbers are not turned into text
        self.assertTrue(pd.isna(df["name"].iloc[1]))                 # caller's frame untouched

    def test_chart_labels(self):
        fig = px.bar(pd.DataFrame({"symbol": ["A"], "risk_budget_utilization": [0.5], "asset_class": ["x"]}),
                     x="symbol", y="risk_budget_utilization", color="asset_class")
        t._pretty_figure(fig)
        self.assertEqual(fig.layout.yaxis.title.text, "Risk budget utilization")
        self.assertEqual(fig.layout.legend.title.text, "Asset class")
        self.assertIn("Risk budget utilization=", fig.data[0].hovertemplate)
        self.assertIn("%{y}", fig.data[0].hovertemplate)


if __name__ == "__main__":
    unittest.main()
