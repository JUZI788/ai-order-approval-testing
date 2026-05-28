import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, hash_password, initialize_database, now_iso
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_database():
    initialize_database()
    with get_connection() as connection:
        connection.execute("DELETE FROM ai_results")
        connection.execute("DELETE FROM approval_logs")
        connection.execute("DELETE FROM orders")
        connection.execute("DELETE FROM users WHERE username = ?", ("enterprise_user_2",))


def login(username: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "password123"},
    )
    assert response.status_code == 200
    return response.json()["data"]["access_token"]


def auth_header(username: str) -> dict:
    return {"Authorization": f"Bearer {login(username)}"}


def valid_order_payload(**overrides):
    payload = {
        "title": "办公设备采购订单",
        "customer_name": "上海示例科技有限公司",
        "amount": 58000.0,
        "description": "采购一批办公电脑和显示器。",
        "remark": "希望本月内完成审批。",
    }
    payload.update(overrides)
    return payload


def create_order(**overrides) -> dict:
    response = client.post(
        "/api/v1/orders",
        json=valid_order_payload(**overrides),
        headers=auth_header("enterprise_user"),
    )
    assert response.status_code == 200
    return response.json()["data"]


def add_second_enterprise_user() -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users (username, password_hash, display_name, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("enterprise_user_2", hash_password("password123"), "企业用户二", "enterprise", now_iso()),
        )
        return cursor.lastrowid


def insert_order_for_user(creator_id: int, status: str = "draft", title: str = "测试订单") -> int:
    timestamp = now_iso()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO orders (
                title, customer_name, amount, description, remark, status,
                creator_id, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (title, "测试客户", 1000.0, "测试订单说明", None, status, creator_id, timestamp, timestamp),
        )
        return cursor.lastrowid


def update_order_status(order_id: int, status: str):
    with get_connection() as connection:
        connection.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (status, now_iso(), order_id),
        )


def test_enterprise_user_can_create_order_as_draft():
    data = create_order()

    assert data["status"] == "draft"
    assert data["status_text"] == "草稿"
    assert data["creator_id"] == 1
    assert data["creator_name"] == "企业用户"


def test_non_enterprise_user_cannot_create_order():
    response = client.post(
        "/api/v1/orders",
        json=valid_order_payload(),
        headers=auth_header("operator_user"),
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301


@pytest.mark.parametrize(
    "field,value",
    [
        ("title", ""),
        ("customer_name", ""),
        ("amount", 0),
        ("description", ""),
        ("remark", "x" * 501),
    ],
)
def test_create_order_validates_fields(field, value):
    response = client.post(
        "/api/v1/orders",
        json=valid_order_payload(**{field: value}),
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_enterprise_user_can_list_only_own_orders_with_filters():
    second_user_id = add_second_enterprise_user()
    create_order(title="办公设备采购订单", customer_name="上海示例科技有限公司")
    insert_order_for_user(second_user_id, title="他人订单")

    response = client.get(
        "/api/v1/orders?keyword=办公&page=1&page_size=10",
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["title"] == "办公设备采购订单"


def test_admin_can_list_all_orders_and_filter_by_status():
    draft_order = create_order(title="草稿订单")
    pending_order = create_order(title="待审核订单")
    update_order_status(pending_order["id"], "pending_operator_review")

    response = client.get(
        "/api/v1/orders?status=pending_operator_review",
        headers=auth_header("admin_user"),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] != draft_order["id"]
    assert data["items"][0]["status"] == "pending_operator_review"


def test_operator_list_defaults_to_pending_operator_review_scope():
    draft_order = create_order(title="草稿订单")
    pending_order = create_order(title="待运营审核订单")
    update_order_status(pending_order["id"], "pending_operator_review")

    response = client.get("/api/v1/orders", headers=auth_header("operator_user"))

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] != draft_order["id"]
    assert data["items"][0]["status"] == "pending_operator_review"


def test_invalid_status_filter_returns_400():
    response = client.get(
        "/api/v1/orders?status=bad_status",
        headers=auth_header("admin_user"),
    )

    assert response.status_code == 400
    assert response.json()["errors"] == [{"field": "status", "reason": "订单状态不存在"}]


def test_order_detail_returns_ai_defaults_and_approval_logs():
    order = create_order()

    response = client.get(
        f"/api/v1/orders/{order['id']}",
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == order["id"]
    assert data["ai_summary"]["status"] == "not_generated"
    assert data["ai_approval_suggestion"]["status"] == "not_generated"
    assert data["ai_risk"]["risk_tags"] == []
    assert data["approval_logs"] == []


def test_enterprise_user_cannot_get_other_user_order_detail():
    second_user_id = add_second_enterprise_user()
    order_id = insert_order_for_user(second_user_id)

    response = client.get(
        f"/api/v1/orders/{order_id}",
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 403
    assert response.json()["message"] == "无权查看该订单"


def test_update_draft_order_success():
    order = create_order()

    response = client.put(
        f"/api/v1/orders/{order['id']}/draft",
        json=valid_order_payload(title="更新后的订单", amount=62000.0),
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["title"] == "更新后的订单"
    assert data["amount"] == 62000.0
    assert data["status"] == "draft"


def test_update_draft_order_rejects_non_draft_status():
    order = create_order()
    update_order_status(order["id"], "pending_operator_review")

    response = client.put(
        f"/api/v1/orders/{order['id']}/draft",
        json=valid_order_payload(title="不允许更新"),
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_update_draft_order_rejects_other_user_order():
    second_user_id = add_second_enterprise_user()
    order_id = insert_order_for_user(second_user_id)

    response = client.put(
        f"/api/v1/orders/{order_id}/draft",
        json=valid_order_payload(title="不允许更新"),
        headers=auth_header("enterprise_user"),
    )

    assert response.status_code == 403
    assert response.json()["code"] == 40301


def test_missing_token_on_orders_returns_401():
    response = client.get("/api/v1/orders")

    assert response.status_code == 401
    assert response.json()["code"] == 40101
