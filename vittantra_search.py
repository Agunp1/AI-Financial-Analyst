"""
Findability: one search box that takes you to any page, tab, tool, concept or company,
plus the role "Focus" used to slim the menu.

Each search target is (label shown in the box, page, tabs to open, widget state to set, market).
Selecting one sets the page, opens the named tab(s) — `install()` makes every st.tabs call open
a pending tab — and fills fields such as the Research ticker. Nothing is executed or saved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import pandas as pd
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
PENDING_TABS = "vt_goto_tabs"
BOX_KEY = "vt-search"


@dataclass(frozen=True)
class Target:
    label: str
    page: str
    tabs: tuple = ()
    state: tuple = ()                      # ((widget key, value), ...)
    market: Optional[str] = None

    def state_dict(self) -> Dict[str, object]:
        return dict(self.state)


def _t(label, page, tabs=(), market=None, **state) -> Target:
    return Target(label, page, tuple([tabs] if isinstance(tabs, str) else tabs), tuple(state.items()), market)


RV = "research-view"                      # Research page view picker
ACADEMY_ROLE = "desk-role"

# Topics, tools and concepts → where they live. Labels carry their own search words.
TOPICS: List[Target] = [
    # Markets & economy
    _t("Morning market note (US and world) — Agent Desk", "Agent Desk", "Run an agent"),
    _t("Morning pack: all seven analyst agents — Agent Desk", "Agent Desk", "Morning pack (all agents)"),
    _t("World Brief: headlines linked to data moves, event calendar — Markets", "Markets", "World Brief"),
    _t("Cross-asset overview: returns, volatility, drawdown — Markets", "Markets", "Overview"),
    _t("Macro betas: how each asset class reacts to growth, inflation, rates — Markets", "Markets", "Macro & Economy"),
    _t("Yield curve, Treasury yields, credit spreads (rates & credit) — Markets", "Markets", "Rates & Credit"),
    _t("Currencies (FX), carry trade — Markets", "Markets", "FX"),
    _t("Commodities: oil, gold, copper — Markets", "Markets", "Commodities"),
    _t("Crypto / digital assets: Bitcoin — Markets", "Markets", "Digital Assets"),
    _t("Real estate, REITs, commercial property — Markets", "Markets", "Real Estate"),
    _t("Alternatives: hedge-fund style, private markets proxies — Markets", "Markets", "Alternatives"),
    _t("Equity indices: S&P 500, Nasdaq, Russell, international — Markets", "Markets", "Equity Indices"),
    _t("US economy: recession watch, Sahm rule, inflation vs 2%, jobs — Economy", "Economy", market="US"),
    _t("India economy: CPI inflation, RBI repo rate, GDP, rupee — Economy (India)", "Economy", market="India"),
    _t("World economies: growth vs inflation, 17 countries, bond yields — Economy (World)", "Economy", market="World"),
    _t("India markets: Nifty 50, Sensex, sectors, India VIX — Markets (India)", "Markets", market="India"),
    _t("Nifty 50 stocks — Markets (India)", "Markets", "Nifty 50 stocks", market="India"),
    _t("Rupee, gold and gilts (India) — Markets (India)", "Markets", "Rupee, gold and gilts", market="India"),
    _t("India REITs and InvITs — Markets (India)", "Markets", "REITs and InvITs", market="India"),
    _t("World stock markets by region: Europe, Japan, China, Gulf — Markets (World)", "Markets", market="World"),
    _t("Europe stock markets: Euro Stoxx, DAX, FTSE — Markets (World)", "Markets", "Europe", market="World"),
    _t("Asia-Pacific stock markets: Nikkei, Hang Seng, Shanghai, KOSPI — Markets (World)", "Markets", "Asia-Pacific",
       market="World"),
    _t("Middle East & Africa markets: Saudi, UAE, South Africa — Markets (World)", "Markets", "Middle East & Africa",
       market="World"),
    _t("World currencies: euro, yen, yuan, pound — Markets (World)", "Markets", "Currencies", market="World"),
    _t("Government bond yields worldwide, real yields — Markets (World)", "Markets", "Bond yields", market="World"),
    # Equity research
    _t("Research any US company: valuation note (type a ticker) — Equity Research", "Research",
       **{RV: "Valuation & reports"}),
    _t("DCF valuation (discounted cash flow), residual income, DDM — Equity Research", "Research",
       **{RV: "Valuation & reports"}),
    _t("Reverse DCF: growth priced in — Equity Research", "Research", **{RV: "Valuation & reports"}),
    _t("Multi-factor ratings, IC (information coefficient), factor tests — Equity Research", "Research",
       **{RV: "Multi-factor ratings"}),
    _t("Stock screener: all US-listed stocks, fundamentals — Equity Research", "Research",
       **{RV: "All US-listed stocks"}),
    _t("Fundamental scores: value, growth, quality, financial health — Equity Research", "Research",
       **{RV: "Research universe (33 stocks)"}),
    # Trading
    _t("Trade ideas: setups, entry, stop, target, size — Trading Desk", "Trading Desk", "Ideas"),
    _t("Market regime: S&P 500 vs 200-day, VIX — Trading Desk", "Trading Desk", "Agent brief"),
    _t("Paper trading blotter (nothing executed) — Trading Desk", "Trading Desk", "Paper blotter"),
    _t("Backtest of trading rules after costs — Trading Desk", "Trading Desk", "Rule history"),
    _t("Full scan of every instrument — Trading Desk", "Trading Desk", "Full scan"),
    # Portfolio & risk
    _t("Model portfolio, optimizer, tracking error, information ratio — Portfolio Construction",
       "Portfolio Manager", "Model portfolio"),
    _t("Performance attribution: Brinson, allocation vs selection — Portfolio Construction", "Portfolio Manager",
       "Attribution"),
    _t("What-if: change weights, macro scenarios, stress test, crash — Portfolio Construction", "Portfolio Manager",
       "What-if"),
    _t("Risk overview: limits, alerts, approvals — Risk Overview", "Command Center"),
    _t("VaR, expected shortfall, risk drivers, stress tests — Risk Analytics", "Risk Intelligence"),
    _t("Risk budgets, Euler risk contributions — Risk Budgets", "Portfolio"),
    _t("Governance: limit breaches and actions — Governance", "Governance"),
    _t("Remediation proposal: reduce risk, approve or reject — Remediation", "Remediation"),
    _t("Risk brief: AI analyst summary of risk — Risk Brief", "AI Analyst", "Risk Drivers"),
    _t("My portfolio: build your own, risk, watchlist, alerts — My Portfolio", "My Portfolio"),
    _t("What changed: investment thesis monitor, sell discipline, kill criteria — What Changed", "What Changed",
       "Needs review"),
    _t("Add an investment thesis: why I own it, what would make me sell — What Changed", "What Changed",
       "Add a thesis"),
    _t("Decision log: dated keep / trim / exit decisions — What Changed", "What Changed", "Decision log"),
    # Clients
    _t("Client questionnaire, risk profile, IPS — Advisory", "Advisory", "New client questionnaire"),
    _t("Model allocations, capital market assumptions — Advisory", "Advisory", "Model allocations"),
    _t("Goal planner, Monte Carlo, retirement odds — Advisory", "Advisory", "Goal planner"),
    _t("Suitability checks for clients — Advisory", "Advisory", "Clients"),
    _t("Ask a question (copilot), answers with citations — Copilot", "Copilot"),
    # PE / VC
    _t("PE/VC deal flow: screen startups — Academy (PE/VC desk)", "Academy", ("Work Desk", "Deal flow"),
       **{ACADEMY_ROLE: "private_markets_analyst"}),
    _t("Term sheet, cap table, option pool, exit waterfall — Academy (PE/VC desk)", "Academy",
       ("Work Desk", "Term sheet"), **{ACADEMY_ROLE: "private_markets_analyst"}),
    _t("LBO model: leveraged buyout, MOIC, IRR — Academy (PE/VC desk)", "Academy", ("Work Desk", "LBO"),
       **{ACADEMY_ROLE: "private_markets_analyst"}),
    _t("PE/VC interview prep — Academy (PE/VC desk)", "Academy", ("Work Desk", "Interview prep"),
       **{ACADEMY_ROLE: "private_markets_analyst"}),
    # Learn
    _t("SQL practice: queries on real data, graded — Tools Lab", "Tools Lab", "SQL"),
    _t("Python practice: pandas, returns, VaR, backtest, Sharpe — Tools Lab", "Tools Lab", "Python"),
    _t("Excel practice: XLOOKUP, PMT, IRR, workbook download — Tools Lab", "Tools Lab", "Excel"),
    _t("Financial modelling: DCF, loan, portfolio volatility, LBO, IFRS 16 leases — Tools Lab", "Tools Lab",
       "Modelling"),
    _t("IFRS vs US GAAP: leases (IFRS 16), FIFO vs LIFO inventory — Tools Lab", "Tools Lab", "Excel"),
    _t("Data hunting: find data on FRED, SEC EDGAR, RBI, World Bank, MOSPI — Tools Lab", "Tools Lab", "Data hunting"),
    _t("Which tools finance professionals use — Tools Lab", "Tools Lab", "Tool guide"),
    _t("CFA Level II item sets, practice questions — Academy", "Academy", "CFA Level II"),
    _t("CFA Level II study plan, exam countdown — Job Tracker", "Job Tracker", "CFA Level II plan"),
    _t("Lessons: concepts with live examples — Academy", "Academy", "Lessons"),
    _t("Daily desk task for your role — Academy", "Academy", "Work Desk"),
    _t("Role handbook: what each job does — Academy", "Academy", "Role Handbook"),
    _t("Case studies from Vittantra data — Academy", "Academy", "Case Studies"),
    _t("My work record: graded tasks — Academy", "Academy", "Work Record"),
    _t("Today's plan: three steps — Job Tracker", "Job Tracker", "Today"),
    _t("Readiness per role: how job-ready am I — Job Tracker", "Job Tracker", "Readiness"),
    _t("Evidence pack for interviews — Job Tracker", "Job Tracker", "Evidence pack"),
    _t("Money Basics: beginner lessons (saving, interest, inflation, stocks) — Money Basics", "Money Basics"),
    _t("Glossary of finance terms — Guide", "Guide", "Glossary"),
    _t("A day on the desk, by role — Guide", "Guide", "A day on the desk"),
    _t("Playbooks: step-by-step how to do each job — Guide", "Guide", "Playbooks"),
    _t("How professionals test factors — Guide", "Guide", "Factors"),
    _t("Asset classes explained — Guide", "Guide", "Asset classes"),
    _t("Careers worldwide: CFA, FRM, FINRA, IMC, NISM licences by region — Guide", "Guide", "Careers worldwide"),
    _t("How to find your way around Vittantra — Guide", "Guide", "Navigation"),
    _t("Data sources, refresh times, data checks — Data & System", "System"),
]

# Topics on the Markets and Economy pages without a market refer to the US view.
TOPICS = [Target(t.label, t.page, t.tabs, t.state, t.market or ("US" if t.page in ("Markets", "Economy") else None))
          for t in TOPICS]

# The role "Focus" slims the menu to the pages that job uses (Home is always shown).
FOCUS: Dict[str, List[str]] = {
    "All pages": [],
    "Investment analyst": ["What Changed", "Agent Desk", "Markets", "Economy", "Research", "Tools Lab", "Job Tracker", "Academy"],
    "Equity research": ["What Changed", "Agent Desk", "Research", "Markets", "Economy", "Tools Lab", "Job Tracker", "Academy"],
    "Portfolio manager": ["My Portfolio", "What Changed", "Agent Desk", "Portfolio Manager", "Command Center", "Risk Intelligence",
                          "Markets", "Economy", "Job Tracker", "Academy"],
    "Risk analyst": ["Agent Desk", "Command Center", "Risk Intelligence", "Portfolio", "Governance", "Remediation",
                     "AI Analyst", "Job Tracker", "Academy"],
    "Trader": ["Agent Desk", "Trading Desk", "Markets", "Economy", "Job Tracker", "Academy"],
    "PE / VC analyst": ["What Changed", "Academy", "Research", "Markets", "Tools Lab", "Job Tracker"],
    "New to finance": ["Money Basics", "Markets", "Economy", "My Portfolio", "Tools Lab", "Guide"],
}
FOCUS_KEY = "vt-focus"


def focus_pages(focus: Optional[str]) -> Optional[List[str]]:
    """Pages to show for a focus (None = every page)."""
    pages = FOCUS.get(focus or "All pages") or []
    return ["Home"] + pages + ["Guide", "System"] if pages else None


# ==============================================================
# INDEX
# ==============================================================

def page_targets(labels: Dict[str, str]) -> List[Target]:
    import vittantra_guide as guide
    out = []
    for page, label in labels.items():
        what = guide.PAGE_HELP.get(page, {}).get("what", "")
        words = what.split(".")[0][:90] if what else ""
        out.append(_t(f"{label} (page){' — ' + words if words else ''}", page))
    return out


def company_targets(base: Path = BASE_DIR) -> List[Target]:
    """Every company in the all-US scan → its on-demand research note."""
    frames = []
    for name in ("day76_us_fundamental_scores.csv", "day76_fundamental_scores.csv"):
        path = base / name
        if path.exists():
            try:
                df = pd.read_csv(path, usecols=lambda c: c in ("ticker", "company", "name", "sector"))
                frames.append(df)
            except Exception:
                pass
    if not frames:
        return []
    df = pd.concat(frames).drop_duplicates("ticker")
    name_col = "company" if "company" in df.columns else "name" if "name" in df.columns else None
    out = []
    for r in df.itertuples(index=False):
        ticker = str(getattr(r, "ticker"))
        name = str(getattr(r, name_col)) if name_col and pd.notna(getattr(r, name_col)) else ""
        out.append(_t(f"{ticker} · {name} — company research note".replace(" ·  —", " —"), "Research",
                      **{RV: "Valuation & reports", "any-ticker": ticker}))
    return out


@st.cache_data(show_spinner=False, ttl=3600)
def _company_index(base: str) -> List[Target]:
    return company_targets(Path(base))


def index(labels: Dict[str, str], base: Path = BASE_DIR) -> List[Target]:
    seen, out = set(), []
    for t in TOPICS + page_targets(labels) + _company_index(str(base)):
        if t.label not in seen:
            seen.add(t.label)
            out.append(t)
    return out


def find(query: str, targets: Sequence[Target], limit: int = 10) -> List[Target]:
    """Simple ranked search (used by tests and as a fallback): all words must appear; label start scores higher."""
    words = [w for w in query.lower().split() if w]
    if not words:
        return []
    hits = []
    for t in targets:
        text = t.label.lower()
        if all(w in text for w in words):
            score = (0 if text.startswith(words[0]) else 1, len(text))
            hits.append((score, t))
    return [t for _, t in sorted(hits, key=lambda x: x[0])[:limit]]


# ==============================================================
# STREAMLIT
# ==============================================================

def go(target: Target) -> None:
    """Move to a target: market (if given), page, tabs to open and fields to fill."""
    import vittantra_market
    if target.market:
        st.session_state["market"] = target.market
    allowed = vittantra_market.allowed_pages(target.market or vittantra_market.current())
    if allowed is not None and target.page not in allowed:
        st.session_state["market"] = "US"                  # e.g. Research exists only in the US view
    st.session_state["nav"] = target.page
    st.session_state[PENDING_TABS] = list(target.tabs)
    for key, value in target.state_dict().items():
        st.session_state[key] = value
    focus = focus_pages(st.session_state.get(FOCUS_KEY))
    if focus is not None and target.page not in focus:
        st.session_state[FOCUS_KEY] = "All pages"          # keep the destination visible in the menu
    st.session_state["vt_close_menu"] = True


def _on_pick() -> None:
    label = st.session_state.get(BOX_KEY)
    target = st.session_state.get("vt_search_map", {}).get(label)
    st.session_state[BOX_KEY] = None
    if target is not None:
        go(target)


def search_box(labels: Dict[str, str]) -> None:
    """The search box at the top of the menu."""
    targets = index(labels)
    st.session_state["vt_search_map"] = {t.label: t for t in targets}
    st.selectbox("Search", [t.label for t in targets], index=None, key=BOX_KEY, on_change=_on_pick,
                 placeholder="Search: DCF, VaR, Apple, SQL, India inflation…", label_visibility="collapsed",
                 help="Type a topic, tool, concept or company (ticker or name) and pick a result.")


def focus_picker() -> None:
    st.session_state.setdefault(FOCUS_KEY, "All pages")
    st.selectbox("Focus", list(FOCUS), key=FOCUS_KEY,
                 help="Show only the pages a role uses. Search still finds everything.")


def install() -> None:
    """Make st.tabs open the tab a search asked for (once), on every page."""
    from streamlit.delta_generator import DeltaGenerator
    if getattr(DeltaGenerator.tabs, "_vt_search", False):
        return
    original = DeltaGenerator.tabs

    def tabs(self, labels, *args, **kwargs):
        pending = st.session_state.get(PENDING_TABS) or []
        match = next((p for p in pending if p in list(labels)), None)
        if match is not None and not kwargs.get("default"):
            kwargs["default"] = match
            st.session_state[PENDING_TABS] = [p for p in pending if p != match]
        return original(self, labels, *args, **kwargs)

    tabs._vt_search = True
    DeltaGenerator.tabs = tabs
    main = st._main
    st.tabs = lambda *a, **k: tabs(main, *a, **k)
