"""Evidence retrieval engine for CaseMind AI.

Indexes text chunks from one or more documents using scikit-learn TF-IDF
and ranks evidence passages via cosine similarity combined with meaningful
query-term coverage and configurable abstention thresholds.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Sequence

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from modules.text_chunker import TextChunk

DEFAULT_TOP_K = 5
DEFAULT_MIN_RELEVANCE_SCORE = 0.02
DEFAULT_MIN_TOP_SCORE = 0.06
DEFAULT_MIN_QUERY_COVERAGE = 0.58

_QUESTION_STOPWORDS = set(ENGLISH_STOP_WORDS) | {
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
_WORD_RE = re.compile(r"[a-z0-9]+")


def _extract_meaningful_terms(text: str) -> set[str]:
    """Extract lowercase alphanumeric terms excluding stopwords and question words."""
    return {
        tok
        for tok in _WORD_RE.findall((text or "").lower())
        if len(tok) >= 2 and tok not in _QUESTION_STOPWORDS
    }


@dataclass
class RetrievedChunk:
    """Ranked search match pairing a TextChunk with its similarity metrics."""

    chunk: TextChunk
    score: float
    raw_cosine: float
    query_coverage: float
    rank: int
    is_relevant: bool

    @property
    def filename(self) -> str:
        return self.chunk.filename

    @property
    def file_type(self) -> str:
        return self.chunk.file_type

    @property
    def page_number(self) -> int | None:
        return self.chunk.page_number

    @property
    def text(self) -> str:
        return self.chunk.text

    @property
    def chunk_id(self) -> str:
        return self.chunk.chunk_id

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "score": round(self.score, 4),
            "raw_cosine": round(self.raw_cosine, 4),
            "query_coverage": round(self.query_coverage, 4),
            "is_relevant": self.is_relevant,
            "chunk": asdict(self.chunk),
        }


@dataclass
class RetrievalResult:
    """Structured retrieval outcome distinguishing sufficient vs. insufficient evidence."""

    query: str
    status: str  # "sufficient" | "insufficient_evidence" | "empty_index" | "invalid_query"
    has_sufficient_evidence: bool
    top_score: float
    min_score: float
    union_query_coverage: float = 0.0
    results: list[RetrievedChunk] = field(default_factory=list)
    weak_matches: list[RetrievedChunk] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "status": self.status,
            "has_sufficient_evidence": self.has_sufficient_evidence,
            "top_score": round(self.top_score, 4),
            "min_score": self.min_score,
            "union_query_coverage": round(self.union_query_coverage, 4),
            "results": [r.to_dict() for r in self.results],
            "weak_matches": [w.to_dict() for w in self.weak_matches],
            "message": self.message,
        }


class EvidenceRetriever:
    """Case-level TF-IDF + cosine similarity evidence search index."""

    def __init__(
        self,
        min_score: float = DEFAULT_MIN_RELEVANCE_SCORE,
        min_top_score: float = DEFAULT_MIN_TOP_SCORE,
        min_query_coverage: float = DEFAULT_MIN_QUERY_COVERAGE,
        ngram_range: tuple[int, int] = (1, 2),
    ) -> None:
        if not 0.0 <= min_score <= 1.0:
            raise ValueError("min_score must be between 0.0 and 1.0.")
        if not 0.0 <= min_top_score <= 1.0:
            raise ValueError("min_top_score must be between 0.0 and 1.0.")
        if not 0.0 <= min_query_coverage <= 1.0:
            raise ValueError("min_query_coverage must be between 0.0 and 1.0.")

        self.min_score = float(min_score)
        self.min_top_score = float(min_top_score)
        self.min_query_coverage = float(min_query_coverage)
        self.ngram_range = ngram_range
        self._chunks: list[TextChunk] = []
        self._chunk_terms: list[set[str]] = []
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    @property
    def indexed_filenames(self) -> list[str]:
        return sorted({ch.filename for ch in self._chunks})

    @property
    def chunks(self) -> list[TextChunk]:
        return list(self._chunks)

    def clear(self) -> None:
        """Reset the search index."""
        self._chunks = []
        self._chunk_terms = []
        self._vectorizer = None
        self._matrix = None

    def build_index(self, chunks: Sequence[TextChunk]) -> int:
        """Build or rebuild the TF-IDF index from a sequence of TextChunk objects."""
        deduped: list[TextChunk] = []
        seen_ids: set[str] = set()
        for ch in chunks:
            if not ch.text or not ch.text.strip():
                continue
            if ch.chunk_id in seen_ids:
                continue
            seen_ids.add(ch.chunk_id)
            deduped.append(ch)

        self._chunks = deduped
        if not self._chunks:
            self._chunk_terms = []
            self._vectorizer = None
            self._matrix = None
            return 0

        corpus = [ch.text for ch in self._chunks]
        vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=self.ngram_range,
            sublinear_tf=True,
        )
        try:
            matrix = vectorizer.fit_transform(corpus)
        except ValueError:
            self._chunk_terms = []
            self._vectorizer = None
            self._matrix = None
            return 0

        self._chunk_terms = [_extract_meaningful_terms(ch.text) for ch in self._chunks]
        self._vectorizer = vectorizer
        self._matrix = matrix
        return len(self._chunks)

    def add_chunks(self, new_chunks: Sequence[TextChunk]) -> int:
        """Add new chunks to the index and rebuild the TF-IDF matrix."""
        combined = list(self._chunks) + list(new_chunks)
        return self.build_index(combined)

    def remove_document(self, filename: str) -> int:
        """Remove all chunks belonging to `filename` and rebuild the index."""
        remaining = [ch for ch in self._chunks if ch.filename != filename]
        return self.build_index(remaining)

    def search(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        min_score: float | None = None,
        min_top_score: float | None = None,
        min_query_coverage: float | None = None,
    ) -> RetrievalResult:
        """Search indexed chunks for evidence relevant to `query`."""
        chunk_threshold = self.min_score if min_score is None else float(min_score)
        top_threshold = (
            max(self.min_top_score, chunk_threshold)
            if min_top_score is None
            else float(min_top_score)
        )
        cov_threshold = (
            self.min_query_coverage
            if min_query_coverage is None
            else float(min_query_coverage)
        )

        if not 0.0 <= chunk_threshold <= 1.0:
            raise ValueError("min_score must be between 0.0 and 1.0.")
        if top_k <= 0:
            raise ValueError("top_k must be greater than 0.")

        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return RetrievalResult(
                query=query or "",
                status="invalid_query",
                has_sufficient_evidence=False,
                top_score=0.0,
                min_score=chunk_threshold,
                message="Query cannot be empty.",
            )

        if not self._chunks or self._vectorizer is None or self._matrix is None:
            return RetrievalResult(
                query=cleaned_query,
                status="empty_index",
                has_sufficient_evidence=False,
                top_score=0.0,
                min_score=chunk_threshold,
                message="No indexed evidence documents are available for this case.",
            )

        query_vec = self._vectorizer.transform([cleaned_query])
        if query_vec.nnz == 0:
            return RetrievalResult(
                query=cleaned_query,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                top_score=0.0,
                min_score=chunk_threshold,
                message="Insufficient evidence found in the uploaded documents.",
            )

        q_terms = _extract_meaningful_terms(cleaned_query)
        similarities = cosine_similarity(query_vec, self._matrix).flatten()

        scored_candidates: list[tuple[int, float, float, float]] = []
        for idx, raw_cos in enumerate(similarities):
            raw_val = float(raw_cos)
            if raw_val <= 0.0:
                continue
            if q_terms:
                cov = len(q_terms & self._chunk_terms[idx]) / len(q_terms)
                combined_score = raw_val * (0.5 + 0.5 * cov)
            else:
                cov = 0.0
                combined_score = raw_val
            scored_candidates.append((idx, combined_score, raw_val, cov))

        scored_candidates.sort(key=lambda item: item[1], reverse=True)
        top_score = scored_candidates[0][1] if scored_candidates else 0.0

        relevant: list[RetrievedChunk] = []
        weak: list[RetrievedChunk] = []
        union_terms: set[str] = set()

        for rank_idx, (chunk_idx, score, raw_cos, cov) in enumerate(scored_candidates, start=1):
            is_rel = score >= chunk_threshold
            item = RetrievedChunk(
                chunk=self._chunks[chunk_idx],
                score=score,
                raw_cosine=raw_cos,
                query_coverage=cov,
                rank=rank_idx,
                is_relevant=is_rel,
            )
            if is_rel and len(relevant) < top_k:
                relevant.append(item)
                union_terms |= self._chunk_terms[chunk_idx]
            elif not is_rel and len(weak) < top_k:
                weak.append(item)

        union_cov = (len(q_terms & union_terms) / len(q_terms)) if q_terms else 0.0
        coverage_ok = True if len(q_terms) < 3 else (union_cov >= cov_threshold)

        if not relevant or top_score < top_threshold or not coverage_ok:
            demoted = [
                RetrievedChunk(
                    chunk=item.chunk,
                    score=item.score,
                    raw_cosine=item.raw_cosine,
                    query_coverage=item.query_coverage,
                    rank=item.rank,
                    is_relevant=False,
                )
                for item in relevant
            ]
            combined_weak = (demoted + weak)[:top_k]
            return RetrievalResult(
                query=cleaned_query,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                top_score=top_score,
                min_score=chunk_threshold,
                union_query_coverage=union_cov,
                results=[],
                weak_matches=combined_weak,
                message="Insufficient evidence found in the uploaded documents.",
            )

        return RetrievalResult(
            query=cleaned_query,
            status="sufficient",
            has_sufficient_evidence=True,
            top_score=top_score,
            min_score=chunk_threshold,
            union_query_coverage=union_cov,
            results=relevant,
            weak_matches=weak,
            message=f"Found {len(relevant)} relevant evidence passage(s).",
        )
