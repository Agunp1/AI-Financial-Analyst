"""
Vittantra Academy — CFA Level II style item sets from live data.

Each generator builds a short case (vignette) from Vittantra's real outputs
followed by multiple-choice questions with three options, the format used
in Level II item sets, and a worked explanation for every answer. Numbers
come from Vittantra data; where a case needs an input free data cannot
provide (e.g. a property's NOI), it is stated as an illustrative assumption.

This is practice for applying the curriculum, not a replacement for the
official CFA Institute curriculum and question bank (topics change yearly).
"""

from __future__ import annotations

import ast
import math
import random
from datetime import date
from typing import Callable, Dict, List, Optional

import pandas as pd

import academy_live as live
from academy_live import MissingData, _csv, money, pct


CFA_TOPICS = [
    "Quantitative Methods", "Economics", "Financial Statement Analysis", "Corporate Issuers",
    "Equity Valuation", "Fixed Income", "Derivatives", "Alternative Investments",
    "Portfolio Management", "Ethical and Professional Standards",
]

# Level II topic area for each Academy lesson.
LESSON_CFA_TOPIC = {
    "IA1": "Quantitative Methods", "IA2": "Quantitative Methods", "IA3": "Fixed Income",
    "IA4": "Fixed Income", "IA5": "Economics", "IA6": "Economics",
    "ER1": "Financial Statement Analysis", "ER2": "Equity Valuation", "ER3": "Financial Statement Analysis",
    "ER4": "Financial Statement Analysis", "ER5": "Quantitative Methods",
    "ER6": "Equity Valuation", "ER7": "Ethical and Professional Standards",
    "RA1": "Portfolio Management", "RA2": "Portfolio Management", "RA3": "Fixed Income",
    "RA4": "Derivatives", "RA5": "Portfolio Management",
    "PM1": "Portfolio Management", "PM2": "Portfolio Management", "PM3": "Portfolio Management",
    "PM4": "Quantitative Methods", "PM5": "Portfolio Management", "PM6": "Portfolio Management",
    "PM7": "Portfolio Management", "PM8": "Portfolio Management", "RA6": "Portfolio Management",
    "AD1": "Ethical and Professional Standards", "AD2": "Portfolio Management",
    "AD3": "Quantitative Methods", "AD4": "Portfolio Management", "AD5": "Ethical and Professional Standards",
    "AD6": "Economics", "AD7": "Ethical and Professional Standards", "AD8": "Quantitative Methods",
    "PV1": "Alternative Investments", "PV2": "Alternative Investments", "PV3": "Alternative Investments",
    "PV4": "Alternative Investments", "PV5": "Alternative Investments", "PV6": "Alternative Investments",
    "PM9": "Portfolio Management", "PM10": "Portfolio Management", "RA7": "Portfolio Management", "RA8": "Portfolio Management",
    "ER8": "Quantitative Methods", "IA7": "Portfolio Management",
    "TR1": "Portfolio Management", "TR2": "Portfolio Management", "TR3": "Portfolio Management",
    "TR4": "Economics", "TR5": "Quantitative Methods", "IA8": "Economics", "IA9": "Ethical and Professional Standards", "IA10": "Economics",
}


def _question(text: str, correct: str, wrong: List[str], explanation: str, rng: random.Random) -> dict:
    """Three options: the answer plus the first two distinct distractors (pass spares in `wrong`)."""
    distinct = []
    for option in wrong:
        if option != correct and option not in distinct:
            distinct.append(option)
    options = [correct] + distinct[:2]
    rng.shuffle(options)
    return {"question": text, "options": options, "answer": options.index(correct), "explanation": explanation}


def _rng(name: str, day: Optional[date] = None) -> random.Random:
    day = day or date.today()
    return random.Random(day.toordinal() * 7 + sum(map(ord, name)))


# ==============================================================
# ITEM SETS
# ==============================================================

def item_fixed_income(day=None) -> dict:
    rng = _rng("fi", day)
    d = live._risk_metric("CORP_BOND", "modified_duration")
    c = live._risk_metric("CORP_BOND", "convexity")
    mac = live._risk_metric("CORP_BOND", "duration")
    dv01 = live._risk_metric("CORP_BOND", "dv01")
    curve = _csv("day76c_yield_curve.csv", "multi_asset_universe.py").set_index("maturity")
    slope = curve["slope_2s10s_bp"].iloc[0]
    dy = 0.01
    correct = -d * dy + 0.5 * c * dy ** 2
    vignette = (f"Maya Patel, a fixed-income analyst, reviews a BBB corporate bond held in a client portfolio. "
                f"Vittantra reports a Macaulay duration of {mac:.2f}, modified duration of {d:.2f}, convexity of "
                f"{c:.1f} and a DV01 of ${dv01:.2f} for the position. The 10-year Treasury yields "
                f"{curve.loc['10Y', 'yield_pct']:.2f}% and the 2s10s spread is {slope:.0f} bp.")
    questions = [
        _question("Using duration and convexity, the estimated percentage price change for a 100 bp parallel "
                  "increase in yield is closest to:",
                  f"{correct:.2%}", [f"{-d * dy:.2%}", f"{-mac * dy:.2%}"],
                  f"ΔP/P ≈ −D_mod·Δy + ½·C·Δy² = −{d:.2f}×0.01 + ½×{c:.1f}×0.01² = {correct:.2%}. Ignoring convexity "
                  "gives −D_mod·Δy; using Macaulay instead of modified duration overstates the loss.", rng),
        _question(f"The DV01 of ${dv01:.2f} means that for a 1 bp increase in yield the position's value:",
                  f"falls by about ${dv01:.2f}", [f"rises by about ${dv01:.2f}", f"falls by about ${dv01 * 100:.2f}"],
                  "DV01 = market value × modified duration × 0.0001: the money loss for a one basis-point rise.", rng),
        _question(f"A 2s10s spread of {slope:.0f} bp most likely indicates that the yield curve is:",
                  "upward sloping" if slope > 0 else "inverted",
                  ["inverted" if slope > 0 else "upward sloping", "flat by construction"],
                  "2s10s = 10-year yield − 2-year yield; a positive value means longer maturities yield more.", rng),
    ]
    return {"topic": "Fixed Income", "title": "Duration, convexity and the curve", "vignette": vignette,
            "questions": questions}


