"""UI integration helpers for CaseMind AI Streamlit pages.

Connects Streamlit pages to backend modules (CaseManager, document_processor,
text_chunker, EvidenceRetriever, InvestigationAssistantEngine) while keeping
all core business logic inside `modules/`.
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import os
from pathlib import Path
import shutil
from typing import Iterable

import streamlit as st

from modules.ai_engine import AnswerResponse, InvestigationAssistantEngine
from modules.case_manager import CaseManager, CaseRecord, DocumentRecord
from modules.document_processor import ProcessedDocument, process_bytes, process_file
from modules.evidence_retriever import EvidenceRetriever, RetrievalResult
from modules.text_chunker import TextChunk, chunk_documents

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_UPLOADS_ROOT = PROJECT_ROOT / "data" / "uploads"
SAMPLE_DEMO_DIR = PROJECT_ROOT / "data" / "sample_cases" / "demo_case"


@dataclass
class CasePipelineOutput:
    """Result of indexing and querying a single case's uploaded documents."""

    case: CaseRecord
    documents: list[DocumentRecord]
    processed_docs: list[ProcessedDocument]
    chunks: list[TextChunk]
    retrieval: RetrievalResult
    answer: AnswerResponse
    missing_files: list[str]
    failed_files: list[tuple[str, str]]


def get_uploads_root() -> Path:
    """Return the root folder for persisted case uploads."""
    override = os.getenv("CASEMIND_UPLOADS_DIR", "").strip()
    return Path(override) if override else DEFAULT_UPLOADS_ROOT


def get_case_upload_dir(case_id: int, uploads_root: Path | None = None) -> Path:
    """Return the case-specific upload directory path (`case_<case_id>`)."""
    root = uploads_root if uploads_root is not None else get_uploads_root()
    return root / f"case_{case_id}"


def get_case_manager() -> CaseManager:
    """Return a CaseManager backed by the configured SQLite database."""
    db_path = os.getenv("CASEMIND_DB_PATH", "").strip() or None
    return CaseManager(db_path=db_path)


