"""Unit tests for modules.document_processor."""

from io import BytesIO
from pathlib import Path
import sys

import docx
import pymupdf
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.document_processor import (
    DEFAULT_MAX_FILE_SIZE_BYTES,
    process_bytes,
    process_file,
    validate_file_metadata,
)


def _build_fictional_pdf(pages_text: list[str]) -> bytes:
    """Create an in-memory fictional PDF with the given per-page text."""
    pdf = pymupdf.open()
    for content in pages_text:
        page = pdf.new_page()
        if content:
            page.insert_text((72, 72), content)
    pdf_bytes = pdf.tobytes()
    pdf.close()
    return pdf_bytes


def _build_fictional_docx(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    """Create an in-memory fictional DOCX document."""
    document = docx.Document()
    for para in paragraphs:
        document.add_paragraph(para)
    if table_rows:
        table = document.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = val
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_pdf_extraction_preserves_page_numbers_and_filename(tmp_path: Path) -> None:
    pdf_bytes = _build_fictional_pdf(
        [
            "Portside Precinct Synthetic Report - Page One Overview.",
            "Incident occurred on 12 December 2026 inside Prototype Bay 3B.",
            "Badge NB-4082 was recorded at 21:18:09.",
        ]
    )
    pdf_path = tmp_path / "Fictional_Police_Report.pdf"
    pdf_path.write_bytes(pdf_bytes)

    result = process_file(pdf_path)

    assert result.is_valid is True
    assert result.status == "success"
    assert result.filename == "Fictional_Police_Report.pdf"
    assert result.file_type == "pdf"
    assert result.page_count == 3
    assert [sec.page_number for sec in result.sections] == [1, 2, 3]
    assert all(sec.filename == "Fictional_Police_Report.pdf" for sec in result.sections)
    assert "12 December 2026" in result.sections[1].text
    assert "Badge NB-4082" in result.sections[2].text


def test_pdf_skips_blank_page_and_warns() -> None:
    pdf_bytes = _build_fictional_pdf(
        [
            "First page evidence note.",
            "",
            "Third page conclusion.",
        ]
    )
    result = process_bytes(pdf_bytes, "Sparse_Report.pdf")

    assert result.is_valid is True
    assert result.page_count == 3
    assert [sec.page_number for sec in result.sections] == [1, 3]
    assert any("Page 2" in w for w in result.warnings)


def test_pdf_with_only_blank_pages_returns_error() -> None:
    pdf_bytes = _build_fictional_pdf(["", ""])
    result = process_bytes(pdf_bytes, "Scanned_Blank.pdf")

    assert result.is_valid is False
    assert result.status == "error"
    assert result.page_count == 2
    assert result.error_message is not None
    assert "No extractable text" in result.error_message


def test_docx_extraction_preserves_metadata_without_page_numbers(tmp_path: Path) -> None:
    docx_bytes = _build_fictional_docx(
        paragraphs=[
            "Fictional Investigation Notes - Demo Case",
            "Witness saw a dark grey windbreaker near East Stairwell.",
        ],
        table_rows=[
            ["Timestamp", "Event"],
            ["22:05:14", "Exit recorded at EAST-STAIR-TURNSTILE"],
        ],
    )
    docx_path = tmp_path / "Investigation_Notes.docx"
    docx_path.write_bytes(docx_bytes)

    result = process_file(docx_path)

    assert result.is_valid is True
    assert result.filename == "Investigation_Notes.docx"
    assert result.file_type == "docx"
    assert result.page_count is None
    assert len(result.sections) == 1
    assert result.sections[0].page_number is None
    assert "dark grey windbreaker" in result.full_text
    assert "22:05:14 | Exit recorded at EAST-STAIR-TURNSTILE" in result.full_text


def test_txt_extraction_on_demo_case_files() -> None:
    demo_dir = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"
    expected_files = [
        "police_report.txt",
        "witness_statement.txt",
        "email_record.txt",
        "activity_log.txt",
        "investigation_notes.txt",
    ]
    for name in expected_files:
        result = process_file(demo_dir / name)
        assert result.is_valid is True, f"Failed on {name}: {result.error_message}"
        assert result.filename == name
        assert result.file_type == "txt"
        assert result.page_count is None
        assert len(result.sections) == 1
        assert result.sections[0].page_number is None
        assert result.char_count > 500


def test_txt_fallback_encoding_cp1252() -> None:
    raw = "Inspector Menon noted — quote from log".encode("cp1252")
    result = process_bytes(raw, "Legacy_Log.txt")

    assert result.is_valid is True
    assert "Inspector Menon noted" in result.full_text
    assert any("fallback encoding" in w for w in result.warnings)


def test_empty_and_whitespace_files_return_error(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_bytes(b"")
    res_empty = process_file(empty_file)
    assert res_empty.is_valid is False
    assert res_empty.status == "error"
    assert "empty" in (res_empty.error_message or "").lower()

    ws_res = process_bytes(b"   \n\t\r\n  ", "whitespace.txt")
    assert ws_res.is_valid is False
    assert ws_res.status == "error"


def test_unsupported_format_rejected() -> None:
    res = process_bytes(b"col1,col2\n1,2\n", "evidence.csv")
    assert res.is_valid is False
    assert res.status == "error"
    assert "Unsupported file format" in (res.error_message or "")


def test_corrupted_pdf_docx_and_binary_txt_errors() -> None:
    bad_pdf = process_bytes(b"NOT_A_REAL_PDF_HEADER", "corrupt.pdf")
    assert bad_pdf.is_valid is False
    assert bad_pdf.status == "error"
    assert "Failed to read PDF" in (bad_pdf.error_message or "")

    bad_docx = process_bytes(b"NOT_A_ZIP_DOCX", "corrupt.docx")
    assert bad_docx.is_valid is False
    assert bad_docx.status == "error"
    assert "Failed to read DOCX" in (bad_docx.error_message or "")

    binary_txt = process_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00IHDR", "fake.txt")
    assert binary_txt.is_valid is False
    assert binary_txt.status == "error"


def test_size_limit_and_missing_file_validation(tmp_path: Path) -> None:
    ok, _, err = validate_file_metadata("report.pdf", DEFAULT_MAX_FILE_SIZE_BYTES + 1)
    assert ok is False
    assert "exceeds maximum allowed size" in (err or "")

    missing = process_file(tmp_path / "does_not_exist.pdf")
    assert missing.is_valid is False
    assert "does not exist" in (missing.error_message or "")
