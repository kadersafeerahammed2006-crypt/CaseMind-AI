"""AI Investigation Assistant page for CaseMind AI."""

from __future__ import annotations

import html
import streamlit as st

from modules.ui_helpers import (
    get_case_manager,
    is_gemini_configured,
    render_case_selector,
    render_page_header,
    run_case_investigation_query,
)

SAMPLE_PROMPTS = [
    "What date did the incident happen?",
    "What item was confirmed missing from Locker 4?",
    "How does Priya Deshmukh's account of the East Corridor lighting compare with the other records?",
    "What was the vehicle registration number?",
]


def _render_citations(citations: list[dict]) -> None:
    if not citations:
        return
    with st.expander(f"View Supporting Evidence Citations ({len(citations)})", expanded=True):
        for cit in citations:
            page_label = (
                f"Page {cit['page_number']}"
                if cit.get("page_number") is not None
                else "Document-level (N/A)"
            )
            score = cit.get("score", 0.0)
            st.markdown(
                f"""
                <div class="cm-citation-card">
                    <strong>[{cit['citation_id']}] {html.escape(cit['filename'])}</strong>
                    <span class="cm-badge" style="margin-left:0.5rem;">{html.escape(cit['file_type'].upper())} • {html.escape(page_label)}</span>
                    <span style="color:#94a3b8; font-size:0.8rem; margin-left:0.5rem;">Score: {score:.4f}</span>
                    <div class="cm-excerpt">{html.escape(cit['excerpt'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render() -> None:
    render_page_header(
        "AI Investigation Assistant",
        "Ask natural-language questions strictly scoped to the selected case's uploaded documents.",
    )

    case_manager = get_case_manager()
    cases, selected_case = render_case_selector(case_manager, key_prefix="assistant")

    if not cases or selected_case is None:
        st.info("Create or load a case on the **Cases** page before asking investigation questions.")
        return

    docs = case_manager.get_case_documents(selected_case.case_id)
    gemini_ready = is_gemini_configured()
    mode_label = (
        "Google Gemini API Configured"
        if gemini_ready
        else "Local Extractive Fallback Active (No API Key)"
    )

    info_col1, info_col2 = st.columns([2, 1])
    with info_col1:
        st.caption(
            f"Scoped Case: **#{selected_case.case_id} — {selected_case.case_title}** "
            f"({len(docs)} uploaded document(s))"
        )
    with info_col2:
        st.caption(f"Engine Mode: **{mode_label}**")

    if not docs:
        st.warning(
            "This case has no uploaded documents yet. Upload PDF, DOCX, or TXT files on the "
            "**Documents** page first."
        )
        return

    history: list[dict] = st.session_state["chat_histories"].setdefault(selected_case.case_id, [])

    header_left, header_right = st.columns([4, 1])
    with header_left:
        st.markdown("**Quick Test Questions:**")
    with header_right:
        if history and st.button("Clear Chat", use_container_width=True):
            st.session_state["chat_histories"][selected_case.case_id] = []
            st.rerun()

    pill_cols = st.columns(len(SAMPLE_PROMPTS))
    queued_prompt: str | None = None
    for idx, sample_q in enumerate(SAMPLE_PROMPTS):
        with pill_cols[idx]:
            if st.button(sample_q, key=f"sample_q_{selected_case.case_id}_{idx}", use_container_width=True):
                queued_prompt = sample_q

    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                mode_tag = (
                    f"Generated with Gemini ({msg['model_name']})"
                    if msg.get("mode") == "gemini"
                    else "Local Extractive Fallback (No LLM used)"
                    if msg.get("mode") == "extractive_fallback"
                    else "Abstained — Insufficient Evidence"
                )
                st.caption(f"Mode: {mode_tag}")
                if msg.get("discrepancy_detected"):
                    st.markdown(
                        '<div class="cm-discrepancy-box"><strong>Unresolved Discrepancy Detected:</strong> '
                        "Conflicting statements exist across retrieved records. Neither claim is presented as established fact.</div>",
                        unsafe_allow_html=True,
                    )
                for warn in msg.get("warnings", []):
                    st.info(warn)
                _render_citations(msg.get("citations", []))

    user_input = st.chat_input("Ask a question across this case's evidence documents...")
    active_query = queued_prompt or user_input

    if active_query:
        history.append({"role": "user", "content": active_query})
        with st.chat_message("user"):
            st.markdown(active_query)

        with st.chat_message("assistant"):
            with st.spinner("Searching case documents and verifying evidence citations..."):
                try:
                    output = run_case_investigation_query(
                        case_manager=case_manager,
                        case_id=selected_case.case_id,
                        query=active_query,
                    )
                    ans = output.answer
                    citations_dicts = [c.to_dict() for c in ans.citations]

                    if output.missing_files:
                        st.warning(
                            "Some metadata records are missing on disk: "
                            + ", ".join(output.missing_files)
                        )
                    for fname, err in output.failed_files:
                        st.warning(f"Skipped '{fname}': {err}")

                    if ans.status == "insufficient_evidence":
                        st.warning(ans.answer)
                    else:
                        st.markdown(ans.answer)

                    mode_tag = (
                        f"Generated with Gemini ({ans.model_name})"
                        if ans.mode == "gemini"
                        else "Local Extractive Fallback (No LLM used)"
                        if ans.mode == "extractive_fallback"
                        else "Abstained — Insufficient Evidence"
                    )
                    st.caption(f"Mode: {mode_tag}")

                    if ans.discrepancy_detected:
                        st.markdown(
                            '<div class="cm-discrepancy-box"><strong>Unresolved Discrepancy Detected:</strong> '
                            "Conflicting statements exist across retrieved records. Neither claim is presented as established fact.</div>",
                            unsafe_allow_html=True,
                        )

                    for warn in ans.warnings:
                        st.info(warn)

                    _render_citations(citations_dicts)

                    history.append(
                        {
                            "role": "assistant",
                            "content": ans.answer,
                            "mode": ans.mode,
                            "model_name": ans.model_name,
                            "status": ans.status,
                            "discrepancy_detected": ans.discrepancy_detected,
                            "warnings": list(ans.warnings),
                            "citations": citations_dicts,
                        }
                    )
                    st.session_state["latest_qa"][selected_case.case_id] = {
                        "query": active_query,
                        "answer": ans.to_dict(),
                        "retrieval": output.retrieval.to_dict(),
                    }
                except Exception:
                    err_text = (
                        "Unable to process this question right now. "
                        "Please verify the uploaded documents and try again."
                    )
                    st.error(err_text)
                    history.append(
                        {
                            "role": "assistant",
                            "content": err_text,
                            "mode": "abstained",
                            "status": "error",
                            "citations": [],
                        }
                    )