def item_derivatives(day=None) -> dict:
    from vittantra_pricing import black_scholes_price

    rng = _rng("deriv", day)
    prices = _csv("day75_live_instrument_prices.csv", "vittantra_data_hub.py").set_index("symbol")
    spot = float(prices.loc["AAPL", "price"])
    strike = round(spot / 5) * 5
    rate, vol, years = 0.04, 0.28, 0.5
    call = black_scholes_price(spot, strike, years, rate, vol, "call")
    put = call - spot + strike * math.exp(-rate * years)
    vignette = (f"Jon Reyes, a derivatives analyst, prices six-month European options on Apple. Apple trades at "
                f"${spot:.2f} (Vittantra live price). An at-the-money strike of ${strike:.0f} is used, the "
                f"continuously compounded risk-free rate is {rate:.0%}, and implied volatility is {vol:.0%} "
                f"(assumptions for the case). The Black-Scholes call value is ${call:.2f}.")
    questions = [
        _question("Using put-call parity, the value of the European put with the same strike and expiry is closest to:",
                  f"${put:.2f}", [f"${call + spot - strike:.2f}", f"${call - spot + strike:.2f}"],
                  f"P = C − S + K·e^(−rT) = {call:.2f} − {spot:.2f} + {strike:.0f}×e^(−0.04×0.5) = {put:.2f}. "
                  "Forgetting to discount the strike gives the third option.", rng),
        _question("If implied volatility rises and everything else is unchanged, the call value will most likely:",
                  "increase", ["decrease", "stay unchanged"],
                  "Vega is positive for both calls and puts: more uncertainty raises the value of optionality.", rng),
        _question("An at-the-money call's delta is closest to:",
                  "about 0.5 to 0.6", ["about 0.0", "exactly 1.0"],
                  "N(d1) for an at-the-money option is slightly above 0.5 because of the drift term (r + σ²/2).", rng),
    ]
    return {"topic": "Derivatives", "title": "Option valuation and parity", "vignette": vignette,
            "questions": questions}


def item_portfolio_risk(day=None) -> dict:
    from var_validation import kupiec_pof_test

    rng = _rng("pmrisk", day)
    v = live._var_summary()
    row95 = next(r for r in v["rows"] if r["Confidence"] == "95%")
    breaches = 20
    kupiec = kupiec_pof_test(breaches, 250, 0.95)
    vignette = (f"The risk team reports a one-day 95% historical VaR of {money(row95['Historical VaR ($)'])} and an "
                f"Expected Shortfall of {money(row95['Expected Shortfall ($)'])} for a {money(v['value'])} portfolio. "
                f"In a backtest over 250 days, the portfolio's losses exceeded VaR on {breaches} days.")
    questions = [
        _question("Which statement about the VaR figure is most accurate?",
                  "On about 5% of days, losses are expected to exceed the VaR amount",
                  ["The maximum possible one-day loss is the VaR amount",
                   "Losses will exceed VaR on 95% of days"],
                  "VaR is a loss threshold at a confidence level, not a maximum loss. ES describes the average beyond it.",
                  rng),
        _question("Using the Kupiec proportion-of-failures test at the 5% level, the analyst should:",
                  "reject the model" if kupiec["Reject at 5%"] else "not reject the model",
                  ["not reject the model" if kupiec["Reject at 5%"] else "reject the model",
                   "conclude nothing without the Christoffersen test"],
                  f"Expected breaches = 12.5. LR = {kupiec['Kupiec LR Statistic']:.2f}, p = {kupiec['P-Value']:.3f}; "
                  f"{'p < 0.05 → reject' if kupiec['Reject at 5%'] else 'p ≥ 0.05 → do not reject'}.", rng),
        _question("Compared with VaR at the same confidence level, Expected Shortfall is:",
                  "greater than or equal to VaR", ["always smaller than VaR", "identical to VaR"],
                  "ES averages the losses beyond VaR, so it cannot be smaller than VaR.", rng),
    ]
    return {"topic": "Portfolio Management", "title": "Measuring and backtesting market risk",
            "vignette": vignette, "questions": questions}


