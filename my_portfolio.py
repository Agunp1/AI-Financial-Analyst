"""
My Portfolio: anyone can build their own portfolio from Vittantra's investable
universe and see its value, mix, risk, limits and stress tests.

Risk uses the Day 81 risk model (whatif_engine): shrinkage covariance, VaR/ES,
beta and Euler risk shares, on daily prices. As advisers do in an investment
policy statement, the portfolio is judged against the owner's chosen risk level
(the advisory risk profiles' target volatility), plus diversification checks.
Nothing is traded — this is a model portfolio for learning.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
PORTFOLIO_DIR = BASE_DIR / "portfolios"
ANALYTICS = "day76c_asset_analytics.csv"
PRICE_HISTORY = "day76c_price_history.csv"
RATINGS = "day77_current_ratings.csv"
US_METRICS = "day76_us_fundamental_metrics.csv"

# Diversification guardrails professionals use for personal portfolios.
MAX_SINGLE_STOCK = 0.20          # one company above 20% of the portfolio is concentrated
MAX_CRYPTO = 0.10                # speculative assets kept small
MAX_RISK_SHARE = 0.50            # one holding driving more than half the risk

TEMPLATES: Dict[str, dict] = {
    "Classic 60/40": {"about": "60% US stocks, 40% bonds — the traditional balanced portfolio.",
                      "weights": {"SPY": 0.60, "AGG": 0.40}},
    "Global diversified": {"about": "Stocks at home and abroad, bonds, real estate and gold.",
                           "weights": {"SPY": 0.35, "EFA": 0.15, "AGG": 0.25, "VNQ": 0.10, "GLD": 0.15}},
    "Growth": {"about": "Mostly equities, with a little gold and bitcoin for diversification.",
               "weights": {"SPY": 0.45, "QQQ": 0.30, "EFA": 0.10, "GLD": 0.10, "BTC-USD": 0.05}},
    "Income": {"about": "Bonds, credit, dividend-heavy real estate and infrastructure.",
               "weights": {"AGG": 0.35, "LQD": 0.20, "HYG": 0.10, "VNQ": 0.15, "AMLP": 0.10, "SPY": 0.10}},
}


# ==============================================================
# UNIVERSE AND PRICES
# ==============================================================

def universe(base: Path = BASE_DIR) -> pd.DataFrame:
    """Investable instruments with a price: the multi-asset universe plus the research-universe stocks."""
    rows = []
    analytics, history = base / ANALYTICS, base / PRICE_HISTORY
    if analytics.exists():
        tradable = set(pd.read_csv(history, nrows=0).columns[1:]) if history.exists() else None
        a = pd.read_csv(analytics)
        a = a[a["price"].notna() & ~a["symbol"].astype(str).str.startswith("^")]
        if tradable is not None:
            a = a[a["symbol"].isin(tradable)]
        rows.append(a[["symbol", "name", "asset_class", "sub_class", "price"]])
    ratings = base / RATINGS
    if ratings.exists():
        r = pd.read_csv(ratings)
        if "price" in r.columns:
            r = r[r["price"].notna()].rename(columns={"ticker": "symbol", "sector": "sub_class"})
            r["asset_class"] = "Stock"
            rows.append(r[["symbol", "name", "asset_class", "sub_class", "price"]])
    us = base / US_METRICS
    if us.exists():
        u = pd.read_csv(us, usecols=["ticker", "name", "sector", "price"])
        u = u[u["price"].notna() & (u["price"] > 0)].rename(columns={"ticker": "symbol", "sector": "sub_class"})
        u["asset_class"] = "Stock"
        rows.append(u[["symbol", "name", "asset_class", "sub_class", "price"]])
    if not rows:
        return pd.DataFrame(columns=["symbol", "name", "asset_class", "sub_class", "price"])
    out = pd.concat(rows, ignore_index=True).drop_duplicates("symbol")
    return out.sort_values(["asset_class", "symbol"]).reset_index(drop=True)


def from_weights(weights: Dict[str, float], amount: float, table: pd.DataFrame) -> List[dict]:
    """Turn target weights and an amount into quantities at today's prices (skips symbols without a price)."""
    prices = table.set_index("symbol")["price"]
    return [{"symbol": s, "quantity": round(amount * w / float(prices[s]), 6)}
            for s, w in weights.items() if s in prices.index and prices[s] > 0]


