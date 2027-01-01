"""
Day 98 — What Changed: investment-thesis monitor.

For each position you own or follow, write down why (the thesis) and what would make you sell,
as conditions Vittantra can check: price, fair-value upside, rating, fundamental scores,
growth, margins, leverage, and US economy levels. Every day the conditions are checked against
Vittantra's saved outputs and one screen shows only what changed since your last review:
conditions that broke (✗), values near the line, material moves and new SEC filings.

Rules: every value cites file · field · value; a metric without saved data reads "No data"
(never invented); decisions you record are notes — nothing is traded.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent

RATING_ORDER = {"Underweight": 0, "Neutral": 1, "Overweight": 2}
DECISIONS = ["Keep", "Add", "Trim", "Exit", "Rewrite thesis"]
STANCES = ["Own", "Follow"]

RESEARCH_METRICS = "day76_fundamental_metrics.csv"
US_METRICS = "day76_us_fundamental_metrics.csv"
RESEARCH_SCORES = "day76_fundamental_scores.csv"
US_SCORES = "day76_us_fundamental_scores.csv"


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    unit: str                    # price, pct, score, x, rating, level
    sources: Tuple[tuple, ...]   # ticker metrics: (file, id column, field); macro: (file, key column, key, field)
    move: float                  # material change (price: relative; others: absolute)
    macro: bool = False
    help: str = ""


_FUND = ((RESEARCH_METRICS, "ticker"), (US_METRICS, "ticker"))
_SCORE = ((RESEARCH_SCORES, "ticker"), (US_SCORES, "ticker"))


def _fund(field):
    return tuple((f, c, field) for f, c in _FUND)


def _score(field):
    return tuple((f, c, field) for f, c in _SCORE)


METRICS: Dict[str, Metric] = {m.key: m for m in [
    Metric("price", "Price", "price", (("day77_current_ratings.csv", "ticker", "price"),
                                       ("day76c_asset_analytics.csv", "symbol", "price"),
                                       (US_METRICS, "ticker", "price")), 0.10,
           help="Last saved price."),
    Metric("upside", "Upside to fair value", "pct", (("day78_valuation.csv", "ticker", "upside"),), 0.10,
           help="Day 78 fair value vs price (research universe)."),
    Metric("rating", "Rating", "rating", (("day77_current_ratings.csv", "ticker", "rating"),), 1,
           help="Day 77 five-pillar rating: Underweight < Neutral < Overweight."),
    Metric("trend_vs_200d", "Price vs 200-day average", "pct",
           (("day77_current_ratings.csv", "ticker", "trend_vs_200d"),), 0.05),
    Metric("fundamental_score", "Fundamental score", "score", _score("fundamental_score"), 10),
    Metric("value_score", "Value score", "score", _score("value_score"), 10),
    Metric("growth_score", "Growth score", "score", _score("growth_score"), 10),
    Metric("quality_score", "Quality score", "score", _score("quality_score"), 10),
    Metric("financial_health_score", "Financial health score", "score", _score("financial_health_score"), 10),
    Metric("revenue_growth", "Revenue growth (y/y)", "pct", _fund("revenue_growth"), 0.05),
    Metric("eps_growth", "EPS growth (y/y)", "pct", _fund("eps_growth"), 0.10),
    Metric("operating_margin", "Operating margin", "pct", _fund("operating_margin"), 0.03),
    Metric("roe", "Return on equity", "pct", _fund("roe"), 0.05),
    Metric("debt_to_equity", "Debt to equity", "x", _fund("debt_to_equity"), 0.5),
    Metric("pe_ratio", "P/E ratio", "x", _fund("pe_ratio"), 5),
    Metric("fcf_yield", "Free-cash-flow yield", "pct", _fund("fcf_yield"), 0.01),
    Metric("us_cpi", "US CPI inflation (y/y, %)", "level",
           (("day95_us_economy.csv", "indicator", "CPI inflation (y/y)", "latest"),), 0.5, macro=True),
    Metric("us_10y", "US 10-year Treasury yield (%)", "level",
           (("day95_us_economy.csv", "indicator", "10-year Treasury yield", "latest"),), 0.25, macro=True),
    Metric("us_unemployment", "US unemployment rate (%)", "level",
           (("day95_us_economy.csv", "indicator", "Unemployment rate", "latest"),), 0.3, macro=True),
    Metric("us_hy_spread", "US high-yield credit spread (pp)", "level",
           (("day95_us_economy.csv", "indicator", "High-yield credit spread", "latest"),), 0.5, macro=True),
    Metric("us_recession_prob", "US recession probability (model, %)", "level",
           (("day95_us_signals.csv", "signal", "Recession probability (model)", "value"),), 10, macro=True),
]}
LABEL_TO_KEY = {m.label: m.key for m in METRICS.values()}


# ==============================================================
# DATA
# ==============================================================

class _Files:
    """Reads each saved file once per check."""

    def __init__(self, base: Path):
        self.base, self.cache = Path(base), {}

    def get(self, name: str) -> Optional[pd.DataFrame]:
        if name not in self.cache:
            path = self.base / name
            try:
                self.cache[name] = pd.read_csv(path, low_memory=False) if path.exists() else None
            except Exception:
                self.cache[name] = None
        return self.cache[name]


def lookup(metric: Metric, ticker: str, files: _Files) -> Optional[dict]:
    """First saved value for the metric: {value, file, field, as_of}; None when no file has it."""
    for src in metric.sources:
        if metric.macro:
            name, key_col, key, field = src
            df = files.get(name)
            if df is None or key_col not in df.columns or field not in df.columns:
                continue
            rows = df[df[key_col].astype(str) == key]
        else:
            name, id_col, field = src
            df = files.get(name)
            if df is None or id_col not in df.columns or field not in df.columns:
                continue
            rows = df[df[id_col].astype(str).str.upper() == ticker.upper()]
        if rows.empty or pd.isna(rows.iloc[0][field]):
            continue
        row = rows.iloc[0]
        value = row[field]
        value = str(value) if metric.unit == "rating" else float(value)
        as_of = next((str(row[c])[:10] for c in ("latest_filing_date", "as_of") if c in row.index and pd.notna(row[c])),
                     None)
        return {"value": value, "file": name, "field": field, "as_of": as_of}
    return None


def company_name(ticker: str, files: _Files) -> str:
    for name, col in (("day77_current_ratings.csv", "ticker"), (RESEARCH_METRICS, "ticker"), (US_METRICS, "ticker"),
                      ("day76c_asset_analytics.csv", "symbol")):
        df = files.get(name)
        if df is not None and col in df.columns and "name" in df.columns:
            rows = df[df[col].astype(str).str.upper() == ticker.upper()]
            if not rows.empty and pd.notna(rows.iloc[0]["name"]):
                return str(rows.iloc[0]["name"])
    return ""


def latest_filing(ticker: str, files: _Files) -> Optional[str]:
    for name in (RESEARCH_METRICS, US_METRICS):
        df = files.get(name)
        if df is not None and "latest_filing_date" in df.columns:
            rows = df[df["ticker"].astype(str).str.upper() == ticker.upper()]
            if not rows.empty and pd.notna(rows.iloc[0]["latest_filing_date"]):
                return str(rows.iloc[0]["latest_filing_date"])[:10]
    return None


def fmt(metric: Metric, value) -> str:
    if value is None:
        return "—"
    if metric.unit == "rating":
        return str(value)
    value = float(value)
    signed = metric.key in ("upside", "trend_vs_200d") and value != 0
    return {"price": f"{value:,.2f}", "pct": f"{value:+.1%}" if signed else f"{value:.1%}",
            "score": f"{value:.0f}", "x": f"{value:.2f}x", "level": f"{value:.2f}"}.get(metric.unit, f"{value:g}")


def parse_threshold(metric: Metric, raw) -> object:
    """Thresholds are typed as shown: 10% → 0.10 for percentages, a rating name for ratings."""
    if metric.unit == "rating":
        text = str(raw).strip().title()
        if text not in RATING_ORDER:
            raise ValueError(f"Rating must be one of {', '.join(RATING_ORDER)}")
        return text
    text = str(raw).strip().replace(",", "").replace("$", "").replace("x", "")
    pct = text.endswith("%")
    number = float(text.rstrip("%"))
    if metric.unit == "pct" and (pct or abs(number) > 1.5):
        number /= 100
    return number


# ==============================================================
# CHECKS
# ==============================================================

def _passes(metric: Metric, op: str, value, threshold) -> bool:
    if metric.unit == "rating":
        a, b = RATING_ORDER.get(str(value), -1), RATING_ORDER[str(threshold)]
    else:
        a, b = float(value), float(threshold)
    return a >= b if op == ">=" else a <= b


def _near(metric: Metric, op: str, value, threshold) -> bool:
    if metric.unit == "rating":
        return False
    band = metric.move / 2 * (abs(float(threshold)) if metric.unit == "price" else 1)
    gap = float(value) - float(threshold) if op == ">=" else float(threshold) - float(value)
    return 0 <= gap <= band


def check(condition: dict, ticker: str, files: _Files) -> dict:
    metric = METRICS[condition["metric"]]
    op, threshold = condition.get("op", ">="), condition["value"]
    text = f"{metric.label} {'≥' if op == '>=' else '≤'} {fmt(metric, threshold)}"
    found = lookup(metric, ticker, files)
    if found is None:
        return {"metric": metric.key, "condition": text, "now": "No data", "value": None, "status": "missing",
                "source": "not in Vittantra's saved data", "as_of": None}
    value = found["value"]
    holds = _passes(metric, op, value, threshold)
    status = "broken" if not holds else "near" if _near(metric, op, value, threshold) else "holds"
    return {"metric": metric.key, "condition": text, "now": fmt(metric, value), "value": value, "status": status,
            "source": f"{found['file']} · {found['field']} · {fmt(metric, value)}", "as_of": found["as_of"]}


def _material(metric: Metric, then, now) -> bool:
    if then is None or now is None:
        return False
    if metric.unit == "rating":
        return str(then) != str(now)
    then, now = float(then), float(now)
    if metric.unit == "price":
        return then != 0 and abs(now / then - 1) >= metric.move
    return abs(now - then) >= metric.move


STATUS_MARK = {"holds": "✓ Holds", "near": "Near the line", "broken": "✗ Broken", "missing": "No data"}


def evaluate(thesis: dict, base: Path = BASE_DIR, files: Optional[_Files] = None) -> dict:
    """Check every condition now and list what changed since the last review."""
    files = files or _Files(base)
    ticker = str(thesis.get("ticker", "")).upper()
    checks = [check(c, ticker, files) for c in thesis.get("conditions", []) if c.get("metric") in METRICS]
    review = thesis.get("review") or {}
    changes: List[str] = []
    if not review:
        changes.append("Not reviewed yet — mark it reviewed to set the baseline for future changes.")
    else:
        then_values, then_status = review.get("values", {}), review.get("status", {})
        for i, c in enumerate(checks):
            metric = METRICS[c["metric"]]
            key = str(i)
            before = then_status.get(key)
            if before and before != c["status"] and {before, c["status"]} & {"broken"}:
                verb = "now broken ✗" if c["status"] == "broken" else "holds again ✓"
                changes.append(f"{c['condition']}: {verb} (was {fmt(metric, then_values.get(key))}, now {c['now']}).")
            elif _material(metric, then_values.get(key), c["value"]):
                changes.append(f"{metric.label}: {fmt(metric, then_values.get(key))} → {c['now']} since "
                               f"{review.get('date')}.")
        filing = latest_filing(ticker, files)
        if filing and review.get("filing") and filing > review["filing"]:
            changes.append(f"New SEC filing on {filing} (after your review on {review.get('date')}) — "
                           "fundamentals were updated.")
    statuses = [c["status"] for c in checks]
    overall = ("broken" if "broken" in statuses else "near" if "near" in statuses
               else "missing" if statuses and all(s == "missing" for s in statuses) else "holds")
    material = [c for c in changes if not c.startswith("Not reviewed")]
    return {"id": thesis.get("id"), "ticker": ticker, "name": company_name(ticker, files),
            "stance": thesis.get("stance", "Own"), "why": thesis.get("why", ""), "sell_if": thesis.get("sell_if", ""),
            "checks": checks, "changes": changes, "overall": overall,
            # Attention: a material change, or a broken condition not yet acknowledged in a review
            "attention": bool(material) or any(c["status"] == "broken" and (review.get("status") or {}).get(str(i))
                                               != "broken" for i, c in enumerate(checks)),
            "reviewed": review.get("date"), "filing": latest_filing(ticker, files)}


def monitor(theses: List[dict], base: Path = BASE_DIR) -> List[dict]:
    files = _Files(base)
    results = [evaluate(t, base, files) for t in theses]
    order = {"broken": 0, "near": 1, "missing": 2, "holds": 3}
    return sorted(results, key=lambda r: (not r["attention"], order[r["overall"]], r["ticker"]))


def attention_count(theses: List[dict], base: Path = BASE_DIR) -> int:
    return sum(r["attention"] for r in monitor(theses, base))


# ==============================================================
# BUILDING AND REVIEWING THESES
# ==============================================================

def suggest_conditions(ticker: str, base: Path = BASE_DIR) -> List[dict]:
    """A starting point from data that exists for this ticker (one reasonable view; edit freely)."""
    files = _Files(base)
    wanted = [("rating", ">=", "Neutral"), ("upside", ">=", 0.0), ("fundamental_score", ">=", 50.0),
              ("revenue_growth", ">=", 0.0), ("debt_to_equity", "<=", 2.0)]
    out = [{"metric": k, "op": op, "value": v} for k, op, v in wanted if lookup(METRICS[k], ticker, files)]
    if not out:
        price = lookup(METRICS["price"], ticker, files)
        if price:
            out.append({"metric": "price", "op": ">=", "value": round(price["value"] * 0.85, 2)})
    return out


def new_thesis(ticker: str, why: str, sell_if: str, conditions: List[dict], stance: str = "Own") -> dict:
    return {"id": uuid.uuid4().hex[:8], "ticker": ticker.strip().upper(), "stance": stance, "why": why.strip(),
            "sell_if": sell_if.strip(), "conditions": conditions, "created": date.today().isoformat(),
            "review": None, "log": []}


def mark_reviewed(thesis: dict, result: dict, decision: str = "Keep", note: str = "") -> dict:
    """Store today's values as the new baseline and log the decision (a note — nothing is traded)."""
    today = date.today().isoformat()
    thesis["review"] = {"date": today, "values": {str(i): c["value"] for i, c in enumerate(result["checks"])},
                        "status": {str(i): c["status"] for i, c in enumerate(result["checks"])},
                        "filing": result.get("filing")}
    thesis.setdefault("log", []).append({"date": today, "decision": decision, "note": note.strip(),
                                         "overall": result["overall"],
                                         "broken": [c["condition"] for c in result["checks"] if c["status"] == "broken"]})
    return thesis


