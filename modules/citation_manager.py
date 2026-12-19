"""Citation extraction and verification module for CaseMind AI.

Builds deduplicated, traceable citations solely from retrieved evidence chunks,
preserving original filenames, PDF page numbers (never invented for TXT/DOCX),
and verbatim supporting excerpts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Sequence

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from modules.evidence_retriever import RetrievalResult, RetrievedChunk

_WORD_RE = re.compile(r"[a-z0-9]+")
_QUESTION_WORDS = set(ENGLISH_STOP_WORDS) | {
    "did",
    "does",
    "was",
    "were",
    "what",
    "which",
    "when",
    "where",
    "who",
    "whom",
    "whose",
    "why",
    "how",
    "tell",
    "explain",
    "describe",
}


@dataclass
class Citation:
    """Single verified evidence citation pointing back to a retrieved chunk."""

    citation_id: int
    chunk_id: str
    filename: str
    file_type: str
    page_number: int | None
    excerpt: str
    full_chunk_text: str
    score: float
    rank: int

    @property
    def page_label(self) -> str:
        return f"Page {self.page_number}" if self.page_number is not None else "N/A"

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["page_label"] = self.page_label
        return payload


def _query_terms(query: str | None) -> set[str]:
    if not query:
        return set()
    return {
        tok
        for tok in _WORD_RE.findall(query.lower())
        if len(tok) >= 2 and tok not in _QUESTION_WORDS
    }


def _extract_verbatim_excerpt(
    chunk_text: str,
    query: str | None = None,
    max_chars: int = 420,
) -> str:
    """Select the most relevant verbatim substring from `chunk_text`.

    Always returns an exact substring of `chunk_text` (no paraphrasing or edits).
    """
    if not chunk_text:
        return ""

    if len(chunk_text) <= max_chars and not query:
        return chunk_text

    # Split into paragraph/log-line spans keeping exact character offsets in chunk_text.
    # Single-line log rows (containing '|') stay line-granular; prose wraps join across single '\n'.
    spans: list[tuple[int, int]] = []
    for block_match in re.finditer(r"(?:[^\n]|\n(?!\s*\n))+", chunk_text):
        b_start, b_end = block_match.span()
        block_str = chunk_text[b_start:b_end]

        if "|" in block_str or len(block_str) <= max_chars and block_str.count("\n") <= 1:
            if len(block_str) <= max_chars:
                spans.append((b_start, b_end))
                continue

        if "|" in block_str:
            for lm in re.finditer(r"[^\n]+", block_str):
                spans.append((b_start + lm.start(), b_start + lm.end()))
            continue

        # Split prose block on sentence boundaries while keeping exact spans in chunk_text
        cursor = 0
        for sent_end in re.finditer(r"(?<=[.!?])\s+", block_str):
            end_pos = sent_end.start()
            if end_pos > cursor:
                spans.append((b_start + cursor, b_start + end_pos))
            cursor = sent_end.end()
        if cursor < len(block_str):
            spans.append((b_start + cursor, b_end))

    if not spans:
        return chunk_text[:max_chars]

    q_terms = _query_terms(query)
    if not q_terms:
        first_start, first_end = spans[0]
        candidate = chunk_text[first_start:first_end].strip()
        return candidate[:max_chars] if len(candidate) > max_chars else candidate

    best_idx = 0
    best_overlap = -1
    for idx, (s_start, s_end) in enumerate(spans):
        seg = chunk_text[s_start:s_end]
        seg_terms = {tok for tok in _WORD_RE.findall(seg.lower()) if len(tok) >= 2}
        overlap = len(q_terms & seg_terms)
        if overlap > best_overlap:
            best_overlap = overlap
            best_idx = idx

    # Expand to include an adjacent line if it fits comfortably and keeps verbatim continuity
    win_start, win_end = spans[best_idx]
    if best_idx + 1 < len(spans):
        next_start, next_end = spans[best_idx + 1]
        if (next_end - win_start) <= max_chars:
            win_end = next_end

    raw_slice = chunk_text[win_start:win_end].strip()
    if len(raw_slice) > max_chars:
        raw_slice = raw_slice[:max_chars].rstrip()

    # Guarantee verbatim containment in chunk_text
    if raw_slice not in chunk_text:
        return chunk_text[:max_chars].strip()
    return raw_slice


def build_citations(
    retrieval_result: RetrievalResult,
    query: str | None = None,
    max_citations: int = 5,
    max_excerpt_chars: int = 420,
) -> list[Citation]:
    """Create deduplicated Citation objects from a RetrievalResult.

    Returns an empty list when evidence is insufficient.
    """
    if not retrieval_result.has_sufficient_evidence or not retrieval_result.results:
        return []

    citations: list[Citation] = []
    seen_chunk_ids: set[str] = set()
    seen_content_keys: set[tuple[str, int | None, str]] = set()
    effective_query = query if query is not None else retrieval_result.query

    for retrieved in retrieval_result.results:
        if len(citations) >= max_citations:
            break

        chunk = retrieved.chunk
        if chunk.chunk_id in seen_chunk_ids:
            continue

        # Never invent page numbers for TXT or DOCX
        safe_page = chunk.page_number if chunk.file_type == "pdf" else None
        excerpt = _extract_verbatim_excerpt(
            chunk.text,
            query=effective_query,
            max_chars=max_excerpt_chars,
        )
        if not excerpt:
            continue

        dedup_key = (chunk.filename, safe_page, " ".join(excerpt.split()))
        if dedup_key in seen_content_keys:
            continue

        seen_chunk_ids.add(chunk.chunk_id)
        seen_content_keys.add(dedup_key)

        citations.append(
            Citation(
                citation_id=len(citations) + 1,
                chunk_id=chunk.chunk_id,
                filename=chunk.filename,
                file_type=chunk.file_type,
                page_number=safe_page,
                excerpt=excerpt,
                full_chunk_text=chunk.text,
                score=retrieved.score,
                rank=retrieved.rank,
            )
        )

    return citations


def verify_citations(
    citations: Sequence[Citation],
    retrieval_result: RetrievalResult,
) -> list[Citation]:
    """Verify that every citation refers strictly to an actually retrieved chunk and verbatim text."""
    by_chunk_id: dict[str, RetrievedChunk] = {
        r.chunk.chunk_id: r for r in retrieval_result.results
    }
    verified: list[Citation] = []

    for cit in citations:
        source = by_chunk_id.get(cit.chunk_id)
        if source is None:
            continue
        if cit.filename != source.filename:
            continue
        expected_page = source.page_number if source.file_type == "pdf" else None
        if cit.page_number != expected_page:
            continue
        if not cit.excerpt or cit.excerpt not in source.text:
            continue
        verified.append(cit)

    return verified


def format_citations_markdown(citations: Sequence[Citation]) -> str:
    """Format verified citations into readable Markdown."""
    if not citations:
        return "No supporting citations."

    lines: list[str] = []
    for cit in citations:
        loc = f"Page {cit.page_number}" if cit.page_number is not None else "Document-level"
        lines.append(
            f"- **[{cit.citation_id}] {cit.filename}** ({loc}, relevance={cit.score:.3f})\n"
            f"  > {cit.excerpt}"
        )
    return "\n".join(lines)