# ==============================================================
# VALUE, MIX AND RISK
# ==============================================================

def valuation(holdings: List[dict], table: pd.DataFrame) -> pd.DataFrame:
    info = table.set_index("symbol")
    rows = []
    for h in holdings:
        symbol, qty = str(h.get("symbol", "")).strip().upper(), float(h.get("quantity") or 0)
        if not symbol or qty <= 0 or symbol not in info.index:
            continue
        price = float(info.at[symbol, "price"])
        rows.append({"symbol": symbol, "name": info.at[symbol, "name"], "asset_class": info.at[symbol, "asset_class"],
                     "quantity": qty, "price": price, "market_value": qty * price})
    frame = pd.DataFrame(rows, columns=["symbol", "name", "asset_class", "quantity", "price", "market_value"])
    if not frame.empty:
        frame = frame.groupby(["symbol", "name", "asset_class", "price"], as_index=False)[["quantity", "market_value"]].sum()
        frame["weight"] = frame["market_value"] / frame["market_value"].sum()
    return frame


def base_history(base: Path = BASE_DIR) -> pd.DataFrame:
    """Saved daily closes: the multi-asset history plus research stocks when their history is daily."""
    import whatif_engine as we
    frames = []
    history = base / PRICE_HISTORY
    if history.exists():
        frames.append(pd.read_csv(history, index_col=0, parse_dates=True))
    try:
        import multi_factor_rating as mfr
        stocks, _ = mfr.load_prices()
        if len(stocks) and pd.Series(stocks.index).diff().dt.days.median() <= 1.5:
            frames.append(stocks)
    except Exception:
        pass
    return we.align_prices(frames) if frames else pd.DataFrame()


def fetch_history(symbols: List[str], fetch=None, years: float = 1.5) -> pd.DataFrame:
    """Daily closes for symbols without saved history (free Yahoo data); empty if the download fails."""
    if not symbols:
        return pd.DataFrame()
    try:
        if fetch is None:
            from vittantra_data_hub import fetch_price_history_yfinance as fetch
        start = (pd.Timestamp.now() - pd.DateOffset(days=int(365 * years))).strftime("%Y-%m-%d")
        raw = fetch(list(symbols), start)
        if raw is None or raw.empty:
            return pd.DataFrame()
        raw = raw.assign(close=raw["adj_close"].fillna(raw["close"]))
        return raw.pivot_table(index="date", columns="ticker", values="close").sort_index()
    except Exception:
        return pd.DataFrame()


def model_for(symbols: List[str], history: pd.DataFrame, fred: pd.DataFrame,
              extra: Optional[pd.DataFrame] = None):
    """A risk model for just these holdings (plus the factor proxies), from saved and fetched history."""
    import whatif_engine as we
    proxies = [source for _, source, kind in we.FACTORS.values() if kind == "return"]
    keep = [c for c in dict.fromkeys(list(symbols) + proxies) if c in history.columns]
    frames = [history[keep]] if keep else []
    if extra is not None and not extra.empty:
        frames.append(extra[[c for c in extra.columns if c not in keep]])
    prices = we.align_prices(frames) if frames else pd.DataFrame()
    return we.RiskModel(prices, fred)


def build_model(base: Path = BASE_DIR):
    """Daily risk model: the multi-asset history, plus research stocks when their history is daily too."""
    import whatif_engine as we
    frames = []
    history = base / PRICE_HISTORY
    if history.exists():
        frames.append(pd.read_csv(history, index_col=0, parse_dates=True))
    try:
        import multi_factor_rating as mfr
        stocks, _ = mfr.load_prices()
        spacing = pd.Series(stocks.index).diff().dt.days.median()
        if len(stocks) and spacing <= 1.5:
            frames.append(stocks)
    except Exception:
        pass
    prices = we.align_prices(frames) if frames else pd.DataFrame()
    return we.RiskModel(prices, we.load_fred(base))