def item_economics_fx(day=None) -> dict:
    rng = _rng("fx", day)
    carry = _csv("day76c_fx_carry.csv", "multi_asset_universe.py").set_index("pair")
    assets = _csv("day76c_asset_analytics.csv", "multi_asset_universe.py").set_index("symbol")
    spot = float(assets.loc["USDJPY=X", "price"])
    r_usd = float(carry.loc["USD/JPY", "base_rate_pct"]) / 100
    r_jpy = float(carry.loc["USD/JPY", "quote_rate_pct"]) / 100
    forward = spot * (1 + r_jpy) / (1 + r_usd)
    vignette = (f"An economist examines USD/JPY (yen per dollar), quoted at {spot:.2f}. One-year interest rates are "
                f"{r_usd:.2%} in the US and {r_jpy:.2%} in Japan (OECD 3-month rates via Vittantra, used as "
                "one-year rates for the case).")
    questions = [
        _question("Using covered interest rate parity, the one-year forward USD/JPY rate is closest to:",
                  f"{forward:.2f}", [f"{spot * (1 + r_usd) / (1 + r_jpy):.2f}", f"{spot:.2f}"],
                  f"F = S × (1 + i_JPY)/(1 + i_USD) = {spot:.2f} × {1 + r_jpy:.4f}/{1 + r_usd:.4f} = {forward:.2f}. "
                  "The price currency's rate goes in the numerator.", rng),
        _question("Relative to the spot rate, the US dollar trades in the forward market at a:",
                  "forward discount" if forward < spot else "forward premium",
                  ["forward premium" if forward < spot else "forward discount", "neither premium nor discount"],
                  "The higher-yielding currency trades at a forward discount, offsetting its interest advantage.", rng),
        _question("A carry trader borrows yen and invests in dollars for one year. If the spot rate is unchanged, the "
                  "return is approximately:",
                  f"{r_usd - r_jpy:.2%}", [f"{r_jpy - r_usd:.2%}", "0%"],
                  "With no currency move, the carry trade earns the interest differential i_USD − i_JPY.", rng),
    ]
    return {"topic": "Economics", "title": "Currency exchange rates and parity", "vignette": vignette,
            "questions": questions}


def item_equity(day=None) -> dict:
    rng = _rng("equity", day)
    m = _csv("day76_fundamental_metrics.csv", "fundamental_engine.py").set_index("ticker")
    m = m.dropna(subset=["market_cap", "total_debt", "cash", "operating_income_ttm", "net_income_ttm",
                         "revenue_ttm", "equity", "equity_to_assets"])
    m = m[(m["equity"] > 0) & (m["sector"] != "Financials")]
    ticker = rng.choice(sorted(m.index))
    r = m.loc[ticker]
    ev = r["market_cap"] + r["total_debt"] - r["cash"]
    assets = r["equity"] / r["equity_to_assets"]
    margin, turnover, leverage = r["net_income_ttm"] / r["revenue_ttm"], r["revenue_ttm"] / assets, assets / r["equity"]
    roe = margin * turnover * leverage
    vignette = (f"An equity analyst reviews {r['name']} ({ticker}) using Vittantra's SEC data: market cap "
                f"{money(r['market_cap'])}, total debt {money(r['total_debt'])}, cash {money(r['cash'])}, TTM revenue "
                f"{money(r['revenue_ttm'])}, operating income (EBIT) {money(r['operating_income_ttm'])}, net income "
                f"{money(r['net_income_ttm'])}, total assets {money(assets)} and equity {money(r['equity'])}.")
    questions = [
        _question("The company's EV/EBIT multiple is closest to:",
                  f"{ev / r['operating_income_ttm']:.1f}x",
                  [f"{r['market_cap'] / r['operating_income_ttm']:.1f}x",
                   f"{(r['market_cap'] + r['total_debt']) / r['operating_income_ttm']:.1f}x"],
                  f"EV = market cap + debt − cash = {money(ev)}; EV/EBIT = {ev / r['operating_income_ttm']:.1f}x. "
                  "Using market cap alone ignores debt holders; forgetting cash overstates EV.", rng),
        _question("Using a three-part DuPont decomposition, return on equity is closest to:",
                  f"{roe:.1%}", [f"{margin * turnover:.1%}", f"{margin * leverage:.1%}"],
                  f"ROE = net margin {margin:.1%} × asset turnover {turnover:.2f} × leverage {leverage:.2f} = {roe:.1%}. "
                  "Margin × turnover alone is ROA.", rng),
        _question("Ranking stocks by earnings yield (E/P) rather than P/E is preferred mainly because it:",
                  "handles negative earnings in a meaningful order",
                  ["always produces higher values", "removes the effect of leverage"],
                  "P/E becomes meaningless with losses; E/P keeps a monotonic ranking.", rng),
    ]
    return {"topic": "Equity Valuation", "title": f"Valuation and DuPont: {ticker}", "vignette": vignette,
            "questions": questions}