def examples(base: Path = BASE_DIR, n: int = 3) -> List[dict]:
    """Illustrative theses for visitors: the first Overweight names, with conditions from their data."""
    path = base / "day77_current_ratings.csv"
    if not path.exists():
        return []
    r = pd.read_csv(path)
    picks = r[r["rating"] == "Overweight"].sort_values("ticker").head(n)
    out = []
    for row in picks.itertuples():
        why = (f"Example (illustrative): rated {row.rating} by the five-pillar model; strongest pillar "
               f"{row.strongest_pillar}.")
        out.append(new_thesis(row.ticker, why, "Rating falls to Underweight, or the price rises above fair value.",
                              suggest_conditions(row.ticker, base)))
    return out


# ==============================================================
# SAVING (inside the person's portfolio file)
# ==============================================================

def load(user: Optional[str]) -> List[dict]:
    import my_portfolio as mp
    return list(mp.load(user).get("theses", [])) if user else []


def save(user: str, theses: List[dict]) -> Path:
    import my_portfolio as mp
    path = mp.portfolio_file(user)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = mp.load(user)
    data.setdefault("holdings", [])
    data["theses"] = theses
    data["theses_updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.write_text(json.dumps(data, indent=2, default=str))
    return path


# ==============================================================
# VALIDATION
# ==============================================================

def main(base: Path = BASE_DIR) -> pd.DataFrame:
    theses = examples(base)
    results = monitor(theses, base)
    checks = [c for r in results for c in r["checks"]]
    rows = [
        ("example theses built", len(theses) > 0),
        ("every check has a status", all(c["status"] in STATUS_MARK for c in checks)),
        ("every value cites file and field", all(c["value"] is None or " · " in c["source"] for c in checks)),
        ("missing data is never filled", all(c["now"] == "No data" for c in checks if c["value"] is None)),
    ]
    out = pd.DataFrame(rows, columns=["check", "passed"])
    out.to_csv(base / "day98_validation_summary.csv", index=False)
    print(out.to_string(index=False))
    print(f"Day 98 thesis monitor complete: {len(theses)} example theses, {len(checks)} conditions checked.")
    return out


if __name__ == "__main__":
    main()
