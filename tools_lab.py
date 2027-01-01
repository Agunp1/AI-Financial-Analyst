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
    # ---------------- Level 2 ----------------
    {"id": "SQL11", "level": 2, "title": "Moving average", "skill": "AVG() OVER (ROWS BETWEEN …)",
     "task": "From `prices`, compute SPY's 20-day moving average of close (the current day and the 19 before it). "
             "Return the latest date and its moving average.",
     "hint": "AVG(close) OVER (ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW), then the newest row",
     "sql": "WITH m AS (SELECT date, AVG(close) OVER (ORDER BY date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW) AS ma20 "
            "FROM prices WHERE symbol = 'SPY') SELECT date, ma20 FROM m ORDER BY date DESC LIMIT 1", "ordered": True,
     "why": "Moving averages smooth noise; traders and chartists compute them constantly."},
    {"id": "SQL12", "level": 2, "title": "Rolling return for every symbol", "skill": "LAG(n), PARTITION BY, ROW_NUMBER",
     "task": "For every symbol in `prices`, return the symbol and its 21-trading-day return on its latest date "
             "(close ÷ close 21 rows earlier − 1).",
     "hint": "LAG(close, 21) OVER (PARTITION BY symbol ORDER BY date) and ROW_NUMBER() OVER (PARTITION BY symbol "
             "ORDER BY date DESC) = 1",
     "sql": "WITH r AS (SELECT symbol, close / LAG(close, 21) OVER (PARTITION BY symbol ORDER BY date) - 1 AS ret21, "
            "ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY date DESC) AS rn FROM prices) "
            "SELECT symbol, ret21 FROM r WHERE rn = 1", "ordered": False,
     "why": "One-month returns across a list is the core of a momentum screen."},
    {"id": "SQL13", "level": 2, "title": "Missing data", "skill": "NULL handling, SUM(CASE …)",
     "task": "For each sector in `companies`, return the sector, the number of companies and how many have a missing "
             "pe_ratio (NULL).",
     "hint": "COUNT(*) and SUM(CASE WHEN pe_ratio IS NULL THEN 1 ELSE 0 END), GROUP BY sector",
     "sql": "SELECT sector, COUNT(*) AS n, SUM(CASE WHEN pe_ratio IS NULL THEN 1 ELSE 0 END) AS missing_pe "
            "FROM companies GROUP BY sector", "ordered": False,
     "why": "Real data has gaps; checking them before analysis is the first job of any data-heavy role."},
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
    # ================= Level 2 · Python =================
    {"id": "PY7", "level": 2, "track": "Python", "title": "Backtest a trend rule", "skill": "rolling, shift, cumulative return",
     "task": "Backtest on SPY: hold SPY only on days when yesterday's 50-day average was above yesterday's 200-day "
             "average, otherwise hold cash (0% return). Total return of the rule over the file, in percent (2 decimals).",
     "code": "s = df['SPY'].dropna(); r = s.pct_change()\n"
             "sig = (s.rolling(50).mean() > s.rolling(200).mean()).shift(1, fill_value=False)\n"
             "total = (1 + r.where(sig, 0).fillna(0)).prod() - 1\nprint(round(total * 100, 2))",
     "answer": lambda: _trend_backtest("SPY") * 100, "unit": "%", "tol": 0.01,
     "why": "Backtesting a rule without look-ahead (using yesterday's signal) is the core skill of quant and trading roles."},
    {"id": "PY8", "level": 2, "track": "Python", "title": "Regression R²", "skill": "np.corrcoef / OLS",
     "task": "Regress QQQ daily returns on SPY daily returns (common days). What share of QQQ's daily moves does SPY "
             "explain — the R² (3 decimals)?",
     "code": "import numpy as np\np = df[['SPY', 'QQQ']].dropna().pct_change().dropna()\n"
             "print(round(np.corrcoef(p['SPY'], p['QQQ'])[0, 1] ** 2, 3))",
     "answer": lambda: float(_pair("SPY", "QQQ").corr().iloc[0, 1] ** 2), "unit": "", "tol": 0.001,
     "why": "R² tells a PM how much of a position is just market exposure — central to factor models (CFA Level II quant)."},
    {"id": "PY9", "level": 2, "track": "Python", "title": "Rolling volatility", "skill": "rolling().std()",
     "task": "SPY's 63-day (about 3 months) rolling volatility on the latest day, annualized, in percent (2 decimals).",
     "code": "import numpy as np\nr = df['SPY'].dropna().pct_change().dropna()\n"
             "print(round(r.rolling(63).std().iloc[-1] * np.sqrt(252) * 100, 2))",
     "answer": lambda: float(_returns("SPY").rolling(63).std().iloc[-1] * math.sqrt(252) * 100), "unit": "%",
     "tol": 0.01, "why": "Risk changes over time; risk managers watch rolling volatility to resize positions."},
    {"id": "PY10", "level": 2, "track": "Python", "title": "Minimum-variance portfolio", "skill": "Portfolio optimisation",
     "task": "For a portfolio of SPY and AGG (common days), what weight in SPY gives the lowest volatility? Percent, "
             "1 decimal. w = (σ₂² − ρσ₁σ₂) / (σ₁² + σ₂² − 2ρσ₁σ₂), with 1 = SPY, 2 = AGG.",
     "code": "p = df[['SPY', 'AGG']].dropna().pct_change().dropna()\n"
             "s1, s2, rho = p['SPY'].std(), p['AGG'].std(), p.corr().iloc[0, 1]\n"
             "w = (s2**2 - rho*s1*s2) / (s1**2 + s2**2 - 2*rho*s1*s2)\nprint(round(w * 100, 1))",
     "answer": lambda: _min_var_weight("SPY", "AGG") * 100, "unit": "%", "tol": 0.05,
     "why": "Optimisers start from exactly this trade-off; PMs must understand what they are doing."},
    {"id": "PY11", "level": 2, "track": "Python", "title": "Historical VaR", "skill": "np.percentile",
     "task": "A 60% SPY / 40% AGG portfolio, rebalanced daily (common days). 1-day 95% historical Value at Risk: the "
             "5th percentile of daily returns, reported as a positive loss in percent (2 decimals).",
     "code": "import numpy as np\np = df[['SPY', 'AGG']].dropna().pct_change().dropna()\n"
             "port = 0.6 * p['SPY'] + 0.4 * p['AGG']\nprint(round(-np.percentile(port, 5) * 100, 2))",
     "answer": lambda: _hist_var(0.6, "SPY", "AGG") * 100, "unit": "%", "tol": 0.01,
     "why": "VaR is the headline number of every bank and fund risk report."},
    {"id": "PY12", "level": 2, "track": "Python", "title": "Sharpe ratio", "skill": "Excess return ÷ volatility",
     "task": "SPY's Sharpe ratio (2 decimals): (mean daily return × 252 − risk-free rate) ÷ (std × √252), using the "
             "3-month Treasury rate shown below as the risk-free rate.",
     "detail": lambda: f"Risk-free rate to use: {_rf():.4f} (3-month Treasury yield, as a decimal).",
     "code": "import numpy as np\nr = df['SPY'].dropna().pct_change().dropna()\nrf = <rate shown>\n"
             "print(round((r.mean() * 252 - rf) / (r.std() * np.sqrt(252)), 2))",
     "answer": lambda: _sharpe("SPY"), "unit": "", "tol": 0.01,
     "why": "The Sharpe ratio is how every fund's risk-adjusted performance is compared."},
    # ================= Level 2 · Excel modelling =================
    {"id": "XL8", "level": 2, "track": "Excel", "title": "Sensitivity table", "skill": "Data Table (What-If Analysis)",
     "task": "Using the FM1 DCF set-up for the company on the 'Company' sheet, build a WACC × terminal-growth data table "
             "(WACC 8–10%, growth 2–3%). What is the value per share at WACC 10% and terminal growth 2.0%? ($, 2 dp)",
     "code": "Build the DCF on one sheet, then Data ▸ What-If Analysis ▸ Data Table\n"
             "Row input = terminal growth cell, column input = WACC cell",
     "answer": lambda: dcf_value_per_share({**dcf_company(), "wacc": 0.10, "terminal": 0.02}), "unit": "$",
     "tol": 0.01, "rel": 0.005, "why": "Every valuation is shown as a range; the sensitivity table is in every pitch book."},
    {"id": "XL9", "level": 2, "track": "Excel", "title": "Bull case scenario", "skill": "Scenario analysis",
     "task": "Same DCF, but in a bull case free cash flow grows 8% a year for 5 years (WACC 9%, terminal 2.5%). Value "
             "per share? ($, 2 dp)",
     "code": "Add a scenario switch (bear 2% / base 5% / bull 8%) with CHOOSE or INDEX, feed the growth cell",
     "answer": lambda: dcf_value_per_share({**dcf_company(), "growth": 0.08}), "unit": "$", "tol": 0.01, "rel": 0.005,
     "why": "Bear/base/bull cases show investors what has to go right — and wrong."},
    {"id": "XL10", "level": 2, "track": "Excel", "title": "Next-year EPS forecast", "skill": "Driver-based forecast",
     "task": "From the 'Company' sheet: next-year revenue = revenue × (1 + revenue growth); operating income = revenue "
             "× the current operating margin; net income = operating income × (1 − 21% tax); EPS = net income ÷ "
             "shares. What is forecast EPS? ($, 2 dp — a simplified model that ignores interest and other income)",
     "code": "margin = operating_income / revenue\nEPS = revenue*(1+growth)*margin*(1-0.21)/shares",
     "answer": lambda: _eps_forecast(), "unit": "$", "tol": 0.01, "rel": 0.005,
     "why": "Analysts' earnings forecasts are driver-based models like this, rolled into valuation."},
    {"id": "XL11", "level": 2, "track": "Excel", "title": "Quick LBO", "skill": "Debt schedule, MOIC, IRR",
     "task": "Sheet 'LBO' (illustrative deal): EBITDA $10m bought at 10× with 5× debt at 8% and 2% fees. EBITDA grows "
             "5% a year for 5 years. Each year cash = 50% of EBITDA − interest × (1 − 25% tax) repays debt. Exit at "
             "10×. Equity IRR = MOIC^(1/5) − 1. IRR in percent (2 dp).",
     "code": "Entry equity = EV × 1.02 − debt\nYear t: EBITDA×1.05; interest = debt×8%; cash = 0.5×EBITDA − interest×0.75;"
             " debt −= cash\nExit equity = EBITDA₅ × 10 − debt₅; MOIC = exit ÷ entry equity",
     "answer": lambda: _lbo_irr() * 100, "unit": "%", "tol": 0.01,
     "why": "The LBO is the standard PE interview test and a core PE analyst model."},
    {"id": "XL12", "level": 2, "track": "Excel", "title": "Lease on the balance sheet (IFRS 16)", "skill": "PV, IFRS vs US GAAP",
     "task": "Sheet 'Lease' (illustrative): a lease with 5 annual payments of $100m (paid at each year end), discount "
             "rate 6%. Under IFRS 16 (and US GAAP ASC 842) the lease goes on the balance sheet at the present value of "
             "the payments. What is the lease liability on day 1? ($m, 2 dp)",
     "code": "=PV(6%, 5, -100)   → lease liability\nIFRS 16: rent leaves operating costs (EBITDA rises); "
             "US GAAP operating lease: straight-line lease cost stays in operating costs",
     "answer": lambda: 100 * (1 - 1.06 ** -5) / 0.06, "unit": "$m", "tol": 0.01,
     "why": "Lease treatment changes EBITDA and debt ratios — analysts adjust for it when comparing IFRS and US GAAP "
            "companies (CFA Level II FSA)."},
    {"id": "XL13", "level": 2, "track": "Excel", "title": "FIFO vs LIFO inventory", "skill": "Inventory accounting",
     "task": "Sheet 'Inventory' (illustrative): start with 100 units at $10, buy 100 at $12 and 100 at $14, sell 150. "
             "How much higher is cost of goods sold under LIFO than FIFO? ($) LIFO is allowed under US GAAP but not "
             "IFRS.",
     "code": "FIFO COGS = 100×10 + 50×12\nLIFO COGS = 100×14 + 50×12\nDifference = LIFO − FIFO",
     "answer": lambda: (100 * 14 + 50 * 12) - (100 * 10 + 50 * 12), "unit": "$", "tol": 0.5,
     "why": "When prices rise LIFO lowers profit and taxes; analysts restate LIFO companies to compare with IFRS peers."},
    # ================= Level 2 · Data hunting (free equivalents of terminal work) =================
    {"id": "DH1", "level": 2, "track": "Data", "title": "US unemployment rate (FRED)", "skill": "Finding official data",
     "task": "Find the latest US unemployment rate on FRED. Go to fred.stlouisfed.org → search 'UNRATE' → read the "
             "latest observation (%, 1 decimal).",
     "detail": lambda: f"Use the reading for {_econ_row('us', 'Unemployment rate')['as_of'][:7]}.",
     "code": "fred.stlouisfed.org/series/UNRATE — the value and date are at the top of the page",
     "answer": lambda: float(_econ_row("us", "Unemployment rate")["latest"]), "unit": "%", "tol": 0.05,
     "why": "Knowing the official source of each number is how analysts check data before it goes in a note."},
    {"id": "DH2", "level": 2, "track": "Data", "title": "10-year Treasury yield on a date (FRED)", "skill": "Historical data lookup",
     "task": "Find the 10-year US Treasury yield (FRED series DGS10) on the date shown below (%, 2 decimals).",
     "detail": lambda: f"Date: {_dgs10_date()}",
     "code": "fred.stlouisfed.org/series/DGS10 → View data / Download (CSV) → find the date",
     "answer": lambda: _dgs10_value(), "unit": "%", "tol": 0.005,
     "why": "Pulling a historical rate for a valuation date is a routine task for analysts and auditors."},
    {"id": "DH3", "level": 2, "track": "Data", "title": "Apple's shares outstanding (SEC EDGAR)", "skill": "Reading filings",
     "task": "On SEC EDGAR, find Apple's shares outstanding on the cover page of its latest 10-Q or 10-K "
             "(billions, 3 decimals). sec.gov → Search filings → 'Apple' → latest 10-Q/10-K → cover page.",
     "code": "The cover page says: 'shares of common stock … were issued and outstanding as of <date>'",
     "answer": lambda: _aapl_shares() / 1e9, "unit": "bn", "tol": 0.001, "rel": 0.01,
     "why": "Share counts drive per-share values; analysts take them from the filing, not a website."},
    {"id": "DH4", "level": 2, "track": "Data", "title": "RBI policy repo rate (RBI)", "skill": "Central bank data",
     "task": "Find India's current policy repo rate on the Reserve Bank of India's website (rbi.org.in → Current Rates) "
             "(%, 2 decimals).",
     "code": "rbi.org.in home page → 'Policy Rates' card, or Current Rates → Policy Repo Rate",
     "answer": lambda: float(_econ_row("india", "Policy repo rate")["latest"]), "unit": "%", "tol": 0.005,
     "why": "Policy rates set borrowing costs; analysts quote them from the central bank itself."},
    {"id": "DH5", "level": 2, "track": "Data", "title": "India GDP growth (World Bank)", "skill": "International data",
     "task": "Find India's real GDP growth for the latest year on the World Bank data site (data.worldbank.org → "
             "search 'GDP growth (annual %)' → India) (%, 1 decimal).",
     "detail": lambda: f"Use the year {_econ_row('india', 'GDP growth (annual)')['as_of'][:4]}.",
     "code": "data.worldbank.org/indicator/NY.GDP.MKTP.KD.ZG?locations=IN",
     "answer": lambda: float(_econ_row("india", "GDP growth (annual)")["latest"]), "unit": "%", "tol": 0.05,
     "why": "Cross-country work starts from comparable international sources such as the World Bank and IMF."},
    {"id": "DH6", "level": 2, "track": "Data", "title": "India CPI inflation (MOSPI)", "skill": "National statistics",
     "task": "Find India's all-India CPI inflation (Combined, General index, base 2012) for the month shown below on "
             "MOSPI's eSankhyiki portal (esankhyiki.mospi.gov.in → CPI) (%, 2 decimals).",
     "detail": lambda: f"Month: {pd.Timestamp(_econ_row('india', 'CPI inflation (y/y, base 2012)')['as_of']):%B %Y}",
     "code": "eSankhyiki → Consumer Price Index → All India · Combined · General Index → inflation for the month",
     "answer": lambda: float(_econ_row("india", "CPI inflation (y/y, base 2012)")["latest"]), "unit": "%",
     "tol": 0.005, "why": "National statistics offices are the primary source behind every inflation headline."},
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


