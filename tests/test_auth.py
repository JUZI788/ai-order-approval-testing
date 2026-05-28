import pytest
from fastapi.testclient import TestClient

from app.core.auth import require_roles
from app.core.exceptions import APIException
from app.db import initialize_database
from app.main import app
from app.models import UserRole


client = TestClient(app)


@pytest.fixture(autouse=True)
def ensure_database():
    initialize_database()


def login(username: str = "enterprise_user", password: str = "password123") -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_all_seed_users_can_login_and_receive_token():
    expected_roles = {
        "enterprise_user": "enterprise",
        "operator_user": "operator",
        "admin_user": "admin",
    }

    for username, role in expected_roles.items():
        data = login(username)
        assert data["access_token"]
        assert data["token_type"] == "Bearer"
        assert data["expires_in"] == 7200
        assert data["user"]["username"] == username
        assert data["user"]["role"] == role


def test_login_with_wrong_password_returns_401():
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "enterprise_user", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json() == {
        "code": 40101,
        "message": "用户名或密码错误",
        "data": None,
    }


def test_me_returns_current_user_for_valid_token():
    token = login()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["username"] == "enterprise_user"
    assert data["role"] == "enterprise"
    assert data["created_at"]


def test_me_without_token_returns_401():
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json() == {
        "code": 40101,
        "message": "未登录或 Token 无效",
        "data": None,
    }


def test_me_with_invalid_token_returns_401():
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.token"},
    )

    assert response.status_code == 401
    assert response.json()["code"] == 40101


def test_require_roles_rejects_mismatched_role_with_403():
    dependency = require_roles(UserRole.admin)

    with pytest.raises(APIException) as exc_info:
        dependency({"id": 1, "role": "enterprise"})

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == 40301