def profiles() -> Dict[int, dict]:
    from advisory_engine import PROFILES
    return PROFILES


def risk_level_status(volatility: float, target: float) -> str:
    ratio = volatility / target if target else float("inf")
    if ratio <= 1.0:
        return "ON TARGET"
    if ratio <= 1.2:
        return "SLIGHTLY ABOVE"
    return "ABOVE RISK LEVEL"


def analyse(holdings: List[dict], model, table: pd.DataFrame, profile: int = 3) -> Dict[str, object]:
    """Value, mix, risk vs the chosen risk level, diversification checks and stress tests."""
    import whatif_engine as we

    positions = valuation(holdings, table)
    if positions.empty:
        return {"positions": positions, "error": "Add at least one holding with a price."}
    value = float(positions["market_value"].sum())
    weights = dict(zip(positions["symbol"], positions["weight"]))
    risk = we.portfolio_risk(model, weights, value)
    if risk.get("error"):
        return {"positions": positions, "value": value, "missing": risk.get("missing"),
                "error": "None of these holdings has enough daily price history for a risk estimate yet."}
    positions["risk_share"] = positions["symbol"].map(risk["risk_shares"])
    mix = positions.groupby("asset_class")["weight"].sum().sort_values(ascending=False)
    level = profiles()[profile]
    vol = float(risk["volatility_annual"])
    checks = []
    stocks = positions[positions["asset_class"] == "Stock"]
    big = stocks[stocks["weight"] > MAX_SINGLE_STOCK + 0.005]          # tolerance for share rounding
    checks.append(("No single company above 20% of the portfolio", big.empty,
                   "Concentrated in " + ", ".join(big["symbol"]) if len(big) else "Company risk is spread out"))
    crypto = float(positions.loc[positions["asset_class"] == "Digital Asset", "weight"].sum())
    checks.append(("Crypto at most 10% of the portfolio", crypto <= MAX_CRYPTO + 0.005, f"Crypto weight {crypto:.0%}"))
    top = positions.sort_values("risk_share", ascending=False).iloc[0]
    checks.append(("No holding drives more than half the risk", bool(top["risk_share"] <= MAX_RISK_SHARE),
                   f"Largest: {top['symbol']} with {top['risk_share']:.0%} of the risk"))
    checks.append(("Spread across at least 3 asset classes", len(mix) >= 3, f"{len(mix)} asset class(es)"))
    scenarios = {}
    for name, shocks in we.SCENARIOS.items():
        pnl = we.scenario_pnl(model, weights, shocks, value)["pnl"]
        scenarios[name] = float(pnl.sum(min_count=1)) if pnl.notna().any() else float("nan")
    tips = []
    if vol > level["target_vol"]:
        tips.append(f"Volatility {vol:.1%} is above the {level['name']} level ({level['target_vol']:.0%}): add "
                    "bonds or cash, or trim the riskiest holdings shown in 'What drives your risk'.")
    tips += [f"{name}: {detail}." for name, ok, detail in checks if not ok]
    return {"positions": positions, "value": value, "mix": mix, "risk": risk, "volatility": vol,
            "profile": level, "status": risk_level_status(vol, level["target_vol"]), "checks": checks,
            "scenarios": scenarios, "tips": tips, "missing": risk.get("missing", [])}


# ==============================================================
# SAVING (one file per user, committed by the app when online)
# ==============================================================

def portfolio_file(user: str) -> Path:
    return PORTFOLIO_DIR / f"{user.strip().lower()}.json"


def load(user: Optional[str]) -> dict:
    if not user:
        return {"holdings": []}
    try:
        data = json.loads(portfolio_file(user).read_text())
        return data if isinstance(data, dict) else {"holdings": []}
    except Exception:
        return {"holdings": []}


def _baseline(holdings: List[dict], table: Optional[pd.DataFrame]) -> Optional[dict]:
    if table is None or table.empty:
        return None
    prices = table.set_index("symbol")["price"]
    known = {h["symbol"]: float(prices[h["symbol"]]) for h in holdings if h["symbol"] in prices.index}
    value = sum(h["quantity"] * known[h["symbol"]] for h in holdings if h["symbol"] in known)
    return {"saved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "prices": known,
            "value": value, "spy": float(prices["SPY"]) if "SPY" in prices.index else None}


