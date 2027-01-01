"""
Vittantra for everyone: three experience levels and an "Explain simply" switch.

  New to money      plain-English explanations everywhere, the Money Basics track
  Learning finance  lessons and CFA practice with explanations one click away
  Professional      the full desks, agents and tools (unchanged)

The level is saved in the person's work record (`profile.level`); visitors keep
it for the visit. "Explain simply" adds a short plain-English box under the top
bar of each page, written from Vittantra's live numbers — never invented: when
data is missing, the box says so. Pure functions plus small Streamlit helpers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent

LEVELS: Dict[str, dict] = {
    "new": {"label": "New to money",
            "who": "Curious about money, saving or investing — no finance background needed.",
            "start": "Start with Money Basics: short lessons using today's real numbers.",
            "simple_default": True},
    "learning": {"label": "Learning finance",
                 "who": "Studying finance, an MBA, or the CFA exams.",
                 "start": "Start with the Academy lessons and a CFA Level II item set each day.",
                 "simple_default": False},
    "pro": {"label": "Professional",
            "who": "Working in or applying for investment, research, trading or risk roles.",
            "start": "Start with the Job Tracker: one real desk task, one CFA item set, one lesson a day.",
            "simple_default": False},
}
DEFAULT_LEVEL = "pro"


# ==============================================================
# LEVEL STORAGE
# ==============================================================

def level_of(progress: Optional[dict]) -> Optional[str]:
    level = ((progress or {}).get("profile") or {}).get("level")
    return level if level in LEVELS else None


def set_level(progress: dict, level: str) -> None:
    if level not in LEVELS:
        raise ValueError(f"Unknown level {level}")
    progress.setdefault("profile", {})["level"] = level


# ==============================================================
# PLAIN-ENGLISH HELPERS
# ==============================================================

def _csv(name: str, base: Path = BASE_DIR) -> Optional[pd.DataFrame]:
    path = Path(base) / name
    try:
        return pd.read_csv(path) if path.exists() else None
    except Exception:
        return None


def _num(x) -> Optional[float]:
    try:
        v = float(x)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def _updown(x: float, up: str = "up", down: str = "down") -> str:
    return up if x >= 0 else down


def _pct(x: float, digits: int = 1) -> str:
    return f"{abs(x) * 100:.{digits}f}%"


def market_lines(base: Path = BASE_DIR) -> List[str]:
    """Today's US market and economy in plain sentences, from Vittantra's saved data."""
    out = []
    assets = _csv("day76c_asset_analytics.csv", base)
    if assets is not None:
        a = assets.set_index("symbol")
        if "SPY" in a.index and _num(a.at["SPY", "return_1d"]) is not None:
            r = float(a.at["SPY", "return_1d"])
            out.append(f"US stocks (the S&P 500, the 500 biggest US companies) went {_updown(r)} {_pct(r, 2)} "
                       f"on the last trading day.")
            yr = _num(a.at["SPY", "return_12m"])
            if yr is not None:
                out.append(f"Over the past year they are {_updown(yr)} {_pct(yr)}: $1,000 invested a year ago is "
                           f"about ${1000 * (1 + yr):,.0f} today (before fees and taxes).")
    econ = _csv("day76c_economic_dashboard.csv", base)
    if econ is not None:
        e = econ.set_index("series_id")
        if "CPIAUCSL" in e.index:
            inf = float(e.at["CPIAUCSL", "latest"]) / 100
            out.append(f"Prices in the US are rising about {_pct(inf)} a year (inflation): something that cost "
                       f"$100 a year ago costs about ${100 * (1 + inf):,.0f} now.")
        if "UNRATE" in e.index:
            u = float(e.at["UNRATE", "latest"])
            out.append(f"About {u:.1f} out of every 100 people who want a job in the US do not have one "
                       f"(unemployment {u:.1f}%).")
        if "FEDFUNDS" in e.index:
            out.append(f"The US central bank's interest rate is {float(e.at['FEDFUNDS', 'latest']):.2f}% — it "
                       "sets the base cost of borrowing for loans and the return on savings.")
    curve = _csv("day76c_yield_curve.csv", base)
    if curve is not None and "10Y" in set(curve["maturity"]):
        y = float(curve.set_index("maturity").at["10Y", "yield_pct"])
        out.append(f"Lending money to the US government for 10 years pays about {y:.2f}% a year "
                   "(the 10-year Treasury yield), a benchmark for mortgages and other loans.")
    return out


def india_lines(base: Path = BASE_DIR) -> List[str]:
    out = []
    data = _csv("day93_india_analytics.csv", base)
    if data is not None:
        d = data.set_index("symbol")
        if "^NSEI" in d.index and _num(d.at["^NSEI", "return_1d"]) is not None:
            r = float(d.at["^NSEI", "return_1d"])
            out.append(f"Indian stocks (the Nifty 50, India's 50 biggest listed companies) went {_updown(r)} "
                       f"{_pct(r, 2)} on the last trading day.")
            yr = _num(d.at["^NSEI", "return_12m"])
            if yr is not None:
                out.append(f"Over the past year they are {_updown(yr)} {_pct(yr)}: ₹10,000 invested a year ago is "
                           f"about ₹{10000 * (1 + yr):,.0f} today.")
        if "INR=X" in d.index and _num(d.at["INR=X", "price"]) is not None:
            px, yr = float(d.at["INR=X", "price"]), _num(d.at["INR=X", "return_12m"])
            move = (f", {'weaker' if yr > 0 else 'stronger'} than a year ago" if yr is not None else "")
            out.append(f"One US dollar costs about ₹{px:,.2f}{move}. A weaker rupee makes imports like petrol "
                       "and electronics dearer.")
    return out


def _trading_lines(base: Path) -> List[str]:
    try:
        import trader_agent as ta
        reg = ta.regime(ta.load_history(base))
    except Exception:
        return []
    mood = {"Risk-on": "calm and rising — investors are confident",
            "Risk-off": "falling and nervous — investors are cautious",
            "Neutral": "mixed — neither clearly calm nor clearly stressed"}[reg["state"]]
    lines = [f"The market mood today is {mood}."]
    if reg["vix"]:
        lines.append(f"The 'fear gauge' (VIX) is {reg['vix']:.0f}: around 12–15 is calm, above 25 is stressed.")
    lines.append("The trader agent suggests practice trades with a planned exit (stop) that limits any loss to a "
                 "small, fixed amount. These are paper trades only — no real money.")
    return lines


def _risk_lines(base: Path) -> List[str]:
    d = _csv("day67_portfolio_risk_dashboard.csv", base)
    if d is None or d.empty:
        return []
    r = d.iloc[0]
    meaning = {"NORMAL": "everything is within its safety limits", "WATCH": "a few positions are near their limits",
               "WARNING": "some positions are close to breaking their limits",
               "BREACH": "at least one position has gone over its limit", "CRITICAL": "limits are badly broken"}
    status = str(r["portfolio_status"])
    return [f"This page watches a practice portfolio of {int(r['instrument_count'])} investments like a safety guard.",
            f"Today's status is {status}: {meaning.get(status, 'see the details below')}.",
            f"The riskiest position is using {float(r['maximum_risk_budget_utilization']):.0%} of the risk it is "
            "allowed. Above 100% means it needs to be made smaller — and a person always approves that."]


def _portfolio_lines(base: Path) -> List[str]:
    s = _csv("day79_portfolio_summary.csv", base)
    if s is None or s.empty:
        return []
    r = s.iloc[0]
    return [f"This is a model basket of {int(r['holdings'])} US stocks, chosen by a computer from "
            f"{int(r['universe'])} and compared with the market as a whole.",
            f"It is allowed to differ from the market by about {float(r['tracking_error_budget']):.0%} a year in "
            "ups and downs — a limit that keeps the basket from taking wild bets.",
            "Nothing is bought or sold automatically: the basket is a proposal waiting for a person's approval."]


def _research_lines(base: Path) -> List[str]:
    s = _csv("day78_report_summary.csv", base)
    if s is None or s.empty:
        return []
    under = int((s["valuation_signal"] == "Undervalued").sum())
    over = int((s["valuation_signal"] == "Overvalued").sum())
    return ["This page estimates what a company is really worth from its official financial reports, and "
            "compares that with its share price.",
            f"Today the models see {under} companies priced below their estimated value and {over} priced above it.",
            "Estimates depend on assumptions about the future, so they are a starting point for thinking — "
            "not a reason to buy or sell."]


def _agents_lines(base: Path) -> List[str]:
    return ["Seven computer 'analysts' each write a first draft of a finance job: a market summary, a company "
            "report, a risk report and more.",
            "Every number shows where it came from. Your job is to check one number, decide if you agree, and "
            "write your own view."]


def _generic(text: str) -> Callable[[Path], List[str]]:
    return lambda base: [text]


def _economy_lines(base: Path, market: str = "US") -> List[str]:
    sig = _csv("day95_india_signals.csv" if market == "India" else "day95_us_signals.csv", base)
    if sig is None or sig.empty:
        return []
    flagged = sig[sig["flag"] != "OK"]
    country = "India's" if market == "India" else "The US"
    lines = [f"{country} economy today: {len(flagged)} of {len(sig)} warning signals are raised."]
    lines += [str(m) for m in sig["meaning"].head(4)]
    return lines


PAGE_EXPLAINERS: Dict[str, Callable[[Path], List[str]]] = {
    "Economy": _economy_lines,
    "Markets": market_lines,
    "Trading Desk": _trading_lines,
    "Command Center": _risk_lines,
    "Portfolio": _risk_lines,
    "Risk Intelligence": _risk_lines,
    "Portfolio Manager": _portfolio_lines,
    "Research": _research_lines,
    "Agent Desk": _agents_lines,
    "What Changed": _generic("Write down why you bought something and what would make you sell. Vittantra checks "
                             "those reasons every day and tells you when one stops being true. Nothing is sold for "
                             "you; you decide."),
    "My Portfolio": _generic("Build your own basket of investments and see how bumpy the ride could be, whether "
                             "it is spread out enough, and how it might do in a crisis. Nothing is bought for real."),
    "Advisory": _generic("This page shows how an adviser matches investments to a person's goals and how much risk "
                         "they can take. The sample clients are fictional."),
    "Academy": _generic("Practise real finance jobs with today's data. Each task is checked and you get an example "
                        "answer, like a teacher marking homework."),
    "Job Tracker": _generic("Your daily to-do list: one task, one practice question set and one lesson. Small steps "
                            "every day build real skill."),
    "Tools Lab": _generic("Practise the everyday tools of finance jobs — databases (SQL), Python, Excel and "
                          "valuation models — with real numbers. Each answer is checked for you."),
    "Money Basics": _generic("Short lessons on saving, prices, interest, loans and investing — each one uses today's "
                             "real numbers, in plain words."),
}


def explain_page(page: str, market: str = "US", base: Path = BASE_DIR) -> List[str]:
    """Plain-English lines for a page; empty when there is nothing reliable to say."""
    if market == "World" and page in ("Markets", "Home", "Economy"):
        from vittantra_world_page import world_lines
        return world_lines()
    if market == "India" and page in ("Markets", "Home"):
        return india_lines(base)
    if page == "Economy":
        return _economy_lines(base, market)
    fn = PAGE_EXPLAINERS.get(page)
    if fn is None:
        return []
    try:
        return fn(base)
    except Exception:
        return []


# ==============================================================
# STREAMLIT
# ==============================================================

def _progress_for_session():
    import academy_desk as desk
    import vittantra_cloud as cloud
    path = cloud.progress_path()
    return (desk.load_progress(path), path) if path is not None else (None, None)


def current_level() -> Optional[str]:
    import streamlit as st
    if st.session_state.get("vt_level") in LEVELS:
        return st.session_state["vt_level"]
    progress, _ = _progress_for_session()
    level = level_of(progress)
    if level:
        st.session_state["vt_level"] = level
    return level


def save_level(level: str) -> None:
    import streamlit as st
    st.session_state["vt_level"] = level
    st.session_state["vt_simple"] = LEVELS[level]["simple_default"]
    progress, path = _progress_for_session()
    if progress is not None:
        set_level(progress, level)
        from vittantra_academy_page import _save
        _save(progress)


def simple_on() -> bool:
    import streamlit as st
    if "vt_simple" not in st.session_state:
        st.session_state["vt_simple"] = LEVELS[current_level() or DEFAULT_LEVEL]["simple_default"]
    return bool(st.session_state["vt_simple"])


def sidebar_controls() -> None:
    """Level picker and the Explain-simply switch, in the sidebar."""
    import streamlit as st
    level = current_level() or DEFAULT_LEVEL
    keys = list(LEVELS)
    st.session_state["vt-level-pick"] = level
    st.selectbox("Your level", keys, format_func=lambda k: LEVELS[k]["label"], key="vt-level-pick",
                 on_change=lambda: save_level(st.session_state["vt-level-pick"]),
                 help="Changes how Vittantra explains things and what Home suggests.")
    simple_on()
    st.toggle("Explain simply", key="vt_simple", help="Adds a plain-English summary at the top of each page.")


def welcome_question() -> bool:
    """First visit: ask how the person describes themselves. Returns True if the question was shown."""
    import streamlit as st
    if current_level():
        return False
    with st.container(border=True):
        st.markdown("#### How would you describe yourself?")
        st.caption("Vittantra adapts its explanations and your daily plan. You can change this any time in the sidebar.")
        cols = st.columns(3)
        for col, (key, info) in zip(cols, LEVELS.items()):
            with col.container(border=True):
                st.markdown(f"**{info['label']}**")
                st.caption(info["who"])
                st.caption(info["start"])
                st.button("This is me", key=f"vt-level-{key}", width="stretch", on_click=save_level, args=(key,),
                          type="primary" if key == "new" else "secondary")
    return True


def page_box(page: str, market: str = "US") -> None:
    """The 'In plain English' box under the top bar, when Explain simply is on."""
    import streamlit as st
    if not simple_on():
        return
    lines = explain_page(page, market)
    if not lines:
        return
    with st.container(border=True):
        st.markdown("**In plain English**  \n" + "  \n".join(f"· {line}" for line in lines))