def item_quant(day=None) -> dict:
    rng = _rng("quant", day)
    s = _csv("day58_factor_regression_summary.csv", "ml_factor_attribution.py").set_index("metric")["value"]
    n = int(float(s["observations"]))
    k = sum(1 for idx in s.index if str(idx).startswith("beta_"))
    r2 = float(s["r_squared"])
    adj = 1 - (1 - r2) * (n - 1) / (n - k - 1)
    t = float(s["alpha_t_statistic"])
    vignette = (f"A quantitative analyst regresses a strategy's period returns on {k} factor returns using {n} "
                f"observations (Vittantra Day 58). The intercept (alpha) has a t-statistic of {t:.2f}, and the "
                f"regression R² is {r2:.2f}.")
    questions = [
        _question("At the 5% significance level (two-tailed critical value ≈ 2.0), the analyst should conclude "
                  "that alpha is:",
                  "not statistically different from zero" if abs(t) < 2 else "statistically different from zero",
                  ["statistically different from zero" if abs(t) < 2 else "not statistically different from zero",
                   "significant because it is positive"],
                  f"|t| = {abs(t):.2f} {'<' if abs(t) < 2 else '>'} 2.0.", rng),
        _question("The adjusted R² is closest to:",
                  f"{adj:.2f}", [f"{r2:.2f}", f"{1 - (1 - r2) * n / (n - k):.2f}"],
                  f"Adjusted R² = 1 − (1 − R²)(n − 1)/(n − k − 1) = 1 − (1 − {r2:.2f})×{n - 1}/{n - k - 1} = {adj:.2f}.",
                  rng),
        _question("A large gap between R² and adjusted R² most likely indicates:",
                  "too many independent variables relative to observations",
                  ["heteroskedasticity in the residuals", "perfect multicollinearity"],
                  "Adjusted R² penalizes adding regressors; with few observations, extra factors inflate R².", rng),
    ]
    return {"topic": "Quantitative Methods", "title": "Multiple regression and significance", "vignette": vignette,
            "questions": questions}


def item_real_estate(day=None) -> dict:
    rng = _rng("re", day)
    curve = _csv("day76c_yield_curve.csv", "multi_asset_universe.py").set_index("maturity")
    assets = _csv("day76c_asset_analytics.csv", "multi_asset_universe.py").set_index("symbol")
    ten = float(curve.loc["10Y", "yield_pct"]) / 100
    premium, noi = 0.035, 12_000_000
    cap = ten + premium
    value = noi / cap
    value_up = noi / (cap + 0.005)
    hotel_12m = assets["return_12m"].get("HST")
    vignette = (f"A real estate analyst values a select-service hotel with net operating income (NOI) of "
                f"{money(noi)} (illustrative). Hotel cap rates are assumed to equal the 10-year Treasury yield "
                f"({ten:.2%}, live) plus a {premium:.1%} risk premium. Host Hotels' 12-month return was "
                f"{pct(hotel_12m)} (Vittantra).")
    questions = [
        _question("Using direct capitalization, the hotel's value is closest to:",
                  money(value), [money(noi / ten), money(noi * cap * 100)],
                  f"Value = NOI / cap rate = {money(noi)} / {cap:.2%} = {money(value)}. Using the Treasury yield "
                  "alone ignores the property risk premium.", rng),
        _question("If Treasury yields rise 50 bp and the premium is unchanged, the hotel's value changes by about:",
                  f"{value_up / value - 1:.1%}", [f"{-0.005:.1%}", f"{value / value_up - 1:+.1%}"],
                  f"New value = NOI/({cap:.2%} + 0.50%) → change = {value_up / value - 1:.1%}. Property values are "
                  "very sensitive to cap rates.", rng),
        _question("Compared with a net-lease property, hotel NOI is typically:",
                  "more volatile, because room rates reset daily and operating costs are high",
                  ["less volatile, because hotels sign long leases", "unaffected by the economic cycle"],
                  "Hotels have very short 'leases' (nightly) and high operating leverage, so NOI swings with "
                  "travel demand.", rng),
    ]
    return {"topic": "Alternative Investments", "title": "Commercial real estate: hotels and cap rates",
            "vignette": vignette, "questions": questions}


def item_macro(day=None) -> dict:
    rng = _rng("macro", day)
    b = _csv("day76d_macro_betas.csv", "macro_drivers.py").set_index("symbol")
    tlt = float(b.loc["TLT", "beta_interest_rates"])   # decimal return per +1pp
    candidates = [s for s in ("EURUSD=X", "GC=F", "SPY") if s in b.index and "beta_us_dollar" in b.columns]
    dollar = {s: b.loc[s, "beta_us_dollar"] for s in candidates if pd.notna(b.loc[s, "beta_us_dollar"])}
    most = min(dollar, key=dollar.get) if dollar else "EURUSD=X"
    vignette = (f"A macro strategist estimates factor sensitivities from one year of daily data (Vittantra macro "
                f"drivers). The long-Treasury ETF's beta to the 10-year yield is {tlt:+.1%} per percentage point. "
                "Dollar betas: " + ", ".join(f"{s} {v:.2f}" for s, v in dollar.items()) + ".")
    questions = [
        _question("If the 10-year yield rises 0.50 percentage points, the expected move in the Treasury ETF is "
                  "closest to:",
                  f"{tlt * 0.5:.1%}", [f"{-tlt * 0.5:.1%}", "0.0%"],
                  f"Expected return ≈ β × Δy = {tlt:+.1%} × 0.5 = {tlt * 0.5:.1%}. The rate beta behaves like "
                  f"(negative) duration: an implied duration of about {-tlt * 100:.0f}.", rng),
        _question("Which instrument is most negatively exposed to a stronger US dollar?",
                  most, [s for s in dollar if s != most][:2] or ["SPY", "GC=F"],
                  "The most negative dollar beta falls the most when the dollar index rises.", rng),
        _question("A low R² in an asset's macro regression most likely means:",
                  "most of its moves come from factors not in the model or asset-specific news",
                  ["the betas must be zero", "the asset has no risk"],
                  "R² is the share of variance explained by the factors; the rest is idiosyncratic.", rng),
    ]
    return {"topic": "Economics", "title": "Macro factor sensitivities", "vignette": vignette,
            "questions": questions}


