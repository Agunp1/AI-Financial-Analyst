"""
Day 96 — Tools Lab: the tools finance professionals use every day, learned by
doing on Vittantra's real data.

  SQL        a read-only SQL sandbox (SQLite, in memory) with Vittantra's tables;
             ten graded exercises from SELECT to window functions
  Python     pandas exercises run in Google Colab or VS Code on a downloaded
             dataset; the numeric answer is graded (no user code runs on the server)
  Excel      a downloadable workbook of real data; formulas the job uses
             (STDEV.S, XLOOKUP, AVERAGEIFS, COUNTIFS, PMT, IRR), answers graded
  Modelling  DCF, loan schedule and two-asset portfolio risk on real numbers

Reference answers are computed from the same saved data the exercises use, so
they change with each data refresh. Education only — not investment advice.
"""

from __future__ import annotations

import io
import math
import re
import sqlite3
import time
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

import vittantra_pricing as vp


BASE_DIR = Path(__file__).resolve().parent
PRACTICE_SYMBOLS = ["SPY", "QQQ", "TLT", "AGG", "GLD", "BTC-USD"]
MAX_ROWS = 500
MAX_SECONDS = 3.0


class MissingData(Exception):
    pass


def _csv(name: str, base: Path = BASE_DIR) -> pd.DataFrame:
    path = Path(base) / name
    if not path.exists():
        raise MissingData(f"{name} is not available yet.")
    return pd.read_csv(path)


# ==============================================================
# PRACTICE DATA (the same tables feed SQL, Python and Excel)
# ==============================================================

def practice_tables(base: Path = BASE_DIR) -> Dict[str, pd.DataFrame]:
    tables: Dict[str, pd.DataFrame] = {}
    try:
        r = _csv("day77_current_ratings.csv", base)
        tables["stocks"] = r[["ticker", "name", "sector", "rating", "composite_ic_weighted", "beta", "volatility_1y",
                              "momentum_12_1", "price"]].rename(columns={"composite_ic_weighted": "score"})
    except MissingData:
        pass
    try:
        v = _csv("day78_report_summary.csv", base)
        tables["valuation"] = v[["ticker", "fair_value", "upside", "valuation_signal", "primary_model",
                                 "implied_growth"]]
    except MissingData:
        pass
    try:
        m = _csv("day76_us_fundamental_metrics.csv", base)
        m = m[m["error"].isna()] if "error" in m else m
        tables["companies"] = m[["ticker", "name", "sector", "exchange", "market_cap", "revenue_ttm", "net_income_ttm",
                                 "total_debt", "cash", "pe_ratio", "revenue_growth", "roe", "gross_margin"]]
    except MissingData:
        pass
    try:
        a = _csv("day76c_asset_analytics.csv", base)
        tables["assets"] = a[a["source"] == "Yahoo Finance"][["symbol", "name", "asset_class", "sub_class", "price",
                                                             "return_1d", "return_1m", "return_12m", "volatility_1y",
                                                             "max_drawdown_1y"]]
    except MissingData:
        pass
    try:
        h = _csv("day76c_price_history.csv", base)
        cols = [c for c in PRACTICE_SYMBOLS if c in h]
        tables["prices"] = (h[["date"] + cols].melt(id_vars="date", var_name="symbol", value_name="close")
                            .dropna().sort_values(["symbol", "date"]).reset_index(drop=True))
    except MissingData:
        pass
    econ = []
    for name, country in (("day95_us_economy.csv", "US"), ("day95_india_economy.csv", "India")):
        try:
            e = _csv(name, base)
            econ.append(e[["category", "indicator", "latest", "unit", "as_of"]].assign(country=country))
        except MissingData:
            continue
    if econ:
        tables["economy"] = pd.concat(econ, ignore_index=True)[["country", "category", "indicator", "latest", "unit",
                                                                "as_of"]]
    return tables


def practice_prices(base: Path = BASE_DIR) -> pd.DataFrame:
    """Wide daily closes used by the Python and Excel exercises (download as CSV)."""
    h = _csv("day76c_price_history.csv", base)
    cols = [c for c in PRACTICE_SYMBOLS if c in h]
    return h[["date"] + cols]


# ==============================================================
# SQL SANDBOX (read-only, in memory, time- and row-limited)
# ==============================================================

