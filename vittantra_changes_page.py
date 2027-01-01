"""Day 98 page: What Changed — the daily thesis check."""

from __future__ import annotations

from typing import List

import pandas as pd
import streamlit as st

import thesis_monitor as tm
import vittantra_cloud as cloud


SESSION_KEY = "wc_theses"
OP_LABELS = {">=": "at least", "<=": "at most"}


def _theses() -> List[dict]:
    user = cloud.current_user()
    if user:
        if st.session_state.get("wc_user") != user:
            st.session_state[SESSION_KEY] = tm.load(user)
            st.session_state["wc_user"] = user
    return st.session_state.setdefault(SESSION_KEY, [])


def _save(theses: List[dict], message: str) -> None:
    st.session_state[SESSION_KEY] = theses
    user = cloud.current_user()
    if user:
        path = tm.save(user, theses)
        cloud.persist(path, message)


@st.cache_data(show_spinner=False, ttl=3600)
def _tickers() -> List[str]:
    import my_portfolio as mp
    return sorted(mp.universe()["symbol"].astype(str).unique())


def _checks_table(result: dict) -> None:
    rows = [{"Condition": c["condition"], "Now": c["now"], "Status": tm.STATUS_MARK[c["status"]],
             "As of": c["as_of"] or "—", "Source (file · field · value)": c["source"]} for c in result["checks"]]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _review_form(theses: List[dict], thesis: dict, result: dict, where: str) -> None:
    c1, c2, c3 = st.columns([1.2, 3, 1])
    decision = c1.selectbox("Your decision", tm.DECISIONS, key=f"wc-dec-{where}-{thesis['id']}")
    note = c2.text_input("Note (why)", key=f"wc-note-{where}-{thesis['id']}",
                         placeholder="e.g. growth slowed but valuation still supports the position")
    c3.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
    if c3.button("Mark reviewed", key=f"wc-rev-{where}-{thesis['id']}", type="primary", width="stretch"):
        tm.mark_reviewed(thesis, result, decision, note)
        _save(theses, f"Thesis reviewed: {thesis['ticker']}")
        st.rerun()


def _thesis_block(theses: List[dict], thesis: dict, result: dict, expanded: bool, where: str) -> None:
    name = f" · {result['name']}" if result["name"] else ""
    head = f"{result['ticker']}{name} — {tm.STATUS_MARK[result['overall']]} · {result['stance']}"
    with st.expander(head, expanded=expanded):
        if result["changes"]:
            st.markdown("**What changed**")
            for line in result["changes"]:
                st.markdown(f"- {line}")
        st.markdown(f"**Why:** {result['why'] or '—'}  \n**Sell / rethink if:** {result['sell_if'] or '—'}")
        _checks_table(result)
        st.caption(f"Last reviewed: {result['reviewed'] or 'never'} · latest SEC filing: {result['filing'] or '—'}")
        _review_form(theses, thesis, result, where)
        if st.button("Delete this thesis", key=f"wc-del-{where}-{thesis['id']}", type="tertiary"):
            _save([t for t in theses if t["id"] != thesis["id"]], f"Thesis deleted: {thesis['ticker']}")
            st.rerun()


def _add_tab(theses: List[dict]) -> None:
    st.markdown("#### Write a thesis")
    st.caption("State why you own or follow it and what would make you sell, then turn that into conditions "
               "Vittantra can check every day. Suggested conditions use data that exists for the ticker — one "
               "reasonable starting point; edit them.")
    c1, c2 = st.columns([2, 1])
    tickers = _tickers()
    ticker = c1.selectbox("Ticker", tickers, index=None, key="wc-ticker", placeholder="Type a ticker, e.g. AAPL")
    stance = c2.radio("Stance", tm.STANCES, horizontal=True, key="wc-stance")
    why = st.text_area("Why you own or follow it", key="wc-why", height=80,
                       placeholder="e.g. Services growth and buybacks; trades below my fair value.")
    sell_if = st.text_area("What would make you sell or rethink", key="wc-sell", height=80,
                           placeholder="e.g. Revenue shrinks, rating cut to Underweight, or price above fair value.")
    if ticker and st.session_state.get("wc-suggested-for") != ticker:
        suggested = tm.suggest_conditions(ticker)
        st.session_state["wc-conditions"] = pd.DataFrame(
            [{"Metric": tm.METRICS[c["metric"]].label, "Rule": OP_LABELS[c["op"]],
              "Threshold": tm.fmt(tm.METRICS[c["metric"]], c["value"]).replace("+", "")} for c in suggested],
            columns=["Metric", "Rule", "Threshold"])
        st.session_state["wc-suggested-for"] = ticker
    table = st.session_state.get("wc-conditions", pd.DataFrame(columns=["Metric", "Rule", "Threshold"]))
    edited = st.data_editor(
        table, num_rows="dynamic", hide_index=True, width="stretch", key=f"wc-editor-{ticker}",
        column_config={
            "Metric": st.column_config.SelectboxColumn("Metric", options=list(tm.LABEL_TO_KEY), required=True),
            "Rule": st.column_config.SelectboxColumn("Rule", options=list(OP_LABELS.values()), required=True),
            "Threshold": st.column_config.TextColumn(
                "Threshold", required=True,
                help="Type as shown: 10% for percentages, 50 for scores, 1.5 for ratios, a price, or "
                     "Underweight / Neutral / Overweight for the rating.")})
    st.caption("Economy conditions (US CPI, 10-year yield, unemployment, credit spread, recession probability) "
               "check the macro backdrop your thesis depends on.")
    if st.button("Save thesis", type="primary", key="wc-save", disabled=not ticker):
        conditions, problems = [], []
        back = {v: k for k, v in OP_LABELS.items()}
        for row in edited.dropna(subset=["Metric"]).to_dict("records"):
            metric = tm.METRICS[tm.LABEL_TO_KEY[row["Metric"]]]
            try:
                value = tm.parse_threshold(metric, row.get("Threshold"))
                conditions.append({"metric": metric.key, "op": back.get(row.get("Rule"), ">="), "value": value})
            except (ValueError, TypeError) as error:
                problems.append(f"{metric.label}: {error if str(error) else 'enter a number'}")
        if problems:
            st.error("Fix these thresholds: " + "; ".join(problems))
        elif not conditions:
            st.error("Add at least one condition.")
        else:
            theses = theses + [tm.new_thesis(ticker, why, sell_if, conditions, stance)]
            _save(theses, f"Thesis added: {ticker}")
            st.session_state.pop("wc-suggested-for", None)
            st.session_state["wc_flash"] = f"Thesis for {ticker} saved. Mark it reviewed to set its baseline."
            st.rerun()


