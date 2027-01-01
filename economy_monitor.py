"""
Day 95 — Economy monitor: the US and Indian economies, kept separate, from
free official sources.

US (FRED public CSV, no key)
  growth      real GDP (q/q annualized), industrial production, retail sales
  inflation   CPI y/y and its 3-month annualized trend, core PCE (the Fed's gauge)
  jobs        unemployment, payrolls, jobless claims (4-week average)
  rates       fed funds, 10-year Treasury, 3m–10y curve
  conditions  high-yield spread, Chicago Fed financial conditions (NFCI), sentiment
  signals     recession watch (curve inversion, Sahm rule, recession probability,
              claims trend), inflation vs the 2% goal, financial conditions

India (official sources, no key)
  MOSPI API      CPI headline and food inflation (base 2012 series), IIP growth
  RBI website    policy repo, SDF, MSF, bank rate, CRR, SLR (current rates card)
  World Bank API GDP growth, CPI inflation, unemployment, current account,
                 forex reserves (annual)
  FRED           10-year government bond yield, rupee per dollar
  signals        inflation vs RBI's 4% target (2–6% band), real repo rate,
                 growth vs its recent average, rupee over a year

Every row carries its source and as-of date; a series the source stopped
publishing is flagged "Stale", not hidden. Nothing is invented: a failed fetch
leaves the row out and the previous files in place.

Outputs: day95_us_economy.csv, day95_us_signals.csv, day95_us_history.csv,
         day95_india_economy.csv, day95_india_signals.csv, day95_india_history.csv,
         day95_validation_summary.csv

Usage:  python economy_monitor.py
Research and education only. Not investment advice.
"""

from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
OUT = {"us": "day95_us_economy.csv", "us_signals": "day95_us_signals.csv", "us_history": "day95_us_history.csv",
       "india": "day95_india_economy.csv", "india_signals": "day95_india_signals.csv",
       "india_history": "day95_india_history.csv", "validation": "day95_validation_summary.csv"}
STALE_DAYS = {"D": 30, "W": 30, "M": 120, "Q": 200, "A": 550}
TIMEOUT = 60


# ==============================================================
# FETCHERS (replaceable in tests)
# ==============================================================

def _get(url: str, params: Optional[dict] = None) -> str:
    import requests
    response = requests.get(url, params=params, timeout=TIMEOUT)      # default client header (FRED rejects custom ones)
    response.raise_for_status()
    return response.text


def fred(series_id: str) -> pd.Series:
    text = _get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": series_id})
    df = pd.read_csv(io.StringIO(text))
    date_col = "observation_date" if "observation_date" in df.columns else df.columns[0]
    s = pd.Series(pd.to_numeric(df[series_id], errors="coerce").values, index=pd.to_datetime(df[date_col]))
    return s.dropna()


def worldbank(indicator: str, country: str = "IND") -> pd.Series:
    data = json.loads(_get(f"https://api.worldbank.org/v2/country/{country}/indicator/{indicator}",
                           {"format": "json", "per_page": 80}))
    rows = data[1] if len(data) > 1 and data[1] else []
    s = pd.Series({pd.Timestamp(f"{r['date']}-12-31"): r["value"] for r in rows if r.get("value") is not None})
    return s.sort_index().astype(float)


def mospi(endpoint: str, params: dict, max_pages: int = 40) -> List[dict]:
    """Pages of a MOSPI API query (public, no key); `max_pages=1` reads only the first page."""
    rows, page = [], 1
    while True:
        data = json.loads(_get(f"https://api.mospi.gov.in/api/{endpoint}", {**params, "Format": "JSON", "page": page}))
        rows += data.get("data") or []
        meta = data.get("meta_data") or data
        if page >= int(meta.get("totalPages") or 1) or page >= max_pages:
            return rows
        page += 1


