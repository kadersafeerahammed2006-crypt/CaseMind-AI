# CaseMind AI — 5-Minute Hackathon Demo Script (`FOR06`)

**Target Time:** ~5 minutes | **Dataset:** Synthetic `Demo Case 001` (`CASE-2026-001`)

---

## Minute 0:00 – 0:45 | 1. Introduce the Real-World Problem & CaseMind AI
**Speaking Points:**
- *"In real investigations, analysts receive dozens of scattered files—police reports, witness statements, email exports, badge logs, and investigator notes. Finding exact dates, people, and contradictions manually wastes critical hours."*
- *"Generic AI chatbots are unsafe here because they guess when facts are missing and rarely show verifiable page-level sources."*
- *"Our solution for **Challenge FOR06 (ForensicQuery)** is **CaseMind AI**: an evidence-grounded forensic investigation assistant that cites exact source excerpts—and refuses to guess when evidence is missing."*

## Minute 0:45 – 1:30 | 2. Dashboard & One-Click Fictional Demo Case
**Action:**
1. Launch `.\.venv\Scripts\streamlit.exe run app.py` and show **Dashboard** (live SQLite metrics).
2. Navigate to **Cases** → click **Load Fictional Demo Case 001**.
3. Open **Documents** to show the 5 fictional records (`police_report.txt`, `witness_statement.txt`, `email_record.txt`, `activity_log.txt`, `investigation_notes.txt`) stored safely in `data/uploads/case_<id>/` with SQLite metadata.

**Speaking Points:**
- *"All files shown are 100% synthetic dummy records. Each case is strictly isolated in its own storage folder and search index."*

## Minute 1:30 – 2:30 | 3. Supported Question + Verified Citation
**Action:**
1. Open **AI Investigation Assistant**.
2. Click or enter: `"What item was confirmed missing from Locker 4?"`

**Expected Result:**
- Displays `Module MOD-X9 (Asset Tag: ASSET-7714)` with engine mode indicator (`Gemini API` or `Local Extractive Fallback (No LLM used)`).
- Expand **Supporting Evidence Citations** → highlights `police_report.txt`, relevance score, and exact verbatim excerpt.

## Minute 2:30 – 3:15 | 4. Insufficient-Evidence Abstention Demo
**Action:**
1. Ask: `"What was the vehicle registration number?"`

**Expected Result:**
- Displays warning: **`Insufficient evidence found in the uploaded documents.`** with **0 citations** (`abstained`).

**Speaking Points:**
- *"Notice CaseMind AI did not guess a plate number or invent a story—when evidence isn't in the case files, it explicitly abstains."*

## Minute 3:15 – 4:15 | 5. Conflicting Evidence & Evidence Viewer Verification
**Action:**
1. Ask: `"How does Priya Deshmukh's account of the East Corridor lighting compare with the other records?"`
2. Show the amber **Unresolved Discrepancy Detected** callout.
3. Open **Evidence Viewer** to show the retrieved excerpts alongside the **Full Document Text Inspector** (search keyword `"lights"` or `"MOD-X9"`).

**Speaking Points:**
- *"Priya recalled the East Corridor lights being off around 21:40, while maintenance emails, CCTV notes, and the police report record them operational. CaseMind AI highlights this as an **unresolved discrepancy**—never treating either claim as proven fact."*

## Minute 4:15 – 5:00 | 6. Analytics, Impact & Future Scope
**Action:**
1. Briefly show **Analytics** (live Plotly charts from SQLite).

**Speaking Points:**
- *"CaseMind AI works both with Google Gemini and 100% offline via our extractive fallback, backed by 66 automated tests. Next steps include OCR for scanned PDFs, semantic hybrid search, and exportable audit reports."*
