"""Document processing module for CaseMind AI.

Extracts text and source metadata from uploaded PDF, DOCX, and TXT files
while safely handling empty, oversized, unsupported, or corrupted inputs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Iterable

import docx
import pymupdf

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}
DEFAULT_MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


@dataclass
class ExtractedSection:
    """Single extracted unit of text with source traceability metadata."""

    filename: str
    file_type: str
    page_number: int | None
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ProcessedDocument:
    """Normalized result returned after validating and extracting a document."""

    filename: str
    file_type: str
    status: str  # "success" | "error"
    sections: list[ExtractedSection] = field(default_factory=list)
    full_text: str = ""
    page_count: int | None = None
    char_count: int = 0
    file_size_bytes: int = 0
    warnings: list[str] = field(default_factory=list)
    error_message: str | None = None

    @property
    def is_valid(self) -> bool:
        return self.status == "success" and len(self.sections) > 0

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["is_valid"] = self.is_valid
        return payload


def _normalize_text(text: str) -> str:
    """Normalize line endings and strip leading/trailing whitespace."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.strip()


def validate_file_metadata(
    filename: str,
    file_size_bytes: int,
    max_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
) -> tuple[bool, str, str | None]:
    """Validate filename extension and file size.

    Returns:
        (is_valid, file_type, error_message)
    """
    clean_name = Path(filename).name.strip()
    if not clean_name:
        return False, "", "Filename cannot be empty."

    suffix = Path(clean_name).suffix.lower()
    file_type = suffix.lstrip(".")

    if suffix not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        return (
            False,
            file_type,
            f"Unsupported file format '{suffix or 'none'}'. Supported formats: {allowed}.",
        )

    if file_size_bytes <= 0:
        return False, file_type, f"File '{clean_name}' is empty (0 bytes)."

    if file_size_bytes > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        return (
            False,
            file_type,
            f"File '{clean_name}' exceeds maximum allowed size of {max_mb:.1f} MB.",
        )

    return True, file_type, None


def _error_result(
    filename: str,
    file_type: str,
    file_size_bytes: int,
    error_message: str,
    page_count: int | None = None,
) -> ProcessedDocument:
    return ProcessedDocument(
        filename=filename,
        file_type=file_type,
        status="error",
        sections=[],
        full_text="",
        page_count=page_count,
        char_count=0,
        file_size_bytes=file_size_bytes,
        warnings=[],
        error_message=error_message,
    )


def _extract_pdf(data: bytes, filename: str, file_size_bytes: int) -> ProcessedDocument:
    """Extract per-page text from a PDF using PyMuPDF, preserving 1-based page numbers."""
    sections: list[ExtractedSection] = []
    warnings: list[str] = []

    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                return _error_result(
                    filename,
                    "pdf",
                    file_size_bytes,
                    f"PDF '{filename}' is password-protected or encrypted.",
                )

            total_pages = len(doc)
            if total_pages == 0:
                return _error_result(
                    filename,
                    "pdf",
                    file_size_bytes,
                    f"PDF '{filename}' contains 0 pages.",
                    page_count=0,
                )

            for page_index in range(total_pages):
                page_number = page_index + 1
                page = doc.load_page(page_index)
                raw_text = page.get_text("text") or ""
                cleaned = _normalize_text(raw_text)

                if not cleaned:
                    warnings.append(f"Page {page_number} contains no extractable text.")
                    continue

                sections.append(
                    ExtractedSection(
                        filename=filename,
                        file_type="pdf",
                        page_number=page_number,
                        text=cleaned,
                    )
                )

            if not sections:
                return _error_result(
                    filename,
                    "pdf",
                    file_size_bytes,
                    f"No extractable text found in PDF '{filename}' (file may be blank or scanned/image-only).",
                    page_count=total_pages,
                )

            full_text = "\n\n".join(
                f"[Page {sec.page_number}]\n{sec.text}" for sec in sections
            )
            return ProcessedDocument(
                filename=filename,
                file_type="pdf",
                status="success",
                sections=sections,
                full_text=full_text,
                page_count=total_pages,
                char_count=sum(len(sec.text) for sec in sections),
                file_size_bytes=file_size_bytes,
                warnings=warnings,
                error_message=None,
            )
    except Exception as exc:
        return _error_result(
            filename,
            "pdf",
            file_size_bytes,
            f"Failed to read PDF '{filename}': {exc}",
        )