def _trend_backtest(symbol: str) -> float:
    s = practice_prices()[symbol].dropna()
    r = s.pct_change()
    sig = (s.rolling(50).mean() > s.rolling(200).mean()).shift(1, fill_value=False)
    return float((1 + r.where(sig, 0).fillna(0)).prod() - 1)


def _min_var_weight(a: str, b: str) -> float:
    p = _pair(a, b)
    s1, s2, rho = p[a].std(), p[b].std(), p.corr().iloc[0, 1]
    return float((s2 ** 2 - rho * s1 * s2) / (s1 ** 2 + s2 ** 2 - 2 * rho * s1 * s2))


def _hist_var(w: float, a: str, b: str) -> float:
    p = _pair(a, b)
    return float(-np.percentile(w * p[a] + (1 - w) * p[b], 5))


def _rf(base: Path = BASE_DIR) -> float:
    c = _csv("day76c_yield_curve.csv", base).set_index("maturity")
    if "3M" not in c.index:
        raise MissingData("No 3-month Treasury yield saved.")
    return round(float(c.at["3M", "yield_pct"]) / 100, 4)


def _sharpe(symbol: str) -> float:
    r = _returns(symbol)
    return float((r.mean() * 252 - _rf()) / (r.std() * math.sqrt(252)))


