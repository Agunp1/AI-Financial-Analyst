"""
Money Basics page: the beginner track (ten plain-English lessons with today's
real numbers and a two-question check). Progress is saved in the work record.
"""

from __future__ import annotations

import random

import streamlit as st

import academy_desk as desk
import beginner_track as bt
import vittantra_cloud as cloud


def _load() -> dict:
    path = cloud.progress_path()
    return desk.load_progress(path) if path is not None else desk.load_progress()


def _lesson(lesson: dict, progress: dict) -> None:
    finished = lesson["id"] in bt.done(progress)
    st.markdown(f"**The idea.** {lesson['idea']}")
    st.markdown(f"**With today's numbers.** {bt.example_text(lesson)}".replace("$", "\\$"))
    st.markdown(f"**Try it.** {lesson['try']}")
    st.markdown("**Quick check**")
    answers = []
    for i, (question, options, correct) in enumerate(lesson["check"]):
        order = list(range(len(options)))
        random.Random(f"{lesson['id']}-{i}").shuffle(order)
        picked = st.radio(question, order, format_func=lambda j, o=options: o[j], index=None,
                          key=f"mb-{lesson['id']}-{i}")
        answers.append(picked)
    if st.button("Check my answers", key=f"mb-check-{lesson['id']}", disabled=None in answers, type="primary"):
        score = bt.grade(lesson, answers)
        for (question, options, correct), picked in zip(lesson["check"], answers):
            st.markdown(f"{'✓' if picked == correct else '✗'} {question} — **{options[correct]}**")
        if score == len(lesson["check"]):
            st.success("All correct.")
        else:
            st.info(f"{score} of {len(lesson['check'])} correct. Read the idea again — it takes a moment to click.")
        if not finished:
            if cloud.cloud_mode() and cloud.current_user() is None:
                st.caption("Sign in (sidebar) to save your progress.")
            else:
                bt.mark_done(progress, lesson["id"])
                from vittantra_academy_page import _save
                _save(progress)
    elif finished:
        st.caption("✓ Done")


def render_basics() -> None:
    st.markdown("### Money Basics")
    st.markdown('<div class="vt-lede">Ten short lessons for anyone new to money: budgeting, inflation, interest, loans, '
                'stocks, risk, diversification, bonds, the economy and common mistakes. Each one uses today\'s real '
                'numbers, in plain words. Education only — not financial advice.</div>', unsafe_allow_html=True)
    progress = _load()
    finished = set(bt.done(progress))
    st.progress(len(finished) / len(bt.LESSONS), text=f"{len(finished)} of {len(bt.LESSONS)} lessons done")
    import vittantra_market
    if vittantra_market.current() == "India":
        st.caption("The worked examples use US data for now; the ideas apply everywhere.")
    nxt = bt.next_lesson(progress)
    st.markdown(f"#### Next: {nxt['id']} · {nxt['title']}")
    with st.container(border=True):
        _lesson(nxt, progress)
    st.markdown("#### All lessons")
    for lesson in bt.LESSONS:
        if lesson["id"] == nxt["id"]:
            continue
        mark = "✓ " if lesson["id"] in finished else ""
        with st.expander(f"{mark}{lesson['id']} · {lesson['title']}"):
            _lesson(lesson, progress)
