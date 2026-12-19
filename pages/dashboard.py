"""Dashboard page for CaseMind AI."""

from __future__ import annotations

import html
import streamlit as st

from modules.ui_helpers import (
    get_case_manager,
    is_gemini_configured,
    render_page_header,
    sync_selected_case,
)


def render() -> None:
    render_page_header(
        "Investigation Dashboard",
        "Real-time case overview, evidence document counts, and quick investigation navigation.",
    )

    case_manager = get_case_manager()
    cases = case_manager.get_all_cases()
    active_case = sync_selected_case(cases)

    total_cases = len(cases)
    open_cases = sum(1 for c in cases if c.status == "Open")
    in_progress_cases = sum(1 for c in cases if c.status == "In Progress")
    closed_cases = sum(1 for c in cases if c.status == "Closed")

    doc_counts: dict[int, int] = {}
    total_documents = 0
    for c in cases:
        docs = case_manager.get_case_documents(c.case_id)
        doc_counts[c.case_id] = len(docs)
        total_documents += len(docs)

    c1, c2, c3, c4, c5 = st.columns(5)
    metrics = [
        ("Total Cases", total_cases, c1),
        ("Open Cases", open_cases, c2),
        ("In Progress", in_progress_cases, c3),
        ("Closed Cases", closed_cases, c4),
        ("Uploaded Docs", total_documents, c5),
    ]
    for label, value, col in metrics:
        with col:
            st.markdown(
                f"""
                <div class="cm-metric-card">
                    <div class="cm-metric-label">{html.escape(label)}</div>
                    <div class="cm-metric-value">{value}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.subheader("Recent Investigation Cases")
        if not cases:
            st.info(
                "No investigation cases exist in the database yet. "
                "Go to **Cases** to create a new case or load the fictional **Demo Case 001**."
            )
        else:
            for case in cases[:6]:
                is_active = active_case is not None and case.case_id == active_case.case_id
                active_tag = " • ACTIVE" if is_active else ""
                safe_title = html.escape(case.case_title)
                safe_desc = html.escape(case.description or "No description provided.")
                safe_status = html.escape(case.status)
                docs_n = doc_counts.get(case.case_id, 0)

                row_col, btn_col = st.columns([5, 1])
                with row_col:
                    st.markdown(
                        f"""
                        <div class="cm-card">
                            <strong>#{case.case_id} — {safe_title}</strong>
                            <span class="cm-badge" style="margin-left:0.5rem;">{safe_status}{active_tag}</span>
                            <div style="color:#94a3b8; font-size:0.88rem; margin-top:0.25rem;">
                                {safe_desc}
                            </div>
                            <div style="color:#cbd5e1; font-size:0.8rem; margin-top:0.45rem;">
                                Documents: <strong>{docs_n}</strong> &nbsp;|&nbsp; Updated: {html.escape(case.updated_at)}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with btn_col:
                    st.write("")
                    if st.button("Open", key=f"dash_open_{case.case_id}", use_container_width=True):
                        st.session_state["selected_case_id"] = case.case_id
                        nav = st.session_state.get("_nav_pages", {})
                        if "assistant" in nav:
                            st.switch_page(nav["assistant"])
                        else:
                            st.rerun()

    with col_right:
        st.subheader("System & Navigation")
        engine_mode = (
            "Google Gemini API Ready"
            if is_gemini_configured()
            else "Local Extractive Fallback (Offline)"
        )
        st.markdown(
            f"""
            <div class="cm-card">
                <strong>AI Grounding Mode</strong><br/>
                <span style="color:#22d3ee;">{html.escape(engine_mode)}</span><br/><br/>
                <strong>Data Policy</strong><br/>
                <span style="color:#94a3b8;">Fictional / synthetic investigation records only. Zero fabrication or guessing.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        nav = st.session_state.get("_nav_pages", {})
        if nav:
            st.markdown("**Quick Actions**")
            for key, label in [
                ("cases", "Manage Investigation Cases"),
                ("documents", "Upload Evidence Documents"),
                ("assistant", "Ask AI Investigation Assistant"),
                ("evidence_viewer", "Inspect Evidence & Discrepancies"),
                ("analytics", "View Case Analytics"),
            ]:
                if key in nav:
                    st.page_link(nav[key], label=label, use_container_width=True)