def rbi_rates() -> Dict[str, float]:
    """Current policy rates and reserve ratios from the RBI home page's rates card."""
    html = _get("https://www.rbi.org.in/")
    rates = {}
    for label, value in re.findall(r'\{"label":"([^"]{2,60})","value":"([0-9.]+)%"', html):
        rates.setdefault(label, float(value))
    return rates


@dataclass
class Sources:
    fred: Callable[[str], pd.Series] = fred
    worldbank: Callable[[str], pd.Series] = worldbank
    mospi: Callable[..., List[dict]] = mospi
    rbi: Callable[[], Dict[str, float]] = rbi_rates


def _safe(fn, *args, default=None):
    try:
        return fn(*args)
    except Exception:
        return default


# ==============================================================
# HELPERS
# ==============================================================

def yoy(s: pd.Series, periods: int = 12) -> pd.Series:
    return (s / s.shift(periods) - 1) * 100


def annualized(s: pd.Series, months: int = 3) -> pd.Series:
    return ((s / s.shift(months)) ** (12 / months) - 1) * 100


def _status(as_of: pd.Timestamp, freq: str, today: pd.Timestamp) -> str:
    age = (today - as_of).days
    return "Current" if age <= STALE_DAYS[freq] else f"Stale — last published {as_of:%b %Y}"


def _row(rows: list, category: str, indicator: str, s: Optional[pd.Series], unit: str, source: str, freq: str,
         today: pd.Timestamp, plain: Callable[[float, Optional[float]], str], digits: int = 2) -> None:
    if s is None or len(s.dropna()) == 0:
        return
    s = s.dropna()
    latest = float(s.iloc[-1])
    previous = float(s.iloc[-2]) if len(s) > 1 else None
    rows.append({"category": category, "indicator": indicator, "latest": round(latest, digits),
                 "previous": round(previous, digits) if previous is not None else None,
                 "change": round(latest - previous, digits) if previous is not None else None,
                 "unit": unit, "as_of": s.index[-1].date().isoformat(), "source": source,
                 "status": _status(s.index[-1], freq, today), "plain": plain(latest, previous)})


def _dir(latest: float, previous: Optional[float], up: str = "up", down: str = "down", flat: str = "unchanged") -> str:
    if previous is None or abs(latest - previous) < 1e-9:
        return flat
    return up if latest > previous else down


# ==============================================================
# UNITED STATES
# ==============================================================

US_SERIES = ["GDPC1", "INDPRO", "RSAFS", "CPIAUCSL", "PCEPILFE", "UNRATE", "PAYEMS", "ICSA", "FEDFUNDS", "DGS10",
             "T10Y3M", "BAMLH0A0HYM2", "NFCI", "UMCSENT", "SAHMREALTIME", "RECPROUSM156N"]


