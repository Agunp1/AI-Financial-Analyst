"""
Money Basics: the beginner track for people new to money (Vittantra for everyone).

Ten short lessons in plain English. Each has the idea, a worked example that
uses Vittantra's real numbers where a number is needed (budget and fee examples
use clearly illustrative amounts), one thing to try, and a two-question check.
Live examples raise MissingData instead of inventing numbers. Education only —
no investment advice.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Callable, Dict, List, Optional

import pandas as pd

from academy_live import MissingData, _assets, _csv


def _econ(series: str) -> float:
    e = _csv("day76c_economic_dashboard.csv", "multi_asset_universe.py").set_index("series_id")
    if series not in e.index:
        raise MissingData(f"{series} is not in the economic dashboard yet.")
    return float(e.at[series, "latest"])


def _yield(maturity: str) -> float:
    c = _csv("day76c_yield_curve.csv", "multi_asset_universe.py").set_index("maturity")
    if maturity not in c.index:
        raise MissingData(f"No {maturity} Treasury yield saved yet.")
    return float(c.at[maturity, "yield_pct"])


def _asset(symbol: str, field: str) -> float:
    a = _assets()
    if symbol not in a.index or pd.isna(a.at[symbol, field]):
        raise MissingData(f"No {field} for {symbol} yet.")
    return float(a.at[symbol, field])


# ---------------------------------------------------------------- worked examples

def ex_budget() -> str:
    pay = 4000
    return (f"Illustrative take-home pay of ${pay:,} a month: **needs** (rent, food, bills) about ${pay * 0.5:,.0f}, "
            f"**wants** (eating out, trips) about ${pay * 0.3:,.0f}, **saving and debt repayment** about "
            f"${pay * 0.2:,.0f}. An emergency fund of 3–6 months of needs would be ${pay * 0.5 * 3:,.0f}–"
            f"${pay * 0.5 * 6:,.0f}.")


def ex_inflation() -> str:
    inf = _econ("CPIAUCSL") / 100
    ten = 1000 / (1 + inf) ** 10
    return (f"US prices are rising about **{inf:.1%} a year** (latest CPI). If that continued, $1,000 kept in a "
            f"drawer would buy only about **${ten:,.0f}** worth of today's goods in 10 years.")


def ex_compounding() -> str:
    rate = _yield("3M") / 100
    simple, compound = 1000 * (1 + rate * 10), 1000 * (1 + rate) ** 10
    thirty = 1000 * (1 + rate) ** 30
    return (f"Safe 3-month US Treasury bills pay about **{rate:.2%} a year** today. $1,000 earning that for 10 years "
            f"grows to **${compound:,.0f}** when interest earns interest (compounding), versus ${simple:,.0f} without; "
            f"after 30 years, **${thirty:,.0f}**.")


def ex_loans() -> str:
    rate = _econ("MORTGAGE30US") / 100
    loan, n = 300_000, 360
    r = rate / 12
    payment = loan * r / (1 - (1 + r) ** -n)
    total = payment * n
    return (f"30-year US mortgage rates are about **{rate:.2%}**. On a $300,000 loan the monthly payment is about "
            f"**${payment:,.0f}**, and over 30 years you pay about **${total:,.0f}** — ${total - loan:,.0f} of it is "
            "interest. Paying extra early cuts that interest the most.")


def ex_stocks() -> str:
    yr, dd = _asset("SPY", "return_12m"), _asset("SPY", "max_drawdown_1y")
    return (f"Owning a share means owning a tiny piece of a company. The S&P 500 (500 big US companies) returned "
            f"**{yr:+.1%}** over the past year, but at its worst point in that year it was **{dd:.1%}** below its "
            "previous high. Stocks grow over long periods but can fall sharply along the way.")


def ex_risk() -> str:
    stock_vol, cash = _asset("SPY", "volatility_1y"), _yield("3M") / 100
    bad_year = -1.645 * stock_vol
    return (f"Risk means how much the value jumps around. US stocks moved about **{stock_vol:.0%} a year** up or "
            f"down (volatility); a bad year (about 1 in 20) could mean roughly **{bad_year:.0%}**. Treasury bills "
            f"barely move and pay about {cash:.1%}. Higher possible return comes with bigger swings.")


def ex_diversification() -> str:
    moves = []
    for symbol, name in (("SPY", "US stocks"), ("AGG", "US bonds"), ("GLD", "Gold"), ("BTC-USD", "Bitcoin")):
        try:
            moves.append((name, _asset(symbol, "return_12m")))
        except MissingData:
            continue
    if len(moves) < 3:
        raise MissingData("Not enough asset returns saved yet.")
    best, worst = max(moves, key=lambda m: m[1]), min(moves, key=lambda m: m[1])
    listing = ", ".join(f"{n} {r:+.0%}" for n, r in moves)
    return (f"Past year: {listing}. The best was **{best[0]}**, the worst **{worst[0]}** — and the order changes "
            "from year to year. Spreading money across different things means one bad performer hurts less.")


def ex_bonds() -> str:
    ten, tlt = _yield("10Y"), _asset("TLT", "return_12m")
    return (f"A bond is a loan you give, which pays interest. Lending to the US government for 10 years pays about "
            f"**{ten:.2f}%** a year. When interest rates rise, older bonds paying less become worth less: long-term "
            f"Treasury bonds (TLT) returned **{tlt:+.1%}** over the past year.")


def ex_economy() -> str:
    u, fed, inf = _econ("UNRATE"), _econ("FEDFUNDS"), _econ("CPIAUCSL")
    stance = "above" if inf > 2 else "near"
    return (f"The economy today: unemployment **{u:.1f}%**, inflation **{inf:.1f}%** ({stance} the 2% goal), and "
            f"the central bank's rate **{fed:.2f}%**. When inflation is high the central bank keeps rates higher, "
            "which makes loans dearer and can slow spending — and that moves markets.")


def ex_mistakes() -> str:
    start, years, gross = 10_000, 30, 0.06
    cheap, dear = start * (1 + gross - 0.001) ** years, start * (1 + gross - 0.01) ** years
    return (f"Illustrative: $10,000 growing 6% a year for 30 years ends near **${cheap:,.0f}** with a 0.1% yearly fee "
            f"but only **${dear:,.0f}** with a 1% fee — a difference of ${cheap - dear:,.0f}. Watch fees, and walk "
            "away from anyone promising 'guaranteed' high returns.")


LESSONS: List[dict] = [
    {"id": "MB1", "title": "Where your money goes: budgeting and an emergency fund",
     "idea": "Know what comes in and what goes out. A simple rule is 50/30/20: half for needs, 30% for wants, 20% for "
             "saving and paying off debt. Keep an emergency fund of 3–6 months of needs before investing.",
     "example": ex_budget, "try": "Write down last month's spending in three groups: needs, wants, saving.",
     "check": [("In the 50/30/20 rule, what is the 20% for?", ["Saving and paying off debt", "Rent", "Holidays"], 0),
               ("Why keep an emergency fund?", ["So a surprise bill does not force you to borrow or sell at a bad time",
                                                "To get rich quickly", "Because banks require it"], 0)]},
    {"id": "MB2", "title": "Inflation: why money loses value",
     "idea": "Inflation means prices rise over time, so the same money buys less. Cash kept idle quietly loses value.",
     "example": ex_inflation, "try": "Think of something you buy often. Did its price go up in the last year?",
     "check": [("If inflation is 4%, a $100 basket next year costs about…", ["$104", "$96", "$100"], 0),
               ("Money kept in a drawer during inflation…", ["Buys less over time", "Grows", "Stays worth the same"], 0)]},
    {"id": "MB3", "title": "Interest and compounding: money that grows on its own",
     "idea": "Interest is what you earn for saving (or pay for borrowing). Compounding is earning interest on your "
             "interest — slow at first, powerful over many years. Starting early matters more than starting big.",
     "example": ex_compounding, "try": "Ask yourself: how many years until you would want to use your savings?",
     "check": [("Compounding means…", ["Earning interest on your interest", "Paying a fee", "Only earning once"], 0),
               ("What helps compounding most?", ["Time", "Checking prices every day", "Luck"], 0)]},
    {"id": "MB4", "title": "Loans and EMIs: the real cost of borrowing",
     "idea": "A loan is repaid in equal monthly instalments (EMIs). Early payments are mostly interest, so the total "
             "paid can be far more than the amount borrowed. Extra early payments save the most interest.",
     "example": ex_loans, "try": "If you have a loan, find its interest rate and how many payments are left.",
     "check": [("Early EMI payments are mostly…", ["Interest", "The amount borrowed", "Fees"], 0),
               ("Paying extra early on a loan…", ["Saves the most interest", "Costs more", "Makes no difference"], 0)]},
    {"id": "MB5", "title": "What is a stock?",
     "idea": "A share is a small piece of ownership in a company. If the company grows its profits, the share can be "
             "worth more; if it struggles, the share can fall. Prices move every day on news and mood.",
     "example": ex_stocks, "try": "Pick a company whose product you use. Open Equity Research and type its ticker.",
     "check": [("Buying a share means…", ["Owning a small piece of a company", "Lending to the company",
                                          "A guaranteed return"], 0),
               ("Over one year, stock prices…", ["Can rise overall but fall sharply along the way", "Only go up",
                                                 "Never change"], 0)]},
    {"id": "MB6", "title": "Risk: how bumpy is the ride?",
     "idea": "Risk is how much an investment's value jumps around. Safe savings barely move; stocks can swing a lot. "
             "Only take risk with money you will not need soon.",
     "example": ex_risk, "try": "Ask yourself: if your investment fell 20% this year, would you stay calm?",
     "check": [("Higher possible returns usually come with…", ["Bigger ups and downs", "No risk", "Lower fees"], 0),
               ("Money needed next month should be…", ["Kept safe, not in stocks", "All in stocks", "In bitcoin"], 0)]},
    {"id": "MB7", "title": "Diversification: don't put all your eggs in one basket",
     "idea": "Spreading money across different investments — stocks, bonds, different countries — means one bad "
             "performer hurts less. Nobody knows in advance which one will do best.",
     "example": ex_diversification, "try": "Open My Portfolio and look at a model portfolio's mix of investments.",
     "check": [("Diversification helps because…", ["One bad investment hurts less", "It guarantees profit",
                                                  "It removes all risk"], 0),
               ("The best investment each year…", ["Changes and is hard to predict", "Is always the same",
                                                  "Is always gold"], 0)]},
    {"id": "MB8", "title": "Bonds: lending money for interest",
     "idea": "A bond is a loan to a government or company that pays regular interest and returns your money at the "
             "end. Bonds usually move less than stocks, but their prices fall when interest rates rise.",
     "example": ex_bonds, "try": "Open Markets and find today's 10-year Treasury yield.",
     "check": [("A bond is…", ["A loan that pays interest", "A piece of a company", "A bank account"], 0),
               ("When interest rates rise, existing bond prices usually…", ["Fall", "Rise", "Stay the same"], 0)]},
    {"id": "MB9", "title": "How the economy moves markets",
     "idea": "Jobs, prices and interest rates shape what companies earn and what investors pay. High inflation makes "
             "central banks keep rates high, which makes borrowing dearer and can cool the economy and markets.",
     "example": ex_economy, "try": "Read today's Market & economy check on Home and say it in your own words.",
     "check": [("When inflation is high, central banks usually…", ["Keep interest rates higher", "Print more money",
                                                                   "Close banks"], 0),
               ("Higher interest rates make loans…", ["More expensive", "Cheaper", "Free"], 0)]},
    {"id": "MB10", "title": "Avoiding money mistakes",
     "idea": "Small fees add up over decades. 'Guaranteed' high returns are a warning sign of a scam. Don't chase "
             "yesterday's winners, and don't invest money you cannot afford to lose.",
     "example": ex_mistakes, "try": "Check the yearly fee of any fund or account you have.",
     "check": [("Someone promises 'guaranteed' 20% a year. This is…", ["A warning sign", "A great deal", "Normal"], 0),
               ("A 1% yearly fee over 30 years…", ["Can cost a large share of your money", "Does not matter",
                                                  "Is always worth it"], 0)]},
]
LESSON_BY_ID: Dict[str, dict] = {l["id"]: l for l in LESSONS}


def example_text(lesson: dict) -> str:
    """The worked example, or the reason it is not available (never an invented number)."""
    try:
        return lesson["example"]()
    except MissingData as exc:
        return f"Example not available yet: {exc}"


def done(progress: dict) -> List[str]:
    return list((progress or {}).get("basics_done", []))


def mark_done(progress: dict, lesson_id: str, day: Optional[date] = None) -> None:
    items = progress.setdefault("basics_done", [])
    if lesson_id not in items:
        items.append(lesson_id)
        progress.setdefault("basics_log", []).append({"id": lesson_id,
                                                      "date": (day or date.today()).isoformat()})


def done_on(progress: dict, day: date) -> List[str]:
    return [e["id"] for e in (progress or {}).get("basics_log", []) if e.get("date") == day.isoformat()]


def next_lesson(progress: dict, day: Optional[date] = None) -> dict:
    """First lesson not finished before `day` (so today's lesson stays put once you finish it)."""
    today = set(done_on(progress, day or date.today()))
    finished = set(done(progress)) - today
    return next((l for l in LESSONS if l["id"] not in finished), LESSONS[-1])


def grade(lesson: dict, answers: List[int]) -> int:
    return sum(a == q[2] for a, q in zip(answers, lesson["check"]))
