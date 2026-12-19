"""Analytics page for CaseMind AI using real SQLite metadata."""

from __future__ import annotations

from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st

from modules.database import VALID_CASE_STATUSES
from modules.ui_helpers import get_case_manager, render_page_header


def _apply_dark_plotly_layout(fig) -> None:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(19,31,51,0.65)",
        font=dict(color="#f1f5f9"),
        margin=dict(l=20, r=20, t=40, b=20),
    )


def render() -> None:
    render_page_header(
        "Case & Evidence Analytics",
        "Live metrics computed strictly from SQLite investigation case and document metadata.",
    )

    case_manager = get_case_manager()
    cases = case_manager.get_all_cases()

    if not cases:
        st.info(
            "No investigation cases or documents exist in SQLite yet. "
            "Create a case or load Demo Case 001 on the **Cases** page to view analytics."
        )
        return

    all_docs = []
    docs_per_case_rows = []
    activity_rows = []

    for c in cases:
        docs = case_manager.get_case_documents(c.case_id)
        all_docs.extend(docs)
        docs_per_case_rows.append(
            {
                "Case": f"#{c.case_id} {c.case_title}",
                "Documents": len(docs),
                "Status": c.status,
            }
        )
        activity_rows.append(
            {
                "Case ID": c.case_id,
                "Case Title": c.case_title,
                "Status": c.status,
                "Documents": len(docs),
                "Created At": c.created_at,
                "Updated At": c.updated_at,
            }
        )

    status_counts = Counter(c.status for c in cases)
    status_df = pd.DataFrame(
        [
            {"Status": st_name, "Count": status_counts.get(st_name, 0)}
            for st_name in VALID_CASE_STATUSES
        ]
    )

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Cases by Status")
        fig_status = px.bar(
            status_df,
            x="Status",
            y="Count",
            color="Status",
            color_discrete_map={
                "Open": "#22d3ee",
                "In Progress": "#14b8a6",
                "Closed": "#64748b",
            },
        )
        _apply_dark_plotly_layout(fig_status)
        st.plotly_chart(fig_status, use_container_width=True)

    with col2:
        st.subheader("Documents by File Type")
        if not all_docs:
            st.info("No uploaded documents recorded yet.")
        else:
            type_counts = Counter(d.file_type.upper() for d in all_docs)
            type_df = pd.DataFrame(
                [{"File Type": k, "Count": v} for k, v in sorted(type_counts.items())]
            )
            fig_types = px.pie(
                type_df,
                names="File Type",
                values="Count",
                hole=0.45,
                color_discrete_sequence=["#14b8a6", "#22d3ee", "#38bdf8"],
            )
            _apply_dark_plotly_layout(fig_types)
            st.plotly_chart(fig_types, use_container_width=True)

    st.subheader("Number of Documents per Case")
    per_case_df = pd.DataFrame(docs_per_case_rows)
    fig_cases = px.bar(
        per_case_df,
        x="Case",
        y="Documents",
        color="Status",
        color_discrete_map={
            "Open": "#22d3ee",
            "In Progress": "#14b8a6",
            "Closed": "#64748b",
        },
    )
    _apply_dark_plotly_layout(fig_cases)
    st.plotly_chart(fig_cases, use_container_width=True)

    st.subheader("Recent Case Activity")
    activity_df = pd.DataFrame(activity_rows)
    st.dataframe(activity_df, use_container_width=True, hide_index=True)
