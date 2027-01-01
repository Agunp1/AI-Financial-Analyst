"""
US | India market switch. The two markets are kept separate: each has its own
data files, benchmark, volatility gauge, currency and pages. Pages that do not
yet have an India version are hidden while India is selected.
"""

from __future__ import annotations

from typing import List, Optional

import streamlit as st


MARKETS = ["US", "India", "World"]
INDIA_PAGES: List[str] = ["Home", "Markets", "Economy", "Trading Desk", "Guide", "Money Basics", "Tools Lab", "Job Tracker", "Academy",
                          "System"]


WORLD_PAGES: List[str] = ["Home", "Markets", "Economy", "Guide", "Money Basics", "Tools Lab", "Job Tracker", "Academy",
                          "System"]


def current() -> str:
    return st.session_state.get("market") or "US"


def allowed_pages(market: Optional[str] = None) -> Optional[List[str]]:
    """None means every page; India and World show only pages with their own data."""
    return {"India": INDIA_PAGES, "World": WORLD_PAGES}.get(market or current())


def _on_change() -> None:
    pages = allowed_pages()
    if pages is not None and st.session_state.get("nav") not in pages:
        st.session_state["nav"] = "Markets"


def render_switch() -> str:
    st.session_state.setdefault("market", "US")
    st.radio("Market", MARKETS, key="market", horizontal=True, on_change=_on_change,
             help="US, India and World are kept separate: each has its own data, benchmark and currency.")
    return current()
