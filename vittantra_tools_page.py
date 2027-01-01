"""
Tools Lab page (Day 96): SQL, Python, Excel and financial modelling practice on
Vittantra's real data, graded automatically. SQL runs in a read-only in-memory
database per visitor; Python and Excel are done in the person's own tools and
the answer is checked here — no user code runs on the server.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

import academy_desk as desk
import tools_lab as tl
import vittantra_cloud as cloud


def _progress() -> dict:
    path = cloud.progress_path()
    return desk.load_progress(path) if path is not None else desk.load_progress()


def _save_result(progress: dict, exercise_id: str, correct: bool) -> None:
    if cloud.cloud_mode() and cloud.current_user() is None:
        return
    tl.record(progress, exercise_id, correct)
    from vittantra_academy_page import _save
    _save(progress)


def _conn():
    stamp = (tl.BASE_DIR / "day76c_asset_analytics.csv").stat().st_mtime if \
        (tl.BASE_DIR / "day76c_asset_analytics.csv").exists() else 0
    if st.session_state.get("tl-conn-stamp") != stamp:
        st.session_state["tl-tables"] = tl.practice_tables()
        st.session_state["tl-conn"] = tl.connect(st.session_state["tl-tables"])
        st.session_state["tl-conn-stamp"] = stamp
    return st.session_state["tl-conn"], st.session_state["tl-tables"]


def _sql_tab(progress: dict) -> None:
    conn, tables = _conn()
    done = set(tl.solved(progress))
    with st.expander("Tables in the practice database"):
        for name, df in tables.items():
            st.markdown(f"**{name}** ({len(df):,} rows): " + ", ".join(f"`{c}`" for c in df.columns))
    ids = [e["id"] for e in tl.SQL_EXERCISES]
    level2 = {e["id"] for e in tl.SQL_EXERCISES if e.get("level") == 2}
    pick = st.radio("Exercise (Level 1: SQL1–SQL10 · Level 2: SQL11–SQL13)", ids, horizontal=True, key="tl-sql-pick",
                    format_func=lambda i: f"{'✓ ' if i in done else ''}{i}{' · L2' if i in level2 else ''}")
    ex = next(e for e in tl.SQL_EXERCISES if e["id"] == pick)
    with st.container(border=True):
        st.markdown(f"**{ex['id']} · {ex['title']}** — *{ex['skill']}*")
        st.markdown(ex["task"])
        st.caption(f"Why it matters: {ex['why']}")
        with st.expander("Hint"):
            st.code(ex["hint"], language="sql")
        query = st.text_area("Your SQL", key=f"tl-sql-{pick}", height=140,
                             placeholder="SELECT … FROM … WHERE …")
        c1, c2 = st.columns(2)
        run = c1.button("Run", key=f"tl-run-{pick}", width="stretch")
        check = c2.button("Check answer", key=f"tl-check-{pick}", type="primary", width="stretch")
        if run or check:
            try:
                result = tl.run_sql(conn, query)
                st.dataframe(result, hide_index=True, width="stretch")
                if check:
                    ok = tl.same_result(result, tl.sql_reference(conn, ex), ex["ordered"])
                    (st.success if ok else st.error)("Correct — the result matches." if ok else
                                                     "Not yet — the rows don't match the expected result.")
                    _save_result(progress, ex["id"], ok)
            except ValueError as exc:
                st.error(str(exc))
        with st.expander("Show a solution"):
            st.code(ex["sql"], language="sql")
    with st.expander("Free practice: run any SELECT"):
        free = st.text_area("Query", key="tl-sql-free", height=100, value="SELECT * FROM stocks LIMIT 10")
        if st.button("Run query", key="tl-free-run"):
            try:
                st.dataframe(tl.run_sql(conn, free), hide_index=True, width="stretch")
            except ValueError as exc:
                st.error(str(exc))
    st.caption(f"Read-only practice database built from Vittantra's saved data. Only SELECT/WITH queries; results "
               f"capped at {tl.MAX_ROWS} rows; queries stop after {tl.MAX_SECONDS:.0f} seconds.")


def _exercise(ex: dict, progress: dict, done: set, track: str, expanded: bool) -> None:
    mark = "✓ " if ex["id"] in done else ""
    with st.expander(f"{mark}{ex['id']} · {ex['title']} — {ex['skill']}", expanded=expanded):
        st.markdown(ex["task"])
        extra = tl.detail(ex)
        if extra:
            st.caption(extra)
        if ex["id"] == "XL3":
            st.caption(f"Ticker to look up: **{tl.lookup_target()}**")
        if ex["id"] == "XL4":
            st.caption(f"Sector: **{tl.sector_target()}**")
        st.caption(f"Why it matters: {ex['why']}")
        answer = st.text_input(f"Your answer{(' (' + ex['unit'] + ')') if ex['unit'] else ''}",
                               key=f"tl-ans-{ex['id']}")
        if st.button("Check", key=f"tl-chk-{ex['id']}", type="primary"):
            try:
                ok = tl.grade_numeric(ex, answer)
            except tl.MissingData as exc:
                st.info(str(exc))
            else:
                if ok:
                    st.success("Correct.")
                else:
                    st.error("Not yet — check the steps and rounding, then try again.")
                _save_result(progress, ex["id"], ok)
        if st.toggle("Show the method", key=f"tl-method-{ex['id']}"):
            st.code(ex["code"], language="python" if track == "Python" else "text")
            if st.session_state.get(f"tl-reveal-{ex['id']}") or ex["id"] in done:
                try:
                    ref = tl.reference(ex)
                    st.caption(f"Reference answer: {ref if isinstance(ref, str) else round(ref, 4)}")
                except tl.MissingData as exc:
                    st.caption(str(exc))
            elif st.button("Reveal the answer", key=f"tl-rev-{ex['id']}"):
                st.session_state[f"tl-reveal-{ex['id']}"] = True
                st.rerun()


def _numeric_tab(progress: dict, track: str) -> None:
    done = set(tl.solved(progress))
    items = [e for e in tl.NUMERIC if e["track"] == track]
    first_open = next((e["id"] for e in items if e["id"] not in done), None)
    for level, label in ((1, "Level 1 · Foundations"), (2, "Level 2 · Professional")):
        group = [e for e in items if e.get("level", 1) == level]
        if not group:
            continue
        st.markdown(f"#### {label}")
        for ex in group:
            _exercise(ex, progress, done, track, ex["id"] == first_open)


def _guide_tab() -> None:
    st.markdown(
        "| Tool | What professionals use it for | Where to practise in Vittantra |\n"
        "|---|---|---|\n"
        "| **Excel** | Models (DCF, LBO, budgets), quick analysis, charts, client tables | Excel tab, PE/VC desk |\n"
        "| **SQL** | Pulling and combining data from databases (prices, fundamentals, trades) | SQL tab |\n"
        "| **Python (pandas, numpy)** | Analysing large datasets, backtests, risk models, automation | Python tab; Vittantra itself is built in Python |\n"
        "| **Financial modelling** | Valuation, debt schedules, portfolio risk | Modelling tab, Equity Research, Portfolio Construction |\n"
        "| **Bloomberg / FactSet / CapIQ** | Market data, news, company financials (paid terminals) | Markets, Economy and Equity Research use free equivalents: Yahoo, FRED, SEC, MOSPI, RBI |\n"
        "| **Power BI / Tableau** | Dashboards for management and clients | Every Vittantra page is a dashboard — study how they are laid out |\n"
        "| **Git / GitHub** | Version control for models and code | Vittantra's code is on GitHub |")
    st.markdown("**Suggested order:** Level 1 of Excel → SQL → Python → Modelling, then Level 2 (advanced Excel "
                "modelling with IFRS vs US GAAP, Python for risk and backtests, advanced SQL) and Data hunting. About "
                "20–30 minutes a day alongside your daily checklist.")
    st.markdown("**Running Python for free:** open colab.research.google.com → New notebook → click the folder icon → "
                "upload the practice CSV → paste the code → Run. Or use VS Code on your own computer.")


def render_tools() -> None:
    st.markdown("### Tools Lab")
    st.markdown('<div class="vt-lede">The tools finance professionals use every day — SQL, Python, Excel and financial '
                'modelling — practised on Vittantra\'s real data and graded automatically.</div>',
                unsafe_allow_html=True)
    progress = _progress()
    counters = st.empty()                      # filled at the end, after any answer on this run is saved
    if cloud.cloud_mode() and cloud.current_user() is None:
        st.caption("Sign in (sidebar) to save your progress.")
    sql, python, excel, model, data, guide = st.tabs(["SQL", "Python", "Excel", "Modelling", "Data hunting",
                                                       "Tool guide"])
    with sql:
        _sql_tab(progress)
    with python:
        try:
            csv = tl.practice_prices().to_csv(index=False)
            st.download_button("Download the practice data (CSV)", csv, file_name="vittantra_practice_prices.csv",
                               key="tl-dl-csv")
        except tl.MissingData as exc:
            st.info(str(exc))
        st.caption("Daily closes for SPY, QQQ, TLT, AGG, GLD and BTC-USD from Vittantra. Run each exercise in Google "
                   "Colab or VS Code (see Tool guide), then enter your answer.")
        _numeric_tab(progress, "Python")
    with excel:
        try:
            st.download_button("Download the Excel workbook", tl.workbook_bytes(), file_name="vittantra_excel_practice.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key="tl-dl-xlsx")
        except tl.MissingData as exc:
            st.info(str(exc))
        st.caption("Sheets: Tasks, Prices (SPY, TLT), Stocks, Loan, CashFlows; level 2: Company, LBO, Lease, "
                   "Inventory. Works in Excel or Google Sheets.")
        _numeric_tab(progress, "Excel")
    with model:
        try:
            c = tl.dcf_company()
            st.markdown(f"**FM1 company:** {c['name']} ({c['ticker']}) — free cash flow ${c['fcf'] / 1e9:,.2f} bn "
                        f"(operating cash flow − capex, trailing 12 months), debt ${c['debt'] / 1e9:,.2f} bn, cash "
                        f"${c['cash'] / 1e9:,.2f} bn, shares {c['shares'] / 1e9:,.3f} bn, price ${c['price']:,.2f}.")
            li = tl.loan_inputs()
            st.markdown(f"**Loan:** ${li['amount']:,} over {li['years']} years at {li['rate']:.2%} "
                        "(latest 30-year US mortgage rate).")
            st.caption("Exact inputs for FM1: FCF = operating cash flow − capex; use the full-precision values from "
                       "Vittantra's SEC data (shown rounded above), or accept a small rounding difference.")
        except tl.MissingData as exc:
            st.info(str(exc))
        _numeric_tab(progress, "Modelling")
    with data:
        st.markdown("Find official numbers at their source — the free equivalent of terminal work. Each task says "
                    "where to look; enter what you find. Sources update, so use the date each task names.")
        _numeric_tab(progress, "Data")
    with guide:
        _guide_tab()
    tracks = tl.track_progress(progress)
    with counters.container():
        cols = st.columns(len(tracks))
        for col, (track, (done, total)) in zip(cols, tracks.items()):
            col.metric(track, f"{done} of {total}")
