"""Unit tests for modules.case_manager using temporary SQLite databases."""

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.case_manager import CaseManager


def _new_manager(tmp_path: Path, name: str = "cases_test.db") -> CaseManager:
    return CaseManager(db_path=tmp_path / name)


def test_create_get_and_list_cases(tmp_path: Path) -> None:
    mgr = _new_manager(tmp_path)

    c1 = mgr.create_case("Demo Case 001", "Synthetic lab intrusion scenario")
    c2 = mgr.create_case("Demo Case 002", "Fictional warehouse log audit", status="In Progress")

    assert c1.case_id > 0
    assert c1.case_title == "Demo Case 001"
    assert c1.status == "Open"
    assert mgr.case_exists(c1.case_id) is True
    assert mgr.case_exists(9999) is False

    fetched = mgr.get_case(c1.case_id)
    assert fetched is not None
    assert fetched.case_title == "Demo Case 001"
    assert fetched.description == "Synthetic lab intrusion scenario"

    all_cases = mgr.get_all_cases()
    assert [c.case_id for c in all_cases] == [c2.case_id, c1.case_id]


def test_update_case_info_and_status(tmp_path: Path) -> None:
    mgr = _new_manager(tmp_path)
    case = mgr.create_case("Initial Title", "Initial description")

    updated = mgr.update_case(
        case.case_id,
        case_title="Updated Case Title",
        description="Updated synthetic description",
    )
    assert updated is not None
    assert updated.case_title == "Updated Case Title"
    assert updated.description == "Updated synthetic description"

    in_prog = mgr.update_case_status(case.case_id, "In Progress")
    assert in_prog is not None
    assert in_prog.status == "In Progress"

    closed = mgr.update_case_status(case.case_id, "Closed")
    assert closed is not None
    assert closed.status == "Closed"


def test_reject_invalid_status_and_empty_title(tmp_path: Path) -> None:
    mgr = _new_manager(tmp_path)
    case = mgr.create_case("Valid Case", "Desc")

    with pytest.raises(ValueError, match="Invalid case status"):
        mgr.create_case("Bad Status Case", status="Deleted")

    with pytest.raises(ValueError, match="Invalid case status"):
        mgr.update_case_status(case.case_id, "Pending")

    with pytest.raises(ValueError, match="Case title"):
        mgr.create_case("   ")

    with pytest.raises(ValueError, match="Case title"):
        mgr.update_case(case.case_id, case_title="   ")


def test_nonexistent_case_handled_gracefully(tmp_path: Path) -> None:
    mgr = _new_manager(tmp_path)

    assert mgr.get_case(404) is None
    assert mgr.case_exists(404) is False
    assert mgr.update_case(404, case_title="Nothing") is None
    assert mgr.update_case_status(404, "Closed") is None
    assert mgr.delete_case(404) is False
    assert mgr.get_case_documents(404) == []
    assert mgr.remove_document(404) is False


def test_add_get_and_remove_documents_and_prevent_duplicates(tmp_path: Path) -> None:
    mgr = _new_manager(tmp_path)
    case = mgr.create_case("Demo Case 001", "Fictional records")

    doc_txt = mgr.add_document(
        case_id=case.case_id,
        filename="police_report.txt",
        file_type="txt",
        file_size=2515,
        page_count=None,
        processing_status="processed",
    )
    doc_pdf = mgr.add_document(
        case_id=case.case_id,
        filename="Exhibit_Scan.pdf",
        file_type="pdf",
        file_size=48120,
        page_count=4,
        processing_status="processed",
    )

    assert doc_txt.page_count is None
    assert doc_pdf.page_count == 4

    docs = mgr.get_case_documents(case.case_id)
    assert len(docs) == 2
    assert [d.filename for d in docs] == ["police_report.txt", "Exhibit_Scan.pdf"]

    # Duplicate filename in same case rejected
    with pytest.raises(ValueError, match="already exists"):
        mgr.add_document(
            case_id=case.case_id,
            filename="police_report.txt",
            file_type="txt",
            file_size=2515,
        )

    # Adding document to nonexistent case rejected
    with pytest.raises(ValueError, match="does not exist"):
        mgr.add_document(
            case_id=9999,
            filename="orphan.txt",
            file_type="txt",
            file_size=100,
        )

    assert mgr.remove_document(doc_txt.document_id) is True
    assert mgr.remove_document(doc_txt.document_id) is False
    remaining = mgr.get_case_documents(case.case_id)
    assert [d.filename for d in remaining] == ["Exhibit_Scan.pdf"]


def test_delete_case_cascades_document_deletion_and_persists_across_reconnect(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "cascade_persist.db"
    mgr1 = CaseManager(db_path=db_path)

    case_a = mgr1.create_case("Case Alpha", "First fictional case")
    case_b = mgr1.create_case("Case Beta", "Second fictional case")

    doc_a1 = mgr1.add_document(case_a.case_id, "a1.txt", "txt", 1200)
    doc_a2 = mgr1.add_document(case_a.case_id, "a2.pdf", "pdf", 5400, page_count=2)
    doc_b1 = mgr1.add_document(case_b.case_id, "b1.docx", "docx", 3200)

    assert mgr1.delete_case(case_a.case_id) is True
    assert mgr1.get_case(case_a.case_id) is None
    assert mgr1.get_document(doc_a1.document_id) is None
    assert mgr1.get_document(doc_a2.document_id) is None

    # Reconnect with new manager and verify persistence & isolation of Case Beta
    mgr2 = CaseManager(db_path=db_path)
    assert mgr2.get_case(case_a.case_id) is None
    assert mgr2.get_case(case_b.case_id) is not None
    beta_docs = mgr2.get_case_documents(case_b.case_id)
    assert len(beta_docs) == 1
    assert beta_docs[0].document_id == doc_b1.document_id