def build_us(raw: Dict[str, pd.Series], today: pd.Timestamp):
    rows: list = []
    g = raw.get
    gdp = ((g("GDPC1") / g("GDPC1").shift(1)) ** 4 - 1) * 100 if g("GDPC1") is not None else None
    _row(rows, "Growth", "Real GDP growth (q/q annualized)", gdp, "%", "FRED GDPC1", "Q", today,
         lambda v, p: f"The US economy grew at a {v:.1f}% yearly pace last quarter ({_dir(v, p, 'faster', 'slower')} "
                      "than the quarter before).")
    _row(rows, "Growth", "Industrial production (y/y)", yoy(g("INDPRO")) if g("INDPRO") is not None else None, "%",
         "FRED INDPRO", "M", today, lambda v, p: f"Factories, mines and utilities produced {v:+.1f}% versus a year ago.")
    _row(rows, "Growth", "Retail sales (y/y)", yoy(g("RSAFS")) if g("RSAFS") is not None else None, "%", "FRED RSAFS",
         "M", today, lambda v, p: f"Shoppers spent {v:+.1f}% more than a year ago (before inflation).")
    cpi = g("CPIAUCSL")
    _row(rows, "Inflation", "CPI inflation (y/y)", yoy(cpi) if cpi is not None else None, "%", "FRED CPIAUCSL", "M",
         today, lambda v, p: f"Prices are {v:.1f}% higher than a year ago ({_dir(v, p, 'rising faster', 'rising slower')}"
                             " than last month's reading).")
    _row(rows, "Inflation", "CPI inflation (3-month annualized)", annualized(cpi) if cpi is not None else None, "%",
         "FRED CPIAUCSL", "M", today, lambda v, p: f"Over the last 3 months prices rose at a {v:.1f}% yearly pace — the "
                                                  "most recent trend.")
    _row(rows, "Inflation", "Core PCE inflation (y/y)", yoy(g("PCEPILFE")) if g("PCEPILFE") is not None else None, "%",
         "FRED PCEPILFE", "M", today, lambda v, p: f"The Fed's preferred inflation measure is {v:.1f}% (goal: 2%).")
    _row(rows, "Jobs", "Unemployment rate", g("UNRATE"), "%", "FRED UNRATE", "M", today,
         lambda v, p: f"{v:.1f}% of people looking for work do not have a job ({_dir(v, p)} from last month).", 1)
    pay = g("PAYEMS").diff() if g("PAYEMS") is not None else None
    _row(rows, "Jobs", "Payrolls (monthly change, thousands)", pay, "k", "FRED PAYEMS", "M", today,
         lambda v, p: f"Employers added {v:,.0f} thousand jobs last month." if v >= 0 else
         f"Employers cut {abs(v):,.0f} thousand jobs last month.", 0)
    claims = g("ICSA").rolling(4).mean() if g("ICSA") is not None else None
    _row(rows, "Jobs", "Jobless claims (4-week average)", claims, "people", "FRED ICSA", "W", today,
         lambda v, p: f"About {v:,.0f} people a week are filing new unemployment claims.", 0)
    _row(rows, "Rates", "Fed funds rate", g("FEDFUNDS"), "%", "FRED FEDFUNDS", "M", today,
         lambda v, p: f"The Federal Reserve's policy rate is {v:.2f}% — the base cost of borrowing.")
    _row(rows, "Rates", "10-year Treasury yield", g("DGS10"), "%", "FRED DGS10", "D", today,
         lambda v, p: f"Lending to the US government for 10 years pays {v:.2f}% a year.")
    _row(rows, "Rates", "Yield curve: 10-year minus 3-month", g("T10Y3M"), "pp", "FRED T10Y3M", "D", today,
         lambda v, p: ("Long-term rates are below short-term rates (an inverted curve) — historically a recession "
                       "warning." if v < 0 else f"Long-term rates are {v:.2f} points above short-term rates (normal)."))
    _row(rows, "Conditions", "High-yield credit spread", g("BAMLH0A0HYM2"), "pp", "FRED BAMLH0A0HYM2", "D", today,
         lambda v, p: f"Riskier companies pay {v:.2f} percentage points more than the government to borrow.")
    _row(rows, "Conditions", "Financial conditions (NFCI)", g("NFCI"), "index", "FRED NFCI", "W", today,
         lambda v, p: ("Credit and markets are easier than average (below zero)." if v < 0 else
                       "Credit and markets are tighter than average (above zero)."), 3)
    _row(rows, "Conditions", "Consumer sentiment (Michigan)", g("UMCSENT"), "index", "FRED UMCSENT", "M", today,
         lambda v, p: f"Consumer confidence reads {v:.1f} ({_dir(v, p, 'better', 'worse')} than last month).", 1)
    table = pd.DataFrame(rows)

    signals = []

    def sig(group, name, value, flag, meaning, source):
        signals.append({"group": group, "signal": name, "value": value, "flag": flag, "meaning": meaning,
                        "source": source})

    t10 = g("T10Y3M")
    if t10 is not None and len(t10):
        inv = float(t10.iloc[-1]) < 0
        sig("Recession watch", "Yield curve inverted (10y < 3m)", round(float(t10.iloc[-1]), 2), "Warning" if inv else "OK",
            "An inverted curve has come before most US recessions." if inv else "The curve is positively sloped.",
            "FRED T10Y3M")
    sahm = g("SAHMREALTIME")
    if sahm is not None and len(sahm):
        v = float(sahm.iloc[-1])
        sig("Recession watch", "Sahm rule (unemployment rise)", round(v, 2), "Warning" if v >= 0.5 else "OK",
            "Unemployment has risen 0.5 points or more from its low — a classic recession trigger." if v >= 0.5 else
            "Unemployment has not risen enough to trigger the Sahm rule (0.5).", "FRED SAHMREALTIME")
    prob = g("RECPROUSM156N")
    if prob is not None and len(prob):
        v = float(prob.iloc[-1])
        sig("Recession watch", "Recession probability (model)", round(v, 1), "Warning" if v >= 30 else "OK",
            f"A research model puts the chance the US is in recession at {v:.0f}%.", "FRED RECPROUSM156N")
    if g("ICSA") is not None and len(g("ICSA")) > 60:
        c4 = g("ICSA").rolling(4).mean().dropna()
        low = float(c4.iloc[-52:].min())
        rise = float(c4.iloc[-1]) / low - 1
        sig("Recession watch", "Jobless claims vs 1-year low", round(rise * 100, 1), "Warning" if rise > 0.2 else "OK",
            f"New claims are {rise:.0%} above their low of the past year" + (" — layoffs are picking up." if rise > 0.2
                                                                              else "."), "FRED ICSA")
    if cpi is not None and len(cpi) > 15:
        y, tr = float(yoy(cpi).iloc[-1]), float(annualized(cpi).iloc[-1])
        flag = "OK" if y <= 2.5 else "Watch" if y <= 3.5 else "Warning"
        sig("Inflation", "CPI vs the 2% goal", round(y, 2), flag,
            f"Inflation is {y:.1f}%; the recent 3-month pace is {tr:.1f}% — " +
            ("steady." if abs(tr - y) < 0.25 else "cooling." if tr < y else "heating up."), "FRED CPIAUCSL")
    nfci = g("NFCI")
    if nfci is not None and len(nfci):
        v = float(nfci.iloc[-1])
        sig("Financial conditions", "Chicago Fed NFCI", round(v, 3), "OK" if v < 0 else "Watch",
            "Easier than average: credit is flowing." if v < 0 else "Tighter than average: credit is harder to get.",
            "FRED NFCI")
    hy = g("BAMLH0A0HYM2")
    if hy is not None and len(hy) > 250:
        pct = float((hy.iloc[-1260:] <= hy.iloc[-1]).mean())
        sig("Financial conditions", "High-yield spread percentile (5y)", round(pct * 100, 0),
            "Watch" if pct > 0.8 else "OK", f"Credit spreads are wider than on {pct:.0%} of days in the last 5 years" +
            (" — lenders want more reward for risk." if pct > 0.8 else "."),
            "FRED BAMLH0A0HYM2")
    signals = pd.DataFrame(signals)

    hist = {}
    for name, s in (("cpi_yoy", yoy(cpi) if cpi is not None else None), ("unemployment", g("UNRATE")),
                    ("fed_funds", g("FEDFUNDS")), ("t10y3m", g("T10Y3M")), ("hy_spread", g("BAMLH0A0HYM2"))):
        if s is not None and len(s):
            hist[name] = s.resample("ME").last()
    history = pd.DataFrame(hist)
    if len(history):
        history = history[history.index >= today - pd.DateOffset(years=10)]
    return table, signals, history


