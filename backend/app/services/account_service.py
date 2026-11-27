"""Small SQLite-backed accounts and personal task store."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


DB_PATH = Path(os.getenv("USER_DB_PATH", str(Path(__file__).resolve().parents[2] / "data" / "users.db")))
TOKEN_DAYS = 30
PBKDF2_ROUNDS = 310_000


@contextmanager
def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize() -> None:
    with _connect() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                faculty TEXT NOT NULL DEFAULT '',
                major TEXT NOT NULL DEFAULT '',
                cohort TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                due_date TEXT NOT NULL DEFAULT '',
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id, done, id DESC);
            CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
        """)


def _user(row: sqlite3.Row) -> dict[str, Any]:
    return {"id": row["id"], "email": row["email"], "faculty": row["faculty"], "major": row["major"], "cohort": row["cohort"]}


def create_account(email: str, password: str) -> dict[str, Any]:
    email = email.strip().lower()
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    try:
        with _connect() as db:
            cursor = db.execute(
                "INSERT INTO users(email,password_hash,salt,created_at) VALUES(?,?,?,?)",
                (email, digest.hex(), salt.hex(), datetime.now(timezone.utc).isoformat()),
            )
            row = db.execute("SELECT * FROM users WHERE id=?", (cursor.lastrowid,)).fetchone()
            return _user(row)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Email này đã được đăng ký.") from exc


def verify_account(email: str, password: str) -> dict[str, Any] | None:
    with _connect() as db:
        row = db.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    if row is None:
        return None
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(row["salt"]), PBKDF2_ROUNDS).hex()
    return _user(row) if hmac.compare_digest(check, row["password_hash"]) else None


def issue_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = (datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)).isoformat()
    with _connect() as db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (datetime.now(timezone.utc).isoformat(),))
        db.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)", (token_hash, user_id, expires))
    return token


def user_for_token(token: str) -> dict[str, Any] | None:
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        row = db.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                           WHERE s.token_hash=? AND s.expires_at>?""", (token_hash, now)).fetchone()
    return _user(row) if row else None


def revoke_session(token: str) -> None:
    with _connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))


def update_profile(user_id: int, faculty: str, major: str, cohort: str) -> dict[str, Any]:
    with _connect() as db:
        db.execute("UPDATE users SET faculty=?,major=?,cohort=? WHERE id=?", (faculty.strip(), major.strip(), cohort.strip(), user_id))
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return _user(row)


def list_tasks(user_id: int) -> list[dict[str, Any]]:
    with _connect() as db:
        rows = db.execute("SELECT id,title,due_date,done,created_at FROM tasks WHERE user_id=? ORDER BY done, due_date, id DESC", (user_id,)).fetchall()
    return [{**dict(row), "done": bool(row["done"])} for row in rows]


def add_task(user_id: int, title: str, due_date: str) -> dict[str, Any]:
    with _connect() as db:
        cursor = db.execute("INSERT INTO tasks(user_id,title,due_date,created_at) VALUES(?,?,?,?)", (user_id, title.strip(), due_date.strip(), datetime.now(timezone.utc).isoformat()))
        row = db.execute("SELECT id,title,due_date,done,created_at FROM tasks WHERE id=? AND user_id=?", (cursor.lastrowid, user_id)).fetchone()
    return {**dict(row), "done": bool(row["done"])}


def update_task(user_id: int, task_id: int, *, done: bool | None = None, title: str | None = None, due_date: str | None = None) -> dict[str, Any] | None:
    with _connect() as db:
        row = db.execute("SELECT id,title,due_date,done,created_at FROM tasks WHERE id=? AND user_id=?", (task_id, user_id)).fetchone()
        if not row:
            return None
        db.execute("UPDATE tasks SET done=?, title=?, due_date=? WHERE id=? AND user_id=?", (int(row["done"]) if done is None else int(done), row["title"] if title is None else title.strip(), row["due_date"] if due_date is None else due_date.strip(), task_id, user_id))
        row = db.execute("SELECT id,title,due_date,done,created_at FROM tasks WHERE id=? AND user_id=?", (task_id, user_id)).fetchone()
    return {**dict(row), "done": bool(row["done"])}


def delete_task(user_id: int, task_id: int) -> bool:
    with _connect() as db:
        cursor = db.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, user_id))
    return cursor.rowcount > 0
