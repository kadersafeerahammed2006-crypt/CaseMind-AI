"""Unit tests for modules.database using temporary SQLite databases."""

from pathlib import Path
import sqlite3
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.database import DatabaseError, DatabaseManager


def test_database_initialization_and_table_creation(tmp_path: Path) -> None:
    db_file = tmp_path / "nested" / "test_casemind.db"
    db = DatabaseManager(db_path=db_file)

    assert db_file.exists()
    tables = db.list_tables()
    assert "cases" in tables
    assert "documents" in tables

    case_cols = {
        row["name"]
        for row in db.fetch_all("PRAGMA table_info(cases);")
    }
    assert case_cols == {
        "case_id",
        "case_title",
        "description",
        "status",
        "created_at",
        "updated_at",
    }

    doc_cols = {
        row["name"]
        for row in db.fetch_all("PRAGMA table_info(documents);")
    }
    assert doc_cols == {
        "document_id",
        "case_id",
        "filename",
        "file_type",
        "file_size",
        "page_count",
        "uploaded_at",
        "processing_status",
    }


def test_foreign_key_constraint_blocks_orphan_document(tmp_path: Path) -> None:
    db = DatabaseManager(db_path=tmp_path / "fk_test.db")

    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO documents (
                case_id, filename, file_type, file_size, page_count, uploaded_at, processing_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (999, "orphan.txt", "txt", 100, None, "2026-12-19T10:00:00+00:00", "processed"),
        )


def test_status_check_constraint_enforced_at_db_level(tmp_path: Path) -> None:
    db = DatabaseManager(db_path=tmp_path / "status_test.db")

    with pytest.raises(sqlite3.IntegrityError):
        db.execute_insert(
            """
            INSERT INTO cases (case_title, description, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            ("Fictional Case", "Desc", "Archived", "2026-12-19T10:00:00+00:00", "2026-12-19T10:00:00+00:00"),
        )


def test_database_persistence_after_reconnecting(tmp_path: Path) -> None:
    db_path = tmp_path / "persist_test.db"
    db1 = DatabaseManager(db_path=db_path)
    case_id = db1.execute_insert(
        """
        INSERT INTO cases (case_title, description, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?);
        """,
        ("Demo Persistence Case", "Synthetic test", "Open", "2026-12-19T10:00:00+00:00", "2026-12-19T10:00:00+00:00"),
    )

    # Reconnect using a brand new DatabaseManager instance
    db2 = DatabaseManager(db_path=db_path)
    row = db2.fetch_one("SELECT * FROM cases WHERE case_id = ?;", (case_id,))
    assert row is not None
    assert row["case_title"] == "Demo Persistence Case"
    assert row["status"] == "Open"


def test_database_error_does_not_leak_full_path(tmp_path: Path) -> None:
    secret_folder = tmp_path / "private_sensitive_dir"
    db = DatabaseManager(db_path=secret_folder / "safe.db")

    with pytest.raises(DatabaseError) as exc_info:
        db.fetch_all("SELECT * FROM nonexistent_table;")

    assert "private_sensitive_dir" not in str(exc_info.value)