# ==============================================================
# INDIA
# ==============================================================

MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], start=1)}
WB = {"NY.GDP.MKTP.KD.ZG": "GDP growth (annual)", "FP.CPI.TOTL.ZG": "CPI inflation (annual)",
      "SL.UEM.TOTL.ZS": "Unemployment rate (annual, ILO)", "BN.CAB.XOKA.GD.ZS": "Current account (% of GDP)",
      "FI.RES.TOTL.CD": "Forex reserves (US$ bn)"}


def _month_series(rows: List[dict], value: str, filt: Callable[[dict], bool]) -> pd.Series:
    out = {}
    for r in rows:
        if filt(r) and r.get(value) not in (None, "") and r.get("month") in MONTHS:
            out[pd.Timestamp(int(r["year"]), MONTHS[r["month"]], 1)] = float(r[value])
    return pd.Series(out).sort_index()


def build_india(src: Sources, today: pd.Timestamp, analytics: Optional[pd.DataFrame] = None):
    rows: list = []
    year = today.year
    cpi_rows = []
    for y in (year - 1, year):
        cpi_rows += _safe(src.mospi, "cpi/getCPIIndex", {"base_year": "2012", "series": "Current", "year": str(y),
                                                         "state_code": "99"}, default=[]) or []
    if not cpi_rows or max((int(r["year"]) for r in cpi_rows), default=0) < year - 1:
        cpi_rows += _safe(src.mospi, "cpi/getCPIIndex", {"base_year": "2012", "series": "Current",
                                                         "year": str(year - 2), "state_code": "99"}, default=[]) or []
    comb = lambda g: (lambda r: r.get("sector") == "Combined" and r.get("group") == g)
    cpi = _month_series(cpi_rows, "inflation", comb("General"))
    food = _month_series(cpi_rows, "inflation", comb("Consumer Food Price"))
    _row(rows, "Inflation", "CPI inflation (y/y, base 2012)", cpi, "%", "MOSPI CPI API", "M", today,
         lambda v, p: f"Consumer prices in India were {v:.1f}% higher than a year earlier (RBI's target is 4%).")
    _row(rows, "Inflation", "Food inflation (y/y)", food, "%", "MOSPI CPI API", "M", today,
         lambda v, p: f"Food prices changed {v:+.1f}% versus a year earlier — food is a big share of family budgets.")
    # WPI is not read: the MOSPI WPI endpoint returns only its latest month whatever year is asked, so a
    # year-on-year change cannot be computed from it (stated in FINANCE_AUDIT.md).
    iip_rows = []
    for y in (year - 1, year):
        iip_rows += _safe(src.mospi, "iip/getIIPMonthly", {"base_year": "2011-12", "year": str(y)}, default=[]) or []
    iip = _month_series(iip_rows, "growth_rate", lambda r: r.get("type") == "General")
    _row(rows, "Growth", "Industrial production growth (IIP, y/y)", iip, "%", "MOSPI IIP API", "M", today,
         lambda v, p: f"Indian factories, mines and power plants produced {v:+.1f}% versus a year earlier.")
    wb = {code: _safe(src.worldbank, code) for code in WB}
    _row(rows, "Growth", "GDP growth (annual)", wb.get("NY.GDP.MKTP.KD.ZG"), "%", "World Bank", "A", today,
         lambda v, p: f"India's economy grew {v:.1f}% in its latest full year ({_dir(v, p, 'faster', 'slower')} than "
                      "the year before).", 1)
    _row(rows, "Jobs", "Unemployment rate (annual, ILO)", wb.get("SL.UEM.TOTL.ZS"), "%", "World Bank", "A", today,
         lambda v, p: f"About {v:.1f}% of India's workforce was unemployed (ILO estimate, yearly).", 1)
    _row(rows, "External", "Current account (% of GDP)", wb.get("BN.CAB.XOKA.GD.ZS"), "%", "World Bank", "A", today,
         lambda v, p: (f"India spent {abs(v):.1f}% of GDP more abroad than it earned (a deficit)." if v < 0 else
                       f"India earned {v:.1f}% of GDP more abroad than it spent (a surplus)."), 1)
    res = wb.get("FI.RES.TOTL.CD")
    _row(rows, "External", "Forex reserves (US$ bn)", res / 1e9 if res is not None else None, "US$ bn", "World Bank",
         "A", today, lambda v, p: f"RBI held about ${v:,.0f} billion of foreign reserves at the end of the year.", 0)
    rates = _safe(src.rbi, default={}) or {}
    stamp = pd.Series([0.0], index=[today])
    for label, key in (("Policy repo rate", "Policy Repo Rate"), ("Standing deposit facility rate",
                                                                  "Standing Deposit Facility (SDF) Rate"),
                       ("Marginal standing facility rate", "Marginal Standing Facility (MSF) Rate"),
                       ("Cash reserve ratio (CRR)", "CRR"), ("Statutory liquidity ratio (SLR)", "SLR")):
        if key in rates:
            _row(rows, "Rates", label, stamp.replace(0.0, rates[key]), "%", "RBI website (current rates)", "D", today,
                 (lambda v, p, lab=label: f"The RBI's policy repo rate is {v:.2f}% — the rate banks pay to borrow from "
                                          "the RBI, which drives loan and deposit rates." if lab == "Policy repo rate"
                  else f"{lab}: {v:.2f}%."))
    g10 = _safe(src.fred, "INDIRLTLT01STM")
    _row(rows, "Rates", "10-year government bond yield", g10, "%", "FRED (OECD) INDIRLTLT01STM", "M", today,
         lambda v, p: f"Lending to the Indian government for 10 years pays about {v:.2f}% a year.")
    inr = _safe(src.fred, "DEXINUS")
    _row(rows, "External", "Rupees per US dollar", inr, "INR", "FRED (Federal Reserve) DEXINUS", "D", today,
         lambda v, p: f"One US dollar costs about ₹{v:,.2f}.")
    table = pd.DataFrame(rows)

    signals = []

    def sig(group, name, value, flag, meaning, source):
        signals.append({"group": group, "signal": name, "value": value, "flag": flag, "meaning": meaning,
                        "source": source})

    if len(cpi):
        v = float(cpi.iloc[-1])
        flag = "OK" if 2 <= v <= 6 else "Warning"
        sig("Inflation", "CPI vs RBI target (4%, band 2–6%)", round(v, 2), flag,
            f"Inflation of {v:.1f}% ({cpi.index[-1]:%b %Y}, latest the API serves) is " +
            ("inside" if flag == "OK" else "outside") + " the RBI's 2–6% band.", "MOSPI CPI API")
        if "Policy Repo Rate" in rates:
            real = rates["Policy Repo Rate"] - v
            sig("Rates", "Real repo rate (repo − CPI)", round(real, 2), "OK" if 0 <= real <= 3 else "Watch",
                f"After inflation (CPI as of {cpi.index[-1]:%b %Y}), the RBI's rate is {real:+.1f} points: " +
                ("tight — borrowing is expensive in real terms." if real > 3 else
                 "negative — money is cheap in real terms." if real < 0 else "moderately positive."),
                "RBI + MOSPI")
    gdp = wb.get("NY.GDP.MKTP.KD.ZG")
    if gdp is not None and len(gdp) >= 6:
        last, avg = float(gdp.iloc[-1]), float(gdp.iloc[-6:-1].mean())
        sig("Growth", "GDP growth vs its 5-year average", round(last, 1), "OK" if last >= avg - 1 else "Watch",
            f"Growth of {last:.1f}% compares with a {avg:.1f}% average over the previous five years.", "World Bank")
    if analytics is not None and "INR=X" in analytics.index and pd.notna(analytics.at["INR=X", "return_12m"]):
        move = float(analytics.at["INR=X", "return_12m"])
        sig("External", "Rupee over a year", round(move * 100, 1), "Watch" if move > 0.05 else "OK",
            f"The rupee is {abs(move):.1%} {'weaker' if move > 0 else 'stronger'} against the dollar than a year ago.",
            "day93_india_analytics.csv")
    signals = pd.DataFrame(signals)

    hist = {}
    for name, code in (("gdp_growth", "NY.GDP.MKTP.KD.ZG"), ("cpi_inflation", "FP.CPI.TOTL.ZG")):
        s = wb.get(code)
        if s is not None and len(s):
            hist[name] = s[s.index >= today - pd.DateOffset(years=25)]
    history = pd.DataFrame(hist)
    return table, signals, history