def save(user: str, holdings: List[dict], profile: int = 3, name: str = "My portfolio",
         table: Optional[pd.DataFrame] = None) -> Path:
    """Save holdings and risk level; keeps the watchlist, and starts a new performance baseline when holdings change."""
    path = portfolio_file(user)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = [{"symbol": str(h["symbol"]).strip().upper(), "quantity": float(h["quantity"])}
             for h in holdings if str(h.get("symbol", "")).strip() and float(h.get("quantity") or 0) > 0]
    old = load(user)
    baseline = old.get("baseline")
    if old.get("holdings") != clean or baseline is None:
        baseline = _baseline(clean, table)
    data = {"name": name, "profile": int(profile), "holdings": clean, "watchlist": old.get("watchlist", []),
            "baseline": baseline, "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": "Hypothetical model portfolio for learning; nothing is traded."}
    if old.get("theses"):
        data["theses"] = old["theses"]            # What Changed theses live in the same file
    path.write_text(json.dumps(data, indent=2))
    return path


def save_watchlist(user: str, watchlist: List[dict]) -> Path:
    path = portfolio_file(user)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = load(user)
    clean = []
    for w in watchlist:
        symbol = str(w.get("symbol") or "").strip().upper()
        if not symbol:
            continue
        item = {"symbol": symbol}
        for key in ("move", "above", "below"):
            value = w.get(key)
            if value is not None and value == value and float(value) > 0:
                item[key] = float(value)
        clean.append(item)
    data["watchlist"] = clean
    data.setdefault("holdings", [])
    path.write_text(json.dumps(data, indent=2))
    return path


# ==============================================================
# PERFORMANCE AND ALERTS
# ==============================================================

def performance(data: dict, table: pd.DataFrame) -> Optional[dict]:
    """Return of the saved holdings since the baseline, next to the S&P 500 (SPY) over the same period."""
    base = data.get("baseline")
    if not base or not base.get("value"):
        return None
    prices = table.set_index("symbol")["price"]
    holdings = [h for h in data.get("holdings", []) if h["symbol"] in base["prices"] and h["symbol"] in prices.index]
    if not holdings:
        return None
    then = sum(h["quantity"] * base["prices"][h["symbol"]] for h in holdings)
    now = sum(h["quantity"] * float(prices[h["symbol"]]) for h in holdings)
    spy_now = float(prices["SPY"]) if "SPY" in prices.index else None
    return {"since": base["saved_utc"][:10], "value_then": then, "value_now": now,
            "portfolio_return": now / then - 1 if then else None,
            "spy_return": (spy_now / base["spy"] - 1) if spy_now and base.get("spy") else None}


def alerts(watchlist: List[dict], table: pd.DataFrame, base: Path = BASE_DIR) -> List[dict]:
    """Triggered alerts: daily move beyond ±X%, price above or below a level. Only from saved market data."""
    prices = table.set_index("symbol")["price"] if not table.empty else pd.Series(dtype=float)
    moves = pd.Series(dtype=float)
    analytics = base / ANALYTICS
    if analytics.exists():
        a = pd.read_csv(analytics)
        moves = a.set_index("symbol")["return_1d"]
    out = []
    for w in watchlist:
        s = w["symbol"]
        price = float(prices[s]) if s in prices.index else None
        move = float(moves[s]) if s in moves.index and pd.notna(moves[s]) else None
        if w.get("move") and move is not None and abs(move) >= w["move"] / 100:
            out.append({"symbol": s, "kind": "move", "text": f"{s} moved {move:+.1%} on the last trading day "
                                                              f"(alert at ±{w['move']:g}%)."})
        if w.get("above") and price is not None and price >= w["above"]:
            out.append({"symbol": s, "kind": "above", "text": f"{s} is at ${price:,.2f}, above your ${w['above']:,.2f} level."})
        if w.get("below") and price is not None and price <= w["below"]:
            out.append({"symbol": s, "kind": "below", "text": f"{s} is at ${price:,.2f}, below your ${w['below']:,.2f} level."})
    return out
