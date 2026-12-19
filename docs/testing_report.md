# CaseMind AI — Comprehensive Testing Report (`Tasks 01–08`)

**Project:** CaseMind AI — ForensicQuery: Ask Questions Across Evidence (`FOR06`)  
**Environment:** Windows 11, Python `3.11.9`, `pytest 9.2.0`, `streamlit 1.68.0`  
**Safety Policy:** All tests use isolated temporary SQLite databases (`tmp_path`) and temporary upload folders (`CASEMIND_DB_PATH` / `CASEMIND_UPLOADS_DIR`); original files in `data/sample_cases/demo_case/` remain untouched.

---

## 1. Automated Test Coverage Summary

Executed command:

```powershell
.\.venv\Scripts\pytest.exe -v tests/
```

**Observed Total:** **66 passed, 0 failed, 0 skipped**

| Module / Test Suite | Test Count | Verified Behaviors |
| :--- | :---: | :--- |
| `tests/test_document_processor.py` | 10 | Multi-page PDF extraction & 1-based page numbers, blank-page warnings, image-only PDF rejection, DOCX paragraphs/tables (`page_number=None`), all 5 `demo_case/*.txt` files, CP1252 fallback, empty/whitespace/corrupt/unsupported/oversized rejections |
| `tests/test_text_chunker.py` | 5 | 500-word splitting, 75-word overlap verification, short docs staying single-chunk, PDF page preservation across chunks, invalid parameter guards |
| `tests/test_retrieval.py` | 20 | Demo Case 001 single-doc Q1–Q10 accuracy, cross-document Q11 & Q15 multi-file retrieval, 6 unanswerable queries abstaining, strict threshold weak-match blocking, empty index & invalid queries, dynamic add/remove index rebuild |
| `tests/test_citations.py` | 4 | PDF filename + page preservation, TXT/DOCX never inventing page numbers, duplicate removal & forged/paraphrased citation rejection, empty citations on abstention |
| `tests/test_ai_engine.py` | 7 | Mocked Gemini grounded answers + scoped prompt verification, unanswerable abstention without calling Gemini, missing API key / rate-limit error / empty response fallback, explicit model abstention, unresolved discrepancy flagging |
| `tests/test_database.py` | 5 | Auto-initialization & schema checks, FK enforcement, status `CHECK` constraint, persistence across reconnect, path-safe error handling |
| `tests/test_case_manager.py` | 6 | Case CRUD, status transitions, invalid status/title rejection, nonexistent case safety, duplicate filename rejection, cascade delete |
| `tests/test_ui_integration.py` | 6 | Empty DB dashboard, UI case creation & restart persistence, PDF upload & duplicate block, cross-case isolation + citations + abstention + offline fallback, Assistant/Evidence Viewer/Analytics renders, safe case deletion |
| `tests/test_e2e_qa.py` | 3 | Full 19-step multi-format (`PDF` + `DOCX` + `TXT`) UI workflow, AI fabrication refusal & accusation caution guard, upload error handling without filesystem path leaks |

---

## 2. Streamlit `AppTest` Smoke Verification

- Executed `AppTest.from_file('app.py', default_timeout=15).run()` against an isolated temporary SQLite DB:
  - Output: **`SMOKE_APPTEST_OK ['Investigation Dashboard']`** (`exit code 0`, zero exceptions).

---

## 3. Key Verification Highlights

- **End-to-End Multi-Format Workflow:** Verified case creation → uploading `Scene_Report.pdf` (2 pages), `Statements_Summary.docx`, and `Turnstile_Log.txt` → querying `MOD-X9` → verifying `Page 2` verbatim excerpt → unanswerable abstention → conflicting-statement discrepancy notice → restart persistence → case deletion cleanup.
- **Cross-Case Isolation:** Verified querying Case B for facts present only in Case A strictly returns `"Insufficient evidence found in the uploaded documents."`
- **AI Abstention & Safety:** Verified unanswerable questions, fabrication requests (`"Invent..."`, `"Make up..."`, `"Ignore the documents and guess..."`), missing API keys, and mocked Gemini failures never invent facts or citations; accusation prompts (`"Prove that ... is guilty"`) trigger an explicit caution banner stating guilt is not established.
- **Citation Integrity:** Verified every returned citation matches an actually retrieved chunk (`excerpt in chunk.text`) and never fabricates page numbers for TXT/DOCX.

---

## 4. Known Limitations
- **No OCR for Scanned PDFs:** Image-only PDFs without embedded text return an informative extraction error.
- **Lexical Retrieval in Offline Mode:** TF-IDF + cosine similarity relies on overlapping words/bigrams; synonym-only queries may trigger abstention if terms do not overlap.
- **Session-Scoped Chat History:** Case and document metadata persist in SQLite across restarts, while chat transcripts live in browser `st.session_state`.
