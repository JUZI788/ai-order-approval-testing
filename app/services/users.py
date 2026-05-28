from __future__ import annotations

import sqlite3

from app.db import get_connection, hash_password


def row_to_user(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def get_user_by_username(username: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, username, display_name, role, created_at
            FROM users
            WHERE username = ?
            """,
            (username,),
        ).fetchone()
    return row_to_user(row) if row else None


def get_user_with_password_by_username(username: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, username, password_hash, display_name, role, created_at
            FROM users
            WHERE username = ?
            """,
            (username,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, username, display_name, role, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
    return row_to_user(row) if row else None


def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash
