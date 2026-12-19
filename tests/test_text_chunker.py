"""Unit tests for modules.text_chunker."""

from pathlib import Path
import sys

import pymupdf
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.document_processor import ProcessedDocument, process_bytes, process_file
from modules.text_chunker import (
    DEFAULT_CHUNK_SIZE_WORDS,
    DEFAULT_OVERLAP_WORDS,
    chunk_document,
    chunk_documents,
)


def _make_long_text(word_count: int) -> str:
    return " ".join(f"token{i}" for i in range(word_count))


def test_long_text_splits_into_multiple_chunks_with_overlap() -> None:
    # 1100 words with chunk_size=500, overlap=75 -> step 425:
    # Chunk 0: 0..500, Chunk 1: 425..925, Chunk 2: 850..1100
    long_text = _make_long_text(1100)
    doc = process_bytes(long_text.encode("utf-8"), "long_report.txt")

    chunks = chunk_document(
        doc,
        chunk_size=DEFAULT_CHUNK_SIZE_WORDS,
        overlap=DEFAULT_OVERLAP_WORDS,
    )

    assert len(chunks) == 3
    assert chunks[0].word_count == 500
    assert chunks[1].word_count == 500
    assert chunks[2].word_count == 250

    words_0 = chunks[0].text.split()
    words_1 = chunks[1].text.split()
    words_2 = chunks[2].text.split()

    assert words_0[-75:] == words_1[:75]
    assert words_1[-75:] == words_2[:75]
    assert all(ch.filename == "long_report.txt" for ch in chunks)
    assert all(ch.page_number is None for ch in chunks)


def test_short_text_stays_in_single_chunk() -> None:
    short_text = "Incident occurred on 12 December 2026 inside Prototype Bay 3B."
    doc = process_bytes(short_text.encode("utf-8"), "short_note.txt")

    chunks = chunk_document(doc)

    assert len(chunks) == 1
    assert chunks[0].text == short_text
    assert chunks[0].filename == "short_note.txt"
    assert chunks[0].file_type == "txt"
    assert chunks[0].page_number is None


def test_pdf_page_metadata_and_filenames_preserved_across_chunks() -> None:
    pdf = pymupdf.open()
    page1 = pdf.new_page()
    page1.insert_textbox(
        pymupdf.Rect(50, 50, 550, 800),
        " ".join(f"p1word{i}" for i in range(600)),
        fontsize=9,
    )
    page2 = pdf.new_page()
    page2.insert_textbox(
        pymupdf.Rect(50, 50, 550, 800),
        "Page two single summary sentence about Badge NB-4082.",
        fontsize=11,
    )
    pdf_bytes = pdf.tobytes()
    pdf.close()

    doc = process_bytes(pdf_bytes, "MultiPage_Report.pdf")
    chunks = chunk_document(doc, chunk_size=500, overlap=75)

    assert len(chunks) == 3
    p1_chunks = [c for c in chunks if c.page_number == 1]
    p2_chunks = [c for c in chunks if c.page_number == 2]

    assert len(p1_chunks) == 2
    assert len(p2_chunks) == 1
    assert all(c.filename == "MultiPage_Report.pdf" for c in chunks)
    assert all(c.file_type == "pdf" for c in chunks)
    assert len({c.chunk_id for c in chunks}) == 3


def test_chunk_documents_handles_demo_case_and_skips_invalid_docs() -> None:
    demo_dir = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"
    docs = [process_file(p) for p in sorted(demo_dir.glob("*.txt"))]
    invalid_doc = ProcessedDocument(
        filename="empty.txt",
        file_type="txt",
        status="error",
        error_message="Empty file",
    )

    chunks = chunk_documents([*docs, invalid_doc])

    assert len(chunks) == 5
    assert {c.filename for c in chunks} == {
        "activity_log.txt",
        "email_record.txt",
        "investigation_notes.txt",
        "police_report.txt",
        "witness_statement.txt",
    }
    assert all(c.text.strip() for c in chunks)


def test_invalid_chunk_parameters_raise_value_error() -> None:
    doc = process_bytes(b"Sample text", "sample.txt")
    with pytest.raises(ValueError):
        chunk_document(doc, chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        chunk_document(doc, chunk_size=100, overlap=100)
    with pytest.raises(ValueError):
        chunk_document(doc, chunk_size=100, overlap=-5)
