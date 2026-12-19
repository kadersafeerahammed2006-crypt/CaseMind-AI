"""Case Management page for CaseMind AI."""

from __future__ import annotations

import html
import streamlit as st

from modules.database import VALID_CASE_STATUSES
from modules.ui_helpers import (
    delete_case_and_files,
    get_case_manager,
    import_sample_demo_case,
    push_flash,
    render_flash_messages,
    render_page_header,
    sync_selected_case,
)


def render() -> None:
    render_page_header(
        "Case Management",
        "Create, inspect, update, and safely delete fictional investigation cases.",
    )
    render_flash_messages()

    case_manager = get_case_manager()
    cases = case_manager.get_all_cases()
    active_case = sync_selected_case(cases)

    top_left, top_right = st.columns([2, 1])

    with top_left:
        with st.expander("Create New Investigation Case", expanded=(len(cases) == 0)):
            with st.form("create_case_form", clear_on_submit=True):
                new_title = st.text_input(
                    "Case Title *",
                    placeholder="e.g., Fictional Warehouse Audit 2026",
                )
                new_desc = st.text_area(
                    "Description",
                    placeholder="Brief summary of the fictional investigation scope...",
                    height=90,
                )
                new_status = st.selectbox("Initial Status", options=list(VALID_CASE_STATUSES))
                submitted = st.form_submit_button("Create Case", type="primary")

                if submitted:
                    try:
                        created = case_manager.create_case(
                            case_title=new_title,
                            description=new_desc,
                            status=new_status,
                        )
                        st.session_state["selected_case_id"] = created.case_id
                        push_flash("success", f"Created case #{created.case_id}: {created.case_title}")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                    except Exception:
                        st.error("Unable to create the case right now. Please try again.")

    with top_right:
        st.markdown(
            """
            <div class="cm-card">
                <strong>Quick Demo Setup</strong><br/>
                <span style="color:#94a3b8; font-size:0.88rem;">
                    Load the 5 fictional documents of Demo Case 001 into a fresh case for immediate testing.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Load Fictional Demo Case 001", use_container_width=True):
            with st.spinner("Copying fictional Demo Case 001 records..."):
                demo_case, loaded_n, errors = import_sample_demo_case(case_manager)
            if demo_case is not None:
                st.session_state["selected_case_id"] = demo_case.case_id
                if errors:
                    push_flash(
                        "warning",
                        f"Created case #{demo_case.case_id} with {loaded_n} document(s), "
                        f"with {len(errors)} warning(s).",
                    )
                else:
                    push_flash(
                        "success",
                        f"Loaded Demo Case #{demo_case.case_id} with {loaded_n} fictional documents.",
                    )
                st.rerun()
            else:
                st.error(errors[0] if errors else "Failed to load demo case.")

    st.divider()

    cases = case_manager.get_all_cases()
    active_case = sync_selected_case(cases)

    if not cases or active_case is None:
        st.info("No cases found. Create a case above or load the fictional Demo Case 001.")
        return

    st.subheader(f"Existing Cases ({len(cases)})")
    for case in cases:
        docs = case_manager.get_case_documents(case.case_id)
        is_selected = case.case_id == active_case.case_id
        badge = "ACTIVE" if is_selected else "SELECTABLE"
        col_info, col_btn = st.columns([5, 1])
        with col_info:
            st.markdown(
                f"""
                <div class="cm-card">
                    <strong>#{case.case_id} — {html.escape(case.case_title)}</strong>
                    <span class="cm-badge" style="margin-left:0.5rem;">{html.escape(case.status)} • {badge}</span>
                    <div style="color:#94a3b8; font-size:0.88rem; margin-top:0.25rem;">
                        {html.escape(case.description or 'No description provided.')}
                    </div>
                    <div style="color:#cbd5e1; font-size:0.8rem; margin-top:0.4rem;">
                        Documents: <strong>{len(docs)}</strong> &nbsp;|&nbsp;
                        Created: {html.escape(case.created_at)} &nbsp;|&nbsp;
                        Updated: {html.escape(case.updated_at)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_btn:
            st.write("")
            btn_label = "Selected" if is_selected else "Open Case"
            if st.button(
                btn_label,
                key=f"select_case_{case.case_id}",
                disabled=is_selected,
                use_container_width=True,
            ):
                st.session_state["selected_case_id"] = case.case_id
                st.rerun()

    st.divider()
    st.subheader(f"Edit Selected Case — #{active_case.case_id}: {active_case.case_title}")

    edit_col, status_col = st.columns([2, 1])

    with edit_col:
        with st.form(f"edit_case_form_{active_case.case_id}"):
            upd_title = st.text_input("Case Title", value=active_case.case_title)
            upd_desc = st.text_area("Description", value=active_case.description, height=100)
            save_details = st.form_submit_button("Save Case Details", type="primary")
            if save_details:
                try:
                    updated = case_manager.update_case(
                        active_case.case_id,
                        case_title=upd_title,
                        description=upd_desc,
                    )
                    if updated is not None:
                        push_flash("success", "Case details updated.")
                        st.rerun()
                    else:
                        st.error("Case was not found.")
                except ValueError as exc:
                    st.error(str(exc))

    with status_col:
        with st.form(f"status_case_form_{active_case.case_id}"):
            status_idx = list(VALID_CASE_STATUSES).index(active_case.status)
            chosen_status = st.selectbox(
                "Case Status",
                options=list(VALID_CASE_STATUSES),
                index=status_idx,
            )
            save_status = st.form_submit_button("Update Status", use_container_width=True)
            if save_status:
                try:
                    updated = case_manager.update_case_status(active_case.case_id, chosen_status)
                    if updated is not None:
                        push_flash("success", f"Status changed to '{updated.status}'.")
                        st.rerun()
                    else:
                        st.error("Case was not found.")
                except ValueError as exc:
                    st.error(str(exc))

        with st.expander("Delete This Case"):
            st.warning(
                "Deleting this case permanently removes its database records and uploaded files."
            )
            confirm_del = st.checkbox(
                f"Confirm deletion of Case #{active_case.case_id}",
                key=f"confirm_del_{active_case.case_id}",
            )
            if st.button(
                "Delete Case Permanently",
                type="secondary",
                disabled=not confirm_del,
                key=f"del_case_btn_{active_case.case_id}",
                use_container_width=True,
            ):
                ok, msg = delete_case_and_files(case_manager, active_case.case_id)
                if ok:
                    push_flash("success", msg)
                    st.rerun()
                else:
                    st.error(msg)
