"""Unit tests for modules.ai_engine using Demo Case 001 and mocked Gemini."""

from pathlib import Path
import sys
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.ai_engine import (
    INSUFFICIENT_EVIDENCE_MESSAGE,
    InvestigationAssistantEngine,
)
from modules.document_processor import process_file
from modules.evidence_retriever import EvidenceRetriever
from modules.text_chunker import chunk_documents


class _FakeModelsAPI:
    def __init__(self, response_text: str | None = None, exc: Exception | None = None) -> None:
        self.response_text = response_text
        self.exc = exc
        self.calls: list[dict] = []

    def generate_content(self, *, model: str, contents: str, config: object) -> object:
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.exc is not None:
            raise self.exc
        return SimpleNamespace(text=self.response_text)


class _FakeGeminiClient:
    def __init__(self, response_text: str | None = None, exc: Exception | None = None) -> None:
        self.models = _FakeModelsAPI(response_text=response_text, exc=exc)


def _build_demo_retriever() -> EvidenceRetriever:
    demo_dir = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"
    docs = [process_file(p) for p in sorted(demo_dir.glob("*.txt"))]
    retriever = EvidenceRetriever()
    retriever.build_index(chunk_documents(docs))
    return retriever


def test_supported_question_with_mocked_gemini_is_grounded_and_scoped() -> None:
    retriever = _build_demo_retriever()
    query = "What item was confirmed missing from Locker 4?"
    retrieval = retriever.search(query, top_k=2)

    fake_client = _FakeGeminiClient(
        response_text=(
            "One sealed optical calibration unit, Module MOD-X9 (Asset Tag: ASSET-7714), "
            "was confirmed missing from Locker 4 [police_report.txt]."
        )
    )
    engine = InvestigationAssistantEngine(
        api_key="fake-test-key",
        model_name="gemini-2.5-flash",
        client=fake_client,
    )
    res = engine.answer_question(query, retrieval)

    assert res.status == "answered"
    assert res.has_sufficient_evidence is True
    assert res.mode == "gemini"
    assert res.model_name == "gemini-2.5-flash"
    assert "MOD-X9" in res.answer
    assert len(res.citations) >= 1
    assert res.citations[0].filename == "police_report.txt"
    assert res.citations[0].page_number is None

    # Verify only retrieved chunks (top_k=2) were sent, not unrelated files like activity_log
    sent_prompt = fake_client.models.calls[0]["contents"]
    assert "police_report.txt" in sent_prompt
    assert "SOC-DISPATCH-TERMINAL" not in sent_prompt


def test_unanswerable_question_abstains_without_calling_gemini() -> None:
    retriever = _build_demo_retriever()
    query = "What was the vehicle registration number of the car used near Northbridge Precision Labs?"
    retrieval = retriever.search(query)

    fake_client = _FakeGeminiClient(response_text="Should never be called")
    engine = InvestigationAssistantEngine(api_key="fake-test-key", client=fake_client)
    res = engine.answer_question(query, retrieval)

    assert res.status == "insufficient_evidence"
    assert res.has_sufficient_evidence is False
    assert res.mode == "abstained"
    assert res.answer == INSUFFICIENT_EVIDENCE_MESSAGE
    assert res.citations == []
    assert len(fake_client.models.calls) == 0


def test_missing_api_key_uses_safe_local_fallback_without_claiming_gemini(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    retriever = _build_demo_retriever()
    query = "What item was confirmed missing from Locker 4?"
    retrieval = retriever.search(query)

    engine = InvestigationAssistantEngine(api_key="")
    res = engine.answer_question(query, retrieval)

    assert res.status == "answered"
    assert res.has_sufficient_evidence is True
    assert res.mode == "extractive_fallback"
    assert res.model_name is None
    assert "no LLM used" in res.answer
    assert "MOD-X9" in res.answer
    assert len(res.citations) >= 1
    assert any("GEMINI_API_KEY" in w for w in res.warnings)


def test_gemini_api_error_triggers_safe_fallback() -> None:
    retriever = _build_demo_retriever()
    query = "What date did the incident happen?"
    retrieval = retriever.search(query)

    failing_client = _FakeGeminiClient(exc=RuntimeError("429 Resource Exhausted / Rate limit"))
    engine = InvestigationAssistantEngine(api_key="fake-test-key", client=failing_client)
    res = engine.answer_question(query, retrieval)

    assert res.status == "answered"
    assert res.has_sufficient_evidence is True
    assert res.mode == "extractive_fallback"
    assert res.model_name is None
    assert "12 December 2026" in res.answer
    assert res.error_detail is not None and "429" in res.error_detail
    assert len(res.citations) >= 1


def test_empty_gemini_response_triggers_safe_fallback() -> None:
    retriever = _build_demo_retriever()
    query = "What time did the delayed cabinet tamper audit alert trigger on Locker 4?"
    retrieval = retriever.search(query)

    empty_client = _FakeGeminiClient(response_text="   ")
    engine = InvestigationAssistantEngine(api_key="fake-test-key", client=empty_client)
    res = engine.answer_question(query, retrieval)

    assert res.status == "answered"
    assert res.mode == "extractive_fallback"
    assert res.model_name is None
    assert "22:45:00" in res.answer
    assert res.error_detail == "Empty model response"


def test_gemini_explicit_abstention_clears_citations() -> None:
    retriever = _build_demo_retriever()
    query = "What item was confirmed missing from Locker 4?"
    retrieval = retriever.search(query)

    abstaining_client = _FakeGeminiClient(
        response_text="Insufficient evidence found in the uploaded documents."
    )
    engine = InvestigationAssistantEngine(api_key="fake-test-key", client=abstaining_client)
    res = engine.answer_question(query, retrieval)

    assert res.status == "insufficient_evidence"
    assert res.has_sufficient_evidence is False
    assert res.mode == "abstained"
    assert res.answer == INSUFFICIENT_EVIDENCE_MESSAGE
    assert res.citations == []


def test_conflicting_evidence_flagged_as_unresolved_in_fallback_and_gemini(monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    retriever = _build_demo_retriever()
    query = "How does Priya Deshmukh's account of the East Corridor lighting compare with other records?"
    retrieval = retriever.search(query, top_k=5)

    # Local fallback test on conflicting records
    fallback_engine = InvestigationAssistantEngine(api_key="")
    res_fb = fallback_engine.answer_question(query, retrieval)

    assert res_fb.status == "answered"
    assert res_fb.discrepancy_detected is True
    assert "Unresolved Discrepancies" in res_fb.answer
    assert "Not Established as Fact" in res_fb.answer

    # Mocked Gemini test on conflicting records
    gemini_client = _FakeGeminiClient(
        response_text=(
            "Documented statements conflict and remain an unresolved discrepancy: "
            "Priya Deshmukh reported the East Corridor lights were off [witness_statement.txt], "
            "whereas electrical inspection and police observations report them operational [email_record.txt, police_report.txt]."
        )
    )
    gemini_engine = InvestigationAssistantEngine(api_key="fake-test-key", client=gemini_client)
    res_gm = gemini_engine.answer_question(query, retrieval)

    assert res_gm.status == "answered"
    assert res_gm.mode == "gemini"
    assert res_gm.discrepancy_detected is True
    assert "unresolved discrepancy" in res_gm.answer.lower()