def format_file_size(num_bytes: int) -> str:
    """Format byte size into a human-readable string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def is_gemini_configured() -> bool:
    """Return True when a non-empty GEMINI_API_KEY is available."""
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def ensure_session_defaults() -> None:
    """Initialize required Streamlit session_state keys safely."""
    st.session_state.setdefault("selected_case_id", None)
    st.session_state.setdefault("chat_histories", {})
    st.session_state.setdefault("latest_qa", {})
    st.session_state.setdefault("_flash_messages", [])
    st.session_state.setdefault("_case_index_cache", {})


def push_flash(level: str, message: str) -> None:
    """Queue a UI notification message so it survives st.rerun()."""
    ensure_session_defaults()
    st.session_state["_flash_messages"].append((level, message))


def render_flash_messages() -> None:
    """Render and clear any queued flash notification messages."""
    ensure_session_defaults()
    queued = st.session_state.pop("_flash_messages", [])
    st.session_state["_flash_messages"] = []
    for level, msg in queued:
        if level == "success":
            st.success(msg)
        elif level == "warning":
            st.warning(msg)
        elif level == "error":
            st.error(msg)
        else:
            st.info(msg)


def _invalidate_case_cache(case_id: int) -> None:
    """Remove any cached processed docs / TF-IDF index for `case_id`."""
    cache = st.session_state.get("_case_index_cache", {})
    keys_to_drop = [k for k in cache if isinstance(k, tuple) and len(k) >= 1 and k[0] == case_id]
    for k in keys_to_drop:
        cache.pop(k, None)


def sync_selected_case(cases: list[CaseRecord]) -> CaseRecord | None:
    """Ensure `st.session_state['selected_case_id']` points to a valid case if any exist."""
    ensure_session_defaults()
    if not cases:
        st.session_state["selected_case_id"] = None
        return None

    by_id = {c.case_id: c for c in cases}
    current_id = st.session_state.get("selected_case_id")
    if current_id in by_id:
        return by_id[current_id]

    st.session_state["selected_case_id"] = cases[0].case_id
    return cases[0]


def render_case_selector(
    case_manager: CaseManager,
    key_prefix: str = "global",
) -> tuple[list[CaseRecord], CaseRecord | None]:
    """Render a consistent case dropdown synced with `selected_case_id`."""
    cases = case_manager.get_all_cases()
    active_case = sync_selected_case(cases)
    if not cases or active_case is None:
        return cases, None

    options = [c.case_id for c in cases]
    labels = {c.case_id: f"#{c.case_id} — {c.case_title} ({c.status})" for c in cases}
    default_idx = options.index(active_case.case_id)

    chosen_id = st.selectbox(
        "Active Investigation Case",
        options=options,
        index=default_idx,
        format_func=lambda cid: labels[cid],
        key=f"{key_prefix}_case_selector",
    )
    st.session_state["selected_case_id"] = chosen_id
    selected = next(c for c in cases if c.case_id == chosen_id)
    return cases, selected


def save_and_register_document(
    case_manager: CaseManager,
    case_id: int,
    filename: str,
    raw_bytes: bytes,
    uploads_root: Path | None = None,
) -> tuple[bool, str, ProcessedDocument | None]:
    """Validate, process, safely save to disk, and register document metadata.

    Never overwrites an existing uploaded file or creates duplicate case metadata.
    """
    clean_name = Path(filename or "").name.strip()
    if not clean_name:
        return False, "Filename cannot be empty.", None

    if not case_manager.case_exists(case_id):
        return False, f"Case ID {case_id} does not exist.", None

    existing_names = {doc.filename for doc in case_manager.get_case_documents(case_id)}
    if clean_name in existing_names:
        return (
            False,
            f"Duplicate upload blocked: '{clean_name}' already exists in this case.",
            None,
        )

    case_dir = get_case_upload_dir(case_id, uploads_root=uploads_root)
    target_path = case_dir / clean_name
    if target_path.exists():
        return (
            False,
            f"File '{clean_name}' already exists in the case upload directory and will not be overwritten.",
            None,
        )

    processed = process_bytes(raw_bytes, clean_name)
    if not processed.is_valid:
        return (
            False,
            processed.error_message or f"Failed to extract text from '{clean_name}'.",
            processed,
        )

    case_dir.mkdir(parents=True, exist_ok=True)
    try:
        with target_path.open("xb") as fh:
            fh.write(raw_bytes)
    except FileExistsError:
        return (
            False,
            f"File '{clean_name}' already exists on disk and will not be overwritten.",
            processed,
        )
    except OSError:
        return False, f"Unable to save '{clean_name}' to disk due to a storage error.", processed

    try:
        case_manager.add_document(
            case_id=case_id,
            filename=processed.filename,
            file_type=processed.file_type,
            file_size=processed.file_size_bytes,
            page_count=processed.page_count,
            processing_status="processed",
        )
    except ValueError as exc:
        target_path.unlink(missing_ok=True)
        return False, str(exc), processed
    except Exception:
        # Roll back disk file if metadata insert fails so state stays consistent
        target_path.unlink(missing_ok=True)
        return False, f"Could not save metadata for '{clean_name}'.", processed

    _invalidate_case_cache(case_id)
    return True, f"Processed and saved '{clean_name}'.", processed


def delete_document_and_file(
    case_manager: CaseManager,
    case_id: int,
    document_id: int,
    filename: str,
    uploads_root: Path | None = None,
) -> tuple[bool, str]:
    """Remove document metadata from SQLite and remove its uploaded file on disk."""
    removed = case_manager.remove_document(document_id)
    if not removed:
        return False, f"Document record '{filename}' was not found."

    _invalidate_case_cache(case_id)
    file_path = get_case_upload_dir(case_id, uploads_root=uploads_root) / Path(filename).name
    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        return True, f"Metadata removed for '{filename}', but the file could not be deleted from storage."

    return True, f"Removed '{filename}' from the case."


def delete_case_and_files(
    case_manager: CaseManager,
    case_id: int,
    uploads_root: Path | None = None,
) -> tuple[bool, str]:
    """Delete a case from SQLite (cascading document metadata) and clean its upload folder."""
    deleted = case_manager.delete_case(case_id)
    if not deleted:
        return False, f"Case #{case_id} was not found."

    _invalidate_case_cache(case_id)
    case_dir = get_case_upload_dir(case_id, uploads_root=uploads_root)
    if case_dir.exists():
        shutil.rmtree(case_dir, ignore_errors=True)

    # Clear cached session state for the deleted case
    if st.session_state.get("selected_case_id") == case_id:
        st.session_state["selected_case_id"] = None
    st.session_state.get("chat_histories", {}).pop(case_id, None)
    st.session_state.get("latest_qa", {}).pop(case_id, None)

    return True, f"Case #{case_id} and its associated files were deleted."


def import_sample_demo_case(
    case_manager: CaseManager,
    uploads_root: Path | None = None,
    sample_dir: Path | None = None,
) -> tuple[CaseRecord | None, int, list[str]]:
    """Create a fresh fictional Demo Case 001 and copy sample docs into its upload folder.

    Never modifies the original files inside `data/sample_cases/demo_case/`.
    """
    src_dir = sample_dir if sample_dir is not None else SAMPLE_DEMO_DIR
    if not src_dir.exists():
        return None, 0, ["Sample demo directory was not found."]

    sample_files = sorted(src_dir.glob("*.txt"))
    if not sample_files:
        return None, 0, ["No sample documents found in sample directory."]

    case = case_manager.create_case(
        case_title="Demo Case 001 — Northbridge Optical Module",
        description=(
            "Fictional investigation case (CASE-2026-001) regarding missing calibration "
            "unit Module MOD-X9 inside Prototype Bay 3B on 12 December 2026."
        ),
        status="In Progress",
    )

    loaded_count = 0
    errors: list[str] = []
    for file_path in sample_files:
        ok, msg, _ = save_and_register_document(
            case_manager=case_manager,
            case_id=case.case_id,
            filename=file_path.name,
            raw_bytes=file_path.read_bytes(),
            uploads_root=uploads_root,
        )
        if ok:
            loaded_count += 1
        else:
            errors.append(msg)

    return case, loaded_count, errors


def load_case_processed_documents(
    case_manager: CaseManager,
    case_id: int,
    uploads_root: Path | None = None,
) -> tuple[list[DocumentRecord], list[ProcessedDocument], list[str], list[tuple[str, str]]]:
    """Load and process all persisted documents belonging strictly to `case_id`."""
    doc_records = case_manager.get_case_documents(case_id)
    case_dir = get_case_upload_dir(case_id, uploads_root=uploads_root)
    doc_signature = tuple(
        (d.document_id, d.filename, d.file_size, d.uploaded_at) for d in doc_records
    )
    cache_key = (case_id, str(case_dir.resolve()), doc_signature)

    try:
        cache = st.session_state.setdefault("_case_index_cache", {})
    except Exception:
        cache = {}

    if cache_key in cache and not cache[cache_key]["missing_files"]:
        cached = cache[cache_key]
        return (
            doc_records,
            cached["processed_docs"],
            cached["missing_files"],
            cached["failed_files"],
        )

    processed_docs: list[ProcessedDocument] = []
    missing_files: list[str] = []
    failed_files: list[tuple[str, str]] = []

    for rec in doc_records:
        file_path = case_dir / rec.filename
        if not file_path.exists():
            missing_files.append(rec.filename)
            continue

        processed = process_file(file_path)
        if processed.is_valid:
            processed_docs.append(processed)
        else:
            failed_files.append(
                (rec.filename, processed.error_message or "Extraction failed.")
            )

    chunks = chunk_documents(processed_docs)
    retriever = EvidenceRetriever()
    retriever.build_index(chunks)
    if isinstance(cache, dict):
        cache[cache_key] = {
            "processed_docs": processed_docs,
            "missing_files": missing_files,
            "failed_files": failed_files,
            "chunks": chunks,
            "retriever": retriever,
        }

    return doc_records, processed_docs, missing_files, failed_files


def run_case_investigation_query(
    case_manager: CaseManager,
    case_id: int,
    query: str,
    uploads_root: Path | None = None,
    top_k: int = 5,
    engine: InvestigationAssistantEngine | None = None,
) -> CasePipelineOutput:
    """Execute the full Task 03–05 pipeline strictly over `case_id`'s uploaded documents."""
    case = case_manager.get_case(case_id)
    if case is None:
        raise ValueError(f"Case ID {case_id} does not exist.")

    doc_records, processed_docs, missing_files, failed_files = load_case_processed_documents(
        case_manager=case_manager,
        case_id=case_id,
        uploads_root=uploads_root,
    )

    case_dir = get_case_upload_dir(case_id, uploads_root=uploads_root)
    doc_signature = tuple(
        (d.document_id, d.filename, d.file_size, d.uploaded_at) for d in doc_records
    )
    cache_key = (case_id, str(case_dir.resolve()), doc_signature)

    cached_entry = None
    try:
        cached_entry = st.session_state.get("_case_index_cache", {}).get(cache_key)
    except Exception:
        cached_entry = None

    if cached_entry is not None:
        chunks = cached_entry["chunks"]
        retriever = cached_entry["retriever"]
    else:
        chunks = chunk_documents(processed_docs)
        retriever = EvidenceRetriever()
        retriever.build_index(chunks)

    retrieval_result = retriever.search(query, top_k=top_k)

    assistant = engine if engine is not None else InvestigationAssistantEngine()
    answer_response = assistant.answer_question(query, retrieval_result, max_citations=top_k)

    return CasePipelineOutput(
        case=case,
        documents=doc_records,
        processed_docs=processed_docs,
        chunks=chunks,
        retrieval=retrieval_result,
        answer=answer_response,
        missing_files=missing_files,
        failed_files=failed_files,
    )


def render_page_header(title: str, subtitle: str, badge_text: str = "FOR06 • ForensicQuery") -> None:
    """Render a consistent header block across all pages."""
    safe_badge = html.escape(badge_text)
    st.markdown(f'<span class="cm-badge">{safe_badge}</span>', unsafe_allow_html=True)
    st.title(title)
    st.caption(subtitle)
