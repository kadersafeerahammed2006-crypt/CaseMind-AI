# CaseMind AI — System Architecture (`FOR06`)

## 1. End-to-End Request & Data Flow

CaseMind AI separates **presentation (`pages/`, `app.py`)**, **case metadata persistence (`modules/database.py`, `modules/case_manager.py`)**, **document ingestion (`modules/document_processor.py`, `modules/text_chunker.py`)**, and **evidence-grounded Q&A (`modules/evidence_retriever.py`, `modules/ai_engine.py`, `modules/citation_manager.py`)**:

```text
User → Streamlit UI → Case Manager → SQLite Database
     → Document Processor → Text Chunker → Evidence Retriever
     → AI Engine → Citation Manager → Assistant & Evidence Viewer
```

## 2. Mermaid Architecture Diagram

```mermaid
flowchart LR
    U[Investigator / User] --> UI[Streamlit UI<br/>app.py & pages/*]
    UI --> UH[UI Helpers & Case Cache<br/>modules/ui_helpers.py]

    UH --> CM[Case Manager<br/>modules/case_manager.py]
    CM --> DB[(SQLite Database<br/>modules/database.py<br/>cases & documents metadata)]

    UH --> DISK[(Case Upload Storage<br/>data/uploads/case_id/)]
    DISK --> DP[Document Processor<br/>modules/document_processor.py<br/>PDF / DOCX / TXT]
    DP --> TC[Text Chunker<br/>modules/text_chunker.py<br/>500w chunks, 75w overlap]
    TC --> ER[Evidence Retriever<br/>modules/evidence_retriever.py<br/>TF-IDF + Cosine + Coverage Gate]

    ER -->|Sufficient Evidence| AI[AI Engine<br/>modules/ai_engine.py<br/>Gemini API or Local Fallback]
    ER -->|Insufficient Evidence| ABS[Strict Abstention<br/>Insufficient evidence found]

    AI --> CIT[Citation Manager<br/>modules/citation_manager.py<br/>Verbatim Excerpt & Page Verifier]
    CIT --> EV[Assistant & Evidence Viewer<br/>pages/assistant.py & evidence_viewer.py]
    ABS --> EV
```

## 3. Module Responsibilities

| Module | Primary Responsibility | Key Inputs / Outputs |
| :--- | :--- | :--- |
| **`app.py`** | Application entrypoint, `st.navigation`, global dark-navy CSS, sidebar active-case summary | Routes to 6 modular pages |
| **`modules/ui_helpers.py`** | Bridges Streamlit UI with backend modules; manages `data/uploads/case_<id>/`, flash alerts, and case-scoped index caching | Prevents file overwrites & cross-case cache leaks |
| **`modules/database.py`** | SQLite connection manager with `PRAGMA foreign_keys = ON`, parameterized queries, and path-safe errors | Manages `cases` and `documents` tables |
| **`modules/case_manager.py`** | Validated CRUD operations for cases (`Open`, `In Progress`, `Closed`) and document metadata | Returns `CaseRecord` & `DocumentRecord` |
| **`modules/document_processor.py`** | Validates file extension/size and extracts text (`PyMuPDF`, `python-docx`, UTF/CP1252 TXT) | Returns `ProcessedDocument` with `page_number` (`1..N` for PDF, `None` for DOCX/TXT) |
| **`modules/text_chunker.py`** | Splits extracted sections into ~500-word overlapping passages (`75`-word overlap) without losing metadata | Returns deduplicated `list[TextChunk]` |
| **`modules/evidence_retriever.py`** | Builds case-scoped TF-IDF index and ranks chunks via cosine similarity + query-term coverage | Returns `RetrievalResult` (`sufficient` vs. `insufficient_evidence`) |
| **`modules/citation_manager.py`** | Extracts verbatim substrings from retrieved chunks, blocks duplicates, and verifies chunk/page authenticity | Returns `list[Citation]` |
| **`modules/ai_engine.py`** | Sends only retrieved chunks to Gemini (`google-genai`), enforces accusation/fabrication guards, and runs local extractive fallback if API is unavailable | Returns `AnswerResponse` |
| **`pages/*.py`** | Six focused Streamlit views: `dashboard`, `cases`, `documents`, `assistant`, `evidence_viewer`, `analytics` | Presentation & user interaction only |