def item_equity_valuation(day=None) -> dict:
    rng = _rng("equity_valuation", day)
    v = _csv("day78_valuation.csv", "valuation_engine.py").dropna(
        subset=["dcf_value", "fcff_ttm", "wacc", "terminal_growth", "risk_free", "beta_adjusted"])
    if v.empty:
        raise MissingData("No DCF valuations yet.")
    r = v.set_index("ticker").loc[rng.choice(sorted(v["ticker"]))]
    erp = (r["cost_of_equity"] - r["risk_free"]) / r["beta_adjusted"]
    g, w, f = r["terminal_growth"], r["wacc"], r["fcff_ttm"]
    single = f * (1 + g) / (w - g)
    vignette = (f"An analyst values {r['name']} with Vittantra's inputs: trailing free cash flow to the firm "
                f"{money(f)}, WACC {w:.2%}, long-run growth {g:.2%}, 10-year Treasury yield {r['risk_free']:.2%}, "
                f"adjusted beta {r['beta_adjusted']:.2f} and an equity risk premium of {erp:.1%}.")
    questions = [
        _question("The cost of equity using CAPM is closest to:",
                  f"{r['cost_of_equity']:.2%}",
                  [f"{r['beta_adjusted'] * erp:.2%}", f"{r['risk_free'] + r['beta_adjusted'] * (erp - r['risk_free']):.2%}",
                   f"{w:.2%}", f"{r['risk_free'] * r['beta_adjusted']:.2%}"],
                  f"r_e = r_f + β × ERP = {r['risk_free']:.2%} + {r['beta_adjusted']:.2f} × {erp:.1%} = "
                  f"{r['cost_of_equity']:.2%}. Forgetting r_f gives β × ERP; subtracting r_f again treats the "
                  "premium as the market return; the WACC is the firm's rate, not the equity rate.", rng),
        _question("If FCFF grew at the long-run rate from today (single-stage model), firm value would be closest to:",
                  f"${single / 1e9:,.0f}B", [f"${f * (1 + g) / w / 1e9:,.0f}B", f"${f / (w + g) / 1e9:,.0f}B",
                                             f"${f / w / 1e9:,.0f}B"],
                  f"V = FCFF_0 × (1 + g) / (WACC − g) = {money(f)} × {1 + g:.4f} / ({w:.2%} − {g:.2%}) = "
                  f"${single / 1e9:,.0f}B. Growth is subtracted in the denominator; leaving it out treats the "
                  "cash flow as flat.", rng),
        _question("In a residual income model, if a company's ROE equals its cost of equity forever, its value is:",
                  "equal to its current book value",
                  ["zero", "equal to its dividends divided by the cost of equity"],
                  "Residual income = (ROE − r) × book = 0, so V_0 = B_0: the firm earns exactly what investors "
                  "require, so it is worth what has been invested.", rng),
        _question(f"A reverse DCF shows the price implies {r['implied_growth']:.1%} growth a year for five years. "
                  "An analyst forecasting lower growth would most likely conclude the stock is:",
                  "overvalued relative to the analyst's forecast",
                  ["undervalued relative to the analyst's forecast", "fairly valued, since price equals DCF value"],
                  "The price already assumes the implied growth; lower expected growth means a lower value than "
                  "the price.", rng) if pd.notna(r.get("implied_growth")) else
        _question("The terminal value in a DCF is most sensitive to:",
                  "the spread between WACC and long-run growth",
                  ["the first year's cash flow only", "the number of shares outstanding"],
                  "TV = CF(1+g)/(WACC − g): as WACC − g narrows, value rises sharply.", rng),
    ]
    return {"topic": "Equity Valuation", "title": f"Free cash flow and residual income: {r['name']}",
            "vignette": vignette, "questions": questions}


def item_news_surprise(day=None) -> dict:
    rng = _rng("news_surprise", day)
    dash = _csv("day76c_economic_dashboard.csv", "multi_asset_universe.py").set_index("series_id")
    betas = _csv("day76d_macro_betas.csv", "macro_drivers.py").set_index("symbol")
    cpi, core = dash.loc["CPIAUCSL"], dash.loc["CPILFESL"]
    fed = dash.loc["FEDFUNDS"]
    tlt = float(betas.loc["TLT", "beta_interest_rates"])
    move = 0.15                                  # assumed yield reaction to the surprise, pp
    vignette = (f"Headline CPI inflation is {cpi['latest']:.1f}% year on year (previous {cpi['previous']:.1f}%), core "
                f"CPI {core['latest']:.1f}%, and the effective fed funds rate {fed['latest']:.2f}%. The next CPI "
                f"release comes in 0.3 percentage points above consensus and the 10-year yield rises {move * 100:.0f} bp "
                f"on the day. Vittantra estimates the long-Treasury ETF loses {-tlt:.1%} per +1pp of 10-year yield.")
    real = fed["latest"] - cpi["latest"]
    questions = [
        _question("The market reaction is driven mainly by:",
                  "the difference between actual and expected inflation",
                  ["the level of inflation alone", "the previous month's inflation"],
                  "Prices already reflect consensus; only the surprise is new information.", rng),
        _question("The expected one-day move in the long-Treasury ETF is closest to:",
                  f"{tlt * move:.1%}", [f"{-tlt * move:.1%}", f"{tlt * move * 10:.1%}", "0.0%"],
                  f"β × Δy = {tlt:+.1%} × {move:.2f} = {tlt * move:.1%}; rising yields mean falling bond prices.", rng),
        _question("Using headline CPI, the real policy rate (fed funds minus inflation) is closest to:",
                  f"{real:+.2f}%", [f"{fed['latest'] + cpi['latest']:+.2f}%", f"{-real:+.2f}%"],
                  f"{fed['latest']:.2f}% − {cpi['latest']:.2f}% = {real:+.2f}%. A positive real rate is restrictive; "
                  "a negative one is accommodative (a Taylor-rule style comparison).", rng),
    ]
    return {"topic": "Economics", "title": "Reading an inflation surprise", "vignette": vignette,
            "questions": questions}


