from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    doc_type TEXT,
    ingested_at TEXT NOT NULL,
    raw_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS extracted_fields (
    doc_id INTEGER PRIMARY KEY,
    vessel_name TEXT,
    reg_number TEXT,
    issue_date TEXT,
    expiry_date TEXT,
    doc_type TEXT,
    incident_category TEXT,
    observations_json TEXT,
    actions_json TEXT,
    raw_json TEXT,
    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS risk_flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id INTEGER NOT NULL,
    flag_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    justification TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (doc_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_flags_doc ON risk_flags(doc_id);
CREATE INDEX IF NOT EXISTS idx_flags_severity ON risk_flags(severity);
CREATE INDEX IF NOT EXISTS idx_fields_expiry ON extracted_fields(expiry_date);
"""


def init_db() -> None:
    config.ensure_dirs()
    with connect() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    config.ensure_dirs()
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def insert_document(filename: str, doc_type: str | None, raw_text: str) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, doc_type, ingested_at, raw_text) VALUES (?, ?, ?, ?)",
            (filename, doc_type, datetime.utcnow().isoformat(timespec="seconds"), raw_text),
        )
        return int(cur.lastrowid)


def upsert_extracted_fields(doc_id: int, fields: dict[str, Any]) -> None:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO extracted_fields
                (doc_id, vessel_name, reg_number, issue_date, expiry_date,
                 doc_type, incident_category, observations_json, actions_json, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                vessel_name=excluded.vessel_name,
                reg_number=excluded.reg_number,
                issue_date=excluded.issue_date,
                expiry_date=excluded.expiry_date,
                doc_type=excluded.doc_type,
                incident_category=excluded.incident_category,
                observations_json=excluded.observations_json,
                actions_json=excluded.actions_json,
                raw_json=excluded.raw_json
            """,
            (
                doc_id,
                fields.get("vessel_name"),
                fields.get("reg_number"),
                fields.get("issue_date"),
                fields.get("expiry_date"),
                fields.get("doc_type"),
                fields.get("incident_category"),
                json.dumps(fields.get("observations") or []),
                json.dumps(fields.get("follow_up_actions") or []),
                json.dumps(fields, default=str),
            ),
        )
        if fields.get("doc_type"):
            conn.execute(
                "UPDATE documents SET doc_type = ? WHERE id = ?",
                (fields.get("doc_type"), doc_id),
            )


def insert_risk_flag(doc_id: int, flag_type: str, severity: str, justification: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO risk_flags (doc_id, flag_type, severity, justification, created_at) VALUES (?, ?, ?, ?, ?)",
            (doc_id, flag_type, severity, justification, datetime.utcnow().isoformat(timespec="seconds")),
        )


def clear_flags_for_doc(doc_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM risk_flags WHERE doc_id = ?", (doc_id,))


def all_documents() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute("SELECT * FROM documents ORDER BY ingested_at DESC"))


def all_fields() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(
            conn.execute(
                """
                SELECT f.*, d.filename, d.ingested_at
                FROM extracted_fields f
                JOIN documents d ON d.id = f.doc_id
                ORDER BY d.ingested_at DESC
                """
            )
        )


def all_flags() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(
            conn.execute(
                """
                SELECT r.*, d.filename
                FROM risk_flags r
                JOIN documents d ON d.id = r.doc_id
                ORDER BY r.created_at DESC
                """
            )
        )


def fields_for_doc(doc_id: int) -> sqlite3.Row | None:
    with connect() as conn:
        cur = conn.execute("SELECT * FROM extracted_fields WHERE doc_id = ?", (doc_id,))
        return cur.fetchone()


def documents_by_filename(filename: str) -> sqlite3.Row | None:
    with connect() as conn:
        cur = conn.execute("SELECT * FROM documents WHERE filename = ? ORDER BY id DESC LIMIT 1", (filename,))
        return cur.fetchone()
