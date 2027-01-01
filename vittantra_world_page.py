"""
World pages (Day 97): World Home, World Markets and World Economy, plus the
World top-bar ticker and sidebar snapshot. Kept separate from the US and India
views. Data: day97_* files from world_markets.py / world_economies.py.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import vittantra_theme as vt
import world_markets as wm


BASE_DIR = Path(__file__).resolve().parent
TICKER = [("ACWI", "World"), ("^GSPC", "S&P 500"), ("^STOXX50E", "Euro Stoxx 50"), ("^FTSE", "FTSE 100"),
          ("^N225", "Nikkei"), ("^HSI", "Hang Seng"), ("000001.SS", "Shanghai"), ("^NSEI", "Nifty 50"),
          ("EURUSD=X", "EUR/USD"), ("JPY=X", "USD/JPY")]
REGIONS = ["Americas", "Europe", "Asia-Pacific", "Middle East & Africa"]
PCT = {c: st.column_config.NumberColumn(format="percent") for c in
       ["1 day", "1 month", "12 months", "Volatility (1y)", "Max drawdown (1y)", "12 months (USD)"]}
MISSING = ("World market prices arrive with the next scheduled refresh (it runs on GitHub). The World economy data "
           "below is already available.")


def _read(name: str) -> Optional[pd.DataFrame]:
    path = BASE_DIR / name
    return pd.read_csv(path) if path.exists() else None


def markets() -> Optional[pd.DataFrame]:
    return _read(wm.OUT_MARKETS)


def economies() -> Optional[pd.DataFrame]:
    return _read(wm.OUT_ECONOMIES)


def _level(price: float) -> str:
    return f"{price:,.0f}" if price >= 1000 else f"{price:,.2f}" if price >= 10 else f"{price:,.4f}"


def ticker_items():
    data = markets()
    if data is None:
        return []
    d = data.set_index("symbol")
    return [(label, _level(float(d.at[s, "price"])), d.at[s, "return_1d"]) for s, label in TICKER
            if s in d.index and pd.notna(d.at[s, "price"])]


def sidebar_snapshot() -> None:
    data = markets()
    if data is None:
        return
    d = data.set_index("symbol")
    st.caption("WORLD MARKETS TODAY")
    lines = []
    for s, label in TICKER[:8]:
        if s in d.index and pd.notna(d.at[s, "return_1d"]):
            move = float(d.at[s, "return_1d"])
            lines.append(f"{label} :{'green' if move >= 0 else 'red'}[{'▲' if move >= 0 else '▼'} {abs(move):.1%}]")
    st.markdown("  \n".join(lines))


def _index_table(data: pd.DataFrame, region: str) -> pd.DataFrame:
    standalone = data["name"].str.endswith("(ETF)")          # markets without a free local index (USD fund)
    idx = data[(data["region"] == region) & ((data["kind"] == "Index") | standalone)].copy()
    usd = data.set_index("symbol")["return_12m"]
    idx["usd_return"] = idx["usd_etf"].map(lambda e: usd.get(e) if isinstance(e, str) and e else None)
    return idx


def render_world_markets() -> None:
    st.markdown("### World Markets")
    st.markdown('<div class="vt-lede">Stock markets across the Americas, Europe, Asia-Pacific and the Middle East & '
                'Africa in their own currencies, the matching US-dollar country funds (so returns compare across '
                'countries), currencies and 10-year bond yields. Prices from Yahoo Finance, about 15 minutes '
                'delayed.</div>', unsafe_allow_html=True)
    data = markets()
    if data is None:
        st.info(MISSING)
        _yields_table()
        return
    priced = data.dropna(subset=["price"])
    st.caption(f"Prices as of {priced['as_of'].max()} · {len(priced)} of {len(data)} instruments priced · world "
               "benchmark: MSCI All-Country World (ACWI)")
    idx = priced[priced["kind"] == "Index"].dropna(subset=["return_12m"])
    if len(idx):
        idx = idx.sort_values("return_12m")
        fig = go.Figure(go.Bar(x=idx["return_12m"], y=idx["country"] + " · " + idx["name"], orientation="h",
                               marker_color=[vt.POSITIVE if v >= 0 else vt.NEGATIVE for v in idx["return_12m"]]))
        fig.update_layout(height=520, margin={"l": 10, "r": 10, "t": 30, "b": 10}, xaxis_tickformat=".0%",
                          title="Stock markets · 12-month return in local currency", paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", font={"color": vt.INK})
        st.plotly_chart(fig, width="stretch")
    tabs = st.tabs(REGIONS + ["Currencies", "Bond yields"])
    for tab, region in zip(tabs, REGIONS):
        with tab:
            t = _index_table(priced, region)
            if t.empty:
                st.info("No prices for this region yet.")
                continue
            st.dataframe(t[["country", "name", "currency", "price", "return_1d", "return_1m", "return_12m",
                            "usd_return", "volatility_1y", "max_drawdown_1y"]].rename(columns={
                "country": "Country", "name": "Index", "currency": "Currency", "price": "Level", "return_1d": "1 day",
                "return_1m": "1 month", "return_12m": "12 months", "usd_return": "12 months (USD)",
                "volatility_1y": "Volatility (1y)", "max_drawdown_1y": "Max drawdown (1y)"}),
                hide_index=True, width="stretch", column_config=PCT)
            st.caption("12 months (USD) is the US-listed country fund — what a dollar investor earned after the "
                       "currency move. Markets marked (ETF) have no free local index feed; their fund is shown in USD.")
    with tabs[len(REGIONS)]:
        fx = priced[priced["kind"] == "Currency"]
        st.dataframe(fx[["name", "symbol", "price", "return_1d", "return_1m", "return_12m"]].rename(columns={
            "name": "Currency", "symbol": "Symbol", "price": "Rate", "return_1d": "1 day", "return_1m": "1 month",
            "return_12m": "12 months"}), hide_index=True, width="stretch", column_config=PCT)
        st.caption("Check each quote's direction: 'USD per EUR' rising means a stronger euro; 'JPY per USD' rising "
                   "means a weaker yen.")
    with tabs[len(REGIONS) + 1]:
        _yields_table()


def _yields_table() -> None:
    eco = economies()
    if eco is None:
        return
    y = eco.dropna(subset=["yield_10y"]).sort_values("yield_10y", ascending=False)
    st.markdown("#### 10-year government bond yields")
    st.dataframe(y[["economy", "yield_10y", "inflation", "real_yield_10y", "yield_10y_as_of"]].rename(columns={
        "economy": "Economy", "yield_10y": "10-year yield (%)", "inflation": "Inflation (%, latest year)",
        "real_yield_10y": "Real yield (%)", "yield_10y_as_of": "As of"}), hide_index=True, width="stretch",
        column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                       ["10-year yield (%)", "Inflation (%, latest year)", "Real yield (%)"]})
    st.caption("Real yield = 10-year yield minus the latest annual inflation (a rough guide). Sources: FRED "
               "(OECD/Federal Reserve), World Bank.")


def render_world_economy() -> None:
    st.markdown("### Economy · World")
    st.markdown('<div class="vt-lede">Growth, inflation, jobs, external balances and bond yields for 17 economies from '
                'the World Bank and FRED — how the world compares.</div>', unsafe_allow_html=True)
    eco = economies()
    if eco is None:
        st.info("World economy data arrives with the next daily refresh.")
        return
    c1, c2, c3, c4 = st.columns(4)
    g = eco.dropna(subset=["gdp_growth"]).sort_values("gdp_growth")
    i = eco.dropna(subset=["inflation"]).sort_values("inflation")
    if len(g):
        c1.metric("Fastest growth", g.iloc[-1]["economy"], f"{g.iloc[-1]['gdp_growth']:.1f}%", delta_color="off",
                  delta_arrow="off")
        c2.metric("Slowest growth", g.iloc[0]["economy"], f"{g.iloc[0]['gdp_growth']:.1f}%", delta_color="off",
                  delta_arrow="off")
    if len(i):
        c3.metric("Highest inflation", i.iloc[-1]["economy"], f"{i.iloc[-1]['inflation']:.1f}%", delta_color="off",
                  delta_arrow="off")
        c4.metric("Lowest inflation", i.iloc[0]["economy"], f"{i.iloc[0]['inflation']:.1f}%", delta_color="off",
                  delta_arrow="off")
    d = eco.dropna(subset=["gdp_growth", "inflation"])
    if len(d):
        fig = go.Figure(go.Scatter(x=d["inflation"], y=d["gdp_growth"], mode="markers+text", text=d["economy"],
                                   textposition="top center", marker={"color": vt.BRASS, "size": 10}))
        fig.update_layout(height=420, margin={"l": 10, "r": 10, "t": 30, "b": 10}, title="Growth vs inflation "
                          "(latest year, %)", xaxis_title="Inflation (%)", yaxis_title="GDP growth (%)",
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font={"color": vt.INK})
        st.plotly_chart(fig, width="stretch")
        st.caption("Top-left is the sweet spot (strong growth, low inflation); bottom-right is stagflation.")
    for region in REGIONS:
        r = eco[eco["region"] == region]
        if r.empty:
            continue
        st.markdown(f"#### {region}")
        st.dataframe(r[["economy", "gdp_growth", "inflation", "unemployment", "current_account", "yield_10y",
                        "gdp_usd_tn", "gdp_growth_year"]].rename(columns={
            "economy": "Economy", "gdp_growth": "GDP growth (%)", "inflation": "Inflation (%)",
            "unemployment": "Unemployment (%)", "current_account": "Current account (% GDP)",
            "yield_10y": "10-year yield (%)", "gdp_usd_tn": "GDP (US$ tn)", "gdp_growth_year": "Year"}),
            hide_index=True, width="stretch",
            column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                           ["GDP growth (%)", "Inflation (%)", "Unemployment (%)", "Current account (% GDP)",
                            "10-year yield (%)", "GDP (US$ tn)"]} | {"Year": st.column_config.NumberColumn(format="%d")})
    st.caption("World Bank data is annual and published with a lag (the 'Year' column); yields are monthly. For the "
               "newest figures see each country's statistics office and central bank. Unemployment is the ILO "
               "estimate; national definitions differ.")


def render_world_home() -> None:
    st.markdown("### World")
    st.markdown('<div class="vt-lede">Global markets and economies at a glance. Switch to US or India in the sidebar '
                'for those views; the three are kept separate.</div>', unsafe_allow_html=True)
    import vittantra_welcome
    vittantra_welcome.render_checklist_compact()
    data = markets()
    if data is not None:
        d = data.set_index("symbol")
        cols = st.columns(5)
        for col, (s, label) in zip(cols, TICKER[:5]):
            if s in d.index and pd.notna(d.at[s, "price"]):
                col.metric(label, _level(float(d.at[s, "price"])),
                           f"{d.at[s, 'return_1d']:+.2%}" if pd.notna(d.at[s, "return_1d"]) else None)
        idx = data[(data["kind"] == "Index")].dropna(subset=["return_1d"])
        if len(idx):
            left, right = st.columns(2)
            for col, frame, title in ((left, idx.nlargest(5, "return_1d"), "Best markets today"),
                                      (right, idx.nsmallest(5, "return_1d"), "Weakest markets today")):
                with col:
                    st.markdown(f"#### {title}")
                    st.dataframe(frame[["country", "name", "return_1d", "return_12m"]].rename(columns={
                        "country": "Country", "name": "Index", "return_1d": "1 day", "return_12m": "12 months"}),
                        hide_index=True, width="stretch", column_config=PCT)
    else:
        st.info(MISSING)
    st.markdown("#### Workspaces")
    c1, c2, c3 = st.columns(3)
    for col, page, text in ((c1, "Markets", "Indices by region, USD comparison, currencies, bond yields"),
                            (c2, "Economy", "Growth, inflation, jobs and yields for 17 economies"),
                            (c3, "Guide", "Careers worldwide: licences and exams by region")):
        with col.container(border=True):
            st.markdown(f"**{page}**")
            st.caption(text)
            st.button(f"Open {page}", key=f"world-home-{page}", on_click=lambda p=page: st.session_state.update(nav=p))


def world_lines() -> List[str]:
    """Plain-English summary for the Explain-simply box in the World view."""
    out = []
    data = markets()
    if data is not None:
        d = data.set_index("symbol")
        if "ACWI" in d.index and pd.notna(d.at["ACWI", "return_1d"]):
            r = float(d.at["ACWI", "return_1d"])
            out.append(f"Stock markets around the world went {'up' if r >= 0 else 'down'} {abs(r):.2%} on the last "
                       "trading day (MSCI All-Country World).")
        idx = data[data["kind"] == "Index"].dropna(subset=["return_12m"])
        if len(idx):
            best, worst = idx.loc[idx["return_12m"].idxmax()], idx.loc[idx["return_12m"].idxmin()]
            out.append(f"Over the past year the best market was {best['country']} ({best['return_12m']:+.0%}) and the "
                       f"weakest {worst['country']} ({worst['return_12m']:+.0%}), in local currency.")
    eco = economies()
    if eco is not None and eco["gdp_growth"].notna().any():
        g = eco.dropna(subset=["gdp_growth"]).sort_values("gdp_growth")
        out.append(f"{g.iloc[-1]['economy']}'s economy grew fastest ({g.iloc[-1]['gdp_growth']:.1f}% in its latest "
                   f"year) and {g.iloc[0]['economy']}'s slowest ({g.iloc[0]['gdp_growth']:.1f}%).")
    return out
