"""
Economy page (Day 95): the US or Indian economy (following the market switch),
with warning signals, every indicator in plain English, charts and sources.
Data: day95_* files from economy_monitor.py.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import economy_monitor as em
import vittantra_theme as vt


BASE_DIR = Path(__file__).resolve().parent
MARK = {"OK": "✓", "Watch": "!", "Warning": "✗"}


def _read(name: str) -> pd.DataFrame:
    path = BASE_DIR / name
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _signals(signals: pd.DataFrame) -> None:
    if signals.empty:
        st.info("Signals appear after the next daily data refresh.")
        return
    groups = list(dict.fromkeys(signals["group"]))
    cols = st.columns(len(groups))
    for col, group in zip(cols, groups):
        rows = signals[signals["group"] == group]
        warn = int((rows["flag"] != "OK").sum())
        with col.container(border=True):
            st.markdown(f"**{group}**")
            st.caption(f"{warn} of {len(rows)} signal(s) flagged" if warn else f"All {len(rows)} signal(s) clear")
            for r in rows.itertuples():
                st.markdown(f"{MARK.get(r.flag, '·')} **{r.signal}** — {r.meaning}")


def _chart(history: pd.DataFrame, series: list, title: str, ref: float = None, ref_label: str = "") -> None:
    if history.empty or not any(s in history for s, _ in series):
        return
    fig = go.Figure()
    colours = [vt.INK, vt.BRASS, vt.MUTED]
    for (col, label), colour in zip(series, colours):
        if col in history:
            s = history[col].dropna()
            fig.add_trace(go.Scatter(x=s.index, y=s, name=label, line={"color": colour, "width": 1.6}))
    if ref is not None:
        fig.add_hline(y=ref, line={"color": vt.NEGATIVE, "width": 1, "dash": "dash"}, annotation_text=ref_label,
                      annotation_position="top left")
    fig.update_layout(title=title, height=300, margin={"l": 10, "r": 10, "t": 40, "b": 10},
                      legend={"orientation": "h"}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font={"color": vt.INK})
    st.plotly_chart(fig, width="stretch")


def _table(table: pd.DataFrame) -> None:
    for category in dict.fromkeys(table["category"]):
        rows = table[table["category"] == category]
        st.markdown(f"#### {category}")
        view = rows[["indicator", "latest", "unit", "change", "as_of", "status", "plain", "source"]].rename(columns={
            "indicator": "Indicator", "latest": "Latest", "unit": "Unit", "change": "Change", "as_of": "As of",
            "status": "Status", "plain": "In plain English", "source": "Source"})
        st.dataframe(view, hide_index=True, width="stretch",
                     column_config={"Latest": st.column_config.NumberColumn(format="%.2f"),
                                    "Change": st.column_config.NumberColumn(format="%+.2f"),
                                    "In plain English": st.column_config.TextColumn(width="large")})


def render_economy(market: str = "US") -> None:
    india = market == "India"
    st.markdown("### Economy · " + ("India" if india else "United States"))
    st.markdown('<div class="vt-lede">' + (
        "India's inflation, growth, jobs, RBI rates, the rupee and external accounts from official sources "
        "(MOSPI, RBI, World Bank), with warning signals in plain English."
        if india else
        "Growth, inflation, jobs, interest rates and financial conditions from FRED, with recession and inflation "
        "signals in plain English.") + "</div>", unsafe_allow_html=True)
    table = _read(em.OUT["india" if india else "us"])
    if table.empty:
        st.info("Economic data arrives with the next daily refresh (python economy_monitor.py).")
        return
    signals = _read(em.OUT["india_signals" if india else "us_signals"])
    history = _read(em.OUT["india_history" if india else "us_history"])
    if not history.empty:
        history = history.set_index(pd.to_datetime(history["date"])).drop(columns="date")
    st.markdown("#### Signals")
    _signals(signals)
    left, right = st.columns(2)
    with left:
        if india:
            _chart(history, [("cpi_inflation", "CPI inflation (annual, %)")], "Inflation vs RBI's 4% target", 4.0,
                   "4% target")
        else:
            _chart(history, [("cpi_yoy", "CPI inflation (y/y, %)")], "Inflation vs the Fed's 2% goal", 2.0, "2% goal")
    with right:
        if india:
            _chart(history, [("gdp_growth", "GDP growth (annual, %)")], "India's GDP growth")
        else:
            _chart(history, [("unemployment", "Unemployment (%)"), ("fed_funds", "Fed funds rate (%)")],
                   "Jobs and the Fed's rate")
    if not india:
        _chart(history, [("t10y3m", "10-year minus 3-month (pp)")], "Yield curve — below zero is an inversion", 0.0,
               "inversion")
    _table(table)
    stale = table[table["status"].astype(str).str.startswith("Stale")]
    with st.expander("Sources and limits"):
        if india:
            st.markdown(
                "- **MOSPI API** (api.mospi.gov.in): CPI and food inflation, IIP. India moved CPI to a new 2024 base "
                "in 2026; the API still serves the 2012-base series, which ends in December 2025.\n"
                "- **RBI website**: current policy rates and reserve ratios.\n"
                "- **World Bank API**: GDP growth, unemployment (ILO estimate), current account, forex reserves — "
                "annual.\n"
                "- **FRED**: 10-year bond yield (OECD, monthly) and rupees per dollar (Federal Reserve).\n"
                "- Not yet included: WPI (the API returns only its latest month), quarterly GDP and monthly PLFS "
                "unemployment (the API needs undocumented codes). For the newest releases see mospi.gov.in and "
                "rbi.org.in.")
        else:
            st.markdown("- **FRED** public data (Federal Reserve Bank of St. Louis): BEA, BLS, Federal Reserve, ICE "
                        "BofA and University of Michigan series.\n- Recession probability is a research model "
                        "(Chauvet–Piger), not a forecast.")
        if len(stale):
            st.caption("Stale rows: " + "; ".join(f"{r.indicator} ({r.status})" for r in stale.itertuples()))
        st.caption("Research and education only — not investment advice.")
