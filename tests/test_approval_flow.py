import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, initialize_database
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_database():
    initialize_database()
    with get_connection() as connection:
        connection.execute("DELETE FROM ai_results")
        connection.execute("DELETE FROM approval_logs")
        connection.execute("DELETE FROM orders")


def login(username: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "password123"},
    )
    assert response.status_code == 200
    return response.json()["data"]["access_token"]


def auth_header(username: str) -> dict:
    return {"Authorization": f"Bearer {login(username)}"}


def create_order() -> dict:
    response = client.post(
        "/api/v1/orders",
        json={
            "title": "审批流测试订单",
            "customer_name": "测试客户",
            "amount": 58000.0,
            "description": "用于审批流状态机测试。",
            "remark": "approval-flow",
        },
        headers=auth_header("enterprise_user"),
    )
    assert response.status_code == 200
    return response.json()["data"]


def submit_order(order_id: int):
    return client.post(
        f"/api/v1/orders/{order_id}/submit",
        json={"comment": "提交运营审核"},
        headers=auth_header("enterprise_user"),
    )


def operator_review(order_id: int, decision: str = "approve", comment: str = "运营审核意见"):
    return client.post(
        f"/api/v1/orders/{order_id}/operator-review",
        json={"decision": decision, "comment": comment},
        headers=auth_header("operator_user"),
    )


def admin_review(order_id: int, decision: str = "approve", comment: str = "管理员终审意见"):
    return client.post(
        f"/api/v1/orders/{order_id}/admin-review",
        json={"decision": decision, "comment": comment},
        headers=auth_header("admin_user"),
    )


def test_positive_approval_flow_reaches_completed_and_writes_logs():
    order = create_order()

    submit_response = submit_order(order["id"])
    operator_response = operator_review(order["id"], "approve", "运营通过")
    admin_response = admin_review(order["id"], "approve", "终审通过")

    assert submit_response.status_code == 200
    assert submit_response.json()["data"]["status"] == "pending_operator_review"
    assert operator_response.status_code == 200
    assert operator_response.json()["data"]["status"] == "pending_admin_review"
    assert admin_response.status_code == 200
    assert admin_response.json()["data"]["status"] == "completed"

    detail = client.get(f"/api/v1/orders/{order['id']}", headers=auth_header("admin_user")).json()["data"]
    assert detail["status"] == "completed"
    assert [log["action"] for log in detail["approval_logs"]] == [
        "submit",
        "operator_approve",
        "admin_approve",
    ]
    assert detail["approval_logs"][0]["from_status"] == "draft"
    assert detail["approval_logs"][2]["to_status"] == "completed"


def test_operator_reject_flow_reaches_operator_rejected():
    order = create_order()
    submit_order(order["id"])

    response = operator_review(order["id"], "reject", "运营驳回")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "operator_rejected"


def test_admin_reject_flow_reaches_admin_rejected():
    order = create_order()
    submit_order(order["id"])
    operator_review(order["id"], "approve")

    response = admin_review(order["id"], "reject", "终审驳回")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "admin_rejected"


def test_repeat_submit_returns_409():
    order = create_order()
    assert submit_order(order["id"]).status_code == 200

    response = submit_order(order["id"])

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_repeat_operator_review_returns_409():
    order = create_order()
    submit_order(order["id"])
    assert operator_review(order["id"], "approve").status_code == 200

    response = operator_review(order["id"], "reject")

    assert response.status_code == 409
    assert response.json()["message"] == "只有待运营审核订单可以执行运营审核"


def test_repeat_admin_review_on_completed_order_returns_409():
    order = create_order()
    submit_order(order["id"])
    operator_review(order["id"], "approve")
    assert admin_review(order["id"], "approve").status_code == 200

    response = admin_review(order["id"], "reject")

    assert response.status_code == 409
    assert response.json()["message"] == "只有待管理员终审订单可以执行终审"


def test_admin_cannot_skip_operator_review():
    order = create_order()
    submit_order(order["id"])

    response = admin_review(order["id"], "approve")

    assert response.status_code == 409
    assert response.json()["code"] == 40901


def test_wrong_roles_are_rejected():
    order = create_order()

    operator_submit = client.post(
        f"/api/v1/orders/{order['id']}/submit",
        json={"comment": "越权提交"},
        headers=auth_header("operator_user"),
    )
    enterprise_operator_review = client.post(
        f"/api/v1/orders/{order['id']}/operator-review",
        json={"decision": "approve", "comment": "越权运营审核"},
        headers=auth_header("enterprise_user"),
    )
    operator_admin_review = client.post(
        f"/api/v1/orders/{order['id']}/admin-review",
        json={"decision": "approve", "comment": "越权终审"},
        headers=auth_header("operator_user"),
    )

    assert operator_submit.status_code == 403
    assert enterprise_operator_review.status_code == 403
    assert operator_admin_review.status_code == 403


def test_review_comment_is_required():
    order = create_order()
    submit_order(order["id"])

    response = client.post(
        f"/api/v1/orders/{order['id']}/operator-review",
        json={"decision": "approve", "comment": ""},
        headers=auth_header("operator_user"),
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001


def test_invalid_review_decision_returns_400():
    order = create_order()
    submit_order(order["id"])

    response = client.post(
        f"/api/v1/orders/{order['id']}/operator-review",
        json={"decision": "maybe", "comment": "非法 decision"},
        headers=auth_header("operator_user"),
    )

    assert response.status_code == 400
    assert response.json()["code"] == 40001
