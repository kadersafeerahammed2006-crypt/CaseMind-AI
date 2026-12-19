"""UI and end-to-end integration tests for CaseMind AI (Task 07).

Uses isolated temporary SQLite databases and upload directories via
CASEMIND_DB_PATH and CASEMIND_UPLOADS_DIR so the real DB and sample files
are never modified.
"""

from pathlib import Path
import sys

import pymupdf
import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.case_manager import CaseManager
from modules.ui_helpers import (
    delete_case_and_files,
    import_sample_demo_case,
    run_case_investigation_query,
    save_and_register_document,
)


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    db_path = tmp_path / "test_ui.db"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CASEMIND_DB_PATH", str(db_path))
    monkeypatch.setenv("CASEMIND_UPLOADS_DIR", str(uploads_dir))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return db_path, uploads_dir


def _run_page_script(page_module: str, selected_case_id: int | None = None) -> AppTest:
    script = (
        f"import sys; sys.path.insert(0, r'{PROJECT_ROOT}');\n"
        f"import streamlit as st\n"
        f"from modules.ui_helpers import ensure_session_defaults\n"
        f"ensure_session_defaults()\n"
        f"st.session_state['selected_case_id'] = {selected_case_id!r}\n"
        f"from pages import {page_module}\n"
        f"{page_module}.render()\n"
    )
    return AppTest.from_string(script, default_timeout=15).run()


def test_app_starts_and_dashboard_loads_with_empty_db(isolated_env) -> None:
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=15).run()
    assert not at.exception
    assert any("Investigation Dashboard" in t.value for t in at.title)
    assert any("No investigation cases exist" in info.value for info in at.info)


def test_case_creation_persists_through_cases_ui(isolated_env) -> None:
    db_path, _ = isolated_env

    at = _run_page_script("cases")
    assert not at.exception

    # Fill create_case_form inputs and submit
    at.text_input[0].set_value("UI Created Case 001")
    at.text_area[0].set_value("Synthetic case created via Streamlit UI.")
    at.button[0].click().run()

    assert not at.exception

    mgr = CaseManager(db_path=db_path)
    cases = mgr.get_all_cases()
    assert len(cases) == 1
    assert cases[0].case_title == "UI Created Case 001"

    # Re-open app from scratch (simulated restart) and verify case appears on Dashboard
    at_restarted = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=15).run()
    assert not at_restarted.exception
    assert any("UI Created Case 001" in md.value for md in at_restarted.markdown)


def test_document_upload_persistence_duplicate_block_and_documents_page(isolated_env) -> None:
    db_path, uploads_dir = isolated_env
    mgr = CaseManager(db_path=db_path)
    case = mgr.create_case("PDF Evidence Case", "Testing persisted uploads")

    pdf = pymupdf.open()
    p1 = pdf.new_page()
    p1.insert_textbox(pymupdf.Rect(50, 50, 550, 800), "Cover sheet for Harbor Audit.")
    p2 = pdf.new_page()
    p2.insert_textbox(
        pymupdf.Rect(50, 50, 550, 800),
        "Incident Date: 12 December 2026. Module MOD-X9 went missing from Locker 4.",
    )
    pdf_bytes = pdf.tobytes()
    pdf.close()

    ok, msg, processed = save_and_register_document(
        case_manager=mgr,
        case_id=case.case_id,
        filename="Harbor_Report.pdf",
        raw_bytes=pdf_bytes,
        uploads_root=uploads_dir,
    )
    assert ok is True, msg
    assert processed is not None and processed.page_count == 2
    assert (uploads_dir / f"case_{case.case_id}" / "Harbor_Report.pdf").exists()

    # Duplicate upload in same case is blocked without overwriting
    dup_ok, dup_msg, _ = save_and_register_document(
        case_manager=mgr,
        case_id=case.case_id,
        filename="Harbor_Report.pdf",
        raw_bytes=pdf_bytes,
        uploads_root=uploads_dir,
    )
    assert dup_ok is False
    assert "Duplicate" in dup_msg

    # Verify documents persist across a fresh CaseManager and Documents UI render
    fresh_mgr = CaseManager(db_path=db_path)
    saved_docs = fresh_mgr.get_case_documents(case.case_id)
    assert len(saved_docs) == 1
    assert saved_docs[0].filename == "Harbor_Report.pdf"
    assert saved_docs[0].page_count == 2

    at_docs = _run_page_script("documents", selected_case_id=case.case_id)
    assert not at_docs.exception
    assert any("Harbor_Report.pdf" in md.value for md in at_docs.markdown)