def _extract_docx(data: bytes, filename: str, file_size_bytes: int) -> ProcessedDocument:
    """Extract document-level text from a DOCX file without inventing page numbers."""
    try:
        document = docx.Document(BytesIO(data))
        parts: list[str] = []

        for paragraph in document.paragraphs:
            text = _normalize_text(paragraph.text)
            if text:
                parts.append(text)

        for table in document.tables:
            for row in table.rows:
                seen_cells = set()
                row_values: list[str] = []
                for cell in row.cells:
                    cell_id = id(cell._tc)
                    if cell_id in seen_cells:
                        continue
                    seen_cells.add(cell_id)
                    cell_text = _normalize_text(cell.text)
                    if cell_text:
                        row_values.append(cell_text)
                if row_values:
                    parts.append(" | ".join(row_values))

        combined = _normalize_text("\n".join(parts))
        if not combined:
            return _error_result(
                filename,
                "docx",
                file_size_bytes,
                f"DOCX '{filename}' contains no extractable text.",
            )

        section = ExtractedSection(
            filename=filename,
            file_type="docx",
            page_number=None,
            text=combined,
        )
        return ProcessedDocument(
            filename=filename,
            file_type="docx",
            status="success",
            sections=[section],
            full_text=combined,
            page_count=None,
            char_count=len(combined),
            file_size_bytes=file_size_bytes,
            warnings=[],
            error_message=None,
        )
    except Exception as exc:
        return _error_result(
            filename,
            "docx",
            file_size_bytes,
            f"Failed to read DOCX '{filename}': {exc}",
        )


def _decode_text_bytes(data: bytes) -> tuple[str | None, list[str]]:
    """Decode text bytes trying UTF encodings first, then common single-byte fallbacks."""
    warnings: list[str] = []

    has_utf16_bom = data.startswith((b"\xff\xfe", b"\xfe\xff"))
    if not has_utf16_bom and b"\x00" in data:
        return None, ["Binary null bytes detected in text file."]

    encodings: Iterable[str] = (
        ("utf-16", "utf-8-sig", "utf-8")
        if has_utf16_bom
        else ("utf-8-sig", "utf-8", "cp1252", "latin-1")
    )

    for encoding in encodings:
        try:
            decoded = data.decode(encoding)
            if encoding in ("cp1252", "latin-1"):
                warnings.append(f"Decoded using fallback encoding '{encoding}'.")
            return decoded, warnings
        except UnicodeDecodeError:
            continue

    return None, ["Unable to decode text file using supported encodings."]


def _extract_txt(data: bytes, filename: str, file_size_bytes: int) -> ProcessedDocument:
    """Extract document-level text from a TXT file without inventing page numbers."""
    decoded, warnings = _decode_text_bytes(data)
    if decoded is None:
        return _error_result(
            filename,
            "txt",
            file_size_bytes,
            f"Failed to read TXT '{filename}': {' '.join(warnings)}",
        )

    cleaned = _normalize_text(decoded)
    if not cleaned:
        return _error_result(
            filename,
            "txt",
            file_size_bytes,
            f"TXT '{filename}' contains only whitespace or no readable text.",
        )

    section = ExtractedSection(
        filename=filename,
        file_type="txt",
        page_number=None,
        text=cleaned,
    )
    return ProcessedDocument(
        filename=filename,
        file_type="txt",
        status="success",
        sections=[section],
        full_text=cleaned,
        page_count=None,
        char_count=len(cleaned),
        file_size_bytes=file_size_bytes,
        warnings=warnings,
        error_message=None,
    )


def process_bytes(
    data: bytes,
    filename: str,
    max_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
) -> ProcessedDocument:
    """Validate and extract text + source metadata from an in-memory file payload."""
    clean_name = Path(filename).name.strip() or filename
    file_size_bytes = len(data) if data is not None else 0

    is_valid, file_type, err = validate_file_metadata(
        clean_name, file_size_bytes, max_size_bytes=max_size_bytes
    )
    if not is_valid:
        return _error_result(
            clean_name,
            file_type,
            file_size_bytes,
            err or "Invalid file.",
        )

    if file_type == "pdf":
        return _extract_pdf(data, clean_name, file_size_bytes)
    if file_type == "docx":
        return _extract_docx(data, clean_name, file_size_bytes)
    if file_type == "txt":
        return _extract_txt(data, clean_name, file_size_bytes)

    return _error_result(
        clean_name,
        file_type,
        file_size_bytes,
        f"Unsupported file type '{file_type}'.",
    )


def process_file(
    file_path: str | Path,
    max_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES,
) -> ProcessedDocument:
    """Validate and extract text + source metadata from a file on disk."""
    path = Path(file_path)
    filename = path.name

    if not path.exists() or not path.is_file():
        return _error_result(
            filename,
            path.suffix.lower().lstrip("."),
            0,
            f"File '{filename}' does not exist or is not a regular file.",
        )

    try:
        file_size = path.stat().st_size
        is_valid, file_type, err = validate_file_metadata(
            filename, file_size, max_size_bytes=max_size_bytes
        )
        if not is_valid:
            return _error_result(filename, file_type, file_size, err or "Invalid file.")

        data = path.read_bytes()
    except OSError as exc:
        return _error_result(
            filename,
            path.suffix.lower().lstrip("."),
            0,
            f"Unable to read file '{filename}': {exc}",
        )

    return process_bytes(data, filename, max_size_bytes=max_size_bytes)