_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _authorizer(action, arg1, arg2, dbname, source):
    if action in _ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def connect(tables: Dict[str, pd.DataFrame]) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    for name, df in tables.items():
        df.to_sql(name, conn, index=False)
    conn.set_authorizer(_authorizer)
    return conn


def check_sql(sql: str) -> Optional[str]:
    """A reason the query is refused, or None. Only one SELECT/WITH statement is allowed."""
    text = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip().rstrip(";").strip()
    if not text:
        return "Write a query first."
    if ";" in text:
        return "Run one statement at a time."
    if not re.match(r"(?is)^(select|with)\b", text):
        return "Only SELECT queries are allowed in the practice database."
    return None


def run_sql(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    problem = check_sql(sql)
    if problem:
        raise ValueError(problem)
    start = time.monotonic()
    conn.set_progress_handler(lambda: 1 if time.monotonic() - start > MAX_SECONDS else 0, 10_000)
    try:
        cur = conn.execute(sql.strip().rstrip(";"))
        rows = cur.fetchmany(MAX_ROWS + 1)
        cols = [d[0] for d in cur.description or []]
    except sqlite3.OperationalError as exc:
        if "interrupted" in str(exc):
            raise ValueError(f"Query stopped after {MAX_SECONDS:.0f} seconds — simplify it.") from exc
        raise ValueError(f"SQL error: {exc}") from exc
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Not allowed: {exc}") from exc
    finally:
        conn.set_progress_handler(None, 0)
    return pd.DataFrame(rows[:MAX_ROWS], columns=cols)


def same_result(user: pd.DataFrame, reference: pd.DataFrame, ordered: bool) -> bool:
    """Same rows and values (column names ignored; numbers compared to 4 decimals)."""
    if user.shape != reference.shape:
        return False

    def norm(df):
        out = df.copy()
        out.columns = range(out.shape[1])
        for c in out.columns:
            if pd.api.types.is_numeric_dtype(out[c]):
                out[c] = out[c].astype(float).round(4)
            else:
                out[c] = out[c].astype(str)
        if not ordered:
            out = out.sort_values(list(out.columns)).reset_index(drop=True)
        return out.reset_index(drop=True)

    try:
        return norm(user).equals(norm(reference))
    except TypeError:
        return False


SQL_EXERCISES: List[dict] = [
    {"id": "SQL1", "title": "Filter and sort", "skill": "SELECT, WHERE, ORDER BY",
     "task": "From `stocks`, list the ticker, name and score of every stock rated 'Overweight', highest score first.",
     "hint": "SELECT … FROM stocks WHERE rating = 'Overweight' ORDER BY score DESC",
     "sql": "SELECT ticker, name, score FROM stocks WHERE rating = 'Overweight' ORDER BY score DESC", "ordered": True,
     "why": "Screening a coverage list is the first query an analyst writes every morning."},
    {"id": "SQL2", "title": "Aggregate by group", "skill": "GROUP BY, AVG",
     "task": "From `assets`, show each asset_class with the average 12-month return (return_12m), best class first.",
     "hint": "GROUP BY asset_class, ORDER BY the average DESC",
     "sql": "SELECT asset_class, AVG(return_12m) AS avg_return FROM assets GROUP BY asset_class ORDER BY avg_return DESC",
     "ordered": True, "why": "Comparing asset classes is how a multi-asset desk starts its weekly review."},
    {"id": "SQL3", "title": "Count with a condition", "skill": "WHERE, COUNT, GROUP BY",
     "task": "From `companies`, count companies worth over $100 billion (market_cap > 100000000000) in each sector, "
             "largest count first (ties in any order).",
     "hint": "WHERE market_cap > 100000000000 GROUP BY sector ORDER BY COUNT(*) DESC",
     "sql": "SELECT sector, COUNT(*) AS n FROM companies WHERE market_cap > 100000000000 GROUP BY sector",
     "ordered": False, "why": "Sizing a sector's large-cap universe is routine for research and index work."},
    {"id": "SQL4", "title": "Join two tables", "skill": "JOIN",
     "task": "Join `stocks` and `valuation` on ticker. List ticker, name and upside for stocks rated 'Overweight' whose "
             "valuation_signal is 'Undervalued'.",
     "hint": "FROM stocks s JOIN valuation v ON s.ticker = v.ticker WHERE …",
     "sql": "SELECT s.ticker, s.name, v.upside FROM stocks s JOIN valuation v ON s.ticker = v.ticker "
            "WHERE s.rating = 'Overweight' AND v.valuation_signal = 'Undervalued'", "ordered": False,
     "why": "Research combines signals from different systems; joins are how you line them up."},
    {"id": "SQL5", "title": "Buckets with CASE", "skill": "CASE WHEN",
     "task": "Put every asset in `assets` with a volatility_1y into a bucket: 'Low' (< 0.10), 'Medium' (0.10 to 0.25) or "
             "'High' (> 0.25). Return each bucket and how many assets fall in it.",
     "hint": "SELECT CASE WHEN volatility_1y < 0.10 THEN 'Low' WHEN volatility_1y <= 0.25 THEN 'Medium' ELSE 'High' END "
             "AS bucket, COUNT(*) … WHERE volatility_1y IS NOT NULL GROUP BY bucket",
     "sql": "SELECT CASE WHEN volatility_1y < 0.10 THEN 'Low' WHEN volatility_1y <= 0.25 THEN 'Medium' ELSE 'High' END "
            "AS bucket, COUNT(*) AS n FROM assets WHERE volatility_1y IS NOT NULL GROUP BY bucket", "ordered": False,
     "why": "Risk teams bucket positions by volatility to set limits and report exposure."},
    {"id": "SQL6", "title": "Filter groups with HAVING", "skill": "HAVING",
     "task": "From `companies`, find sectors with at least 20 companies and an average roe above 0.15. Return the sector "
             "and its average roe.",
     "hint": "GROUP BY sector HAVING COUNT(*) >= 20 AND AVG(roe) > 0.15",
     "sql": "SELECT sector, AVG(roe) AS avg_roe FROM companies GROUP BY sector HAVING COUNT(*) >= 20 AND AVG(roe) > 0.15",
     "ordered": False, "why": "HAVING answers 'which groups meet the bar' — common in screens and quality filters."},
    {"id": "SQL7", "title": "Compare with a subquery", "skill": "Correlated subquery",
     "task": "How many companies have a market_cap above the average market_cap of their own sector? Return one number.",
     "hint": "WHERE market_cap > (SELECT AVG(market_cap) FROM companies c2 WHERE c2.sector = c.sector)",
     "sql": "SELECT COUNT(*) FROM companies c WHERE market_cap > "
            "(SELECT AVG(market_cap) FROM companies c2 WHERE c2.sector = c.sector)", "ordered": True,
     "why": "Comparing each item with its peer group is the core of relative-value analysis."},
    {"id": "SQL8", "title": "Daily returns with LAG", "skill": "Window function LAG",
     "task": "From `prices`, compute SPY's daily return (close / previous close − 1). Return date and daily_return for "
             "the 5 most recent days, newest first.",
     "hint": "close / LAG(close) OVER (ORDER BY date) - 1, inside a WITH, then ORDER BY date DESC LIMIT 5",
     "sql": "WITH r AS (SELECT date, close / LAG(close) OVER (ORDER BY date) - 1 AS daily_return FROM prices "
            "WHERE symbol = 'SPY') SELECT date, daily_return FROM r ORDER BY date DESC LIMIT 5", "ordered": True,
     "why": "Return series are the raw material of risk and performance work; LAG builds them in SQL."},
    {"id": "SQL9", "title": "Best stock per sector with RANK", "skill": "Window function RANK, PARTITION BY",
     "task": "From `stocks`, return the sector, ticker and score of the highest-scoring stock in each sector.",
     "hint": "RANK() OVER (PARTITION BY sector ORDER BY score DESC) in a WITH, then keep rank = 1",
     "sql": "WITH r AS (SELECT sector, ticker, score, RANK() OVER (PARTITION BY sector ORDER BY score DESC) AS rk "
            "FROM stocks) SELECT sector, ticker, score FROM r WHERE rk = 1", "ordered": False,
     "why": "'Top name per sector' is how PMs build diversified idea lists."},
    {"id": "SQL10", "title": "Economy table", "skill": "Filtering text columns",
     "task": "From `economy`, return the country, indicator and latest value of every row in the 'Inflation' category.",
     "hint": "WHERE category = 'Inflation'",
     "sql": "SELECT country, indicator, latest FROM economy WHERE category = 'Inflation'", "ordered": False,
     "why": "Analysts pull macro data from databases every day for notes and models."},
]


def sql_reference(conn: sqlite3.Connection, exercise: dict) -> pd.DataFrame:
    return run_sql(conn, exercise["sql"])


# ==============================================================
# NUMERIC EXERCISES (Python, Excel, Modelling)
# ==============================================================

def _returns(symbol: str, base: Path = BASE_DIR) -> pd.Series:
    p = practice_prices(base)
    if symbol not in p:
        raise MissingData(f"No {symbol} prices saved.")
    return p[symbol].dropna().pct_change().dropna()


def _pair(a: str, b: str, base: Path = BASE_DIR) -> pd.DataFrame:
    p = practice_prices(base)[["date", a, b]].dropna()
    return p[[a, b]].pct_change().dropna()


def _max_drawdown(symbol: str, base: Path = BASE_DIR) -> float:
    s = practice_prices(base)[symbol].dropna()
    return float((s / s.cummax() - 1).min())


def _econ(series: str, base: Path = BASE_DIR) -> float:
    e = _csv("day76c_economic_dashboard.csv", base).set_index("series_id")
    if series not in e.index:
        raise MissingData(f"{series} not saved.")
    return float(e.at[series, "latest"])


def loan_inputs(base: Path = BASE_DIR) -> dict:
    return {"amount": 300_000, "rate": round(_econ("MORTGAGE30US", base) / 100, 4), "years": 30}


CASH_FLOWS = [-1000, 300, 400, 500, 200]


def _irr(flows: List[float]) -> float:
    lo, hi = -0.99, 10.0
    f = lambda r: sum(cf / (1 + r) ** t for t, cf in enumerate(flows))
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _payment(amount: float, rate: float, years: int) -> float:
    r, n = rate / 12, years * 12
    return amount * r / (1 - (1 + r) ** -n)


def dcf_company(base: Path = BASE_DIR) -> dict:
    m = _csv("day76_fundamental_metrics.csv", base)
    m = m.assign(fcf=m["operating_cash_flow_ttm"] - m["capex_ttm"].fillna(0))
    m = m[(m["fcf"] > 0) & m["shares_outstanding"].gt(0) & m["total_debt"].notna() & m["cash"].notna()]
    if m.empty:
        raise MissingData("No company with positive free cash flow saved.")
    row = m.set_index("ticker").loc["AAPL"] if "AAPL" in set(m["ticker"]) else m.set_index("ticker").iloc[0]
    return {"ticker": row.name, "name": row["name"], "fcf": float(row["fcf"]), "debt": float(row["total_debt"]),
            "cash": float(row["cash"]), "shares": float(row["shares_outstanding"]), "price": float(row["price"]),
            "growth": 0.05, "years": 5, "terminal": 0.025, "wacc": 0.09}


def dcf_value_per_share(c: dict) -> float:
    ev = vp.two_stage_value(c["fcf"], c["wacc"], [c["growth"]] * c["years"], c["terminal"])["value"]
    return (ev - c["debt"] + c["cash"]) / c["shares"]


def _stocks(base: Path = BASE_DIR) -> pd.DataFrame:
    return practice_tables(base)["stocks"]


def lookup_target(base: Path = BASE_DIR) -> str:
    return str(_stocks(base).sort_values("score", ascending=False).iloc[0]["ticker"])


def sector_target(base: Path = BASE_DIR) -> str:
    return str(_stocks(base)["sector"].value_counts().index[0])


NUMERIC: List[dict] = [
    # ---------------- Python (pandas) ----------------
    {"id": "PY1", "track": "Python", "title": "Load and count", "skill": "pandas read_csv, dropna",
     "task": "Load the practice CSV. How many days have a SPY price?",
     "code": "import pandas as pd\ndf = pd.read_csv('vittantra_practice_prices.csv')\nprint(df['SPY'].dropna().shape[0])",
     "answer": lambda: float(practice_prices()["SPY"].dropna().shape[0]), "unit": "days", "tol": 0.5,
     "why": "Every analysis starts by loading data and checking what is there."},
    {"id": "PY2", "track": "Python", "title": "Daily returns", "skill": "pct_change, mean",
     "task": "Average daily return of SPY, in percent (4 decimals). Use df['SPY'].dropna().pct_change().dropna().",
     "code": "r = df['SPY'].dropna().pct_change().dropna()\nprint(round(r.mean() * 100, 4))",
     "answer": lambda: float(_returns("SPY").mean() * 100), "unit": "%", "tol": 0.0005,
     "why": "Returns, not prices, are what risk and performance are measured on."},
    {"id": "PY3", "track": "Python", "title": "Annualized volatility", "skill": "std, sqrt(252)",
     "task": "Annualized volatility of QQQ daily returns, in percent (2 decimals): std × √252.",
     "code": "import numpy as np\nr = df['QQQ'].dropna().pct_change().dropna()\nprint(round(r.std() * np.sqrt(252) * 100, 2))",
     "answer": lambda: float(_returns("QQQ").std() * math.sqrt(252) * 100), "unit": "%", "tol": 0.01,
     "why": "Volatility is the basic risk number on every fact sheet and risk report."},
    {"id": "PY4", "track": "Python", "title": "Correlation", "skill": "corr on aligned data",
     "task": "Correlation between SPY and TLT daily returns (3 decimals), using only days where both have prices.",
     "code": "p = df[['SPY', 'TLT']].dropna().pct_change().dropna()\nprint(round(p['SPY'].corr(p['TLT']), 3))",
     "answer": lambda: float(_pair("SPY", "TLT").corr().iloc[0, 1]), "unit": "", "tol": 0.001,
     "why": "Correlation decides how much diversification a second asset really adds."},
    {"id": "PY5", "track": "Python", "title": "Maximum drawdown", "skill": "cummax",
     "task": "Maximum drawdown of BTC-USD over the file, in percent (2 decimals, negative).",
     "code": "s = df['BTC-USD'].dropna()\nprint(round((s / s.cummax() - 1).min() * 100, 2))",
     "answer": lambda: _max_drawdown("BTC-USD") * 100, "unit": "%", "tol": 0.01,
     "why": "Drawdown is the loss investors actually feel; every risk report shows it."},
    {"id": "PY6", "track": "Python", "title": "Beta", "skill": "cov / var",
     "task": "Beta of QQQ to SPY (3 decimals): covariance of their daily returns ÷ variance of SPY's, on common days.",
     "code": "p = df[['SPY', 'QQQ']].dropna().pct_change().dropna()\nbeta = p['QQQ'].cov(p['SPY']) / p['SPY'].var()\nprint(round(beta, 3))",
     "answer": lambda: float(_pair("SPY", "QQQ").cov().iloc[0, 1] / _pair("SPY", "QQQ")["SPY"].var()),
     "unit": "", "tol": 0.001, "why": "Beta measures market exposure — used for hedging and CAPM."},
    # ---------------- Excel ----------------
    {"id": "XL1", "track": "Excel", "title": "Average daily return", "skill": "Return formula, AVERAGE",
     "task": "Sheet 'Prices': add a SPY return column (=B3/B2-1, filled down) and report the AVERAGE in percent "
             "(4 decimals).",
     "code": "C3: =B3/B2-1   (fill down)\nAnswer: =AVERAGE(C3:C…)*100",
     "answer": lambda: float(_pair("SPY", "TLT")["SPY"].mean() * 100), "unit": "%", "tol": 0.0005,
     "why": "Return columns are the most common Excel task on any desk."},
    {"id": "XL2", "track": "Excel", "title": "Annualized volatility", "skill": "STDEV.S, SQRT",
     "task": "Annualized volatility of the SPY return column, in percent (2 decimals).",
     "code": "=STDEV.S(C3:C…)*SQRT(252)*100",
     "answer": lambda: float(_pair("SPY", "TLT")["SPY"].std() * math.sqrt(252) * 100), "unit": "%", "tol": 0.01,
     "why": "STDEV.S × √252 is the standard annualized risk calculation."},
    {"id": "XL3", "track": "Excel", "title": "Look up a value", "skill": "XLOOKUP",
     "task": "Sheet 'Stocks': what is the sector of the top-scoring ticker (named on the 'Tasks' sheet)?",
     "code": "=XLOOKUP(ticker, Stocks!A:A, Stocks!C:C)", "text": True,
     "answer": lambda: str(_stocks().set_index("ticker").at[lookup_target(), "sector"]), "unit": "", "tol": 0.0,
     "why": "XLOOKUP (or INDEX/MATCH) is how analysts pull one value from a big table."},
    {"id": "XL4", "track": "Excel", "title": "Average by condition", "skill": "AVERAGEIFS",
     "task": "Average score of stocks in the sector named on the 'Tasks' sheet (2 decimals).",
     "code": "=AVERAGEIFS(Stocks!E:E, Stocks!C:C, sector)",
     "answer": lambda: float(_stocks().query("sector == @sector_target()")["score"].mean()), "unit": "", "tol": 0.01,
     "why": "Conditional averages summarize a table by group without a pivot."},
    {"id": "XL5", "track": "Excel", "title": "Count by condition", "skill": "COUNTIFS",
     "task": "How many stocks are rated 'Overweight'?", "code": "=COUNTIFS(Stocks!D:D, \"Overweight\")",
     "answer": lambda: float((_stocks()["rating"] == "Overweight").sum()), "unit": "stocks", "tol": 0.5,
     "why": "Counts by category feed every summary table and pivot."},
    {"id": "XL6", "track": "Excel", "title": "Loan payment", "skill": "PMT",
     "task": "Sheet 'Loan': monthly payment on the mortgage (amount, annual rate and years given), as a positive number "
             "(2 decimals).",
     "code": "=-PMT(rate/12, years*12, amount)",
     "answer": lambda: _payment(**loan_inputs()), "unit": "$", "tol": 0.01, "rel": 0.001,
     "why": "PMT is used for loans, leases and any level payment stream."},
    {"id": "XL7", "track": "Excel", "title": "Internal rate of return", "skill": "IRR, NPV",
     "task": "Sheet 'CashFlows': IRR of the cash flows, in percent (2 decimals).", "code": "=IRR(B2:B6)*100",
     "answer": lambda: _irr(CASH_FLOWS) * 100, "unit": "%", "tol": 0.01,
     "why": "IRR and NPV are how projects, private deals and bonds are compared."},
    # ---------------- Financial modelling ----------------
    {"id": "FM1", "track": "Modelling", "title": "DCF value per share", "skill": "Two-stage DCF",
     "task": "Value the company below: grow free cash flow 5% a year for 5 years, terminal growth 2.5%, discount at 9% "
             "(WACC). Enterprise value − debt + cash = equity; ÷ shares = value per share ($, 2 decimals).",
     "code": "FCF_t = FCF_0 × 1.05^t (t = 1..5)\nTV = FCF_5 × 1.025 / (0.09 − 0.025)\nEV = Σ FCF_t/1.09^t + TV/1.09^5\n"
             "Value/share = (EV − debt + cash) / shares",
     "answer": lambda: dcf_value_per_share(dcf_company()), "unit": "$", "tol": 0.01, "rel": 0.005,
     "why": "The DCF is the core valuation model in equity research and PE."},
    {"id": "FM2", "track": "Modelling", "title": "Loan schedule: first-year interest", "skill": "Amortization schedule",
     "task": "For the 'Loan' mortgage, how much interest is paid in the first 12 months? ($, 0 decimals)",
     "code": "Each month: interest = balance × rate/12; principal = payment − interest; balance −= principal\n"
             "Sum interest for months 1–12  (Excel: =-CUMIPMT(rate/12, years*12, amount, 1, 12, 0))",
     "answer": lambda: _first_year_interest(**loan_inputs()), "unit": "$", "tol": 1.0, "rel": 0.002,
     "why": "Amortization schedules sit inside every mortgage, lease and LBO debt model."},
    {"id": "FM3", "track": "Modelling", "title": "Two-asset portfolio risk", "skill": "Portfolio variance",
     "task": "60% SPY and 40% AGG. Using annualized volatilities and correlation of their daily returns (common days), "
             "what is the portfolio's annualized volatility? (%, 2 decimals)",
     "code": "σ_p = √(w₁²σ₁² + w₂²σ₂² + 2w₁w₂ρσ₁σ₂)",
     "answer": lambda: _two_asset_vol(0.6, "SPY", "AGG") * 100, "unit": "%", "tol": 0.01,
     "why": "Portfolio variance shows why mixing assets lowers risk — the basis of asset allocation."},
]
NUMERIC_BY_ID: Dict[str, dict] = {e["id"]: e for e in NUMERIC}


def _first_year_interest(amount: float, rate: float, years: int) -> float:
    pay, balance, total = _payment(amount, rate, years), amount, 0.0
    for _ in range(12):
        interest = balance * rate / 12
        total += interest
        balance -= pay - interest
    return total


def _two_asset_vol(w: float, a: str, b: str) -> float:
    p = _pair(a, b)
    s1, s2 = p[a].std() * math.sqrt(252), p[b].std() * math.sqrt(252)
    rho = p.corr().iloc[0, 1]
    return float(math.sqrt(w ** 2 * s1 ** 2 + (1 - w) ** 2 * s2 ** 2 + 2 * w * (1 - w) * rho * s1 * s2))


def reference(exercise: dict):
    """The reference answer, or None with MissingData when the data is not saved."""
    return exercise["answer"]()


def grade_numeric(exercise: dict, given) -> bool:
    ref = reference(exercise)
    if exercise.get("text"):
        return str(given).strip().lower() == str(ref).strip().lower()
    try:
        value = float(str(given).replace(",", "").replace("$", "").replace("%", "").strip())
    except ValueError:
        return False
    diff = abs(value - ref)
    return diff <= exercise.get("tol", 0.0) + 1e-9 or diff <= abs(ref) * exercise.get("rel", 0.0)


# ==============================================================
# EXCEL WORKBOOK
# ==============================================================

def workbook_bytes(base: Path = BASE_DIR) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "Tasks"
    ws.append(["Vittantra Tools Lab — Excel practice (data as saved in Vittantra; education only)"])
    ws["A1"].font = Font(bold=True)
    ws.append([])
    ws.append(["XL3 ticker to look up", lookup_target(base)])
    ws.append(["XL4 sector to average", sector_target(base)])
    ws.append([])
    for e in NUMERIC:
        if e["track"] == "Excel":
            ws.append([f"{e['id']} · {e['title']}", e["task"]])
    prices = _csv("day76c_price_history.csv", base)[["date", "SPY", "TLT"]].dropna()
    ps = wb.create_sheet("Prices")
    ps.append(["date", "SPY", "TLT"])
    for r in prices.itertuples(index=False):
        ps.append([r.date, float(r.SPY), float(r.TLT)])
    ss = wb.create_sheet("Stocks")
    stocks = _stocks(base)[["ticker", "name", "sector", "rating", "score", "beta"]]
    ss.append(list(stocks.columns))
    for r in stocks.itertuples(index=False):
        ss.append(list(r))
    ls = wb.create_sheet("Loan")
    li = loan_inputs(base)
    for k in ("amount", "rate", "years"):
        ls.append([k, li[k]])
    ls.append(["note", "rate = latest 30-year US mortgage rate (FRED MORTGAGE30US)"])
    cs = wb.create_sheet("CashFlows")
    cs.append(["year", "cash flow"])
    for t, cf in enumerate(CASH_FLOWS):
        cs.append([t, cf])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ==============================================================
# PROGRESS
# ==============================================================

TRACKS = ["SQL", "Python", "Excel", "Modelling"]


def all_exercise_ids() -> List[str]:
    return [e["id"] for e in SQL_EXERCISES] + [e["id"] for e in NUMERIC]


def record(progress: dict, exercise_id: str, correct: bool, day: Optional[date] = None) -> None:
    done = progress.setdefault("tools_done", {})
    prev = done.get(exercise_id, {})
    done[exercise_id] = {"correct": bool(correct) or bool(prev.get("correct")),
                         "date": (day or date.today()).isoformat(),
                         "attempts": int(prev.get("attempts", 0)) + 1}


def solved(progress: dict) -> List[str]:
    return [k for k, v in (progress or {}).get("tools_done", {}).items() if v.get("correct")]


def track_progress(progress: dict) -> Dict[str, tuple]:
    done = set(solved(progress))
    out = {"SQL": (sum(e["id"] in done for e in SQL_EXERCISES), len(SQL_EXERCISES))}
    for track in TRACKS[1:]:
        ids = [e["id"] for e in NUMERIC if e["track"] == track]
        out[track] = (sum(i in done for i in ids), len(ids))
    return out