def item_active_management(day=None) -> dict:
    rng = _rng("active_management", day)
    s = _csv("day79_portfolio_summary.csv", "portfolio_construction.py").iloc[0]
    p = _csv("day79_model_portfolio.csv", "portfolio_construction.py")
    a = _csv("day80_attribution_summary.csv", "performance_attribution.py").iloc[0]
    r = p[p["weight"] > 0].set_index("ticker").loc[rng.choice(sorted(p[p["weight"] > 0]["ticker"]))]
    ic, te, ir = float(s["signal_ic"]), float(s["tracking_error"]), float(s["information_ratio"])
    breadth = 33 * 12.6
    vignette = (f"A PM's model portfolio has a signal IC of {ic:.3f}, tracking error {te:.1%} and expected active "
                f"return {s['expected_active_return']:.1%}. {r['name']} has annual volatility {r['volatility']:.0%} "
                f"and an IC-weighted score of {r['score']:.0f}. Over {a['start']} to {a['end']} the backtested "
                f"portfolio's active return of {a['active_cumulative']:.1%} split into allocation "
                f"{a['allocation_linked']:.1%}, selection {a['selection_linked']:.1%}, interaction "
                f"{a['interaction_linked']:.1%} and costs {a['costs_linked']:.1%}.")
    questions = [
        _question("The ex-ante information ratio is closest to:", f"{ir:.2f}",
                  [f"{s['expected_active_return'] / s['portfolio_volatility']:.2f}", f"{ic * breadth ** 0.5:.2f}",
                   f"{te / s['expected_active_return']:.2f}"],
                  f"IR = expected active return / tracking error = {s['expected_active_return']:.2%} / {te:.2%} = "
                  f"{ir:.2f}. Dividing by total volatility gives a Sharpe-like ratio, not the IR.", rng),
        _question("By the fundamental law of active management, with 33 stocks rebalanced 12.6 times a year the "
                  "maximum IR is closest to:", f"{ic * breadth ** 0.5:.2f}", [f"{ic * 33 ** 0.5:.2f}", f"{ic * breadth:.1f}"],
                  f"IR ≈ IC × √breadth = {ic:.3f} × √{breadth:.0f} = {ic * breadth ** 0.5:.2f} (an upper bound; the "
                  "transfer coefficient is below 1 when constraints bind).", rng),
        _question("In the attribution, the selection effect measures:",
                  "the return from choosing better stocks within each sector",
                  ["the return from overweighting sectors that beat the benchmark",
                   "the return lost to trading costs"],
                  "Selection = benchmark sector weight × (portfolio sector return − benchmark sector return).", rng),
    ]
    return {"topic": "Portfolio Management", "title": "Active management: IR, breadth and attribution",
            "vignette": vignette, "questions": questions}


def item_advisory(day=None) -> dict:
    rng = _rng("advisory", day)
    cma = _csv("day82_capital_market_assumptions.csv", "advisory_engine.py").set_index("sleeve")
    profiles = _csv("day82_client_profiles.csv", "advisory_engine.py")
    goals = _csv("day84_goal_summary.csv", "advisory_engine.py").set_index("client_id")
    r = profiles.iloc[rng.randrange(len(profiles))]
    hy = cma.loc["High-yield credit"]
    eq = cma.loc["US equity"]
    vignette = (f"An advisor reviews {r['name']}: profile {r['profile_name']}, recommended portfolio expected return "
                f"{r['expected_return']:.1%} and volatility {r['volatility']:.1%}. The firm's capital market "
                f"assumptions put US equities at {eq['expected_return']:.2%} and high-yield bonds at "
                f"{hy['expected_return']:.2%} ({hy['method']}). Monte Carlo gives a "
                f"{goals.at[r['client_id'], 'probability']:.0%} chance of meeting the goal.")
    loss = 1.645 * r["volatility"] - r["expected_return"]
    questions = [
        _question("Using a normal approximation, the loss in a 1-in-20 bad year is closest to:",
                  f"{loss:.1%}", [f"{1.645 * r['volatility']:.1%}", f"{2.326 * r['volatility'] - r['expected_return']:.1%}",
                                  f"{r['volatility']:.1%}"],
                  f"L ≈ 1.645σ − E[R] = 1.645 × {r['volatility']:.1%} − {r['expected_return']:.1%} = {loss:.1%}. "
                  "2.326 is the 1-in-100 multiplier.", rng),
        _question("When a client's willingness to take risk exceeds their capacity, the advisor should generally:",
                  "set the profile by the lower capacity and explain why",
                  ["follow the client's stated willingness", "average the two and not discuss it"],
                  "Capacity is a hard financial limit; CFA Standard III(C) requires suitability for the client's "
                  "situation, documented.", rng),
        _question("A Monte Carlo probability of success of 95% compared with 70% most likely means the plan:",
                  "may be too conservative — the client could spend or save differently",
                  ["is guaranteed to succeed", "has a higher expected return"],
                  "Very high probabilities often mean the client is giving up spending or taking too little risk; "
                  "advisors usually target a range, not 100%.", rng),
    ]
    return {"topic": "Portfolio Management", "title": "Suitability and goals-based planning",
            "vignette": vignette, "questions": questions}


