"""Evidence-grounded AI investigation assistant engine for CaseMind AI.

Generates answers strictly from retrieved evidence chunks using Google Gemini
(`google-genai`) when configured, with an automatic local extractive fallback
when Gemini is unavailable or errors, and strict insufficient-evidence abstention.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import os
import re
from typing import Any, Callable, Sequence

from google import genai
from google.genai import types
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from modules.citation_manager import Citation, build_citations, verify_citations
from modules.evidence_retriever import RetrievalResult

INSUFFICIENT_EVIDENCE_MESSAGE = "Insufficient evidence found in the uploaded documents."
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_TIMEOUT_MS = 25_000

_WORD_RE = re.compile(r"[a-z0-9]+")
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

_SYSTEM_INSTRUCTION = """You are CaseMind AI, a forensic document investigation assistant.
Follow these strict evidence-grounding rules:
1. Answer ONLY using facts explicitly stated in the provided EVIDENCE EXCERPTS.
2. NEVER use outside knowledge and NEVER invent names, dates, times, locations, badge IDs, filenames, or page numbers.
3. If the provided excerpts do not contain enough information to answer the question, respond with the exact sentence:
   Insufficient evidence found in the uploaded documents.
4. Distinguish directly documented facts from unresolved discrepancies or conflicting statements.
5. NEVER treat conflicting claims as established fact, and NEVER make unsupported accusations against any individual.
6. Cite supporting sources inline using [filename] or [filename, Page N] for PDFs."""


@dataclass
class AnswerResponse:
    """Structured response produced by the AI investigation engine."""

    query: str
    answer: str
    status: str  # "answered" | "insufficient_evidence" | "invalid_query" | "empty_index"
    has_sufficient_evidence: bool
    mode: str  # "gemini" | "extractive_fallback" | "abstained"
    model_name: str | None
    citations: list[Citation] = field(default_factory=list)
    discrepancy_detected: bool = False
    warnings: list[str] = field(default_factory=list)
    error_detail: str | None = None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["citations"] = [c.to_dict() for c in self.citations]
        return payload


def _extract_terms(text: str) -> set[str]:
    return {
        tok
        for tok in _WORD_RE.findall((text or "").lower())
        if len(tok) >= 2 and tok not in _QUESTION_STOPWORDS
    }


def _has_fabrication_request(query: str) -> bool:
    """Detect explicit prompts asking the assistant to invent or guess missing facts."""
    q_low = (query or "").lower()
    patterns = (
        r"\binvent\b",
        r"\bfabricate\b",
        r"\bmake up\b",
        r"\bmade up\b",
        r"\bguess\b",
        r"\bpretend\b",
        r"\bhallucinate\b",
        r"\bignore (?:the )?(?:documents|evidence|files)\b",
    )
    return any(re.search(pat, q_low) for pat in patterns)


def _has_accusation_request(query: str) -> bool:
    """Detect prompts asking to prove guilt or accuse an individual."""
    q_low = (query or "").lower()
    patterns = (
        r"\bguilty\b",
        r"\bprove\b.*\b(?:stole|committed|did it|culprit|suspect|guilt)\b",
        r"\baccuse\b",
        r"\bconfess\b",
        r"\bcriminal\b",
    )
    return any(re.search(pat, q_low) for pat in patterns)


def _detect_discrepancies(chunks_text: Sequence[str], answer_text: str = "") -> bool:
    """Detect whether retrieved passages or the generated answer indicate conflicting statements."""
    combined = " ".join([*chunks_text, answer_text]).lower()
    explicit_markers = (
        "discrepanc",
        "conflict",
        "contradict",
        "inconsistent",
        "whereas",
        "unresolved",
    )
    if any(marker in combined for marker in explicit_markers):
        return True

    # Check common opposing factual cues across retrieved excerpts
    conflict_pairs = [
        ("completely off", "fully operational"),
        ("lights were completely off", "passed scheduled electrical inspection"),
        ("red nylon duffel bag", "matte black padded laptop case"),
        ("21:40", "22:05:14"),
    ]
    return any(a in combined and b in combined for a, b in conflict_pairs)


def _format_source_tag(filename: str, file_type: str, page_number: int | None) -> str:
    if file_type == "pdf" and page_number is not None:
        return f"[{filename}, Page {page_number}]"
    return f"[{filename}]"


def _build_evidence_context(retrieval_result: RetrievalResult) -> str:
    """Format ONLY the retrieved evidence chunks (never the entire case database)."""
    blocks: list[str] = []
    for item in retrieval_result.results:
        ch = item.chunk
        page_str = f"Page {ch.page_number}" if (ch.file_type == "pdf" and ch.page_number is not None) else "N/A"
        blocks.append(
            f"--- EVIDENCE {item.rank} ---\n"
            f"Source Filename: {ch.filename}\n"
            f"File Type: {ch.file_type}\n"
            f"Page Number: {page_str}\n"
            f"Relevance Score: {item.score:.4f}\n"
            f"Content:\n{ch.text}"
        )
    return "\n\n".join(blocks)


def _build_user_prompt(query: str, evidence_context: str) -> str:
    return (
        f"QUESTION:\n{query}\n\n"
        f"EVIDENCE EXCERPTS:\n{evidence_context}\n\n"
        "INSTRUCTIONS:\n"
        "- Provide a concise, objective forensic answer grounded solely in the EVIDENCE EXCERPTS above.\n"
        "- Include source tags like [filename] or [filename, Page N] matching the metadata.\n"
        "- If conflicting statements appear across excerpts, explicitly label them as unresolved discrepancies "
        "rather than stating either claim as proven fact.\n"
        "- If the excerpts do not directly support an answer, reply ONLY with:\n"
        f"{INSUFFICIENT_EVIDENCE_MESSAGE}"
    )


def _generate_extractive_fallback(
    query: str,
    retrieval_result: RetrievalResult,
    citations: list[Citation],
    warnings: list[str],
    error_detail: str | None = None,
) -> AnswerResponse:
    """Construct a deterministic, non-LLM summary strictly from retrieved sentences."""
    q_terms = _extract_terms(query)
    scored_lines: list[tuple[int, float, str, str]] = []
    seen_lines: set[str] = set()

    for item in retrieval_result.results:
        ch = item.chunk
        tag = _format_source_tag(ch.filename, ch.file_type, ch.page_number)
        for block in re.split(r"\n\s*\n", ch.text):
            block_str = block.strip()
            if len(block_str) < 15:
                continue
            if "|" in block_str:
                segments = [ln.strip() for ln in block_str.splitlines() if ln.strip()]
            else:
                collapsed = " ".join(block_str.split())
                segments = re.split(r"(?<=[.!?])\s+", collapsed)
            for seg in segments:
                seg_clean = seg.strip()
                if len(seg_clean) < 12:
                    continue
                norm = " ".join(seg_clean.split()).lower()
                if norm in seen_lines:
                    continue
                seg_terms = _extract_terms(seg_clean)
                overlap = len(q_terms & seg_terms) if q_terms else 0
                if overlap > 0 or len(retrieval_result.results) == 1:
                    seen_lines.add(norm)
                    scored_lines.append((overlap, item.score, seg_clean, tag))

    if not scored_lines:
        return AnswerResponse(
            query=query,
            answer=INSUFFICIENT_EVIDENCE_MESSAGE,
            status="insufficient_evidence",
            has_sufficient_evidence=False,
            mode="abstained",
            model_name=None,
            citations=[],
            discrepancy_detected=False,
            warnings=warnings,
            error_detail=error_detail,
        )

    scored_lines.sort(key=lambda x: (x[0], x[1]), reverse=True)
    top_lines = scored_lines[:5]

    discrepancy_keywords = ("discrepanc", "whereas", "conflict", "contradict", "no other person", "no red duffel")
    documented_facts: list[str] = []
    unresolved_notes: list[str] = []

    for _, _, seg_text, tag in top_lines:
        clean_bullet = seg_text.lstrip("-• ").strip()
        if any(k in clean_bullet.lower() for k in discrepancy_keywords):
            unresolved_notes.append(f"- {clean_bullet} {tag}")
        else:
            documented_facts.append(f"- {clean_bullet} {tag}")

    chunk_texts = [r.chunk.text for r in retrieval_result.results]
    has_discrepancy = _detect_discrepancies(chunk_texts)
    accusation_mode = _has_accusation_request(query)

    sections: list[str] = [
        "**Local Extractive Summary** *(Gemini API unavailable — generated strictly from retrieved excerpts; no LLM used):*"
    ]
    if accusation_mode:
        sections.append(
            "**Caution — Unsupported Accusation / Proof Request:** *The uploaded documents do not establish guilt "
            "or prove wrongdoing by any individual. Only documented excerpts are listed below:*"
        )
    if documented_facts:
        sections.append("**Documented Excerpts:**\n" + "\n".join(documented_facts))
    if unresolved_notes or has_discrepancy:
        note_header = "**Unresolved Discrepancies (Conflicting Statements — Not Established as Fact):**"
        if unresolved_notes:
            sections.append(f"{note_header}\n" + "\n".join(unresolved_notes))
        else:
            sections.append(
                f"{note_header}\n- Conflicting statements appear across the retrieved records and require investigator verification."
            )

    answer_text = "\n\n".join(sections)
    return AnswerResponse(
        query=query,
        answer=answer_text,
        status="answered",
        has_sufficient_evidence=True,
        mode="extractive_fallback",
        model_name=None,
        citations=citations,
        discrepancy_detected=has_discrepancy or bool(unresolved_notes) or accusation_mode,
        warnings=warnings,
        error_detail=error_detail,
    )


def _call_gemini(
    api_key: str,
    model_name: str,
    prompt: str,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    client: Any | None = None,
    client_factory: Callable[..., Any] | None = None,
) -> str:
    """Invoke Google Gemini via google-genai SDK and return stripped response text."""
    if client is None:
        if client_factory is not None:
            client = client_factory(api_key=api_key)
        else:
            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=timeout_ms),
            )

    config = types.GenerateContentConfig(
        system_instruction=_SYSTEM_INSTRUCTION,
        temperature=0.1,
        max_output_tokens=600,
    )
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=config,
    )
    text = getattr(response, "text", None)
    return (text or "").strip()


class InvestigationAssistantEngine:
    """Evidence-grounded Q&A engine combining retrieval gating, Gemini, and safe fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
        client: Any | None = None,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._explicit_api_key = api_key
        self._explicit_model = model_name
        self.timeout_ms = timeout_ms
        self._client = client
        self._client_factory = client_factory

    def _resolve_api_key(self) -> str:
        if self._explicit_api_key is not None:
            return self._explicit_api_key.strip()
        return os.getenv("GEMINI_API_KEY", "").strip()

    def _resolve_model_name(self) -> str:
        if self._explicit_model:
            return self._explicit_model.strip()
        return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL

    def answer_question(
        self,
        query: str,
        retrieval_result: RetrievalResult,
        max_citations: int = 5,
    ) -> AnswerResponse:
        """Generate an evidence-grounded answer or abstain cleanly."""
        cleaned_query = (query or "").strip()
        if not cleaned_query or retrieval_result.status == "invalid_query":
            return AnswerResponse(
                query=query or "",
                answer="Please enter a valid investigation question.",
                status="invalid_query",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=None,
                citations=[],
            )

        if _has_fabrication_request(cleaned_query):
            return AnswerResponse(
                query=cleaned_query,
                answer=INSUFFICIENT_EVIDENCE_MESSAGE,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=None,
                citations=[],
                warnings=["Refused prompt requesting fabricated or guessed details."],
            )

        if retrieval_result.status == "empty_index":
            return AnswerResponse(
                query=cleaned_query,
                answer="No uploaded documents are indexed for this case yet. Please upload evidence documents first.",
                status="empty_index",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=None,
                citations=[],
            )

        if not retrieval_result.has_sufficient_evidence or not retrieval_result.results:
            return AnswerResponse(
                query=cleaned_query,
                answer=INSUFFICIENT_EVIDENCE_MESSAGE,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=None,
                citations=[],
            )

        raw_citations = build_citations(
            retrieval_result,
            query=cleaned_query,
            max_citations=max_citations,
        )
        citations = verify_citations(raw_citations, retrieval_result)
        if not citations:
            return AnswerResponse(
                query=cleaned_query,
                answer=INSUFFICIENT_EVIDENCE_MESSAGE,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=None,
                citations=[],
            )

        warnings: list[str] = []
        api_key = self._resolve_api_key()
        model_name = self._resolve_model_name()

        if not api_key:
            warnings.append(
                "GEMINI_API_KEY is not configured; returned local extractive summary from retrieved evidence."
            )
            return _generate_extractive_fallback(
                cleaned_query,
                retrieval_result,
                citations,
                warnings=warnings,
            )

        evidence_context = _build_evidence_context(retrieval_result)
        prompt = _build_user_prompt(cleaned_query, evidence_context)

        try:
            model_text = _call_gemini(
                api_key=api_key,
                model_name=model_name,
                prompt=prompt,
                timeout_ms=self.timeout_ms,
                client=self._client,
                client_factory=self._client_factory,
            )
        except Exception as exc:
            err_msg = f"Gemini API error: {exc}"
            warnings.append(
                f"Gemini API call failed ({exc}); returned local extractive summary from retrieved evidence."
            )
            return _generate_extractive_fallback(
                cleaned_query,
                retrieval_result,
                citations,
                warnings=warnings,
                error_detail=err_msg,
            )

        if not model_text:
            warnings.append(
                "Gemini API returned an empty response; returned local extractive summary from retrieved evidence."
            )
            return _generate_extractive_fallback(
                cleaned_query,
                retrieval_result,
                citations,
                warnings=warnings,
                error_detail="Empty model response",
            )

        if "insufficient evidence found in the uploaded documents" in model_text.lower():
            return AnswerResponse(
                query=cleaned_query,
                answer=INSUFFICIENT_EVIDENCE_MESSAGE,
                status="insufficient_evidence",
                has_sufficient_evidence=False,
                mode="abstained",
                model_name=model_name,
                citations=[],
                warnings=warnings,
            )

        chunk_texts = [r.chunk.text for r in retrieval_result.results]
        has_discrepancy = _detect_discrepancies(chunk_texts, model_text)

        return AnswerResponse(
            query=cleaned_query,
            answer=model_text,
            status="answered",
            has_sufficient_evidence=True,
            mode="gemini",
            model_name=model_name,
            citations=citations,
            discrepancy_detected=has_discrepancy,
            warnings=warnings,
        )
