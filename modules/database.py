"""SQLite database persistence layer for CaseMind AI.

Manages local SQLite storage for investigation cases and document metadata
with foreign-key enforcement, parameterized queries, and safe transactions.
"""

from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from typing import Any, Iterator

DEFAULT_DB_PATH = "data/casemind.db"
VALID_CASE_STATUSES = ("Open", "In Progress", "Closed")


class DatabaseError(RuntimeError):
    """Safe database exception that avoids exposing sensitive local paths."""


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the SQLite database path from argument or environment variable."""
    raw = db_path if db_path is not None else os.getenv("CASEMIND_DB_PATH", DEFAULT_DB_PATH)
    cleaned = str(raw).strip() or DEFAULT_DB_PATH
    return Path(cleaned)


class DatabaseManager:
    """Thread-safe, short-lived connection manager for CaseMind AI SQLite storage."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = resolve_db_path(db_path)
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a parameterized SQLite connection with foreign keys enabled."""
        conn: sqlite3.Connection | None = None
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except sqlite3.IntegrityError:
            if conn is not None:
                conn.rollback()
            raise
        except sqlite3.Error as exc:
            if conn is not None:
                conn.rollback()
            raise DatabaseError(f"Database operation failed: {type(exc).__name__}") from exc
        finally:
            if conn is not None:
                conn.close()

    def initialize(self) -> None:
        """Create required database tables if they do not already exist."""
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Open'
                        CHECK (status IN ('Open', 'In Progress', 'Closed')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    document_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_size INTEGER NOT NULL DEFAULT 0,
                    page_count INTEGER,
                    uploaded_at TEXT NOT NULL,
                    processing_status TEXT NOT NULL,
                    FOREIGN KEY (case_id) REFERENCES cases(case_id) ON DELETE CASCADE,
                    UNIQUE (case_id, filename)
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_documents_case_id
                ON documents(case_id);
                """
            )

    def list_tables(self) -> list[str]:
        """Return user table names present in the database."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name;
                """
            ).fetchall()
            return [str(r["name"]) for r in rows]

    def execute_insert(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        """Execute an INSERT statement and return the newly created row ID."""
        with self._connect() as conn:
            cursor = conn.execute(sql, params)
            return int(cursor.lastrowid)

    def execute_write(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        """Execute an UPDATE or DELETE statement and return affected row count."""
        with self._connect() as conn:
            cursor = conn.execute(sql, params)
            return int(cursor.rowcount)

    def fetch_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        """Execute a SELECT query and return a single row dict or None."""
        with self._connect() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row is not None else None

    def fetch_all(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Execute a SELECT query and return all rows as dicts."""
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(row) for row in rows]
