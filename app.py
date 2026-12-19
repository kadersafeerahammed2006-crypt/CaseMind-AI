"""CaseMind AI - Main Streamlit Application Entrypoint."""

from __future__ import annotations

from pathlib import Path
from dotenv import load_dotenv
import streamlit as st

from pages import analytics, assistant, cases, dashboard, documents, evidence_viewer
from modules.ui_helpers import (
    ensure_session_defaults,
    get_case_manager,
    is_gemini_configured,
    sync_selected_case,
)

# Load environment variables from .env if present
load_dotenv()

st.set_page_config(
    page_title="CaseMind AI | ForensicQuery (FOR06)",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_custom_css() -> None:
    """Load global dark-navy forensic CSS stylesheet."""
    css_path = Path(__file__).parent / "assets" / "styles.css"
    if css_path.exists():
        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


def main() -> None:
    load_custom_css()
    ensure_session_defaults()

    pages = {
        "dashboard": st.Page(
            dashboard.render,
            title="Dashboard",
            icon="📊",
            url_path="dashboard",
            default=True,
        ),
        "cases": st.Page(
            cases.render,
            title="Cases",
            icon="📁",
            url_path="cases",
        ),
        "documents": st.Page(
            documents.render,
            title="Documents",
            icon="📄",
            url_path="documents",
        ),
        "assistant": st.Page(
            assistant.render,
            title="AI Investigation Assistant",
            icon="🕵️",
            url_path="assistant",
        ),
        "evidence_viewer": st.Page(
            evidence_viewer.render,
            title="Evidence Viewer",
            icon="🔎",
            url_path="evidence_viewer",
        ),
        "analytics": st.Page(
            analytics.render,
            title="Analytics",
            icon="📈",
            url_path="analytics",
        ),
    }
    st.session_state["_nav_pages"] = pages

    with st.sidebar:
        st.markdown("### CaseMind AI")
        st.caption("DECODEP HACKDAY 2.0 • FOR06")
        st.divider()

    current_page = st.navigation(list(pages.values()), position="sidebar")

    with st.sidebar:
        st.divider()
        case_manager = get_case_manager()
        all_cases = case_manager.get_all_cases()
        active_case = sync_selected_case(all_cases)
        if active_case is not None:
            doc_n = len(case_manager.get_case_documents(active_case.case_id))
            st.markdown(f"**Active Case:** #{active_case.case_id}")
            st.caption(f"{active_case.case_title} ({active_case.status}) • {doc_n} doc(s)")
        else:
            st.caption("No active case selected")

        mode_txt = "Gemini API" if is_gemini_configured() else "Offline Fallback"
        st.caption(f"AI Mode: **{mode_txt}**")
        st.caption("Synthetic / Fictional Data Only")

    current_page.run()


if __name__ == "__main__":
    main()