def item_private_equity(day=None) -> dict:
    """CFA L2 Alternative Investments: VC method, ownership, dilution and LBO returns (fictional deal)."""
    import private_markets as pm
    rng = _rng("private_equity", day)
    exit_value = rng.choice([150, 200, 250, 300, 400]) * 1e6
    years = rng.choice([5, 6, 7])
    rate = rng.choice([0.40, 0.45, 0.50])
    invest = rng.choice([2, 3, 4, 5]) * 1e6
    retention = rng.choice([0.6, 0.7, 0.75])
    multiple = (1 + rate) ** years
    v = pm.vc_method(exit_value, multiple, invest, retention)
    deal = pm.lbo(10e6, 9.0, 5.0, 0.08, 0.06, 5, 9.0)
    vignette = (f"A venture fund considers investing {money(invest)} in a fictional startup. It expects an exit "
                f"value of {money(exit_value)} in {years} years, requires a {rate:.0%} annual return, and expects "
                f"its stake to be diluted by later rounds so that it keeps {retention:.0%} of its ownership. "
                f"Separately, a buyout fund models a company with $10m EBITDA bought at 9× with 5× debt at 8%, "
                f"EBITDA growing 6% a year and an exit at 9× after 5 years.")
    questions = [
        _question("Using the VC method, the post-money valuation is closest to:",
                  money(v["post_money"]), [money(exit_value / multiple), money(exit_value * retention / (1 + rate)),
                                           money(v["post_money"] + invest)],
                  f"Target multiple = (1 + {rate:.0%})^{years} = {multiple:.1f}×. Post = exit × retention ÷ multiple = "
                  f"{money(exit_value)} × {retention:.2f} ÷ {multiple:.1f} = {money(v['post_money'])}. Ignoring "
                  "dilution overstates the value you can pay.", rng),
        _question("The ownership the fund needs at investment is closest to:",
                  pct(v["ownership_needed"]), [pct(invest / (exit_value / multiple)), pct(invest / exit_value * multiple * 2)],
                  f"Ownership = investment ÷ post-money = {money(invest)} ÷ {money(v['post_money'])} = "
                  f"{pct(v['ownership_needed'])}.", rng),
        _question("In the buyout, the equity multiple (MOIC) is closest to:",
                  f"{deal['moic']:.2f}×", [f"{deal['exit_ev'] / deal['entry_ev']:.2f}×", f"{(deal['moic'] - 1) / 2 + 1:.2f}×"],
                  f"Exit equity {money(deal['exit_equity'])} ÷ entry equity {money(deal['entry_equity'])} = "
                  f"{deal['moic']:.2f}×. Leverage makes the equity multiple larger than the enterprise-value multiple "
                  f"({deal['exit_ev'] / deal['entry_ev']:.2f}×).", rng),
    ]
    return {"topic": "Alternative Investments", "title": "Venture capital method and LBO returns",
            "vignette": vignette, "questions": questions}


def item_stress_testing(day=None) -> dict:
    """CFA L2 Portfolio Management: risk contributions, risk vs target and factor stress tests (live 60/40)."""
    from academy_live import _classic_6040
    rng = _rng("stress_testing", day)
    out = _classic_6040()
    if out.get("error"):
        raise MissingData(out["error"])
    shares = out["positions"].set_index("symbol")["risk_share"]
    rate, crash = out["scenarios"]["Rate shock (2022-like)"], out["scenarios"]["Credit crisis (2008-like)"]
    value, vol, target = out["value"], out["volatility"], out["profile"]["target_vol"]
    vignette = (f"An adviser reviews a {money(value)} portfolio: 60% S&P 500 ETF (SPY), 40% US aggregate bond ETF "
                f"(AGG). Vittantra's risk model (daily data, shrinkage covariance) estimates volatility of "
                f"{pct(vol)} a year; the client's Moderate risk level targets {pct(target, 0)}. Factor scenarios "
                f"sized like past episodes give {money(rate)} in a 2022-like rate shock and {money(crash)} in a "
                f"2008-like credit crisis.")
    questions = [
        _question("The share of the portfolio's risk coming from the stock ETF is closest to:",
                  pct(shares["SPY"], 0), [pct(0.60, 0), pct(0.40, 0), pct(1 - shares["SPY"], 0)],
                  f"Euler risk contribution RC = w·(Σw)/σ². Stocks are far more volatile than bonds, so 60% of the "
                  f"money is {pct(shares['SPY'], 0)} of the risk — weights understate where risk sits.", rng),
        _question("Relative to the client's risk level, the portfolio is best described as:",
                  "Within the target" if vol <= target else "Above the target",
                  ["Above the target" if vol <= target else "Within the target", "Impossible to judge without returns"],
                  f"Volatility {pct(vol)} vs target {pct(target, 0)}. Suitability compares risk with the IPS risk "
                  "level, not past returns.", rng),
        _question("The best check that the stress model is credible is to:",
                  "Compare scenario losses with what similar portfolios lost in the real episodes",
                  ["Increase the confidence level of VaR", "Use more factors until R² is close to 1"],
                  f"A 60/40 lost about 17% in 2022 and about 20% in 2008; the model shows "
                  f"{rate / value * 100:+.1f}% and {crash / value * 100:+.1f}%. Back-checking against history keeps "
                  "scenarios honest; more factors can overfit.", rng),
    ]
    return {"topic": "Portfolio Management", "title": "Risk contributions and stress tests (live 60/40)",
            "vignette": vignette, "questions": questions}


