"""
Application chrome: grouped navigation and the top bar with a market ticker,
in the style of professional platforms (terse, data-first, no decoration).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import streamlit as st

import vittantra_theme as vt


BASE_DIR = Path(__file__).resolve().parent

NAV_GROUPS: List[Tuple[str, List[str]]] = [
    ("Overview", ["Home", "My Portfolio", "What Changed"]),
    ("Assistants", ["Agent Desk", "Copilot"]),
    ("Markets & Research", ["Markets", "Economy", "Research", "Trading Desk"]),
    ("Portfolio & Risk", ["Portfolio Manager", "Command Center", "Risk Intelligence", "Portfolio", "Governance",
                          "Remediation", "AI Analyst", "Advisory"]),
    ("Learn", ["Guide", "Money Basics", "Tools Lab", "Job Tracker", "Academy"]),
    ("System", ["System"]),
]
ALWAYS_OPEN = {"Overview", "System"}         # short areas shown without folding

TICKER: List[Tuple[str, str, str]] = [            # symbol, label, kind
    ("SPY", "S&P 500", "pct"), ("QQQ", "Nasdaq 100", "pct"), ("IWM", "Russell 2000", "pct"),
    ("EFA", "Intl Dev", "pct"), ("DGS10", "UST 10Y", "yield"), ("DX-Y.NYB", "DXY", "pct"),
    ("EURUSD=X", "EUR/USD", "pct"), ("GC=F", "Gold", "pct"), ("CL=F", "WTI", "pct"),
    ("BTC-USD", "Bitcoin", "pct"), ("^VIX", "VIX", "pct"),
]


def _go(page: str) -> None:
    st.session_state["nav"] = page
    st.session_state["vt_close_menu"] = True          # on a phone, close the menu so the page is visible


_CLOSE_MENU_JS = """
<script>
  const doc = window.parent.document;
  if (window.parent.innerWidth <= 640) {
    const btn = doc.querySelector('[data-testid="stSidebarCollapseButton"] button')
             || doc.querySelector('[data-testid="stSidebarCollapseButton"]');
    const bar = doc.querySelector('section[data-testid="stSidebar"]');
    if (btn && bar && bar.getAttribute('aria-expanded') !== 'false') { btn.click(); }
  }