def test_case_isolation_citations_abstention_and_offline_fallback(isolated_env) -> None:
    db_path, uploads_dir = isolated_env
    mgr = CaseManager(db_path=db_path)

    # Case A: Demo Case 001 (contains MOD-X9, 12 December 2026)
    case_a, loaded_n, errs = import_sample_demo_case(mgr, uploads_root=uploads_dir)
    assert case_a is not None
    assert loaded_n == 5
    assert errs == []

    # Case B: Separate case with completely different fictional facts
    case_b = mgr.create_case("Case B — Warehouse Fire", "Separate fictional case")
    ok_b, _, _ = save_and_register_document(
        case_manager=mgr,
        case_id=case_b.case_id,
        filename="warehouse_note.txt",
        raw_bytes=b"Warehouse Sector 9 experienced an electrical relay spark on 04 November 2026.",
        uploads_root=uploads_dir,
    )
    assert ok_b is True

    # Query Case A for Case A fact -> answered via offline fallback with citations
    out_a = run_case_investigation_query(
        case_manager=mgr,
        case_id=case_a.case_id,
        query="What item was confirmed missing from Locker 4?",
        uploads_root=uploads_dir,
    )
    assert out_a.answer.status == "answered"
    assert out_a.answer.mode == "extractive_fallback"
    assert out_a.answer.model_name is None
    assert "MOD-X9" in out_a.answer.answer
    assert len(out_a.answer.citations) >= 1
    assert out_a.answer.citations[0].filename == "police_report.txt"

    # Query Case B for Case A fact -> must abstain (strict case isolation!)
    out_b_isolated = run_case_investigation_query(
        case_manager=mgr,
        case_id=case_b.case_id,
        query="What item was confirmed missing from Locker 4?",
        uploads_root=uploads_dir,
    )
    assert out_b_isolated.answer.status == "insufficient_evidence"
    assert "Insufficient evidence" in out_b_isolated.answer.answer
    assert out_b_isolated.answer.citations == []

    # Unanswerable query on Case A -> must abstain
    out_a_unans = run_case_investigation_query(
        case_manager=mgr,
        case_id=case_a.case_id,
        query="What was the vehicle registration number of the car?",
        uploads_root=uploads_dir,
    )
    assert out_a_unans.answer.status == "insufficient_evidence"
    assert out_a_unans.answer.citations == []


def test_assistant_evidence_viewer_and_analytics_pages_render_and_answer(isolated_env) -> None:
    db_path, uploads_dir = isolated_env
    mgr = CaseManager(db_path=db_path)
    demo_case, loaded_n, _ = import_sample_demo_case(mgr, uploads_root=uploads_dir)
    assert demo_case is not None and loaded_n == 5

    # Run Assistant UI page and submit a chat question
    at_asst = _run_page_script("assistant", selected_case_id=demo_case.case_id)
    assert not at_asst.exception
    at_asst.chat_input[0].set_value("What item was confirmed missing from Locker 4?").run()
    assert not at_asst.exception
    assert any("MOD-X9" in md.value for md in at_asst.markdown)
    assert any("Local Extractive Fallback" in cap.value for cap in at_asst.caption)

    # Verify Evidence Viewer renders without exception on populated case
    at_viewer = _run_page_script("evidence_viewer", selected_case_id=demo_case.case_id)
    assert not at_viewer.exception
    assert any("Full Document Text Inspector" in sub.value for sub in at_viewer.subheader)

    # Verify Analytics renders without exception on populated case
    at_analytics = _run_page_script("analytics", selected_case_id=demo_case.case_id)
    assert not at_analytics.exception
    assert any("Cases by Status" in sub.value for sub in at_analytics.subheader)


def test_deleting_case_removes_uploaded_files_safely(isolated_env) -> None:
    db_path, uploads_dir = isolated_env
    mgr = CaseManager(db_path=db_path)
    demo_case, loaded_n, _ = import_sample_demo_case(mgr, uploads_root=uploads_dir)
    assert demo_case is not None and loaded_n == 5

    case_dir = uploads_dir / f"case_{demo_case.case_id}"
    assert case_dir.exists()
    assert len(list(case_dir.glob("*"))) == 5

    ok, msg = delete_case_and_files(mgr, demo_case.case_id, uploads_root=uploads_dir)
    assert ok is True, msg
    assert mgr.get_case(demo_case.case_id) is None
    assert mgr.get_case_documents(demo_case.case_id) == []
    assert not case_dir.exists()

    # Original sample files must remain untouched
    sample_dir = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"
    assert len(list(sample_dir.glob("*.txt"))) == 5