def _log_tab(theses: List[dict]) -> None:
    rows = [{"Date": e["date"], "Ticker": t["ticker"], "Decision": e["decision"],
             "Thesis status": tm.STATUS_MARK.get(e.get("overall"), "—"), "Broken conditions": "; ".join(e.get("broken", [])),
             "Note": e.get("note") or "—"} for t in theses for e in t.get("log", [])]
    if not rows:
        st.info("No reviews yet. Each 'Mark reviewed' adds a dated entry here: your decision record.")
        return
    st.dataframe(pd.DataFrame(rows).sort_values("Date", ascending=False), hide_index=True, width="stretch")
    st.caption("Decisions are notes for your record — nothing is traded. A dated log of why you acted is what "
               "CFA Standard V(C) (record retention) asks for and what interviewers probe.")


def render_what_changed() -> None:
    st.markdown("### What Changed")
    st.caption("Your reasons for owning or following each position, checked every day against Vittantra's saved "
               "data. Only what changed since your last review needs your time. Nothing is traded.")
    theses = _theses()
    if st.session_state.get("wc_flash"):
        st.success(st.session_state.pop("wc_flash"))
    user = cloud.current_user()
    if not user:
        st.info("You are not signed in: theses last for this visit only. Sign in (sidebar) to save them.")
    if not theses:
        st.markdown("No theses yet. Write one on the **Add a thesis** tab, or start from examples.")
        if st.button("Load three examples", key="wc-examples"):
            _save(tm.examples(), "Example theses loaded")
            st.rerun()

    results = tm.monitor(theses)
    by_id = {t["id"]: t for t in theses}
    attention = [r for r in results if r["attention"]]
    c = st.columns(4)
    c[0].metric("Theses", len(results))
    c[1].metric("Need review", len(attention))
    c[2].metric("Broken conditions", sum(ch["status"] == "broken" for r in results for ch in r["checks"]))
    c[3].metric("Near the line", sum(ch["status"] == "near" for r in results for ch in r["checks"]))

    today, all_tab, add, log = st.tabs(["Needs review", "All theses", "Add a thesis", "Decision log"])
    with today:
        if not results:
            st.caption("Nothing to check yet.")
        elif not attention:
            st.success("Nothing needs your review: no new broken condition, no material move and no new filing "
                       "since your last review.")
        for r in attention:
            _thesis_block(theses, by_id[r["id"]], r, expanded=True, where="att")
        unreviewed = [r for r in results if not r["reviewed"] and not r["attention"]]
        if unreviewed:
            st.caption("Not reviewed yet (no baseline): " + ", ".join(r["ticker"] for r in unreviewed)
                       + " — open them on 'All theses' and mark reviewed.")
    with all_tab:
        if results:
            summary = pd.DataFrame([{"Ticker": r["ticker"], "Name": r["name"] or "—", "Stance": r["stance"],
                                     "Status": tm.STATUS_MARK[r["overall"]],
                                     "Conditions holding": f"{sum(ch['status'] in ('holds', 'near') for ch in r['checks'])}"
                                                           f"/{len(r['checks'])}",
                                     "Changes": len([x for x in r["changes"] if not x.startswith("Not reviewed")]),
                                     "Last reviewed": r["reviewed"] or "never"} for r in results])
            st.dataframe(summary, hide_index=True, width="stretch")
            for r in results:
                _thesis_block(theses, by_id[r["id"]], r, expanded=False, where="all")
    with add:
        _add_tab(theses)
    with log:
        _log_tab(theses)
    st.caption("Sources: Day 77 ratings, Day 78 valuation, Day 76 SEC fundamentals and scores, Day 95 US economy, "
               "saved prices. 'Near the line' = within half the material move of the threshold. Material moves: "
               "price 10%, upside 10 points, scores 10 points, growth 5 points, rating any change.")
