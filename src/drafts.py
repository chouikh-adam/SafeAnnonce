from __future__ import annotations

import hashlib
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings


class DraftError(ValueError):
    pass


class DraftNotFoundError(DraftError):
    pass


class DraftForbiddenError(DraftError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def content_hash(reason: str, description: str) -> str:
    return hashlib.sha256(f"{reason}\0{description}".encode("utf-8")).hexdigest()


class DraftStore:
    def __init__(self, settings: Settings) -> None:
        self.path = settings.drafts_db_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        return connection

    def _init(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS drafts (
                    draft_id TEXT PRIMARY KEY,
                    owner_user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    thread_id TEXT NOT NULL,
                    listing_id TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    description TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    approval_token TEXT,
                    report_id TEXT,
                    version INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS draft_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    draft_id TEXT NOT NULL REFERENCES drafts(draft_id),
                    action TEXT NOT NULL,
                    actor_user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_drafts_owner ON drafts(owner_user_id);
                """
            )

    @staticmethod
    def _public(row: sqlite3.Row) -> dict:
        data = dict(row)
        data.pop("approval_token", None)
        return data

    def create_draft(
        self,
        owner_user_id: str,
        role: str,
        thread_id: str,
        listing_id: str,
        reason: str,
        description: str,
    ) -> dict:
        draft_id = f"draft_{secrets.token_hex(8)}"
        now = _now()
        digest = content_hash(reason, description)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO drafts(
                    draft_id, owner_user_id, role, thread_id, listing_id, reason,
                    description, content_hash, status, approval_token, report_id,
                    version, created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?, 'proposed', NULL, NULL, 1, ?, ?)
                """,
                (
                    draft_id,
                    owner_user_id,
                    role,
                    thread_id,
                    listing_id,
                    reason,
                    description,
                    digest,
                    now,
                    now,
                ),
            )
            connection.execute(
                "INSERT INTO draft_events(draft_id, action, actor_user_id, created_at) VALUES(?,?,?,?)",
                (draft_id, "proposed", owner_user_id, now),
            )
        return self.get_draft(draft_id, owner_user_id)

    def _owned(self, connection: sqlite3.Connection, draft_id: str, owner_user_id: str) -> sqlite3.Row:
        row = connection.execute("SELECT * FROM drafts WHERE draft_id=?", (draft_id,)).fetchone()
        if row is None:
            raise DraftNotFoundError("brouillon introuvable")
        if row["owner_user_id"] != owner_user_id:
            raise DraftForbiddenError("brouillon appartenant à un autre utilisateur")
        return row

    def get_draft(self, draft_id: str, owner_user_id: str | None = None) -> dict:
        with self._connect() as connection:
            if owner_user_id is None:
                row = connection.execute("SELECT * FROM drafts WHERE draft_id=?", (draft_id,)).fetchone()
                if row is None:
                    raise DraftNotFoundError("brouillon introuvable")
            else:
                row = self._owned(connection, draft_id, owner_user_id)
            return self._public(row)

    def get_draft_internal(self, draft_id: str, owner_user_id: str) -> sqlite3.Row:
        with self._connect() as connection:
            return self._owned(connection, draft_id, owner_user_id)

    def approve_draft(self, draft_id: str, owner_user_id: str, token: str) -> dict:
        now = _now()
        with self._connect() as connection:
            row = self._owned(connection, draft_id, owner_user_id)
            if row["status"] != "proposed":
                raise DraftError("brouillon déjà traité")
            connection.execute(
                "UPDATE drafts SET status='approved', approval_token=?, updated_at=? WHERE draft_id=?",
                (token, now, draft_id),
            )
            connection.execute(
                "INSERT INTO draft_events(draft_id, action, actor_user_id, created_at) VALUES(?,?,?,?)",
                (draft_id, "approved", owner_user_id, now),
            )
        return self.get_draft(draft_id, owner_user_id)

    def reject_draft(self, draft_id: str, owner_user_id: str) -> dict:
        now = _now()
        with self._connect() as connection:
            self._owned(connection, draft_id, owner_user_id)
            connection.execute(
                "UPDATE drafts SET status='rejected', approval_token=NULL, updated_at=? WHERE draft_id=?",
                (now, draft_id),
            )
            connection.execute(
                "INSERT INTO draft_events(draft_id, action, actor_user_id, created_at) VALUES(?,?,?,?)",
                (draft_id, "rejected", owner_user_id, now),
            )
        return self.get_draft(draft_id, owner_user_id)

    def edit_draft(self, draft_id: str, owner_user_id: str, reason: str, description: str) -> dict:
        now = _now()
        digest = content_hash(reason, description)
        with self._connect() as connection:
            row = self._owned(connection, draft_id, owner_user_id)
            if row["status"] == "created":
                raise DraftError("signalement déjà créé")
            connection.execute(
                """
                UPDATE drafts SET reason=?, description=?, content_hash=?, status='proposed',
                    approval_token=NULL, version=version+1, updated_at=? WHERE draft_id=?
                """,
                (reason, description, digest, now, draft_id),
            )
            connection.execute(
                "INSERT INTO draft_events(draft_id, action, actor_user_id, created_at) VALUES(?,?,?,?)",
                (draft_id, "edited", owner_user_id, now),
            )
        return self.get_draft(draft_id, owner_user_id)

    def mark_created(self, draft_id: str, owner_user_id: str, report_id: str) -> dict:
        now = _now()
        with self._connect() as connection:
            self._owned(connection, draft_id, owner_user_id)
            connection.execute(
                "UPDATE drafts SET status='created', report_id=?, approval_token=NULL, updated_at=? WHERE draft_id=?",
                (report_id, now, draft_id),
            )
            connection.execute(
                "INSERT INTO draft_events(draft_id, action, actor_user_id, created_at) VALUES(?,?,?,?)",
                (draft_id, "created", owner_user_id, now),
            )
        return self.get_draft(draft_id, owner_user_id)

    def events(self, draft_id: str, owner_user_id: str) -> list[dict]:
        with self._connect() as connection:
            self._owned(connection, draft_id, owner_user_id)
            rows = connection.execute(
                "SELECT action, actor_user_id, created_at FROM draft_events WHERE draft_id=? ORDER BY event_id",
                (draft_id,),
            ).fetchall()
            return [dict(row) for row in rows]
