"""Text chunking module for CaseMind AI.

Splits validated ProcessedDocument sections into overlapping word-bounded chunks
while preserving source filename, file type, page number, and section metadata.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Iterable

from modules.document_processor import ExtractedSection, ProcessedDocument

DEFAULT_CHUNK_SIZE_WORDS = 500
DEFAULT_OVERLAP_WORDS = 75
_TOKEN_RE = re.compile(r"\S+")


@dataclass
class TextChunk:
    """Single searchable text chunk with full source traceability."""

    chunk_id: str
    filename: str
    file_type: str
    page_number: int | None
    section_index: int
    chunk_index: int
    word_count: int
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def _validate_chunk_params(chunk_size: int, overlap: int) -> None:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")
    if overlap < 0:
        raise ValueError("overlap cannot be negative.")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size.")


def _split_section_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE_WORDS,
    overlap: int = DEFAULT_OVERLAP_WORDS,
) -> list[tuple[str, int]]:
    """Split text into (chunk_text, word_count) pairs using token offsets.

    Keeping original character slices preserves line breaks and punctuation verbatim.
    """
    cleaned = text.strip()
    if not cleaned:
        return []

    tokens = list(_TOKEN_RE.finditer(cleaned))
    total_words = len(tokens)
    if total_words == 0:
        return []

    if total_words <= chunk_size:
        return [(cleaned, total_words)]

    chunks: list[tuple[str, int]] = []
    step = chunk_size - overlap
    start = 0

    while start < total_words:
        end = min(start + chunk_size, total_words)
        char_start = tokens[start].start()
        char_end = tokens[end - 1].end()
        slice_text = cleaned[char_start:char_end].strip()
        if slice_text:
            chunks.append((slice_text, end - start))
        if end >= total_words:
            break
        start += step

    return chunks


def chunk_section(
    section: ExtractedSection,
    section_index: int = 0,
    chunk_size: int = DEFAULT_CHUNK_SIZE_WORDS,
    overlap: int = DEFAULT_OVERLAP_WORDS,
) -> list[TextChunk]:
    """Split one ExtractedSection into TextChunk objects with preserved metadata."""
    _validate_chunk_params(chunk_size, overlap)

    pieces = _split_section_text(section.text, chunk_size=chunk_size, overlap=overlap)
    result: list[TextChunk] = []
    seen_texts: set[str] = set()

    for idx, (chunk_text, word_count) in enumerate(pieces):
        normalized_key = " ".join(chunk_text.split())
        if not normalized_key or normalized_key in seen_texts:
            continue
        seen_texts.add(normalized_key)

        page_tag = f"p{section.page_number}" if section.page_number is not None else "doc"
        chunk_id = f"{section.filename}::{page_tag}::s{section_index}::c{idx}"
        result.append(
            TextChunk(
                chunk_id=chunk_id,
                filename=section.filename,
                file_type=section.file_type,
                page_number=section.page_number,
                section_index=section_index,
                chunk_index=idx,
                word_count=word_count,
                text=chunk_text,
            )
        )

    return result


def chunk_document(
    processed_doc: ProcessedDocument,
    chunk_size: int = DEFAULT_CHUNK_SIZE_WORDS,
    overlap: int = DEFAULT_OVERLAP_WORDS,
) -> list[TextChunk]:
    """Split a ProcessedDocument into traceable TextChunk objects."""
    _validate_chunk_params(chunk_size, overlap)

    if not processed_doc.is_valid:
        return []

    chunks: list[TextChunk] = []
    seen_global: set[tuple[str, int | None, str]] = set()

    for sec_idx, section in enumerate(processed_doc.sections):
        sec_chunks = chunk_section(
            section,
            section_index=sec_idx,
            chunk_size=chunk_size,
            overlap=overlap,
        )
        for ch in sec_chunks:
            dedup_key = (ch.filename, ch.page_number, " ".join(ch.text.split()))
            if dedup_key in seen_global:
                continue
            seen_global.add(dedup_key)
            chunks.append(ch)

    return chunks


def chunk_documents(
    processed_docs: Iterable[ProcessedDocument],
    chunk_size: int = DEFAULT_CHUNK_SIZE_WORDS,
    overlap: int = DEFAULT_OVERLAP_WORDS,
) -> list[TextChunk]:
    """Chunk multiple ProcessedDocument objects into a combined list."""
    _validate_chunk_params(chunk_size, overlap)

    all_chunks: list[TextChunk] = []
    for doc in processed_docs:
        all_chunks.extend(chunk_document(doc, chunk_size=chunk_size, overlap=overlap))
    return all_chunks
