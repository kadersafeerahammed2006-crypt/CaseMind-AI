"""Unit tests for modules.citation_manager."""

from io import BytesIO
from pathlib import Path
import sys

import docx
import pymupdf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.citation_manager import (
    Citation,
    build_citations,
    format_citations_markdown,
    verify_citations,
)
from modules.document_processor import process_bytes, process_file
from modules.evidence_retriever import EvidenceRetriever, RetrievalResult, RetrievedChunk
from modules.text_chunker import TextChunk, chunk_document, chunk_documents


def test_citations_preserve_filenames_and_pdf_page_numbers() -> None:
    pdf = pymupdf.open()
    p1 = pdf.new_page()
    p1.insert_textbox(
        pymupdf.Rect(50, 50, 550, 800),
        "Portside Precinct initial cover page summary.",
    )
    p2 = pdf.new_page()
    p2.insert_textbox(
        pymupdf.Rect(50, 50, 550, 800),
        "Incident Date: 12 December 2026. The incident happened inside Prototype Bay 3B.",
    )
    pdf_doc = process_bytes(pdf.tobytes(), "Police_Report.pdf")
    pdf.close()

    retriever = EvidenceRetriever()
    retriever.build_index(chunk_document(pdf_doc))
    retrieval = retriever.search("What date did the incident happen?")

    citations = build_citations(retrieval)

    assert len(citations) == 1
    cit = citations[0]
    assert cit.filename == "Police_Report.pdf"
    assert cit.file_type == "pdf"
    assert cit.page_number == 2
    assert cit.page_label == "Page 2"
    assert "12 December 2026" in cit.excerpt
    assert cit.excerpt in retrieval.results[0].text
    assert verify_citations(citations, retrieval) == citations


def test_txt_and_docx_citations_never_invent_page_numbers() -> None:
    txt_doc = process_file(
        PROJECT_ROOT / "data" / "sample_cases" / "demo_case" / "witness_statement.txt"
    )

    word_doc = docx.Document()
    word_doc.add_paragraph(
        "Investigation note: Camera CAM-03 showed individual exiting Prototype Bay 3B at 22:03:55."
    )
    buf = BytesIO()
    word_doc.save(buf)
    docx_doc = process_bytes(buf.getvalue(), "Notes.docx")

    retriever = EvidenceRetriever()
    retriever.build_index(chunk_documents([txt_doc, docx_doc]))

    res_txt = retriever.search("Which room was Priya Deshmukh working in?")
    cit_txt = build_citations(res_txt)
    assert len(cit_txt) >= 1
    assert cit_txt[0].filename == "witness_statement.txt"
    assert cit_txt[0].page_number is None
    assert cit_txt[0].page_label == "N/A"

    res_docx = retriever.search("What time did Camera CAM-03 show exiting Prototype Bay 3B?")
    cit_docx = build_citations(res_docx)
    assert len(cit_docx) >= 1
    assert cit_docx[0].filename == "Notes.docx"
    assert cit_docx[0].page_number is None
    assert cit_docx[0].page_label == "N/A"


def test_duplicate_citations_are_removed_and_forged_citations_rejected() -> None:
    chunk_a = TextChunk(
        chunk_id="file.txt::doc::s0::c0",
        filename="file.txt",
        file_type="txt",
        page_number=None,
        section_index=0,
        chunk_index=0,
        word_count=9,
        text="Module MOD-X9 was reported missing from Locker 4.",
    )
    chunk_dup = TextChunk(
        chunk_id="file.txt::doc::s0::c1",
        filename="file.txt",
        file_type="txt",
        page_number=None,
        section_index=0,
        chunk_index=1,
        word_count=9,
        text="Module MOD-X9 was reported missing from Locker 4.",
    )
    retrieval = RetrievalResult(
        query="Module MOD-X9 missing",
        status="sufficient",
        has_sufficient_evidence=True,
        top_score=0.45,
        min_score=0.02,
        results=[
            RetrievedChunk(chunk_a, 0.45, 0.45, 1.0, 1, True),
            RetrievedChunk(chunk_dup, 0.45, 0.45, 1.0, 2, True),
        ],
    )

    citations = build_citations(retrieval)
    assert len(citations) == 1

    forged = Citation(
        citation_id=99,
        chunk_id="nonexistent::c0",
        filename="fabricated.txt",
        file_type="txt",
        page_number=5,
        excerpt="Invented fact not in evidence.",
        full_chunk_text="Invented fact not in evidence.",
        score=0.99,
        rank=1,
    )
    bad_excerpt = Citation(
        citation_id=2,
        chunk_id="file.txt::doc::s0::c0",
        filename="file.txt",
        file_type="txt",
        page_number=None,
        excerpt="Paraphrased text not verbatim in chunk",
        full_chunk_text=chunk_a.text,
        score=0.45,
        rank=1,
    )
    verified = verify_citations([citations[0], forged, bad_excerpt], retrieval)
    assert verified == [citations[0]]
    assert "file.txt" in format_citations_markdown(verified)


def test_insufficient_evidence_produces_no_citations() -> None:
    empty_res = RetrievalResult(
        query="What was the vehicle registration number?",
        status="insufficient_evidence",
        has_sufficient_evidence=False,
        top_score=0.05,
        min_score=0.02,
        results=[],
    )
    assert build_citations(empty_res) == []