def item_trading(day=None) -> dict:
    """CFA L2 Portfolio Management: position sizing from risk, reward-to-risk and trading cost (live prices)."""
    import academy_desk as desk
    rng = _rng("trading", day)
    try:
        plan = desk.trade_plan_task(day)
        execution = desk.execution_task(day)
    except MissingData:
        raise
    ref = plan["reference"]
    distance = abs(plan["price"] - ref["stop"])
    budget = plan["budget"]
    vignette = (f"A trader runs a {money(plan['book'])} paper book and risks {pct(budget / plan['book'])} of it per "
                f"trade. Today's idea is {plan['direction'].lower()} {plan['name']} ({plan['symbol']}) at "
                f"{plan['price']:,.4g}; its average daily move (ATR) is {plan['atr']:,.4g}. The stop is placed 2 ATR "
                f"from entry and the target 3 ATR. Separately, a {execution['side'].lower()} order in "
                f"{execution['symbol']} arrived at {execution['arrival']:,.4f} and filled at an average of "
                f"{execution['avg_fill']:,.4f}.")
    units = budget / distance
    questions = [
        _question("Ignoring position limits, the number of units the trader should take is closest to:",
                  f"{units:,.0f}", [f"{budget / plan['atr']:,.0f}", f"{budget / plan['price']:,.0f}",
                                    f"{units * 2:,.0f}"],
                  f"Units = risk budget ÷ distance to stop = {budget:,.0f} ÷ {distance:,.4g} = {units:,.0f}. "
                  "Size comes from the stop, not from conviction.", rng),
        _question("The trade's reward-to-risk ratio is:", "1.5", ["2.0", "0.67", "3.0"],
                  "Target 3 ATR ÷ stop 2 ATR = 1.5: a 40% hit rate already breaks even before costs "
                  "(0.4 × 1.5 − 0.6 × 1 = 0).", rng),
        _question("The implementation shortfall of the order is closest to:",
                  f"{execution['is_bps']:.1f} bp", [f"{-execution['is_bps']:.1f} bp", f"{execution['is_bps'] * 10:.1f} bp",
                                                     f"{execution['is_bps'] / 10:.2f} bp"],
                  f"IS = {'(avg − arrival)' if execution['side'] == 'Buy' else '(arrival − avg)'} ÷ arrival × "
                  f"10,000 = {execution['is_bps']:.1f} bp — a cost paid on top of the strategy's return.", rng),
    ]
    return {"topic": "Portfolio Management", "title": f"Trade sizing and execution costs: {plan['symbol']}",
            "vignette": vignette, "questions": questions}


ITEM_SETS: Dict[str, Callable] = {
    "fixed_income": item_fixed_income, "derivatives": item_derivatives,
    "portfolio_risk": item_portfolio_risk, "economics_fx": item_economics_fx,
    "equity": item_equity, "quant": item_quant, "real_estate": item_real_estate, "macro": item_macro,
    "equity_valuation": item_equity_valuation, "news_surprise": item_news_surprise,
    "active_management": item_active_management, "advisory": item_advisory,
    "private_equity": item_private_equity, "stress_testing": item_stress_testing, "trading": item_trading,
}

DESK_ITEM_SETS = {
    "investment_analyst": ["news_surprise", "macro", "economics_fx"],
    "equity_researcher": ["equity_valuation", "equity", "quant"],
    "portfolio_analyst": ["portfolio_risk", "fixed_income", "stress_testing"],
    "portfolio_manager": ["active_management", "quant", "derivatives", "stress_testing"],
    "advisor": ["advisory", "real_estate", "portfolio_risk"],
    "private_markets_analyst": ["private_equity", "equity_valuation", "real_estate"],
    "trader": ["trading", "derivatives", "stress_testing"],
}


def todays_item_set(role: str, day: Optional[date] = None) -> Optional[dict]:
    """One item set for the desk, rotating daily; skips sets whose data is missing."""
    keys = DESK_ITEM_SETS[role]
    start = (day or date.today()).toordinal() % len(keys)
    for key in keys[start:] + keys[:start]:
        try:
            return {"key": key, **ITEM_SETS[key](day)}
        except (MissingData, KeyError, ValueError, IndexError, StopIteration):
            continue
    return None


def grade(item: dict, choices: List[Optional[int]]) -> tuple:
    correct = sum(c == q["answer"] for c, q in zip(choices, item["questions"]))
    return 100 * correct / len(item["questions"]), correct


def record_cfa(progress: dict, topic: str, correct: int, total: int) -> dict:
    stats = progress.setdefault("cfa", {}).setdefault(topic, {"answered": 0, "correct": 0})
    stats["answered"] += total
    stats["correct"] += correct
    return progress