def _company_row(base: Path = BASE_DIR) -> pd.Series:
    m = _csv("day76_fundamental_metrics.csv", base).set_index("ticker")
    ticker = dcf_company(base)["ticker"]
    return m.loc[ticker]


def _eps_forecast(base: Path = BASE_DIR) -> float:
    r = _company_row(base)
    margin = float(r["operating_income_ttm"]) / float(r["revenue_ttm"])
    return float(r["revenue_ttm"]) * (1 + float(r["revenue_growth"])) * margin * (1 - 0.21) / float(r["shares_outstanding"])


def _lbo_irr() -> float:
    import private_markets as pm
    return float(pm.lbo(10e6, 10.0, 5.0, 0.08, 0.05, 5, 10.0)["irr"])


def _econ_row(country: str, indicator: str, base: Path = BASE_DIR) -> pd.Series:
    e = _csv(f"day95_{country}_economy.csv", base).set_index("indicator")
    if indicator not in e.index:
        raise MissingData(f"{indicator} is not in the saved {country} economy data.")
    return e.loc[indicator]


def _dgs10_series(base: Path = BASE_DIR) -> pd.Series:
    h = _csv("day76c_fred_daily_history.csv", base)
    s = h.set_index("date")["DGS10"].dropna()
    if len(s) < 30:
        raise MissingData("Not enough saved 10-year yield history.")
    return s