</script>
"""


def close_menu_on_phone() -> None:
    """After a page is picked from the menu, close the sidebar on small screens (no effect on desktop)."""
    if st.session_state.pop("vt_close_menu", False):
        st.html(_CLOSE_MENU_JS, unsafe_allow_javascript=True)


def render_nav(labels: Dict[str, str]) -> str:
    """Search, market switch, role focus and the menu (six areas; only the current one unfolded)."""
    import vittantra_market
    import vittantra_search
    st.session_state.setdefault("nav", "Home")
    st.markdown('<div class="vt-brand">VITTANTRA</div>', unsafe_allow_html=True)
    vittantra_search.search_box(labels)
    vittantra_market.render_switch()
    allowed = vittantra_market.allowed_pages()
    if allowed is not None and st.session_state["nav"] not in allowed:
        st.session_state["nav"] = "Markets"
    vittantra_search.focus_picker()
    focus = vittantra_search.focus_pages(st.session_state.get(vittantra_search.FOCUS_KEY))
    current = st.session_state["nav"]
    if focus is not None and current not in focus:
        focus = focus + [current]
    for section, pages in NAV_GROUPS:
        pages = [p for p in pages if (allowed is None or p in allowed) and (focus is None or p in focus)]
        if not pages:
            continue
        if focus is not None or section in ALWAYS_OPEN:
            st.markdown(f'<div class="vt-nav-section">{section}</div>', unsafe_allow_html=True)
            _nav_buttons(pages, labels, current)
        else:
            with st.expander(section, expanded=current in pages):
                _nav_buttons(pages, labels, current)
    return current


def _nav_buttons(pages, labels, current) -> None:
    for page in pages:
        st.button(labels.get(page, page), key=f"nav-{page}", on_click=_go, args=(page,), width="stretch",
                  type="primary" if page == current else "tertiary")


def _quote(row, kind: str) -> Tuple[str, str]:
    price, move = row.get("price"), row.get("return_1d")
    if kind == "yield":
        return (f"{price:.2f}%" if pd.notna(price) else "—"), ""
    if pd.isna(price):
        return "—", ""
    level = f"{price:,.0f}" if price >= 1000 else f"{price:,.2f}" if price >= 10 else f"{price:,.4f}"
    if pd.isna(move):
        return level, ""
    cls = "vt-up" if move >= 0 else "vt-down"
    return level, f'<span class="{cls}">{move:+.2%}</span>'


def render_topbar(page_label: str, refreshed: str = "") -> None:
    """Compact header (product | market | page | data time) and a ticker tape for the selected market."""
    import vittantra_market
    market = vittantra_market.current()
    path = BASE_DIR / "day76c_asset_analytics.csv"
    items = []
    if market == "India":
        from vittantra_india_page import ticker_items
        for label, level, move in ticker_items():
            change = (f'<span class="{"vt-up" if move >= 0 else "vt-down"}">{move:+.2%}</span>'
                      if pd.notna(move) else "")
            items.append(f'<span class="vt-tick"><span class="vt-tick-label">{label}</span> '
                         f'<span class="vt-tick-level">{level}</span> {change}</span>')
        page_label = f"India · {page_label}"
    elif market == "World":
        from vittantra_world_page import ticker_items as world_items
        for label, level, move in world_items():
            change = (f'<span class="{"vt-up" if move >= 0 else "vt-down"}">{move:+.2%}</span>'
                      if pd.notna(move) else "")
            items.append(f'<span class="vt-tick"><span class="vt-tick-label">{label}</span> '
                         f'<span class="vt-tick-level">{level}</span> {change}</span>')
        page_label = f"World · {page_label}"
    elif path.exists():
        data = pd.read_csv(path).set_index("symbol")
        for symbol, label, kind in TICKER:
            if symbol in data.index:
                level, change = _quote(data.loc[symbol], kind)
                items.append(f'<span class="vt-tick"><span class="vt-tick-label">{label}</span> '
                             f'<span class="vt-tick-level">{level}</span> {change}</span>')
    st.markdown(
        f'<div class="vt-topbar"><span class="vt-topbar-brand">VITTANTRA</span>'
        f'<span class="vt-topbar-sep">/</span><span class="vt-topbar-page">{page_label}</span>'
        f'<span class="vt-topbar-time">{refreshed}</span></div>'
        + (f'<div class="vt-tape">{"".join(items)}</div>' if items else ""),
        unsafe_allow_html=True)


def css() -> str:
    """Styles for the chrome, from the theme palette."""
    return f"""
    <style>
    .vt-brand {{ font-family: "Source Serif 4", Georgia, serif; font-weight: 700; letter-spacing: 0.28em;
                 color: {vt.BRASS}; font-size: 1.05rem; padding: 0.2rem 0 0.6rem 0.35rem; }}
    .vt-nav-section {{ display: block; height: 1.0rem; color: {vt.MUTED}; font-size: 0.68rem; letter-spacing: 0.14em;
                       text-transform: uppercase; margin: 0.9rem 0 0.35rem 0.35rem; line-height: 1.0rem; }}
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.vt-nav-section),
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"]:has(.vt-brand) {{ margin-bottom: 0 !important; }}
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.2rem; }}
    section[data-testid="stSidebar"] .stButton button {{ justify-content: flex-start; text-align: left;
                       padding: 0.2rem 0.7rem; min-height: 1.85rem; font-size: 0.88rem; border-radius: 3px;
                       border: none; border-left: 3px solid transparent; background: transparent; color: {vt.INK}; }}
    section[data-testid="stSidebar"] .stButton button div {{ justify-content: flex-start; }}
    section[data-testid="stSidebar"] .stButton button p {{ text-align: left; }}
    section[data-testid="stSidebar"] .stButton button:hover {{ background: {vt.PAPER}; color: {vt.BRASS}; }}
    section[data-testid="stSidebar"] .stButton button[data-testid="stBaseButton-primary"],
    section[data-testid="stSidebar"] .stButton button[kind="primary"] {{ border-left: 3px solid {vt.BRASS};
                       background: {vt.PAPER}; color: {vt.BRASS}; font-weight: 600; }}
    .vt-topbar {{ display: flex; align-items: baseline; gap: 0.6rem; border-bottom: 1px solid {vt.LINE};
                  padding: 0.1rem 0 0.45rem 0; margin-bottom: 0.35rem; }}
    .vt-topbar-brand {{ font-family: "Source Serif 4", Georgia, serif; letter-spacing: 0.22em; color: {vt.BRASS};
                        font-weight: 700; font-size: 0.85rem; }}
    .vt-topbar-sep {{ color: {vt.MUTED}; }}
    .vt-topbar-page {{ color: {vt.INK}; font-weight: 600; font-size: 0.95rem; }}
    .vt-topbar-time {{ margin-left: auto; color: {vt.MUTED}; font-size: 0.75rem; font-family: "IBM Plex Mono",
                       monospace; }}
    .vt-tape {{ display: flex; flex-wrap: wrap; gap: 0.25rem 1.2rem; padding: 0.35rem 0 0.6rem 0;
                border-bottom: 1px solid {vt.LINE}; margin-bottom: 0.9rem; font-family: "IBM Plex Mono", monospace;
                font-size: 0.78rem; }}
    .vt-tick-label {{ color: {vt.MUTED}; }}
    .vt-tick-level {{ color: {vt.INK}; }}
    .vt-lede {{ color: {vt.MUTED}; font-size: 1.02rem; max-width: 60rem; margin: 0.2rem 0 1rem 0; }}
    .vt-up {{ color: {vt.POSITIVE}; }}
    .vt-down {{ color: {vt.NEGATIVE}; }}
    .vt-card.vt-desk-card {{ min-height: 205px; }}
    /* Sidebar menu areas: folded sections that look like the section labels */
    section[data-testid="stSidebar"] [data-testid="stExpander"] details {{ border: none !important;
        background: transparent !important; box-shadow: none !important; }}
    section[data-testid="stSidebar"] [data-testid="stExpander"] summary {{ padding: 0.35rem 0.35rem !important; }}
    section[data-testid="stSidebar"] [data-testid="stExpander"] summary p {{ text-transform: uppercase;
        letter-spacing: 0.14em; font-size: 0.7rem !important; color: {vt.MUTED}; }}
    section[data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] {{
        padding: 0 0 0.3rem 0 !important; }}                 /* Home workspaces: equal heights, aligned buttons */
    /* Phones: clear the header bar, wrap the top bar, tighten the tape and large numbers. */
    @media (max-width: 640px) {{
        .block-container {{ padding-top: 3.9rem !important; padding-left: 0.9rem !important;
                            padding-right: 0.9rem !important; }}
        .vt-topbar {{ flex-wrap: wrap; row-gap: 0.1rem; }}
        .vt-topbar-time {{ margin-left: 0; flex-basis: 100%; font-size: 0.68rem; }}
        .vt-tape {{ font-size: 0.72rem; gap: 0.15rem 0.9rem; }}
        .vt-lede {{ font-size: 0.95rem; }}
        .vt-card.vt-desk-card {{ min-height: 0; }}
        h2 {{ font-size: 1.6rem !important; }}
        h3 {{ font-size: 1.35rem !important; }}
        [data-testid="stMetricValue"] {{ font-size: 1.55rem !important; }}
        [data-testid="stTabs"] [role="tablist"] {{ overflow-x: auto; scrollbar-width: none; }}
        /* rows of headline numbers: two per line instead of one */
        [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {{
            flex-wrap: wrap !important; gap: 0.5rem !important; }}
        [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"])
            > [data-testid="stColumn"] {{ min-width: calc(50% - 0.25rem) !important;
            flex: 1 1 calc(50% - 0.25rem) !important; width: calc(50% - 0.25rem) !important; }}
        [data-testid="stMetric"] {{ padding: 0.6rem 0.75rem !important; }}
        [data-testid="stMetricLabel"] p {{ font-size: 0.8rem !important; }}
        .modebar-container {{ display: none !important; }}      /* chart toolbar overlaps titles on phones */
    }}
    </style>
    """
