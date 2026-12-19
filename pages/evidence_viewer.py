"""Evidence Viewer page for CaseMind AI."""

from __future__ import annotations

import html
import streamlit as st

from modules.ui_helpers import (
    get_case_manager,
    load_case_processed_documents,
    render_case_selector,
    render_page_header,
)


def render() -> None:
    render_page_header(
        "Evidence Viewer",
        "Inspect retrieved citations, unresolved discrepancies, and full extracted document text.",
    )

    case_manager = get_case_manager()
    cases, selected_case = render_case_selector(case_manager, key_prefix="viewer")

    if not cases or selected_case is None:
        st.info("No investigation cases available yet. Create or load a case on the **Cases** page.")
        return

    latest_qa = st.session_state.get("latest_qa", {}).get(selected_case.case_id)

    st.subheader("1. Latest Investigation Query Evidence")
    if not latest_qa:
        st.info(
            "No question has been asked for this case in the current session yet. "
            "Ask a question in the **AI Investigation Assistant** to inspect retrieved evidence here."
        )
    else:
        ans = latest_qa["answer"]
        retrieval = latest_qa["retrieval"]

        st.markdown(
            f"""
            <div class="cm-card">
                <strong>Question:</strong> {html.escape(latest_qa['query'])}<br/>
                <strong>Answer Status:</strong> {html.escape(ans['status'])} &nbsp;|&nbsp;
                <strong>Mode:</strong> {html.escape(ans['mode'])} &nbsp;|&nbsp;
                <strong>Top Retrieval Score:</strong> {retrieval.get('top_score', 0.0):.4f}
            </div>
            """,
            unsafe_allow_html=True,
        )

        if ans.get("discrepancy_detected"):
            st.markdown(
                """
                <div class="cm-discrepancy-box">
                    <strong>Unresolved Discrepancies Flagged</strong><br/>
                    Conflicting statements were detected across the retrieved documents.
                    CaseMind AI treats these strictly as unverified discrepancies requiring investigator follow-up,
                    never as established fact.
                </div>
                """,
                unsafe_allow_html=True,
            )

        citations = ans.get("citations", [])
        if citations:
            st.markdown("**Documented Evidence Citations:**")
            for cit in citations:
                page_str = (
                    f"Page {cit['page_number']}"
                    if cit.get("page_number") is not None
                    else "N/A (Document-level)"
                )
                st.markdown(
                    f"""
                    <div class="cm-citation-card">
                        <strong>[{cit['citation_id']}] {html.escape(cit['filename'])}</strong>
                        <span class="cm-badge" style="margin-left:0.5rem;">{html.escape(cit['file_type'].upper())} • {html.escape(page_str)}</span>
                        <span style="color:#94a3b8; font-size:0.82rem; margin-left:0.5rem;">
                            Retrieval Score: {cit.get('score', 0.0):.4f}
                        </span>
                        <div class="cm-excerpt">{html.escape(cit['excerpt'])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.warning(ans.get("answer", "Insufficient evidence found in the uploaded documents."))

    st.divider()
    st.subheader("2. Full Document Text Inspector")

    doc_records, processed_docs, missing_files, failed_files = load_case_processed_documents(
        case_manager=case_manager,
        case_id=selected_case.case_id,
    )
    if missing_files:
        st.warning("Missing on disk: " + ", ".join(missing_files))
    for fname, err in failed_files:
        st.error(f"Could not extract '{fname}': {err}")

    if not doc_records or not processed_docs:
        st.info("No readable documents are available in this case.")
        return

    doc_map = {doc.filename: doc for doc in processed_docs}
    chosen_filename = st.selectbox(
        "Select Document to Inspect",
        options=list(doc_map.keys()),
        key=f"viewer_doc_{selected_case.case_id}",
    )
    chosen_doc = doc_map[chosen_filename]

    page_options = [
        sec.page_number if sec.page_number is not None else 0
        for sec in chosen_doc.sections
    ]
    selected_section = chosen_doc.sections[0]
    if chosen_doc.file_type == "pdf" and len(chosen_doc.sections) > 1:
        chosen_page = st.selectbox(
            "PDF Page",
            options=page_options,
            format_func=lambda p: f"Page {p}",
            key=f"viewer_page_{selected_case.case_id}_{chosen_filename}",
        )
        selected_section = next(
            s for s in chosen_doc.sections if s.page_number == chosen_page
        )

    keyword = st.text_input(
        "Search within this document",
        placeholder="Enter a name, badge ID, date, or keyword...",
        key=f"viewer_kw_{selected_case.case_id}_{chosen_filename}",
    ).strip()

    text_to_show = selected_section.text
    if keyword:
        matching_lines = [
            ln for ln in text_to_show.splitlines() if keyword.lower() in ln.lower()
        ]
        st.caption(f"Matched {len(matching_lines)} line(s) containing `{keyword}`.")
        if matching_lines:
            st.code("\n".join(matching_lines), language=None)
        else:
            st.info(f"No occurrences of '{keyword}' found in this section.")

    page_caption = (
        f"Page {selected_section.page_number} of {chosen_doc.page_count}"
        if selected_section.page_number is not None
        else "Document-level text (no page numbers)"
    )
    st.caption(f"Source: `{chosen_doc.filename}` ({chosen_doc.file_type.upper()}) • {page_caption}")
    st.text_area(
        "Extracted Text",
        value=text_to_show,
        height=360,
        disabled=True,
        key=f"viewer_text_{selected_case.case_id}_{chosen_filename}_{selected_section.page_number}",
    )
