from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib
import sqlite3
from typing import Iterator

from app.core.config import get_settings


CHINA_TZ = timezone(timedelta(hours=8))

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('enterprise', 'operator', 'admin')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    amount REAL NOT NULL,
    description TEXT NOT NULL,
    remark TEXT,
    status TEXT NOT NULL,
    creator_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (creator_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS approval_logs (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    operator_id INTEGER NOT NULL,
    operator_role TEXT NOT NULL,
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    comment TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (operator_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS ai_results (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    result_type TEXT NOT NULL CHECK (result_type IN ('summary', 'approval_suggestion', 'risk')),
    status TEXT NOT NULL CHECK (status IN ('not_generated', 'generating', 'success', 'failed')),
    content_json TEXT,
    error_message TEXT,
    generated_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (order_id, result_type),
    FOREIGN KEY (order_id) REFERENCES orders(id)
);
"""

SEED_USERS = [
    (1, "enterprise_user", "企业用户", "enterprise"),
    (2, "operator_user", "运营人员", "operator"),
    (3, "admin_user", "管理员", "admin"),
]


def now_iso() -> str:
    return datetime.now(CHINA_TZ).isoformat(timespec="seconds")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_database_path() -> Path:
    return get_settings().database_path


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    database_path = get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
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


def initialize_database() -> None:
    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)
        seed_users(connection)


def seed_users(connection: sqlite3.Connection) -> None:
    created_at = now_iso()
    password_hash = hash_password("password123")
    connection.executemany(
        """
        INSERT INTO users (id, username, password_hash, display_name, role, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(username) DO UPDATE SET
            password_hash = excluded.password_hash,
            display_name = excluded.display_name,
            role = excluded.role
        """,
        [(user_id, username, password_hash, display_name, role, created_at) for user_id, username, display_name, role in SEED_USERS],
    )


def check_database() -> dict[str, object]:
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1")
            user_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        return {"status": "ok", "user_count": user_count}
    except sqlite3.Error as exc:
        return {"status": "error", "message": str(exc)}
