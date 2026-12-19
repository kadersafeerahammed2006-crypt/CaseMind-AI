# CaseMind AI

**Evidence-Grounded Forensic Document Investigation Assistant**

> **DECODEP HACKDAY 2.0** | **Official Domain:** ForensicTech | **Official Challenge ID:** `FOR06` — *ForensicQuery: Ask Questions Across Evidence*

CaseMind AI helps investigators upload multi-format case files (`PDF`, `DOCX`, `TXT`), search across all documents in a case, and ask natural-language questions that return answers grounded strictly in retrieved evidence with source filenames, PDF page numbers, and verbatim excerpts—or explicitly abstain when evidence is insufficient.

> **Responsible Data Notice:** This prototype uses **100% synthetic and fictional** investigation data (`Demo Case 001`). Never upload real confidential evidence, passwords, OTPs, PINs, or personal sensitive records.

---

## 1. Problem Statement

During investigations, analysts receive scattered reports, witness statements, email threads, electronic access logs, and working notes across multiple document formats.
- Manually reading and cross-referencing dozens of pages to locate dates, badge IDs, events, and discrepancies is slow and error-prone.
- General-purpose AI chatbots can fabricate plausible-sounding details when evidence is missing and often lack verifiable page-level source citations.

## 2. Proposed Solution

CaseMind AI provides a **case-scoped, zero-fabrication forensic Q&A workflow**:
1. Organizes files into isolated investigation cases backed by SQLite metadata (`cases` and `documents`) and per-case disk folders (`data/uploads/case_<id>/`).
2. Extracts text with page-number preservation for PDFs (`PyMuPDF`) and document-level metadata for `DOCX`/`TXT` (never inventing page numbers).
3. Chunks text into overlapping passages (`500` words, `75`-word overlap) and indexes each case independently using **TF-IDF + Cosine Similarity** (`scikit-learn`).
4. Applies a two-layer **insufficient-evidence abstention gate** plus **accusation/fabrication safeguards**: if supporting evidence is missing or weak, the system responds `"Insufficient evidence found in the uploaded documents."`
5. Synthesizes grounded answers using **Google Gemini** (`google-genai`) when configured, or automatically falls back to a deterministic **local extractive summary** (explicitly stating no LLM was used).

---

## 3. Key Features

- **Investigation Dashboard:** Live SQLite counts (total, open, in-progress, closed cases, total uploaded documents) and one-click case switching.
- **Case Management:** Create, edit, update status (`Open`, `In Progress`, `Closed`), load fictional `Demo Case 001` in one click, and safely delete cases (cleaning DB + disk uploads).
- **Validated Multi-Format Uploads:** Supports `PDF`, `DOCX`, and `TXT` (up to `25 MB`), rejecting empty, corrupted, unsupported, and duplicate files without exposing local paths.
- **AI Investigation Assistant:** Case-scoped chat with mode indicators (`Gemini API` vs. `Local Extractive Fallback`), expandable verbatim citation cards, and automatic flagging of conflicting statements as unresolved discrepancies.
- **Evidence Viewer:** Inspect latest query citations, scores, and unresolved discrepancy warnings alongside a full-text document & PDF page viewer with keyword search.
- **Case Analytics:** Real-time Plotly charts built solely from SQLite metadata (cases by status, documents by type, documents per case, recent activity).

---

## 4. Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python `3.11+` |
| **Frontend UI** | Streamlit + Custom Dark-Navy CSS + Plotly |
| **Document Parsing** | `PyMuPDF` (`pymupdf`), `python-docx` |
| **Search & Ranking** | `scikit-learn` (`TfidfVectorizer` + `cosine_similarity`) |
| **AI Generation (Optional)** | Google Gemini (`google-genai`) + Local Extractive Fallback |
| **Persistence** | Built-in `sqlite3` (metadata) + local disk storage (`data/uploads/`) |
| **Testing** | `pytest` + `streamlit.testing.v1.AppTest` |

---

## 5. System Architecture

```text
User → Streamlit UI (app.py, pages/*.py, modules/ui_helpers.py)
     → Case Manager (modules/case_manager.py) ↔ SQLite (modules/database.py)
     → Document Processor (modules/document_processor.py)
     → Text Chunker (modules/text_chunker.py)
     → Evidence Retriever (modules/evidence_retriever.py)
     → AI Engine (modules/ai_engine.py) ↔ Citation Manager (modules/citation_manager.py)
     → Assistant & Evidence Viewer UI
```

