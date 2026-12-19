# Database & Case Management Architecture (`Task 06`)

## 1. Database Location & Initialization
- **Engine:** Python built-in `sqlite3`
- **Default Path:** `data/casemind.db` (configurable via `CASEMIND_DB_PATH` in `.env` or `DatabaseManager(db_path=...)`)
- **Initialization:** Instantiating `DatabaseManager()` or `CaseManager()` automatically creates parent directories and executes `CREATE TABLE IF NOT EXISTS` statements with `PRAGMA foreign_keys = ON`.

```python
from modules.database import DatabaseManager
from modules.case_manager import CaseManager

db = DatabaseManager()          # Auto-initializes data/casemind.db
cases = CaseManager(db=db)      # Ready for CRUD operations
```

## 2. Database Schema

### `cases`
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `case_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `case_title` | `TEXT` | `NOT NULL` |
| `description` | `TEXT` | `NOT NULL DEFAULT ''` |
| `status` | `TEXT` | `NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'In Progress', 'Closed'))` |
| `created_at` | `TEXT` | UTC ISO-8601 timestamp (`NOT NULL`) |
| `updated_at` | `TEXT` | UTC ISO-8601 timestamp (`NOT NULL`) |

### `documents` (Metadata Only — No Raw File Contents Stored)
| Column | Type | Constraints / Notes |
| :--- | :--- | :--- |
| `document_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `case_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY (case_id) REFERENCES cases(case_id) ON DELETE CASCADE` |
| `filename` | `TEXT` | `NOT NULL` (`UNIQUE (case_id, filename)`) |
| `file_type` | `TEXT` | `NOT NULL` (`pdf`, `docx`, `txt`) |
| `file_size` | `INTEGER` | `NOT NULL DEFAULT 0` (bytes) |
| `page_count` | `INTEGER` | Nullable (`NULL` for TXT/DOCX; `1..N` for PDF) |
| `uploaded_at` | `TEXT` | UTC ISO-8601 timestamp (`NOT NULL`) |
| `processing_status` | `TEXT` | `NOT NULL` (e.g., `processed`, `error`) |

## 3. Case Management API (`modules/case_manager.py`)
- `create_case(case_title, description="", status="Open") -> CaseRecord`
- `case_exists(case_id) -> bool`
- `get_case(case_id) -> CaseRecord | None`
- `get_all_cases() -> list[CaseRecord]`
- `update_case(case_id, case_title=None, description=None) -> CaseRecord | None`
- `update_case_status(case_id, status) -> CaseRecord | None`
- `delete_case(case_id) -> bool` *(cascades to delete linked `documents` rows)*
- `add_document(case_id, filename, file_type, file_size, page_count=None, processing_status="processed") -> DocumentRecord`
- `get_document(document_id) -> DocumentRecord | None`
- `get_case_documents(case_id) -> list[DocumentRecord]`
- `remove_document(document_id) -> bool`

## 4. Running Tests
All database and case manager tests run on isolated temporary databases (`tmp_path`):

```powershell
.\.venv\Scripts\pytest.exe -v tests/test_database.py tests/test_case_manager.py
```

Run the full test suite:

```powershell
.\.venv\Scripts\pytest.exe -v tests/
```
