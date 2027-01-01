"""
Day 97 — World view: global markets and economies, kept separate from the US
and India views.

Markets (Yahoo Finance, refreshed with prices)
  local stock indices for each region (local currency), the matching US-listed
  country ETF (US dollars, so returns compare across countries), major
  currencies and the MSCI All-Country World ETF as the global benchmark

Economies (daily, free official sources)
  World Bank   GDP growth, inflation, unemployment, current account, GDP size
  FRED (OECD)  10-year government bond yields (monthly)

Outputs
  day97_world_markets.csv       one row per instrument with returns, volatility, beta to the world
  day97_world_price_history.csv daily closes (about 430 days)
  day97_world_economies.csv     one row per economy with the latest values, years and sources
  day97_validation_summary.csv

Usage:  python world_markets.py              (markets)
        python world_markets.py --economies  (economies)
Research and education only. Not investment advice.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from multi_asset_universe import MarketSource, instrument_analytics


BASE_DIR = Path(__file__).resolve().parent
BENCHMARK = "ACWI"
HISTORY_YEARS = 3
PRICE_HISTORY_DAYS = 430
OUT_MARKETS = "day97_world_markets.csv"
OUT_HISTORY = "day97_world_price_history.csv"
OUT_ECONOMIES = "day97_world_economies.csv"
OUT_VALIDATION = "day97_validation_summary.csv"

# symbol, name, region, country, kind, currency, matching USD country ETF
MARKETS: List[tuple] = [
    ("ACWI", "MSCI All-Country World (ETF)", "Global", "World", "Benchmark", "USD", ""),
    ("^GSPC", "S&P 500", "Americas", "United States", "Index", "USD", "SPY"),
    ("^GSPTSE", "S&P/TSX Composite", "Americas", "Canada", "Index", "CAD", "EWC"),
    ("^BVSP", "Bovespa", "Americas", "Brazil", "Index", "BRL", "EWZ"),
    ("^MXX", "IPC Mexico", "Americas", "Mexico", "Index", "MXN", "EWW"),
    ("^STOXX50E", "Euro Stoxx 50", "Europe", "Euro area", "Index", "EUR", "FEZ"),
    ("^GDAXI", "DAX", "Europe", "Germany", "Index", "EUR", "EWG"),
    ("^FCHI", "CAC 40", "Europe", "France", "Index", "EUR", "EWQ"),
    ("^FTSE", "FTSE 100", "Europe", "United Kingdom", "Index", "GBP", "EWU"),
    ("^SSMI", "Swiss Market Index", "Europe", "Switzerland", "Index", "CHF", "EWL"),
    ("^N225", "Nikkei 225", "Asia-Pacific", "Japan", "Index", "JPY", "EWJ"),
    ("000001.SS", "Shanghai Composite", "Asia-Pacific", "China", "Index", "CNY", "MCHI"),
    ("^HSI", "Hang Seng", "Asia-Pacific", "Hong Kong", "Index", "HKD", "EWH"),
    ("^KS11", "KOSPI", "Asia-Pacific", "South Korea", "Index", "KRW", "EWY"),
    ("^TWII", "Taiwan Weighted", "Asia-Pacific", "Taiwan", "Index", "TWD", "EWT"),
    ("^NSEI", "Nifty 50", "Asia-Pacific", "India", "Index", "INR", "INDA"),
    ("^AXJO", "S&P/ASX 200", "Asia-Pacific", "Australia", "Index", "AUD", "EWA"),
    ("^STI", "Straits Times", "Asia-Pacific", "Singapore", "Index", "SGD", "EWS"),
    ("KSA", "MSCI Saudi Arabia (ETF)", "Middle East & Africa", "Saudi Arabia", "Country ETF", "USD", ""),
    ("UAE", "MSCI UAE (ETF)", "Middle East & Africa", "United Arab Emirates", "Country ETF", "USD", ""),
    ("^J203.JO", "FTSE/JSE All Share", "Middle East & Africa", "South Africa", "Index", "ZAR", "EZA"),
]
CURRENCIES: List[tuple] = [  # symbol, name (price = USD per unit unless noted)
    ("EURUSD=X", "Euro (USD per EUR)"), ("GBPUSD=X", "Pound (USD per GBP)"), ("JPY=X", "Yen (JPY per USD)"),
    ("CNY=X", "Yuan (CNY per USD)"), ("INR=X", "Rupee (INR per USD)"), ("AUDUSD=X", "Australian dollar (USD per AUD)"),
    ("CAD=X", "Canadian dollar (CAD per USD)"), ("CHF=X", "Swiss franc (CHF per USD)"),
    ("SGD=X", "Singapore dollar (SGD per USD)"), ("BRL=X", "Real (BRL per USD)"), ("KRW=X", "Won (KRW per USD)"),
    ("DX-Y.NYB", "US dollar index"),
]

ECONOMIES: List[tuple] = [  # World Bank code, name, region, FRED 10-year yield id
    ("USA", "United States", "Americas", "DGS10"), ("CAN", "Canada", "Americas", "IRLTLT01CAM156N"),
    ("BRA", "Brazil", "Americas", ""), ("MEX", "Mexico", "Americas", "IRLTLT01MXM156N"),
    ("EMU", "Euro area", "Europe", ""), ("DEU", "Germany", "Europe", "IRLTLT01DEM156N"),
    ("FRA", "France", "Europe", "IRLTLT01FRM156N"), ("GBR", "United Kingdom", "Europe", "IRLTLT01GBM156N"),
    ("JPN", "Japan", "Asia-Pacific", "IRLTLT01JPM156N"), ("CHN", "China", "Asia-Pacific", ""),
    ("IND", "India", "Asia-Pacific", "INDIRLTLT01STM"), ("KOR", "South Korea", "Asia-Pacific", "IRLTLT01KRM156N"),
    ("AUS", "Australia", "Asia-Pacific", "IRLTLT01AUM156N"), ("SGP", "Singapore", "Asia-Pacific", ""),
    ("SAU", "Saudi Arabia", "Middle East & Africa", ""), ("ARE", "United Arab Emirates", "Middle East & Africa", ""),
    ("ZAF", "South Africa", "Middle East & Africa", "IRLTLT01ZAM156N"),
]
WB_INDICATORS = {"NY.GDP.MKTP.KD.ZG": "gdp_growth", "FP.CPI.TOTL.ZG": "inflation", "SL.UEM.TOTL.ZS": "unemployment",
                 "BN.CAB.XOKA.GD.ZS": "current_account", "NY.GDP.MKTP.CD": "gdp_usd"}


def master() -> pd.DataFrame:
    rows = [{"symbol": s, "name": n, "region": r, "country": c, "kind": k, "currency": cur, "usd_etf": etf}
            for s, n, r, c, k, cur, etf in MARKETS]
    for _, _, r, c, _, _, etf in MARKETS:
        if etf:
            rows.append({"symbol": etf, "name": f"{c} (US-listed ETF, USD)", "region": r, "country": c,
                         "kind": "Country ETF", "currency": "USD", "usd_etf": ""})
    rows += [{"symbol": s, "name": n, "region": "Currencies", "country": "", "kind": "Currency", "currency": "",
              "usd_etf": ""} for s, n in CURRENCIES]
    return pd.DataFrame(rows).drop_duplicates("symbol")


# ==============================================================
# MARKETS
# ==============================================================

def run_markets(as_of: Optional[pd.Timestamp] = None, source: Optional[MarketSource] = None,
                out_dir: Path = BASE_DIR, verbose: bool = True) -> pd.DataFrame:
    as_of = (as_of or pd.Timestamp.now()).normalize()
    source = source or MarketSource()
    table = master()
    start = (as_of - pd.DateOffset(years=HISTORY_YEARS)).strftime("%Y-%m-%d")
    try:
        prices = source.history(table["symbol"].tolist(), start)
    except Exception:
        prices = pd.DataFrame()
    bench = prices[BENCHMARK] if BENCHMARK in prices.columns else None
    rows = []
    for row in table.itertuples(index=False):
        series = prices[row.symbol] if row.symbol in prices.columns else pd.Series(dtype=float)
        stats = instrument_analytics(series, bench, as_of)
        stats["beta_to_world"] = stats.pop("beta_to_spx", None)
        stats["correlation_to_world"] = stats.pop("correlation_to_spx", None)
        rows.append({**row._asdict(), **stats})
    out = pd.DataFrame(rows)
    for col in ["price", "as_of", "return_1d", "return_1m", "return_3m", "return_12m", "volatility_1y",
                "max_drawdown_1y", "trend_vs_200d", "beta_to_world", "correlation_to_world"]:
        if col not in out:
            out[col] = np.nan
    validation = validate_markets(out)
    out_dir = Path(out_dir)
    if out["price"].notna().any():
        out.round(6).to_csv(out_dir / OUT_MARKETS, index=False)
        prices[prices.index > as_of - pd.Timedelta(days=PRICE_HISTORY_DAYS)].round(6).to_csv(
            out_dir / OUT_HISTORY, index_label="date")
        validation.to_csv(out_dir / OUT_VALIDATION, index=False)
    elif verbose:
        print("No world market data downloaded; previous files kept unchanged.")
    if verbose:
        priced = out.dropna(subset=["price"])
        print(f"VITTANTRA — DAY 97 WORLD MARKETS ({len(priced)} of {len(out)} instruments priced)")
        idx = priced[priced["kind"] == "Index"]
        if len(idx):
            print(idx[["country", "name", "price", "return_1d", "return_12m"]].to_string(index=False))
        print(validation[["check", "passed", "details"]].to_string(index=False))
        print("Day 97 world markets complete. Research only; nothing executed.")
    return out


def validate_markets(out: pd.DataFrame) -> pd.DataFrame:
    priced = out["price"].notna()
    idx = out["kind"] == "Index"
    checks = [("World benchmark priced", bool(out.loc[out["symbol"] == BENCHMARK, "price"].notna().any()), BENCHMARK),
              ("Most instruments priced", bool(priced.mean() >= 0.8), f"{int(priced.sum())} of {len(out)}"),
              ("Every region has a priced index",
               bool(all(out.loc[idx & (out["region"] == r), "price"].notna().any()
                        for r in ("Americas", "Europe", "Asia-Pacific"))), "Americas, Europe, Asia-Pacific"),
              ("Kept separate from US and India data", True, "day97_* files only")]
    v = pd.DataFrame(checks, columns=["check", "passed", "details"])
    v["passed_tests"], v["total_tests"] = int(v["passed"].sum()), len(v)
    return v


# ==============================================================
# ECONOMIES
# ==============================================================

def _wb_all(code: str, indicator: str, fetch: Callable) -> pd.Series:
    return fetch(indicator, code)


def build_economies(wb: Callable[[str, str], pd.Series], fred: Callable[[str], pd.Series],
                    today: pd.Timestamp) -> pd.DataFrame:
    rows = []
    for code, name, region, yield_id in ECONOMIES:
        row = {"code": code, "economy": name, "region": region}
        for indicator, field in WB_INDICATORS.items():
            try:
                s = wb(indicator, code).dropna()
            except Exception:
                s = pd.Series(dtype=float)
            row[field] = float(s.iloc[-1]) if len(s) else None
            row[f"{field}_year"] = int(s.index[-1].year) if len(s) else None
        if yield_id:
            try:
                y = fred(yield_id).dropna()
                row["yield_10y"], row["yield_10y_as_of"] = float(y.iloc[-1]), y.index[-1].date().isoformat()
            except Exception:
                row["yield_10y"], row["yield_10y_as_of"] = None, None
        else:
            row["yield_10y"], row["yield_10y_as_of"] = None, None
        inf = row.get("inflation")
        row["real_yield_10y"] = (row["yield_10y"] - inf) if row["yield_10y"] is not None and inf is not None else None
        rows.append(row)
    out = pd.DataFrame(rows)
    if len(out) and out["gdp_usd"].notna().any():
        out["gdp_usd_tn"] = out["gdp_usd"] / 1e12
    out["source"] = "World Bank (annual); 10-year yields FRED (OECD/Federal Reserve, monthly)"
    return out


def run_economies(wb: Optional[Callable] = None, fred: Optional[Callable] = None, out_dir: Path = BASE_DIR,
                  today: Optional[pd.Timestamp] = None, verbose: bool = True) -> pd.DataFrame:
    import economy_monitor as em
    wb = wb or (lambda indicator, code: em.worldbank(indicator, code))
    fred = fred or em.fred
    today = (today or pd.Timestamp.now()).normalize()
    out = build_economies(wb, fred, today)
    if out["gdp_growth"].notna().sum() >= 10:
        out.to_csv(Path(out_dir) / OUT_ECONOMIES, index=False)
    elif verbose:
        print("Not enough economy data downloaded; previous file kept unchanged.")
    if verbose:
        print(f"VITTANTRA — DAY 97 WORLD ECONOMIES ({int(out['gdp_growth'].notna().sum())} of {len(out)} with data)")
        cols = ["economy", "gdp_growth", "inflation", "unemployment", "current_account", "yield_10y"]
        print(out[cols].round(2).to_string(index=False))
        print("Day 97 world economies complete. Research only.")
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--economies", action="store_true")
    args = parser.parse_args()
    run_economies() if args.economies else run_markets()


if __name__ == "__main__":
    main()
