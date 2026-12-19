"""Case and document-metadata management module for CaseMind AI.

Provides validated CRUD operations on top of DatabaseManager without
duplicating SQL logic or storing raw document contents.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from modules.database import DatabaseManager, VALID_CASE_STATUSES


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class CaseRecord:
    """Investigation case metadata record."""

    case_id: int
    case_title: str
    description: str
    status: str
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: dict) -> CaseRecord:
        return cls(
            case_id=int(row["case_id"]),
            case_title=str(row["case_title"]),
            description=str(row["description"]),
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DocumentRecord:
    """Uploaded document metadata record belonging to a case."""

    document_id: int
    case_id: int
    filename: str
    file_type: str
    file_size: int
    page_count: int | None
    uploaded_at: str
    processing_status: str

    @classmethod
    def from_row(cls, row: dict) -> DocumentRecord:
        page_val = row["page_count"]
        return cls(
            document_id=int(row["document_id"]),
            case_id=int(row["case_id"]),
            filename=str(row["filename"]),
            file_type=str(row["file_type"]),
            file_size=int(row["file_size"]),
            page_count=int(page_val) if page_val is not None else None,
            uploaded_at=str(row["uploaded_at"]),
            processing_status=str(row["processing_status"]),
        )

    def to_dict(self) -> dict:
        return asdict(self)


def _validate_status(status: str) -> str:
    cleaned = (status or "").strip()
    if cleaned not in VALID_CASE_STATUSES:
        allowed = ", ".join(VALID_CASE_STATUSES)
        raise ValueError(f"Invalid case status '{status}'. Allowed statuses: {allowed}.")
    return cleaned


class CaseManager:
    """High-level manager for investigation cases and document metadata."""

    def __init__(self, db: DatabaseManager | None = None, db_path: str | Path | None = None) -> None:
        self.db = db if db is not None else DatabaseManager(db_path=db_path)

    def create_case(
        self,
        case_title: str,
        description: str = "",
        status: str = "Open",
    ) -> CaseRecord:
        """Create and persist a new investigation case."""
        clean_title = (case_title or "").strip()
        if not clean_title:
            raise ValueError("Case title is required and cannot be empty.")

        clean_desc = (description or "").strip()
        clean_status = _validate_status(status)
        now = _utc_now_iso()

        case_id = self.db.execute_insert(
            """
            INSERT INTO cases (case_title, description, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (clean_title, clean_desc, clean_status, now, now),
        )
        created = self.get_case(case_id)
        if created is None:
            raise RuntimeError("Failed to retrieve newly created case.")
        return created

    def case_exists(self, case_id: int) -> bool:
        """Return True if a case with `case_id` exists."""
        if not isinstance(case_id, int) or case_id <= 0:
            return False
        row = self.db.fetch_one(
            "SELECT 1 AS found FROM cases WHERE case_id = ?;",
            (case_id,),
        )
        return row is not None

    def get_case(self, case_id: int) -> CaseRecord | None:
        """Fetch a single case by ID, or None if not found."""
        if not isinstance(case_id, int) or case_id <= 0:
            return None
        row = self.db.fetch_one(
            """
            SELECT case_id, case_title, description, status, created_at, updated_at
            FROM cases
            WHERE case_id = ?;
            """,
            (case_id,),
        )
        return CaseRecord.from_row(row) if row is not None else None

    def get_all_cases(self) -> list[CaseRecord]:
        """Return all cases ordered from newest to oldest."""
        rows = self.db.fetch_all(
            """
            SELECT case_id, case_title, description, status, created_at, updated_at
            FROM cases
            ORDER BY case_id DESC;
            """
        )
        return [CaseRecord.from_row(row) for row in rows]

    def update_case(
        self,
        case_id: int,
        case_title: str | None = None,
        description: str | None = None,
    ) -> CaseRecord | None:
        """Update a case's title and/or description. Returns None if case does not exist."""
        existing = self.get_case(case_id)
        if existing is None:
            return None

        new_title = existing.case_title if case_title is None else (case_title or "").strip()
        if not new_title:
            raise ValueError("Case title cannot be empty.")

        new_desc = existing.description if description is None else (description or "").strip()
        now = _utc_now_iso()

        self.db.execute_write(
            """
            UPDATE cases
            SET case_title = ?, description = ?, updated_at = ?
            WHERE case_id = ?;
            """,
            (new_title, new_desc, now, case_id),
        )
        return self.get_case(case_id)

    def update_case_status(self, case_id: int, status: str) -> CaseRecord | None:
        """Update a case's workflow status. Validates status against allowed values."""
        clean_status = _validate_status(status)
        if not self.case_exists(case_id):
            return None

        now = _utc_now_iso()
        self.db.execute_write(
            """
            UPDATE cases
            SET status = ?, updated_at = ?
            WHERE case_id = ?;
            """,
            (clean_status, now, case_id),
        )
        return self.get_case(case_id)

    def delete_case(self, case_id: int) -> bool:
        """Delete a case and cascade-delete its associated document records."""
        if not self.case_exists(case_id):
            return False
        affected = self.db.execute_write(
            "DELETE FROM cases WHERE case_id = ?;",
            (case_id,),
        )
        return affected > 0

    def add_document(
        self,
        case_id: int,
        filename: str,
        file_type: str,
        file_size: int,
        page_count: int | None = None,
        processing_status: str = "processed",
    ) -> DocumentRecord:
        """Add document metadata to an existing case."""
        if not self.case_exists(case_id):
            raise ValueError(f"Case ID {case_id} does not exist.")

        clean_name = Path(filename or "").name.strip()
        if not clean_name:
            raise ValueError("Document filename cannot be empty.")

        clean_type = (file_type or "").strip().lower().lstrip(".")
        if not clean_type:
            raise ValueError("Document file_type cannot be empty.")

        if file_size is None or int(file_size) < 0:
            raise ValueError("Document file_size cannot be negative.")

        if page_count is not None and int(page_count) <= 0:
            raise ValueError("Document page_count must be positive when provided.")

        clean_proc_status = (processing_status or "").strip()
        if not clean_proc_status:
            raise ValueError("Document processing_status cannot be empty.")

        now = _utc_now_iso()
        try:
            doc_id = self.db.execute_insert(
                """
                INSERT INTO documents (
                    case_id, filename, file_type, file_size, page_count, uploaded_at, processing_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    case_id,
                    clean_name,
                    clean_type,
                    int(file_size),
                    int(page_count) if page_count is not None else None,
                    now,
                    clean_proc_status,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                f"A document named '{clean_name}' already exists in case {case_id}."
            ) from exc

        self.db.execute_write(
            "UPDATE cases SET updated_at = ? WHERE case_id = ?;",
            (now, case_id),
        )
        created = self.get_document(doc_id)
        if created is None:
            raise RuntimeError("Failed to retrieve newly created document record.")
        return created

    def get_document(self, document_id: int) -> DocumentRecord | None:
        """Fetch a single document metadata record by ID, or None if not found."""
        if not isinstance(document_id, int) or document_id <= 0:
            return None
        row = self.db.fetch_one(
            """
            SELECT document_id, case_id, filename, file_type, file_size,
                   page_count, uploaded_at, processing_status
            FROM documents
            WHERE document_id = ?;
            """,
            (document_id,),
        )
        return DocumentRecord.from_row(row) if row is not None else None

    def get_case_documents(self, case_id: int) -> list[DocumentRecord]:
        """Return all document metadata records belonging to `case_id`."""
        if not self.case_exists(case_id):
            return []
        rows = self.db.fetch_all(
            """
            SELECT document_id, case_id, filename, file_type, file_size,
                   page_count, uploaded_at, processing_status
            FROM documents
            WHERE case_id = ?
            ORDER BY document_id ASC;
            """,
            (case_id,),
        )
        return [DocumentRecord.from_row(row) for row in rows]

    def remove_document(self, document_id: int) -> bool:
        """Remove a document metadata record by ID. Returns False if not found."""
        existing = self.get_document(document_id)
        if existing is None:
            return False
        affected = self.db.execute_write(
            "DELETE FROM documents WHERE document_id = ?;",
            (document_id,),
        )
        if affected > 0:
            self.db.execute_write(
                "UPDATE cases SET updated_at = ? WHERE case_id = ?;",
                (_utc_now_iso(), existing.case_id),
            )
        return affected > 0
