"""
app/storage.py — SQLite storage layer using the built-in sqlite3 module.

Exposes init_db() and four CRUD functions:
  create_complaint, get_complaint, list_complaints, update_complaint
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.models import Complaint

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "campusfix.db"


def _get_connection() -> sqlite3.Connection:
    """Return a connection to the SQLite database (autocommit mode)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    """Create the complaints table if it doesn't exist."""
    with _get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id              TEXT    PRIMARY KEY,
                raw_text        TEXT    NOT NULL,
                category        TEXT,
                urgency         TEXT,
                action_taken    TEXT,
                reasoning_log   TEXT,
                status          TEXT    NOT NULL DEFAULT 'pending',
                created_at      TEXT    NOT NULL
            )
            """
        )


def _row_to_complaint(row: sqlite3.Row) -> Complaint:
    """Convert a sqlite3.Row into a Complaint model."""
    return Complaint(
        id=row["id"],
        raw_text=row["raw_text"],
        category=row["category"],
        urgency=row["urgency"],
        action_taken=row["action_taken"],
        reasoning_log=row["reasoning_log"],
        status=row["status"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def create_complaint(raw_text: str) -> Complaint:
    """Insert a new complaint with a generated UUID and return it."""
    now = datetime.now(timezone.utc).isoformat()
    complaint_id = uuid.uuid4().hex
    with _get_connection() as conn:
        conn.execute(
            """
            INSERT INTO complaints (id, raw_text, status, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (complaint_id, raw_text, "pending", now),
        )
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return _row_to_complaint(row)


def get_complaint(complaint_id: str) -> Optional[Complaint]:
    """Return a single complaint by its string ID, or None."""
    with _get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return _row_to_complaint(row) if row else None


def list_complaints() -> list[Complaint]:
    """Return all complaints ordered by creation time (newest first)."""
    with _get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM complaints ORDER BY created_at DESC"
        ).fetchall()
        return [_row_to_complaint(r) for r in rows]


def update_complaint(
    complaint_id: str,
    *,
    category: Optional[str] = None,
    urgency: Optional[str] = None,
    status: Optional[str] = None,
    action_taken: Optional[str] = None,
    reasoning_log: Optional[str] = None,
) -> Optional[Complaint]:
    """Update select fields on an existing complaint. Returns the updated row."""
    updates: dict[str, str] = {}
    if category is not None:
        updates["category"] = category
    if urgency is not None:
        updates["urgency"] = urgency
    if status is not None:
        updates["status"] = status
    if action_taken is not None:
        updates["action_taken"] = action_taken
    if reasoning_log is not None:
        updates["reasoning_log"] = reasoning_log

    if not updates:
        return get_complaint(complaint_id)

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [complaint_id]

    with _get_connection() as conn:
        conn.execute(
            f"UPDATE complaints SET {set_clause} WHERE id = ?", values
        )
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return _row_to_complaint(row) if row else None