def _dgs10_date() -> str:
    return str(_dgs10_series().index[-30])


def _dgs10_value() -> float:
    s = _dgs10_series()
    return float(s.iloc[-30])


def _aapl_shares(base: Path = BASE_DIR) -> float:
    m = _csv("day76_fundamental_metrics.csv", base).set_index("ticker")
    if "AAPL" not in m.index:
        raise MissingData("Apple is not in the saved SEC data.")
    return float(m.at["AAPL", "shares_outstanding"])


def detail(exercise: dict) -> str:
    fn = exercise.get("detail")
    if fn is None:
        return ""
    try:
        return fn()
    except MissingData as exc:
        return f"({exc})"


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
    # Level 2 sheets
    co = wb.create_sheet("Company")
    c, r = dcf_company(base), _company_row(base)
    co.append(["item", "value", "note"])
    for label, value, note in (
            ("ticker", c["ticker"], c["name"]),
            ("free cash flow (TTM)", c["fcf"], "operating cash flow − capex, SEC filings"),
            ("total debt", c["debt"], ""), ("cash", c["cash"], ""), ("shares outstanding", c["shares"], ""),
            ("price", c["price"], "latest saved"), ("revenue (TTM)", float(r["revenue_ttm"]), ""),
            ("operating income (TTM)", float(r["operating_income_ttm"]), ""),
            ("revenue growth (y/y)", float(r["revenue_growth"]), ""),
            ("DCF: FCF growth years 1–5", 0.05, "bear 0.02 / base 0.05 / bull 0.08"),
            ("DCF: terminal growth", 0.025, ""), ("DCF: WACC", 0.09, "")):
        co.append([label, value, note])
    lb = wb.create_sheet("LBO")
    for row in (("item", "value"), ("entry EBITDA ($m)", 10), ("entry multiple", 10), ("debt multiple", 5),
                ("interest rate", 0.08), ("fees (% of EV)", 0.02), ("EBITDA growth", 0.05), ("years", 5),
                ("exit multiple", 10), ("cash conversion (of EBITDA)", 0.5), ("tax rate", 0.25),
                ("note", "Illustrative deal for practice")):
        lb.append(list(row))
    le = wb.create_sheet("Lease")
    for row in (("item", "value"), ("annual payment ($m, year end)", 100), ("years", 5), ("discount rate", 0.06),
                ("note", "Illustrative lease")):
        le.append(list(row))
    inv = wb.create_sheet("Inventory")
    for row in (("event", "units", "cost per unit ($)"), ("opening inventory", 100, 10), ("purchase 1", 100, 12),
                ("purchase 2", 100, 14), ("units sold", 150, None), ("note", "Illustrative", None)):
        inv.append(list(row))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ==============================================================
# PROGRESS
# ==============================================================

TRACKS = ["SQL", "Python", "Excel", "Modelling", "Data"]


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
