"""Document Upload & Case Evidence Files page for CaseMind AI."""

from __future__ import annotations

import html
import streamlit as st

from modules.document_processor import DEFAULT_MAX_FILE_SIZE_BYTES, SUPPORTED_EXTENSIONS
from modules.ui_helpers import (
    delete_document_and_file,
    format_file_size,
    get_case_manager,
    get_case_upload_dir,
    push_flash,
    render_case_selector,
    render_flash_messages,
    render_page_header,
    save_and_register_document,
)


def render() -> None:
    render_page_header(
        "Document Upload & Management",
        "Upload fictional PDF, DOCX, and TXT investigation files into a selected case.",
    )
    render_flash_messages()

    case_manager = get_case_manager()
    cases, selected_case = render_case_selector(case_manager, key_prefix="docs")

    if not cases or selected_case is None:
        st.info("No investigation cases available yet. Please create a case on the **Cases** page first.")
        return

    case_dir = get_case_upload_dir(selected_case.case_id)
    st.caption(
        f"Storage Folder: `data/uploads/case_{selected_case.case_id}/` • "
        f"Allowed Types: `{', '.join(sorted(SUPPORTED_EXTENSIONS))}` • "
        f"Max File Size: {DEFAULT_MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB • Fictional data only"
    )

    uploaded_files = st.file_uploader(
        "Select one or more documents to attach to this case",
        type=["pdf", "docx", "txt"],
        accept_multiple_files=True,
        key=f"uploader_case_{selected_case.case_id}",
    )

    if uploaded_files:
        st.markdown(f"**Selected Files ({len(uploaded_files)}):**")
        for uf in uploaded_files:
            st.write(f"- `{uf.name}` ({format_file_size(uf.size)})")

        if st.button("Process & Upload Documents", type="primary"):
            success_count = 0
            with st.spinner("Validating, extracting text, and saving documents..."):
                for uf in uploaded_files:
                    raw_bytes = uf.getvalue()
                    ok, msg, processed = save_and_register_document(
                        case_manager=case_manager,
                        case_id=selected_case.case_id,
                        filename=uf.name,
                        raw_bytes=raw_bytes,
                    )
                    if ok:
                        success_count += 1
                        page_note = (
                            f", {processed.page_count} page(s)"
                            if processed and processed.page_count is not None
                            else ""
                        )
                        push_flash(
                            "success",
                            f"{msg} ({processed.char_count if processed else 0} chars{page_note})",
                        )
                        if processed and processed.warnings:
                            for warn in processed.warnings:
                                push_flash("warning", f"{uf.name}: {warn}")
                    else:
                        push_flash("error", f"{uf.name}: {msg}")

            if success_count > 0:
                st.rerun()
            else:
                render_flash_messages()

    st.divider()
    existing_docs = case_manager.get_case_documents(selected_case.case_id)
    st.subheader(f"Documents in Case #{selected_case.case_id} ({len(existing_docs)})")

    if not existing_docs:
        st.info("No documents have been uploaded to this case yet.")
        return

    for doc in existing_docs:
        on_disk = (case_dir / doc.filename).exists()
        disk_status = "Stored on disk" if on_disk else "Missing on disk"
        page_display = f"{doc.page_count} page(s)" if doc.page_count is not None else "N/A"

        col_info, col_action = st.columns([5, 1])
        with col_info:
            st.markdown(
                f"""
                <div class="cm-card">
                    <strong>{html.escape(doc.filename)}</strong>
                    <span class="cm-badge" style="margin-left:0.5rem;">{html.escape(doc.file_type.upper())}</span>
                    <div style="color:#94a3b8; font-size:0.84rem; margin-top:0.35rem;">
                        Size: <strong>{html.escape(format_file_size(doc.file_size))}</strong> &nbsp;|&nbsp;
                        Pages: <strong>{html.escape(page_display)}</strong> &nbsp;|&nbsp;
                        Status: <strong>{html.escape(doc.processing_status)}</strong> ({html.escape(disk_status)}) &nbsp;|&nbsp;
                        Uploaded: {html.escape(doc.uploaded_at)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_action:
            st.write("")
            if st.button(
                "Remove",
                key=f"remove_doc_{doc.document_id}",
                use_container_width=True,
            ):
                ok, msg = delete_document_and_file(
                    case_manager=case_manager,
                    case_id=selected_case.case_id,
                    document_id=doc.document_id,
                    filename=doc.filename,
                )
                if ok:
                    push_flash("success", msg)
                    st.rerun()
                else:
                    st.error(msg)
