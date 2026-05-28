import sqlite3

from app.db import get_database_path, initialize_database


def test_initialize_database_creates_required_tables_and_seed_users():
    initialize_database()

    database_path = get_database_path()
    assert database_path.exists()

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        users = connection.execute(
            "SELECT username, role FROM users ORDER BY id"
        ).fetchall()

    assert {"users", "orders", "approval_logs", "ai_results"}.issubset(tables)
    assert users == [
        ("enterprise_user", "enterprise"),
        ("operator_user", "operator"),
        ("admin_user", "admin"),
    ]