See [docs/architecture.md](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/docs/architecture.md) for the full module breakdown and Mermaid diagram.

---

## 6. Folder Structure

```text
CaseMind-AI/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── .streamlit/config.toml
├── assets/styles.css
├── data/
│   └── sample_cases/demo_case/
│       ├── police_report.txt
│       ├── witness_statement.txt
│       ├── email_record.txt
│       ├── activity_log.txt
│       └── investigation_notes.txt
├── modules/
│   ├── __init__.py
│   ├── database.py
│   ├── case_manager.py
│   ├── document_processor.py
│   ├── text_chunker.py
│   ├── evidence_retriever.py
│   ├── citation_manager.py
│   ├── ai_engine.py
│   └── ui_helpers.py
├── pages/
│   ├── dashboard.py
│   ├── cases.py
│   ├── documents.py
│   ├── assistant.py
│   ├── evidence_viewer.py
│   └── analytics.py
├── tests/
│   ├── test_document_processor.py
│   ├── test_text_chunker.py
│   ├── test_retrieval.py
│   ├── test_citations.py
│   ├── test_ai_engine.py
│   ├── test_database.py
│   ├── test_case_manager.py
│   ├── test_ui_integration.py
│   └── test_e2e_qa.py
└── docs/
    ├── architecture.md
    ├── demo_case_overview.md
    ├── demo_script.md
    ├── evaluation_questions.md
    ├── database_and_case_management.md
    ├── testing_report.md
    └── CaseMind_AI_Hackathon_Presentation.pptx
```

---

## 7. Installation & Setup (Windows PowerShell)

1. **Clone the repository and enter the folder:**
   ```powershell
   git clone <your-repo-url>
   cd CaseMind-AI
   ```
2. **Create and activate a Python virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
4. **Configure environment variables (optional Gemini API):**
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` and optionally set `GEMINI_API_KEY=<your-key>`. Leave `GEMINI_API_KEY=` blank to run completely offline using the built-in local extractive fallback.

---

## 8. Launching the Application

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
*(Or with `.venv` activated: `streamlit run app.py`)*

---

## 9. Running Tests

Run the full automated `pytest` suite (all tests use isolated temporary databases and upload folders):

```powershell
.\.venv\Scripts\pytest.exe -v tests/
```

See [docs/testing_report.md](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/docs/testing_report.md) for verified test results (`66 passed`).

---

## 10. Sample Demo Workflow (`Demo Case 001`)

1. Launch the app and open **Cases** → click **Load Fictional Demo Case 001**.
2. Open **Documents** to inspect the 5 copied fictional files (`police_report.txt`, `witness_statement.txt`, `email_record.txt`, `activity_log.txt`, `investigation_notes.txt`).
3. Open **AI Investigation Assistant** and ask:
   - *Supported:* `"What item was confirmed missing from Locker 4?"` → returns `Module MOD-X9 (Asset Tag: ASSET-7714)` citing `police_report.txt`.
   - *Unanswerable:* `"What was the vehicle registration number?"` → returns `"Insufficient evidence found in the uploaded documents."`
   - *Conflicting Statements:* `"How does Priya Deshmukh's account of the East Corridor lighting compare with the other records?"` → flags an **Unresolved Discrepancy** without asserting either claim as proven fact.
4. Open **Evidence Viewer** to verify exact verbatim excerpts against the full extracted document text.

Full 5-minute presenter script: [docs/demo_script.md](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/docs/demo_script.md).

---

## 11. Known Limitations & Future Improvements

**Known Limitations:**
- No OCR for scanned/image-only PDFs (returns a clear extraction error rather than indexing blank pages).
- Offline retrieval uses lexical TF-IDF + cosine similarity (`ngram_range=(1, 2)`), so synonym-only queries with low term overlap may abstain unless phrased with document terms or paired with future semantic embeddings.
- Chat transcripts are stored in browser `st.session_state` (case and document metadata persist across restarts in SQLite).

**Future Improvements:**
- Optional OCR (`pytesseract`) for scanned exhibits.
- Hybrid dense vector + BM25/TF-IDF retrieval for stronger synonym recall.
- Persistent Q&A audit logs and exportable PDF/CSV investigation briefs.

---

## 12. Team Contributions (`DECODEP HACKDAY 2.0 — FOR06`)

- **Team Member 1 — Project Lead & Application Developer:** *[Placeholder: Insert Name / Role Details]*
- **Team Member 2 — Document Processing & Retrieval Developer:** *[Placeholder: Insert Name / Role Details]*