# ==============================================================
# VALIDATION / MAIN
# ==============================================================

def validate(us: pd.DataFrame, india: pd.DataFrame, us_sig: pd.DataFrame, india_sig: pd.DataFrame) -> pd.DataFrame:
    def has_sources(df):
        return bool(len(df)) and bool(df["source"].notna().all()) and bool(df["as_of"].notna().all())
    checks = [
        ("US indicators available", len(us) >= 10, f"{len(us)} indicators"),
        ("India indicators available", len(india) >= 6, f"{len(india)} indicators"),
        ("Every row names its source and as-of date", has_sources(us) and has_sources(india), "provenance"),
        ("Recession and inflation signals computed", len(us_sig) >= 3 and len(india_sig) >= 1,
         f"US {len(us_sig)}, India {len(india_sig)}"),
        ("Stale series are flagged, not hidden",
         bool(pd.concat([us, india])["status"].notna().all()) if len(us) + len(india) else False, "status column"),
    ]
    out = pd.DataFrame(checks, columns=["check", "passed", "details"])
    out["passed_tests"], out["total_tests"] = int(out["passed"].sum()), len(out)
    return out


def run(src: Optional[Sources] = None, today: Optional[pd.Timestamp] = None, out_dir: Path = BASE_DIR,
        verbose: bool = True):
    src = src or Sources()
    today = (today or pd.Timestamp.now()).normalize()
    raw = {s: _safe(src.fred, s) for s in US_SERIES}
    us, us_sig, us_hist = build_us({k: v for k, v in raw.items() if v is not None}, today)
    analytics_path = Path(out_dir) / "day93_india_analytics.csv"
    analytics = pd.read_csv(analytics_path).set_index("symbol") if analytics_path.exists() else None
    india, india_sig, india_hist = build_india(src, today, analytics)
    validation = validate(us, india, us_sig, india_sig)
    out_dir = Path(out_dir)
    if len(us):
        us.to_csv(out_dir / OUT["us"], index=False)
        us_sig.to_csv(out_dir / OUT["us_signals"], index=False)
        us_hist.round(4).to_csv(out_dir / OUT["us_history"], index_label="date")
    if len(india):
        india.to_csv(out_dir / OUT["india"], index=False)
        india_sig.to_csv(out_dir / OUT["india_signals"], index=False)
        india_hist.round(4).to_csv(out_dir / OUT["india_history"], index_label="date")
    if len(us) or len(india):
        validation.to_csv(out_dir / OUT["validation"], index=False)
    if verbose:
        print("VITTANTRA — DAY 95 ECONOMY MONITOR")
        for name, table, sigs in (("United States", us, us_sig), ("India", india, india_sig)):
            print(f"\n{name}: {len(table)} indicators")
            if len(table):
                print(table[["category", "indicator", "latest", "unit", "as_of", "status"]].to_string(index=False))
            if len(sigs):
                print(sigs[["group", "signal", "value", "flag"]].to_string(index=False))
        print(validation[["check", "passed", "details"]].to_string(index=False))
        print(f"\nPassed: {int(validation['passed'].sum())}/{len(validation)}")
        print("Day 95 economy monitor complete. Research and education only.")
    return us, india, us_sig, india_sig, validation


def main() -> None:
    run()


if __name__ == "__main__":
    main()
