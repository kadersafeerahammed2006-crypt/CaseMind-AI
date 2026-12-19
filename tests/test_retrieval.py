"""Unit tests for modules.evidence_retriever using Demo Case 001."""

from pathlib import Path
import sys

import pymupdf
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.document_processor import process_bytes, process_file
from modules.evidence_retriever import EvidenceRetriever
from modules.text_chunker import chunk_document, chunk_documents


def _build_demo_retriever() -> EvidenceRetriever:
    demo_dir = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"
    docs = [process_file(p) for p in sorted(demo_dir.glob("*.txt"))]
    chunks = chunk_documents(docs)
    retriever = EvidenceRetriever()
    retriever.build_index(chunks)
    return retriever


@pytest.mark.parametrize(
    ("question", "expected_source"),
    [
        ("What date did the incident happen?", "police_report.txt"),
        ("What item was confirmed missing from Locker 4?", "police_report.txt"),
        ("Were there any signs of forced entry on Door BAY-3B-MAIN?", "police_report.txt"),
        ("What did the swab check on the Locker 4 latch handle find?", "police_report.txt"),
        (
            "Which room was Priya Deshmukh working in before she stepped into the East Corridor?",
            "witness_statement.txt",
        ),
        (
            "What reason did Rohan Kulkarni give in his email for asking about his weekend badge access?",
            "email_record.txt",
        ),
        (
            "Which corridor and floor did Maintenance Ticket FAC-904 apply to?",
            "email_record.txt",
        ),
        (
            "What time did the delayed cabinet tamper audit alert trigger on Locker 4?",
            "activity_log.txt",
        ),
        (
            "What was the clock synchronization status of Building C badge readers on 12 December 2026?",
            "activity_log.txt",
        ),
        (
            "What time does Camera CAM-03 show the individual exiting Prototype Bay 3B?",
            "investigation_notes.txt",
        ),
    ],
)
def test_supported_questions_retrieve_correct_top_source(
    question: str, expected_source: str
) -> None:
    retriever = _build_demo_retriever()
    result = retriever.search(question, top_k=5)

    assert result.has_sufficient_evidence is True
    assert result.status == "sufficient"
    assert len(result.results) >= 1
    assert result.results[0].filename == expected_source


def test_cross_document_retrieval_returns_multiple_sources() -> None:
    retriever = _build_demo_retriever()

    res_badge = retriever.search(
        "Who is Badge NB-4082 assigned to, when did it enter Prototype Bay 3B, and why was it still active during the weekend audit?",
        top_k=5,
    )
    assert res_badge.has_sufficient_evidence is True
    returned_files = {item.filename for item in res_badge.results}
    assert {"email_record.txt", "police_report.txt", "activity_log.txt"}.issubset(
        returned_files
    )

    res_timeline = retriever.search(
        "Trace the full sequence from when the tamper alert fired to when Inspector Menon inspected Locker 4.",
        top_k=5,
    )
    assert res_timeline.has_sufficient_evidence is True
    timeline_files = {item.filename for item in res_timeline.results}
    assert {"police_report.txt", "activity_log.txt"}.issubset(timeline_files)


@pytest.mark.parametrize(
    "unanswerable_question",
    [
        "What was the vehicle registration number of the car used near Northbridge Precision Labs?",
        "What is Rohan Kulkarni's residential home address?",
        "What is the estimated monetary value or replacement cost of Module MOD-X9?",
        "What is the hardware serial number and manufacturer of Camera CAM-03?",
        "What were the weather conditions and outdoor temperature on the night of 12 December 2026?",
        "What was the airplane flight tail number?",
    ],
)
def test_unanswerable_questions_return_insufficient_evidence(
    unanswerable_question: str,
) -> None:
    retriever = _build_demo_retriever()
    result = retriever.search(unanswerable_question, top_k=5)

    assert result.has_sufficient_evidence is False
    assert result.status == "insufficient_evidence"
    assert result.results == []
    assert "Insufficient evidence" in result.message


def test_weak_matches_blocked_under_strict_threshold() -> None:
    retriever = _build_demo_retriever()
    result = retriever.search(
        "What date did the incident happen?",
        top_k=5,
        min_score=0.90,
        min_top_score=0.90,
    )

    assert result.has_sufficient_evidence is False
    assert result.status == "insufficient_evidence"
    assert result.results == []
    assert len(result.weak_matches) > 0
    assert all(w.is_relevant is False for w in result.weak_matches)


def test_empty_index_and_invalid_queries() -> None:
    empty_retriever = EvidenceRetriever()

    res_empty = empty_retriever.search("Who entered Prototype Bay 3B?")
    assert res_empty.has_sufficient_evidence is False
    assert res_empty.status == "empty_index"
    assert res_empty.results == []

    demo_retriever = _build_demo_retriever()
    for bad_query in ["", "   ", "the and of"]:
        res_bad = demo_retriever.search(bad_query)
        assert res_bad.has_sufficient_evidence is False
        assert res_bad.results == []


def test_index_rebuild_on_add_and_remove_document() -> None:
    pdf = pymupdf.open()
    p1 = pdf.new_page()
    p1.insert_text((72, 72), "Page one notes on harbor gate security.")
    p2 = pdf.new_page()
    p2.insert_text((72, 72), "Page two mentions blue maintenance forklift unit FK-88.")
    pdf_doc = process_bytes(pdf.tobytes(), "Gate_Inspection.pdf")
    pdf.close()

    retriever = _build_demo_retriever()
    assert retriever.chunk_count == 5

    pdf_chunks = chunk_document(pdf_doc)
    new_count = retriever.add_chunks(pdf_chunks)
    assert new_count == 7
    assert "Gate_Inspection.pdf" in retriever.indexed_filenames

    hit = retriever.search("blue maintenance forklift unit FK-88")
    assert hit.has_sufficient_evidence is True
    assert hit.results[0].filename == "Gate_Inspection.pdf"
    assert hit.results[0].page_number == 2

    after_remove = retriever.remove_document("Gate_Inspection.pdf")
    assert after_remove == 5
    assert "Gate_Inspection.pdf" not in retriever.indexed_filenames

    post_remove_hit = retriever.search("blue maintenance forklift unit FK-88")
    assert post_remove_hit.has_sufficient_evidence is False
    assert post_remove_hit.results == []
